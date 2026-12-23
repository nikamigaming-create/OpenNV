using System.Buffers.Binary;
using System.Security.Cryptography;
using System.Text;
using OpenNV.Runtime.Gameplay.State;

namespace OpenNV.Runtime.Content;

internal sealed record FalloutPatrolPoint(FalloutFormKey Reference, float[] Position, float WaitSeconds,
    bool FaceHeading, FalloutIdleCollection? Idles, FalloutPackageEvent? Arrival, FalloutFormKey? ArrivalIdle)
{
    /// <summary>A thing with a body, not a marker: it is walked up to, not onto.</summary>
    internal bool Solid { get; init; }
    internal float Reach => Solid ? 1.1f : .25f;
}

internal sealed record FalloutPatrolRoute(FalloutFormKey Package, string SourceSha256,
    IReadOnlyList<FalloutPatrolPoint> Points, bool Circular, bool Repeatable, int Radius, bool Running, bool WeaponDrawn)
{
    internal static bool RequiresLinkedStart(FalloutPluginRecord package)
    {
        if (FalloutPackageData.Read(package).Procedure != 13) return false;
        return FalloutPackageLocation.Read(package)?.Type != 0;
    }

    internal static FalloutPatrolRoute Read(FalloutPluginStack records, FalloutPluginRecord package, FalloutFormKey actor)
    {
        if (package.Signature != "PACK") throw new InvalidDataException("Patrol source is not PACK.");
        var fields = package.ReadSubrecords().ToArray();
        var data = FalloutPackageData.Read(package);
        if (data.Procedure != 13) throw new InvalidDataException("Package procedure is not Patrol.");
        var flags = data.Flags;
        const uint owned = 2 | 4 | 0x400 | 0x00800000 | 0x00001000 | 0x00002000 | 0x01000000 |
            FalloutScriptPackage.WeaponsUnequippedFlag;
        FalloutPackageParts.Manners(package, data, owned, 0, "PLD2", "PTDT", "PTD2");
        var location = FalloutPackageLocation.Read(package);
        var repeat = fields.FirstOrDefault(field => field.Signature == "PKPT" && field.Data.Length is 1 or 2) is { Signature: not null } shown ? shown.Data.Span[0] : (byte)0;
        if (repeat > 1) throw new InvalidDataException("Patrol repeat flag is invalid.");
        var radius = location?.Radius ?? 0;
        // A patrol walks from link to link. Unless it names its first point, that chain starts at what its actor is linked to.
        var first = location is { Type: 0, Form: { } named } ? named : Linked(records.GetEffective(actor)) ??
            throw new NotSupportedException("Patrol actor has no linked start reference.");
        using var hash = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        hash.AppendData(package.ReadData()); hash.AppendData(Encoding.UTF8.GetBytes(first.ToString()));
        var points = new List<FalloutPatrolPoint>(); var visited = new HashSet<FalloutFormKey>();
        FalloutFormKey? next = first;
        while (next is { } key && visited.Add(key))
        {
            var point = records.GetEffective(key);
            if (point.Signature is not ("REFR" or "ACHR" or "ACRE") || point.IsDeleted) throw new InvalidDataException("Patrol point is not a live placed reference.");
            var rows = point.ReadSubrecords().ToArray();
            var position = Required(rows, "DATA", 24);
            var xyz = Enumerable.Range(0, 3).Select(index => BinaryPrimitives.ReadSingleLittleEndian(position.Span[(index * 4)..])).ToArray();
            if (xyz.Any(value => !float.IsFinite(value))) throw new InvalidDataException("Patrol point position is invalid.");
            var wait = rows.Any(row => row.Signature == "XPRD") ? BinaryPrimitives.ReadSingleLittleEndian(Required(rows, "XPRD", 4).Span) : 0;
            if (!float.IsFinite(wait) || wait < 0) throw new InvalidDataException("Patrol wait duration is invalid.");
            var baseRecord = records.GetEffective(FalloutDialogueTopic.RequiredForm(point, "NAME"));
            var solid = baseRecord.Signature != "IDLM" && !FalloutNewVegasBuiltinForms.IsInternalStatic(baseRecord.Signature, records.RuntimeFormId(baseRecord.FormKey));
            if (solid) FalloutPackageParts.Report(package.FormKey, $"using the {baseRecord.Signature} at a patrol point");
            var marker = Array.FindIndex(rows, row => row.Signature == "XPPA");
            FalloutPackageEvent? arrival = null; FalloutFormKey? idle = null;
            if (marker >= 0)
            {
                if (rows.Count(row => row.Signature == "XPPA") != 1 || rows[marker].Data.Length != 0)
                    throw new InvalidDataException("Patrol arrival marker is invalid.");
                var eventFields = rows.Skip(marker + 1).TakeWhile(row => row.Signature is "INAM" or "SCHR" or "SCDA" or "SCTX" or "SCRO" or "SCRV" or "SLSD" or "SCVR" or "TNAM").ToArray();
                arrival = new(point, "XPPA", eventFields);
                if (eventFields.Any(row => row.Signature == "INAM")) idle = point.Plugin.AdjustOptionalFormId(BinaryPrimitives.ReadUInt32LittleEndian(Required(eventFields, "INAM", 4).Span));
            }
            hash.AppendData(Encoding.UTF8.GetBytes(key.ToString())); hash.AppendData(point.ReadData()); hash.AppendData(baseRecord.ReadData());
            points.Add(new(key, xyz, wait, baseRecord.Signature == "IDLM" || records.RuntimeFormId(baseRecord.FormKey) is 0x32 or 0x34,
                baseRecord.Signature == "IDLM" && (flags & 0x01000000) == 0 ? FalloutIdleCollection.Read(baseRecord) : null, arrival, idle)
            { Solid = solid });
            next = Linked(point);
        }
        // A lead-in to a loop: the whole chain is walked and, where the package repeats, walked again.
        if (next is not null && next != first) FalloutPackageParts.Report(package.FormKey, "looping back to a later point");
        return new(package.FormKey, Convert.ToHexString(hash.GetHashAndReset()), points, next == first,
            repeat == 1, radius, (flags & 0x2000) != 0, (flags & 0x800000) != 0);
    }

    internal static FalloutFormKey? Linked(FalloutPluginRecord record)
    {
        var links = record.ReadSubrecords().Where(field => field.Signature == "XLKR").ToArray();
        if (links.Length == 0) return null;
        if (links.Length != 1 || links[0].Data.Length != 4) throw new InvalidDataException("Source linked reference has an invalid extent/count.");
        return record.Plugin.AdjustOptionalFormId(BinaryPrimitives.ReadUInt32LittleEndian(links[0].Data.Span));
    }

    private static ReadOnlyMemory<byte> Required(FalloutPluginSubrecord[] fields, string name, int size)
    {
        var selected = fields.Where(field => field.Signature == name).ToArray();
        return selected.Length == 1 && selected[0].Data.Length == size ? selected[0].Data :
            throw new InvalidDataException($"Patrol has invalid {name} extent/count.");
    }

    internal FalloutPatrolProgress Start(Func<FalloutPatrolPoint, float> distance)
    {
        var index = Repeatable ? Enumerable.Range(0, Points.Count).MinBy(index => distance(Points[index])) : 0;
        return new(SourceSha256, index, 1, false, 0, false, false);
    }

    internal void Validate(FalloutPatrolProgress state)
    {
        state.Validate();
        if (!state.SourceSha256.Equals(SourceSha256, StringComparison.OrdinalIgnoreCase) || state.Index >= Points.Count ||
            state.RemainingSeconds > Points[state.Index].WaitSeconds || Circular && state.Direction != 1 ||
            state.Complete && (Repeatable || state.RemainingSeconds != 0) ||
            state.ReturningToStart && (Repeatable || !Circular || state.Index != 0))
            throw new InvalidDataException("Saved patrol progress differs from its winning route.");
    }

    internal FalloutPatrolProgress Advance(FalloutPatrolProgress state, bool arrived, double seconds)
    {
        Validate(state);
        if (!double.IsFinite(seconds) || seconds < 0) throw new ArgumentOutOfRangeException(nameof(seconds));
        if (state.Complete) return state;
        if (!state.Arrived) return arrived ? state with { Arrived = true, RemainingSeconds = Points[state.Index].WaitSeconds } : state;
        var remaining = Math.Max(0, state.RemainingSeconds - seconds);
        if (remaining > 0) return state with { RemainingSeconds = remaining };
        if (!Repeatable && (Points.Count == 1 || state.ReturningToStart || !Circular && state.Index == Points.Count - 1))
            return state with { RemainingSeconds = 0, Complete = true };
        if (Points.Count == 1) return state with { RemainingSeconds = Points[0].WaitSeconds };
        var direction = state.Direction; var index = state.Index + direction;
        if (Circular) index %= Points.Count;
        else if (index < 0 || index >= Points.Count) { direction = -direction; index = state.Index + direction; }
        return state with
        {
            Index = index,
            Direction = direction,
            Arrived = false,
            RemainingSeconds = 0,
            ReturningToStart = !Repeatable && Circular && index == 0
        };
    }
}
