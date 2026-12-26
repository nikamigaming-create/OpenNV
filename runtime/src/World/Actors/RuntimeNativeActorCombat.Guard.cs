using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;

namespace OpenNV.Runtime.World.Actors;

internal sealed partial class RuntimeNativeActorCombat
{
    private (FalloutFormKey Package, Vector3 Authored, Vector3 Floor)? _guardDestination;

    private readonly record struct GuardRange(Vector3 Center, float Radius)
    {
        internal float Fraction(Vector3 from, Vector3 motion) =>
            FalloutGuardPackage.PursuitFraction(from.X - Center.X, from.Z - Center.Z, motion.X, motion.Z, Radius);

        internal Vector3? Limit(Vector3 from, Vector3 waypoint)
        {
            var motion = waypoint - from;
            var fraction = Fraction(from, motion);
            return fraction == 0 ? null : from + motion * fraction;
        }
    }

    private GuardRange? GuardPursuitRange()
    {
        var active = _actor switch
        {
            RuntimeNativeNpc npc => npc.GuardCombatSource,
            RuntimeNativeCreature creature => creature.GuardCombatSource,
            _ => null
        };
        if (active is not { } guard) return null;
        var center = GuardMarker(guard.Progress);
        var radius = guard.Source.CombatRadius(FalloutGameSettingFloats.Read(_records, "fCombatGuardRadiusMin"),
            FalloutGameSettingFloats.Read(_records, "fCombatGuardRadiusMult"));
        return new(center, radius * _skeleton.UnitsToMetres);
    }

    private (FalloutFormKey Package, Vector3 To, double Pause, double Patience)? _guardBeat;

    private Vector3? GuardBeat(FalloutPluginRecord package, FalloutGuardPackage source, Vector3 post, double delta)
    {
        if (_guardBeat is not { } beat || beat.Package != package.FormKey)
            _guardBeat = beat = (package.FormKey, _actor.GlobalPosition, 2 + 6 * _state.SoundRandom.NextUnitFloat(), 0);
        if (beat.Pause > 0)
        {
            _guardBeat = beat with { Pause = beat.Pause - delta };
            return null;
        }
        var near = _actor.GlobalPosition.DistanceTo(beat.To) <= .4f;
        beat.Patience -= delta;
        if (!near && beat.Patience > 0)
        {
            _guardBeat = beat;
            return beat.To;
        }
        if (near && beat.Patience > 0)
        {
            _guardBeat = beat with { Pause = 4 + 8 * _state.SoundRandom.NextUnitFloat(), Patience = 0 };
            return null;
        }
        var turn = Mathf.Tau * _state.SoundRandom.NextUnitFloat();
        var away = source.Radius * _skeleton.UnitsToMetres * MathF.Sqrt(_state.SoundRandom.NextUnitFloat());
        try
        {
            beat.To = ProjectPackageDestination(post + new Vector3(MathF.Cos(turn), 0, MathF.Sin(turn)) * away);
            beat.Patience = 5 + away;
        }
        catch (Exception error) when (error is NotSupportedException or InvalidDataException)
        {
            beat.Pause = 3;
        } // no floor there: another spot after a while
        _guardBeat = beat;
        return null;
    }

    private Vector3 GuardMarker(FalloutTravelProgress progress) => _actor.GetParent<Node3D>().ToGlobal(
        new Vector3(progress.Location[0], progress.Location[2], -progress.Location[1]) * _skeleton.UnitsToMetres);

    internal FalloutTravelProgress AdvanceGuard(FalloutPluginRecord package, FalloutGuardPackage source,
        FalloutTravelProgress progress, double delta)
    {
        var current = source.Start(_records, _world, _state.Reference);
        if (current.Cell != progress.Cell) throw new NotSupportedException("Guard marker moved outside its resident cell.");
        if (!current.Location.SequenceEqual(progress.Location)) progress = current;
        var authored = GuardMarker(progress);
        if (_guardDestination is not { } previous || previous.Package != package.FormKey || previous.Authored != authored)
            _guardDestination = (package.FormKey, authored, ProjectPackageDestination(authored));
        var destination = _guardDestination.Value.Floor;
        var actor = _actor as CharacterBody3D ?? throw new NotSupportedException("Guard has no native actor capsule.");
        var tolerance = actor.SafeMargin * 8;
        // A post with room around it is walked: to and fro between spots within its radius, with a pause at each.
        var beat = progress.Complete && source.Radius > 0 ? GuardBeat(package, source, authored, delta) : null;
        AdvancePackageMotion(package, beat ?? (progress.Complete ? _actor.GlobalPosition : destination),
            progress.Complete && beat is null ? 0 : tolerance, source.Running, delta, source.WeaponDrawn, requireArrivalHeight: true);
        if (!progress.Complete && actor.IsOnFloor() && _actor.GlobalPosition.DistanceTo(destination) <= tolerance)
            progress = progress with { Complete = true };
        if (_state.PackageMotion is not { } motion) throw new NotSupportedException("Guard has no observed native motion.");
        _state.PackageMotion = motion with { Guard = progress };
        _state.ProcedureCaptureBlocker = null;
        // Approach does not finish an ongoing Guard package or dispatch OnEnd.
        return progress;
    }
}
