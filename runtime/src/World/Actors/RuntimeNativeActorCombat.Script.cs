using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Content.Definitions;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime.World.Actors;

// What scripts ask of a body, and do to it.
internal sealed partial class RuntimeNativeActorCombat
{
    private long _criticalRevision = -1;

    /// <summary>Tied down, or with their own mind switched off by a script.</summary>
    private bool HeldStill => _state.Restrained || _world.Stopped(_state.Reference);

    /// <summary>The middle of the body, where somebody aims.</summary>
    internal Vector3 BodyPoint => _actor.GlobalPosition + Vector3.Up * .95f * _actor.GlobalBasis.Scale.Y;

    internal bool IdlePlaying => !Dead && _actor is RuntimeNativeNpc { ScriptIdlePlaying: true } or RuntimeNativeCreature { ScriptIdlePlaying: true };

    /// <summary>Ends a movement that a script or a package started.</summary>
    internal void StopIdle()
    {
        if (_actor is RuntimeNativeNpc person) person.EndScriptIdle(); else if (_actor is RuntimeNativeCreature creature) creature.EndScriptIdle();
    }

    // The numbers the game's own scripts compare with: attacking is 2, reeling from a blow 10, a special idle 13, nothing -1.
    internal int ScriptAnimationAction => Dead ? -1 : _attackDecision is not null && _state.Engagement is not null ? 2 : _state.HitReaction is not null ? 10 : IdlePlaying ? 13 : -1;

    /// <summary>Knocks somebody over and away from a point.</summary>
    internal void ShoveAway(Vector3 from, float force)
    {
        if (!float.IsFinite(force) || force < 0) throw new InvalidDataException("A shove has no force.");
        var source = FalloutActorTemplateOwner.Resolve(_records, _records.GetEffective(_state.Base), (ushort)FalloutActorTemplateGroup.BaseData, _state.Templates);
        if (FalloutHitKnockback.NotPushable(source)) return;
        if (!Dead && !_state.KnockedDown && !_state.Unconscious)
        {
            PrepareRecovery();
            PrepareDeath();
            _state.KnockedDown = true;
            BeginKnockdown();
        }
        if (_ragdoll is { Active: true }) _ragdoll.ApplyBlast(from, force * _ragdoll.Mass);
    }

    /// <summary>Somebody burnt to ash or melted to goo is gone from sight. The pile they leave is a thing of its own.</summary>
    internal void ShowCriticalStage()
    {
        if (_criticalRevision == _world.ScriptFactRevision) return;
        _criticalRevision = _world.ScriptFactRevision;
        if (_world.ScriptFact(FalloutScriptFactKind.CriticalStage, _state.Reference) is not { Number: 2 or 4 }) return;
        _actor.Visible = false;
        foreach (var body in _actor.FindChildren("*", "", true, false).OfType<CollisionObject3D>())
        {
            body.CollisionLayer = 0;
            body.CollisionMask = 0;
        }
    }
}
