using System.Buffers.Binary;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime.Content;

internal sealed record FalloutGuardPackage(FalloutFormKey Form, uint Flags, int LocationType,
    FalloutFormKey? Reference, int Radius, FalloutFormKey? Target, int? TargetRadius, bool RemainNearReference)
{
    /// <summary>Holds up a save from the choice of a post until the first step towards it tells where the guard stands.</summary>
    internal const string CaptureBlocker = "Guard approach has no first native motion observation.";
    internal int? TargetKind { get; init; }
    internal bool Running => (Flags & 0x2000) != 0;
    internal bool WeaponDrawn => (Flags & 0x800000) != 0;
    internal bool WarnAndAttack => (Flags & 0x10000000) == 0;
    internal bool ContinueCombat => (Flags & 0x04000000) != 0;
    internal bool NoCombatAlert => (Flags & 0x08000000) != 0;

    internal static FalloutGuardPackage Read(FalloutPluginRecord record)
    {
        var source = FalloutScriptPackage.Read(record);
        if (source.Procedure != 14) throw new InvalidDataException("Package is not Guard.");
        var fields = record.ReadSubrecords().ToArray();
        var data = FalloutPackageData.Read(record);
        var flags = data.Flags;
        const uint owned = 2 | 4 | 0x400 | 0x1000 | 0x2000 | 0x800000 | 0x04000000;
        FalloutPackageParts.Manners(record, data, owned, 4, "PLD2", "PTD2");
        if (source.Idles.Count != 0) FalloutPackageParts.Report(record.FormKey, "idles while guarding");
        if ((flags & 0x10000000) == 0) FalloutPackageParts.Report(record.FormKey, "warning and attacking intruders");
        int? targetKind = null;
        var targets = fields.Where(field => field.Signature == "PTDT").ToArray();
        FalloutFormKey? target = null;
        int? targetRadius = null;
        if (targets.Length != 0)
        {
            if (targets.Length != 1 || targets[0].Data.Length is not (12 or 16))
                throw new InvalidDataException("Guard target has an invalid extent.");
            var value = targets[0].Data.Span;
            targetKind = BinaryPrimitives.ReadInt32LittleEndian(value);
            if (targetKind is 0 or 1) target = record.Plugin.AdjustOptionalFormId(BinaryPrimitives.ReadUInt32LittleEndian(value[4..]));
            else if (targetKind != 3)
            {
                FalloutPackageParts.Report(record.FormKey, $"guarding any object of a kind {targetKind}");
                targetKind = null;
            }
            targetRadius = BinaryPrimitives.ReadInt32LittleEndian(value[8..]);
            if (targetRadius < 0) throw new InvalidDataException("Guard target radius is negative.");
        }
        var remain = data.SpecificFlags == 4 && targetKind is not null && targetRadius is > 0;
        return new(record.FormKey, flags, source.LocationType ?? 3, source.LocationDeclaration?.Form,
            source.LocationRadius, target, targetRadius, remain)
        { TargetKind = targetKind };
    }

    internal FalloutTravelProgress Start(FalloutPluginStack records, FalloutReferenceWorld world, FalloutFormKey actor)
    {
        // Guard first approaches its location. The location radius belongs to
        // later wandering; it is not an early arrival tolerance for this leg.
        var approach = new FalloutTravelPackage(Form, Flags, LocationType, Reference, 0);
        var progress = approach.Start(records, world, actor);
        if (RemainNearReference)
        {
            var target = world.PackagePlace(actor, TargetKind switch { 1 => 4, 3 => 6, _ => 0 }, Target)!.Value;
            // The player is guarded like anyone else, but is no placed object with a post to compare.
            if (target == records.RuntimeFormKey(0x14)) return progress;
            var state = world.Get(target);
            if (state.Deleted || state.DeletePending) return progress;
            var placement = world.Placement(target);
            placement.Validate();
            var p = placement.Position;
            var m = progress.Location;
            var dx = p[0] - m[0];
            var dy = p[1] - m[1];
            var dz = p[2] - m[2];
            if (placement.Cell != progress.Cell || dx * dx + dy * dy + dz * dz > (float)TargetRadius!.Value * TargetRadius.Value)
                FalloutPackageParts.Report(Form, "guarding a reference its post is not near");
        }
        return progress;
    }

    internal void Validate(FalloutPluginStack records, FalloutReferenceWorld world, FalloutFormKey actor,
        FalloutTravelProgress progress)
    {
        progress.Validate();
        var source = Start(records, world, actor);
        if (progress.Cell != source.Cell || !progress.Location.SequenceEqual(source.Location))
            throw new InvalidDataException("Saved Guard location differs from its winning reference owner.");
        if (TargetKind == 0 && Target is { } target && target != records.RuntimeFormKey(0x14)) _ = world.Get(target);
    }

    // The PLDT radius determines the combat boundary. PTDT describes the
    // guarded reference and must never enlarge the pursuit range.
    internal float CombatRadius(float minimum, float multiplier)
    {
        var radius = Math.Max(minimum, multiplier * Radius);
        if (!ContinueCombat || Radius < 0 || minimum < 0 || multiplier < 0 ||
            !float.IsFinite(minimum) || !float.IsFinite(multiplier) || !float.IsFinite(radius))
            throw new InvalidDataException("Guard combat confinement has no valid source radius.");
        return radius;
    }

    // Clip only voluntary horizontal travel along the actual animation path.
    // A displaced guard can walk inward from outside the patrol area.
    internal static float PursuitFraction(float x, float z, float dx, float dz, float radius)
    {
        var motion = dx * dx + dz * dz;
        if (motion == 0) return 1;
        var distance = x * x + z * z;
        var dot = x * dx + z * dz;
        var slack = Math.Max(0, radius * radius - distance);
        if (2 * dot + motion <= slack) return 1;
        if (slack == 0 && dot >= 0) return 0;
        var root = MathF.Sqrt(dot * dot + motion * slack);
        return Math.Clamp(dot > 0 ? slack / (root + dot) : (root - dot) / motion, 0, 1);
    }
}
