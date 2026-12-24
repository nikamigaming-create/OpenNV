using System.Buffers.Binary;

namespace OpenNV.Runtime.Content;

internal sealed record FalloutFollowPackage(FalloutFormKey Form, FalloutFormKey Target, int Distance, uint Flags,
    bool Accompany = false, int TargetKind = 0)
{
    internal bool AllowSwimming => (Flags & 0x00040000) != 0;
    internal bool AllowFalls => (Flags & FalloutScriptPackage.AllowFallsFlag) != 0;
    internal bool NoWarnAttack => (Flags & 0x10000000) != 0;
    internal bool DefensiveCombat => (Flags & 0x400000) != 0;
    internal bool ContinueIfPlayerNear => (Flags & 0x200) != 0;
    internal bool RetainsSelection(bool playerInSameCell, bool forced) =>
        !forced && ContinueIfPlayerNear && playerInSameCell;
    /// <summary>Finds the one to follow where the routine does not name them. Nothing when there is nobody: whoever has it stays where they are.</summary>
    internal FalloutFollowPackage? ResolveTarget(Func<FalloutFormKey?> linked, Func<FalloutFormKey, FalloutFormKey?>? nearest = null)
    {
        if (TargetKind == 0) return this;
        if (TargetKind == 1)
        {
            try { return nearest?.Invoke(Target) is { } near ? this with { Target = near } : null; }
            catch (NotSupportedException) { return null; } // nobody of the kind is near
        }
        if (TargetKind != 3) throw new NotSupportedException("Follow target has no admitted selection owner.");
        if (linked() is not { } actual) return null;
        if (actual.ObjectId == 0 || string.IsNullOrWhiteSpace(actual.OwnerPlugin))
            throw new InvalidDataException("Linked-reference Follow resolved an invalid target identity.");
        return this with { Target = actual };
    }
    internal bool Running => (Flags & 0x2000) != 0;
    internal bool AllowsUnprovokedCombat(FalloutFormKey? attackedTarget)
    {
        if (NoWarnAttack && attackedTarget is null) return false;
        // Defensive: joins in only for the one being followed.
        return !DefensiveCombat || attackedTarget == Target;
    }
    internal static FalloutFollowPackage Read(FalloutPluginRecord record) => Read(record, false);
    internal static FalloutFollowPackage ReadAccompany(FalloutPluginRecord record) => Read(record, true);

    private static FalloutFollowPackage Read(FalloutPluginRecord record, bool accompany)
    {
        if (record.Signature != "PACK") throw new InvalidDataException("Follow source is not PACK.");
        var fields = record.ReadSubrecords().ToArray();
        ReadOnlyMemory<byte> Required(string name, int size)
        {
            var found = fields.Where(field => field.Signature == name).ToArray();
            return found.Length == 1 && found[0].Data.Length == size ? found[0].Data :
                throw new InvalidDataException($"Follow package {record.FormKey} has invalid {name}.");
        }
        var data = FalloutPackageData.Read(record);
        if (data.Procedure != (accompany ? 7 : 1)) throw new InvalidDataException("Package has another companion procedure.");
        if (accompany)
        {
            // Continue During Combat is retained but has no effect for
            // Accompany. Defensive combat is handled by the engagement owner.
            const uint owned = 0x200 | 0x1000 | 0x2000 | FalloutScriptPackage.HeadTrackingOffFlag |
                0x400000 | 0x04000000;
            FalloutPackageParts.Manners(record, data, owned, 0, "PTD2", "PKFD");
        }
        if (fields.Any(field => field.Signature is "PLDT" or "PLD2"))
            FalloutPackageParts.Report(record.FormKey, "where following begins or ends");
        // PKFD is the optional trigger radius for a start location. A
        // location-free Follow can retain an explicitly zero radius.
        if (fields.Any(field => field.Signature == "PKFD"))
        {
            var radius = BinaryPrimitives.ReadSingleLittleEndian(Required("PKFD", 4).Span);
            if (!float.IsFinite(radius) || radius < 0)
                throw new InvalidDataException("Follow trigger radius is invalid.");
            if (radius != 0) FalloutPackageParts.Report(record.FormKey, "following only once near the start");
        }
        var target = FalloutPackageTarget.Read(record);
        if (target.Type is not (0 or 1 or 3)) throw new NotSupportedException("Follow target requires its object selection owner.");
        // Linked declarations have an unused target word, not an authored form.
        // Every resident owner must resolve this declaration before validation/use.
        var key = target.Type == 3 ? default : target.Form ?? throw new InvalidDataException("Follow target is absent.");
        var kind = target.Type;
        var distance = target.CountOrDistance > 0 ? target.CountOrDistance : FalloutPackageParts.SpeakingDistance;
        return new(record.FormKey, key, distance, data.Flags, accompany, kind);
    }
}
