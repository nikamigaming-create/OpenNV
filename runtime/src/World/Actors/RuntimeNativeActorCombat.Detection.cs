using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime.World.Actors;

internal sealed partial class RuntimeNativeActorCombat
{
    // Light for somebody seen while there is no player to take the light of the place from.
    private const float MiddlingLight = 25;
    // Slower than this, in metres a second, somebody stands.
    private const float Standing = .05f;
    private const int FastAsleep = 3;

    private bool Asleep { get { try { return _world.GetSleeping(_state.Reference) >= FastAsleep; } catch (NotSupportedException) { return false; } } }

    private float DetectionRange() => _world.DetectionRules.Reach(_context?.Player()?.Outdoors == true) * _skeleton.UnitsToMetres;

    /// <summary>
    /// Whether this one notices the player, or somebody else when named: by how far off and how well hidden they are, whether they stand before the eyes, the light and the noise.
    /// The eyes are only asked when the answer hangs on them.
    /// </summary>
    private bool Perceives(RuntimeNativeActorCombat? other, RuntimeNativePlayer? player)
    {
        if (other is null && player is null) return false;
        var target = other?._state.Reference ?? _records.RuntimeFormKey(0x14); var rules = _world.DetectionRules;
        var toward = (other?._actor.GlobalPosition ?? player!.GlobalPosition) - _actor.GlobalPosition; var distance = toward.Length() / _skeleton.UnitsToMetres;
        var reach = other is null ? player!.Visibility?.Invoke() ?? 1 : 1; var outdoors = _context?.Player()?.Outdoors == true;
        if (reach <= 0 || distance >= rules.Reach(outdoors) * reach) return false;
        var velocity = other is null ? player!.Velocity : (other._actor as CharacterBody3D)?.Velocity ?? Vector3.Zero;
        var moving = new Vector2(velocity.X, velocity.Z).Length() > Standing;
        var ahead = -_actor.GlobalBasis.Z; ahead.Y = 0; toward.Y = 0;
        var sneaking = other?.Activity.Sneaking ?? player!.Activity.Sneaking;
        var fight = _state.Engagement?.Target;
        var sample = new FalloutDetectionSample(distance)
        {
            Outdoors = outdoors,
            Reach = reach,
            Perception = _world.ActorValue(_state.Reference, "perception"),
            Asleep = Asleep,
            Wary = _state.AggroWarning is not null || _state.Investigation is not null,
            FightsThis = fight == target,
            FightsAnother = fight is { } foe && foe != target,
            Ahead = toward.LengthSquared() < .0001f || Mathf.RadToDeg(ahead.AngleTo(toward)) < rules.ViewCone / 2,
            ClearLine = true,
            Sneaking = sneaking,
            Sneak = !sneaking ? 0 : other is null ? player!.SneakSkill : _world.ActorValue(target, "sneak"),
            LevelsAbove = sneaking ? (other is null ? _context!.Level() : _world.ActorLevel(target)) - _world.ActorLevel(_state.Reference) : 0,
            Light = _context?.Player()?.LightOnPlayer ?? MiddlingLight,
            Moving = moving,
            Running = moving && (other?.Activity.Running ?? player!.Running),
            RunsSilently = other is null && player!.RunsSilently,
            ArmorWeight = moving ? _world.WornWeight(other is null ? player!.Worn : other._state.Inventory?.Contents) : 0,
            SoundLevel = _world.Noises.LevelOf(target, _records.NumericSettings.Float("fDetectionActionTimer"))
        };
        return rules.Notices(sample) && (rules.Notices(sample with { ClearLine = false }) || CanSeePoint(other?.BodyTargetPoint() ?? player!.CombatTargetPoint, other));
    }

    // Detection is independent of hostility and never starts combat.
    internal bool Detects(FalloutFormKey target)
    {
        if (Dead || !EffectiveEnabled || _state.Unconscious) return false;
        if (_context is null || !_actor.IsInsideTree() || !_context.Resident(_actor.GlobalPosition))
            throw new DetectionNotResidentException();
        if (target == _records.RuntimeFormKey(0x14))
        {
            var player = _context.Player() ?? throw new NotSupportedException("Detection has no published player.");
            if (!player.CollisionResident) throw new NotSupportedException("Player detection needs resident collision.");
            return _context.Vitals().HitPoints > 0 && Perceives(null, player);
        }
        var seen = CombatActors.SingleOrDefault(actor => actor._state.Reference == target) ??
            throw new NotSupportedException($"No resident detection target for {target}.");
        if (seen == this || seen.Dead || !seen.EffectiveEnabled) return false;
        if (!_context.Resident(seen._actor.GlobalPosition)) throw new NotSupportedException("Detection target needs resident collision.");
        return Perceives(seen, _context.Player());
    }

    internal FalloutFormKey Who => _state.Reference;
    internal Vector3 Stands => _actor.GlobalPosition;
    internal bool FightsPlayer => _state.Engagement?.Target == _records.RuntimeFormKey(0x14);
    internal bool WarnsPlayer => _state.AggroWarning?.Target == _records.RuntimeFormKey(0x14);
    /// <summary>After the player without knowing where they are.</summary>
    internal bool SearchesPlayer => FightsPlayer && Astray || _state.Investigation?.Maker == _records.RuntimeFormKey(0x14);

    /// <summary>Everybody near who notices the player at this moment.</summary>
    internal static IReadOnlyList<RuntimeNativeActorCombat> Onlookers(SceneTree tree, FalloutFormKey player)
    {
        var nodes = tree.GetNodesInGroup(CombatActorsGroup); using var lifetime = (Godot.Collections.Array)nodes;
        return [.. nodes.OfType<RuntimeNativeActorCombat>().Where(actor => !actor.IsQueuedForDeletion() && actor.Notices(player))];
    }

    private bool Notices(FalloutFormKey target)
    {
        try { return Detects(target); }
        catch (NotSupportedException) { return false; }
    }

    /// <summary>Whether a blow from somebody would come out of nowhere.</summary>
    private bool Unaware(FalloutFormKey attacker)
    {
        if (Dead || _state.Engagement is not null) return false;
        try { return !Detects(attacker); }
        catch (NotSupportedException) { return false; }
    }
}
