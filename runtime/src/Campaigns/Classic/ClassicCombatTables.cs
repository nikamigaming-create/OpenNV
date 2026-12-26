namespace OpenNV.Runtime.Campaigns.Classic;

internal sealed record ClassicCriticalRow(int Multiplier, int Flags, int Stat, int Modifier, int FailedFlags, int Message, int FailedMessage);

/// <summary>What an attack can do to a body besides removing health.</summary>
internal static class ClassicHitFlags
{
    internal const int KnockedOut = 1, KnockedDown = 2, LeftLeg = 4, RightLeg = 8, LeftArm = 16, RightArm = 32, Blind = 64, Dead = 128,
        BypassArmor = 0x800, Explode = 0x1000, Destroy = 0x2000, Drop = 0x4000, LoseTurn = 0x8000, HitSelf = 0x10000, LoseAmmunition = 0x20000,
        HurtSelf = 0x80000, RandomLimb = 0x200000;
    internal const int Lasting = KnockedOut | KnockedDown | LeftLeg | RightLeg | LeftArm | RightArm | Blind | Dead | LoseTurn;
}

/// <summary>Critical hit and critical failure tables, read in place from the installed game's own program.</summary>
internal sealed class ClassicCombatTables
{
    private const int Locations = 9, Severities = 6, FailureTypes = 7, FailureSeverities = 5;
    private static readonly int[] CriticalLimits = [20, 45, 70, 90, 100], FailureLimits = [20, 50, 75, 95];
    private readonly ClassicCriticalRow[] _criticals;
    private readonly int[] _failures;
    internal int BodyTypes => _criticals.Length / (Locations * Severities) - 1;

    private ClassicCombatTables(ClassicCriticalRow[] criticals, int[] failures)
    {
        _criticals = criticals;
        _failures = failures;
    }

    internal static ClassicCombatTables Read(byte[] program)
    {
        const int words = 7, group = Locations * Severities;
        int Word(long offset) => offset < 0 || offset > program.Length - 4 ? int.MinValue
            : System.Buffers.Binary.BinaryPrimitives.ReadInt32LittleEndian(program.AsSpan((int)offset));
        ClassicCriticalRow Row(long offset) => new(Word(offset), Word(offset + 4), Word(offset + 8), Word(offset + 12), Word(offset + 16), Word(offset + 20), Word(offset + 24));
        static bool Valid(ClassicCriticalRow row) => row.Multiplier is >= 1 and <= 20 && row.Stat is >= -1 and <= 6 && row.Modifier is >= -10 and <= 10 &&
            row.Flags is >= 0 and < 1 << 24 && row.FailedFlags is >= 0 and < 1 << 24 && row.Message is > 0 and < 100000;
        // A torso hit on the first body type has the same six outcomes in both
        // games. They sit in the fourth of nine location rows.
        int[][] torso = [[3, 0, -1, 0, 0], [3, 0x800, -1, 0, 0], [4, 0x802, -1, 0, 0], [4, 0x802, -1, 0, 0], [6, 0x801, -1, 0, 0], [6, 0x80, -1, 0, 0]];
        var criticals = new List<ClassicCriticalRow>();
        for (var at = 0L; at <= program.Length - 4 && criticals.Count == 0; at += 4)
        {
            if (!torso.Select((row, index) => (row, index)).All(item => item.row.Select((value, column) => (value, column))
                .All(cell => Word(at + item.index * words * 4 + cell.column * 4) == cell.value))) continue;
            var start = at - 3 * Severities * words * 4;
            for (var body = 0; ; body++)
            {
                var rows = Enumerable.Range(0, group).Select(index => Row(start + (body * group + index) * words * 4L)).ToArray();
                if (!rows.All(Valid)) break;
                criticals.AddRange(rows);
            }
        }
        int[] first = [0, 0x8000, 0x8000, 0x80002, 0x200000];
        var failures = Array.Empty<int>();
        for (var at = 0L; at <= program.Length - 4 && failures.Length == 0; at += 4)
            if (first.Select((value, index) => (value, index)).All(item => Word(at + item.index * 4) == item.value))
                failures = Enumerable.Range(0, FailureTypes * FailureSeverities).Select(index => Word(at + index * 4L)).ToArray();
        if (criticals.Count < 2 * group || failures.Length == 0 || failures.Any(flags => flags is < 0 or >= 1 << 24))
            throw new InvalidDataException("The installed game program holds no recognizable critical hit tables.");
        return new([.. criticals], failures);
    }

    /// <summary>The player's own row follows every creature type.</summary>
    internal ClassicCriticalRow Critical(int? bodyType, int location, int roll)
    {
        var body = bodyType ?? BodyTypes;
        if (body < 0 || body > BodyTypes || location is < 0 or >= Locations) throw new InvalidDataException("A critical hit names an unknown body or location.");
        return _criticals[(body * Locations + location) * Severities + CriticalLimits.Count(limit => roll > limit)];
    }

    internal int Failure(int type, int roll) => _failures[Math.Clamp(type, 0, FailureTypes - 1) * FailureSeverities + FailureLimits.Count(limit => roll > limit)];
}
