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
        ReadOnlyMemory<byte> Required(string name, int size)
        {
            var values = fields.Where(field => field.Signature == name).ToArray();
            return values.Length == 1 && values[0].Data.Length == size ? values[0].Data :
                throw new InvalidDataException($"Dialogue package {name} extent is invalid.");
        }
        var packageData = FalloutPackageData.Read(record);
        if (packageData.Procedure != 15) throw new InvalidDataException("Package procedure is not Dialogue.");
        _ = FalloutScriptPackage.Read(record);
        var target = Required("PTDT", 16).Span;
        if (BinaryPrimitives.ReadInt32LittleEndian(target) != 0)
            throw new NotSupportedException("Dialogue target selection requires its non-reference owner.");
        var distance = BinaryPrimitives.ReadInt32LittleEndian(target[8..]);
        if (distance <= 0) throw new InvalidDataException("Dialogue activation distance is not positive.");
        var data = Required("PKDD", 24).Span;
        var fov = BinaryPrimitives.ReadSingleLittleEndian(data);
        var flags = BinaryPrimitives.ReadUInt32LittleEndian(data[8..]);
        var type = BinaryPrimitives.ReadUInt32LittleEndian(data[16..]);
        if (!float.IsFinite(fov) || fov <= 0 || fov >= 180 || (flags & ~0x101u) != 0 || type > 1)
            throw new NotSupportedException("Dialogue package FOV, flags or type is unbound.");
        var topic = record.Plugin.AdjustOptionalFormId(BinaryPrimitives.ReadUInt32LittleEndian(data[4..]));
        if (type == 1 && topic is null) throw new InvalidDataException("SayTo dialogue package has no source topic.");
        return new(record.FormKey, record.Plugin.AdjustFormId(BinaryPrimitives.ReadUInt32LittleEndian(target[4..])), distance,
            fov, topic, flags, type, BinaryPrimitives.ReadUInt32LittleEndian(data[20..]))
        { PackageFlags = packageData.Flags, TriggerLocation = FalloutDialogueTriggerLocation.Read(record) };
    }
}

internal sealed record FalloutDialogueTriggerLocation(int Type, FalloutFormKey? Reference, int Radius)
{
    internal static FalloutDialogueTriggerLocation? Read(FalloutPluginRecord record)
    {
        var fields = record.ReadSubrecords().Where(field => field.Signature == "PLD2").ToArray();
        if (fields.Length == 0) return null;
        if (fields.Any(field => field.Data.Length != 12 || !field.Data.Span.SequenceEqual(fields[0].Data.Span)))
            throw new InvalidDataException("Dialogue trigger declarations differ or have an invalid extent.");
        var data = fields[0].Data.Span;
        var type = BinaryPrimitives.ReadInt32LittleEndian(data);
        var radius = BinaryPrimitives.ReadInt32LittleEndian(data[8..]);
        if (type is not (0 or 2 or 3) || radius < 0)
            throw new NotSupportedException("Dialogue trigger location requires its location selection owner.");
        var reference = type == 0 ? record.Plugin.AdjustOptionalFormId(BinaryPrimitives.ReadUInt32LittleEndian(data[4..])) ??
            throw new InvalidDataException("Dialogue trigger has no source reference.") : (FalloutFormKey?)null;
        return new(type, reference, radius);
    }
}
