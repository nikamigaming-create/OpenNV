using System.Buffers.Binary;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime.Content;

internal sealed record FalloutGuardPackage(FalloutFormKey Form, uint Flags, int LocationType,
    FalloutFormKey? Reference, int Radius, FalloutFormKey? Target, int? TargetRadius, bool RemainNearReference)
{
    internal bool Running => (Flags & 0x2000) != 0;
    internal bool WeaponDrawn => (Flags & 0x800000) != 0;
    internal bool WarnAndAttack => (Flags & 0x10000000) == 0;
    internal bool ContinueCombat => (Flags & 0x04000000) != 0;
    internal bool NoCombatAlert => (Flags & 0x08000000) != 0;

    internal static FalloutGuardPackage Read(FalloutPluginRecord record)
    {
        var source = FalloutScriptPackage.Read(record);
        if (source.Procedure != 14 || source.LocationType is not (0 or 3))
            throw new NotSupportedException("Guard requires its reference-marker or editor-location owner.");
        var fields = record.ReadSubrecords().ToArray();
        var data = FalloutPackageData.Read(record);
        var flags = data.Flags;
        const uint supported = 0x1000 | 0x2000 | 0x800000 | 0x04000000 | 0x08000000 | 0x10000000;
        if ((flags & ~supported) != 0 || data.BehaviorFlags != 0 || data.SpecificFlags is not (null or 0 or 4) || source.Idles.Count != 0 ||
            fields.Any(field => field.Signature is "PLD2" or "PTD2"))
            throw new NotSupportedException("Guard has additional unowned behavior or idle inputs.");
        var targets = fields.Where(field => field.Signature == "PTDT").ToArray();
        FalloutFormKey? target = null;
        int? targetRadius = null;
        if (targets.Length != 0)
        {
            if (targets.Length != 1 || targets[0].Data.Length != 16)
                throw new InvalidDataException("Guard target has an invalid extent.");
            var value = targets[0].Data.Span;
            if (BinaryPrimitives.ReadInt32LittleEndian(value) != 0 || BinaryPrimitives.ReadUInt32LittleEndian(value[12..]) != 0)
                throw new NotSupportedException("Guard target selection requires its non-reference owner.");
            target = record.Plugin.AdjustOptionalFormId(BinaryPrimitives.ReadUInt32LittleEndian(value[4..])) ??
                throw new InvalidDataException("Guard target reference is absent.");
            targetRadius = BinaryPrimitives.ReadInt32LittleEndian(value[8..]);
            if (targetRadius < 0) throw new InvalidDataException("Guard target radius is negative.");
        }
        var remain = data.SpecificFlags == 4;
        if (remain && (source.LocationType != 0 || source.LocationRadius != 0 || target is null || targetRadius is not > 0))
            throw new NotSupportedException("Guard needs a stationary marker and a positive reference radius to remain near its target.");
        return new(record.FormKey, flags, source.LocationType.Value, source.LocationReference,
            source.LocationRadius, target, targetRadius, remain);
    }

    internal FalloutTravelProgress Start(FalloutPluginStack records, FalloutReferenceWorld world, FalloutFormKey actor)
    {
        // Guard first approaches its location. The location radius belongs to
        // later wandering; it is not an early arrival tolerance for this leg.
        var approach = new FalloutTravelPackage(Form, Flags, LocationType, Reference, 0);
        var progress = approach.Start(records, world, actor);
        if (RemainNearReference)
        {
            var target = Target!.Value;
            var state = world.Get(target);
            if (state.Deleted || state.DeletePending || records.GetEffective(state.Base).Signature is not ("DOOR" or "STAT"))
                throw new NotSupportedException("Guard needs a live stationary target or a moving reference procedure.");
            var placement = world.Placement(target);
            placement.Validate();
            var p = placement.Position;
            var m = progress.Location;
            var dx = p[0] - m[0]; var dy = p[1] - m[1]; var dz = p[2] - m[2];
            if (placement.Cell != progress.Cell || dx * dx + dy * dy + dz * dz > (float)TargetRadius!.Value * TargetRadius.Value)
                throw new NotSupportedException("Guard marker is outside the guarded reference area.");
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
        if (Target is { } target) _ = world.Get(target);
    }

    internal void RequireStationaryBehavior()
    {
        if (Radius != 0) throw new NotSupportedException("Guard reached its location; radial wandering needs its source clock and destination owner.");
        if (WarnAndAttack) throw new NotSupportedException("Guard reached its location; intrusion warnings and attacks need their source owner.");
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
