using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime.World.Actors;

internal sealed partial class RuntimeNativeActorCombat
{
    private RuntimeNativeShotEffects? _goreEffects;
    private string? _goreError;
    private object? _lastSeverEffect;

    private RuntimeNativeShotEffects GoreEffects
    {
        get
        {
            if (_goreEffects is not null) return _goreEffects;
            _goreEffects = new(_records, _content, _skeleton.UnitsToMetres, null, _mask);
            _actor.AddChild(_goreEffects);
            return _goreEffects;
        }
    }

    private Vector3 PlaceOf(FalloutBodyPart part) => (_skeleton.Node.GlobalTransform * _skeleton.Node.GetBoneGlobalPose(Math.Max(0, _skeleton.BoneIndex(part.Node)))).Origin;

    private void EmitGore(FalloutBodyPartGore gore, Vector3 point)
    {
        if (gore.Debris is { } debris && gore.DebrisCount > 0) GoreEffects.Pieces(debris, gore.DebrisCount, gore.DebrisScale, point);
        if (gore.Explosion is { } blast) GoreEffects.Explosion(FalloutExplosion.Read(_records, blast), point);
    }

    private void EmitBurstEffect(FalloutBodyPart part)
    {
        try
        {
            var point = PlaceOf(part);
            EmitGore(part.Explode, point);
            if (part.Explode.ImpactSet is { } set && FalloutImpact.Resolve(_records, set, checked((int)_world.HealthSource(_state.Reference).ImpactMaterial)) is { } impact)
                GoreEffects.Impact(impact, point, Vector3.Up, Vector3.Down, decal: false);
        }
        catch (Exception error)
        {
            _goreError = error.Message;
            GD.PushError($"OPENNV_BURST_EFFECT_UNBOUND reference={_state.Reference} part={part.Type} {error.Message}");
        }
    }

    private void EmitSeverEffect(FalloutBodyPart part)
    {
        try
        {
            EmitGore(part.Sever, PlaceOf(part));
            if (part.Sever.ImpactSet is not { } set) return;
            var material = checked((int)_world.HealthSource(_state.Reference).ImpactMaterial);
            var impact = FalloutImpact.Resolve(_records, set, material);
            if (impact is null) return;
            var bone = _skeleton.BoneIndex(part.GoreBone ?? part.Node);
            if (bone < 0) throw new NotSupportedException("Source sever effect has no bound gore bone.");
            var offset = new Transform3D(GamebryoCoordinate.ConvertReferenceEuler(new(part.GoreRotation.X, part.GoreRotation.Y, part.GoreRotation.Z), 1),
                GamebryoCoordinate.ConvertVector(new(part.GoreTranslation.X, part.GoreTranslation.Y, part.GoreTranslation.Z)) * _skeleton.UnitsToMetres);
            Transform3D Frame() => _skeleton.Node.GlobalTransform * _skeleton.Node.GetBoneGlobalPose(bone) * offset;
            var pose = Frame();
            GoreEffects.Impact(impact, pose.Origin, pose.Basis.Y.Normalized(), -pose.Basis.Y.Normalized(), decal: false, follow: Frame);
            _lastSeverEffect = new
            {
                part = part.Type,
                impact = impact.Form.ToString(),
                impact.Model,
                bone = part.GoreBone,
                sourceDecals = part.Sever.Decals,
                boundary = "source-BPTD-impact;environment-spray-decals-unbound"
            };
            _goreError = null;
        }
        catch (Exception error)
        {
            _goreError = error.Message;
            GD.PushError($"OPENNV_SEVER_EFFECT_UNBOUND reference={_state.Reference} part={part.Type} {error.Message}");
        }
    }
}
