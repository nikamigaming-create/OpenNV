using System.Buffers.Binary;

namespace OpenNV.Runtime.Content;

internal sealed record FalloutDialoguePackage(FalloutFormKey Form, FalloutFormKey Target, int ActivationDistance,
    float FieldOfView, FalloutFormKey? Topic, uint Flags, uint Type, uint TrailingData)
{
    internal uint PackageFlags { get; init; }
    internal FalloutDialogueTriggerLocation? TriggerLocation { get; init; }
    internal bool Running => (PackageFlags & 0x2000) != 0;
    internal bool WeaponDrawn => (PackageFlags & 0x800000) != 0;
    internal bool ControlsTargetMovement => (Flags & 0x100) == 0;
    // A current/editor wait describes a region. A named waiting marker or
    // furniture reference requires its exact marker/seat arrival owner.
    internal static bool SupportsWait(FalloutScriptPackage source) => source.LocationType switch
    {
        null or 0 => source.LocationRadius == 0,
        2 or 3 => source.LocationRadius >= 0,
        _ => false
    };

    internal bool WaitsForTarget(FalloutScriptPackage source) =>
        TriggerLocation is not null && source.LocationType is not null && source.LocationRadius == 0;

    // A fixed speaker may still have a separate, positive-radius area
    // that the listener must enter. A zero-radius seat tests occupancy.
    internal bool RequiresTriggerRegion(FalloutScriptPackage source) =>
        TriggerLocation is { } trigger && (!WaitsForTarget(source) ||
            trigger is { Type: 0, Radius: > 0 } && source.LocationType == 0 && trigger.Reference != source.LocationReference);

    internal static FalloutDialoguePackage ReadSeated(FalloutPluginRecord record, FalloutScriptPackage source,
        FalloutFormKey chair)
    {
        var dialogue = Read(record);
        if (source.Form != dialogue.Form || source.Procedure != 15 || source.LocationType != 0 ||
            source.LocationReference != chair || source.LocationRadius != 0 ||
            dialogue.TriggerLocation is not null && dialogue.ControlsTargetMovement)
            throw new NotSupportedException("Seated dialogue requires an exact seat and no unowned target destination.");
        return dialogue;
    }

    internal static FalloutDialoguePackage Read(FalloutPluginRecord record)
    {
        if (record.Signature != "PACK") throw new InvalidDataException("Dialogue package is not PACK.");
        var fields = record.ReadSubrecords().ToArray();
        var packageData = FalloutPackageData.Read(record);
        if (packageData.Procedure != 15) throw new InvalidDataException("Package procedure is not Dialogue.");
        _ = FalloutScriptPackage.Read(record);
        var target = FalloutPackageTarget.Read(record);
        if (target is not { Type: 0, Form: { } partner })
            throw new NotSupportedException("Dialogue target selection requires its non-reference owner.");
        // No distance given: at the distance people talk.
        var distance = target.CountOrDistance > 0 ? target.CountOrDistance : FalloutPackageParts.SpeakingDistance;
        // Older forms of this field end sooner; what they leave out is nothing.
        var written = fields.Where(field => field.Signature == "PKDD").ToArray();
        if (written.Length != 1 || written[0].Data.Length is not (12 or 16 or 20 or 24)) throw new InvalidDataException("Dialogue package PKDD extent is invalid.");
        var data = new byte[24]; written[0].Data.Span.CopyTo(data);
        var fov = BinaryPrimitives.ReadSingleLittleEndian(data);
        var flags = BinaryPrimitives.ReadUInt32LittleEndian(data.AsSpan(8));
        var type = BinaryPrimitives.ReadUInt32LittleEndian(data.AsSpan(16));
        if (!float.IsFinite(fov) || fov <= 0 || fov >= 180 || (flags & ~0x101u) != 0 || type > 1)
            FalloutPackageParts.Report(record.FormKey, $"dialogue view {fov}, flags 0x{flags & ~0x101u:x}, type {type}");
        var topic = record.Plugin.AdjustOptionalFormId(BinaryPrimitives.ReadUInt32LittleEndian(data.AsSpan(4)));
        if (type == 1 && topic is null) throw new InvalidDataException("SayTo dialogue package has no source topic.");
        return new(record.FormKey, partner, distance,
            fov, topic, flags, type, BinaryPrimitives.ReadUInt32LittleEndian(data.AsSpan(20)))
        { PackageFlags = packageData.Flags, TriggerLocation = FalloutDialogueTriggerLocation.Read(record) };
    }
}

internal sealed record FalloutDialogueTriggerLocation(int Type, FalloutFormKey? Reference, int Radius)
{
    internal static FalloutDialogueTriggerLocation? Read(FalloutPluginRecord record)
    {
        var fields = record.ReadSubrecords().Where(field => field.Signature == "PLD2").ToArray();
        if (fields.Length == 0) return null;
        if (fields[0].Data.Length != 12) throw new InvalidDataException("Dialogue trigger declaration has an invalid extent.");
        if (fields.Any(field => !field.Data.Span.SequenceEqual(fields[0].Data.Span))) FalloutPackageParts.Report(record.FormKey, "a second place to meet at");
        var data = fields[0].Data.Span;
        var type = BinaryPrimitives.ReadInt32LittleEndian(data);
        var radius = BinaryPrimitives.ReadInt32LittleEndian(data[8..]);
        if (type is < 0 or > 6 or 5 || radius < 0)
            throw new NotSupportedException("Dialogue trigger location requires its location selection owner.");
        var reference = type is 0 or 1 or 4 ? record.Plugin.AdjustOptionalFormId(BinaryPrimitives.ReadUInt32LittleEndian(data[4..])) ??
            throw new InvalidDataException("Dialogue trigger has no source reference.") : (FalloutFormKey?)null;
        return new(type, reference, radius);
    }
}
