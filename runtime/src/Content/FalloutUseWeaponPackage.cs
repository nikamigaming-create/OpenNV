using System.Buffers.Binary;

namespace OpenNV.Runtime.Content;

/// <summary>
/// How a routine uses a weapon: with which one or which kind, at whom or what, in how many volleys of how many shots, and whether the shots
/// are sure to land or do no harm.
/// </summary>
internal sealed record FalloutUseWeaponPackage(FalloutFormKey Form, FalloutFormKey? Weapon, uint WeaponKind, bool HasMark, bool AlwaysHits, bool NoDamage,
    bool CrouchToReload, bool HoldFireWhenBlocked, bool Volley, bool Repeats, int Volleys, int FewestShots, int MostShots, float ShortestPause, float LongestPause)
{
    /// <summary>
    /// Whether a weapon is of the kind a routine asks for by number instead of by name: 21 for fists and what is worn on them, 22 for what is
    /// swung, 23 for what is fired or thrown, anything else for all of them.
    /// </summary>
    internal static bool Serves(uint kind, uint animation, bool melee) => kind switch
    {
        21 => melee && animation == 0,
        22 => melee && animation != 0,
        23 => !melee,
        _ => true
    };

    internal static FalloutUseWeaponPackage Read(FalloutPluginRecord record)
    {
        if (FalloutPackageData.Read(record).Procedure != 16) throw new InvalidDataException("Package procedure is not Use Weapon.");
        var fields = record.ReadSubrecords().ToArray();
        var target = fields.Any(field => field.Signature == "PTDT") ? FalloutPackageTarget.Read(record) : null;
        var weapon = target is { Type: 1, Form: { } named } ? named : (FalloutFormKey?)null;
        var kind = target?.Type == 2 ? target.RawTarget : 0;
        var marked = fields.Any(field => field.Signature == "PTD2");
        var rows = fields.Where(field => field.Signature == "PKW3").ToArray();
        // With nothing said about it a weapon is fired shot by shot for as long as the routine lasts.
        if (rows.Length == 0) return new(record.FormKey, weapon, kind, marked, false, false, false, false, true, true, 1, 1, 1, 1, 2);
        if (rows.Length != 1 || rows[0].Data.Length != 24) throw new InvalidDataException("Use Weapon has invalid PKW3 extent/count.");
        var data = rows[0].Data.Span;
        var flags = BinaryPrimitives.ReadUInt32LittleEndian(data);
        int Short(ReadOnlySpan<byte> from) => BinaryPrimitives.ReadUInt16LittleEndian(from);
        var (fewest, most) = (Math.Max(1, Short(data[8..])), Math.Max(1, Short(data[10..])));
        var (shortest, longest) = (BinaryPrimitives.ReadSingleLittleEndian(data[12..]), BinaryPrimitives.ReadSingleLittleEndian(data[16..]));
        if (data[4] > 1 || data[5] > 1 || !float.IsFinite(shortest) || !float.IsFinite(longest) || shortest < 0 || longest < 0)
            throw new InvalidDataException("Use Weapon has an invalid firing pattern.");
        return new(record.FormKey, weapon, kind, marked, (flags & 1) != 0, (flags & 0x100) != 0, (flags & 0x10000) != 0, (flags & 0x1000000) != 0,
            data[4] == 1, data[5] == 1, Math.Max(1, Short(data[6..])), Math.Min(fewest, most), Math.Max(fewest, most),
            Math.Min(shortest, longest), Math.Max(shortest, longest));
    }
}

/// <summary>Counts out the volleys of a routine that uses a weapon: when the next is due, how many shots it has, and when the last is over.</summary>
internal sealed class FalloutVolleys(FalloutUseWeaponPackage use, Func<double> random)
{
    private double _wait;
    internal int Fired { get; private set; }
    internal bool Over => !use.Repeats && Fired >= use.Volleys && _wait <= 0;

    /// <param name="seconds">How much time went by.</param>
    /// <param name="ready">Whether the shooter is on the mark with nothing in between.</param>
    /// <param name="secondsPerShot">How long the weapon takes from one shot to the next.</param>
    /// <returns>How many shots to fire now; mostly none.</returns>
    internal int Advance(double seconds, bool ready, double secondsPerShot)
    {
        if (_wait > 0) _wait -= seconds;
        if (_wait > 0 || !ready || !use.Repeats && Fired >= use.Volleys) return 0;
        var shots = use.FewestShots + (int)Math.Min(use.MostShots - use.FewestShots, Math.Floor(random() * (use.MostShots - use.FewestShots + 1)));
        Fired = Math.Min(Fired, int.MaxValue - 1) + 1;
        _wait = shots * Math.Max(0, secondsPerShot);
        // A weapon held on automatic does not pause between its bursts.
        if (use.Volley && (use.Repeats || Fired < use.Volleys)) _wait += use.ShortestPause + random() * (use.LongestPause - use.ShortestPause);
        return shots;
    }
}
