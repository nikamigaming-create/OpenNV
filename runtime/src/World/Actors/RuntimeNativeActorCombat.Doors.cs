using Godot;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.World.Actors;

internal sealed partial class RuntimeNativeActorCombat
{
    /// <summary>
    /// How far from a door somebody stands who saw the player go through it and comes after them: in the middle of the chase, free to leave their post,
    /// near enough and with a right to that door.
    /// </summary>
    internal float? ChasesThrough(FalloutFormKey door, Vector3 at)
    {
        try
        {
            if (Dead || !EffectiveEnabled || !FightsPlayer || _state.PlayerTeammate || _state.Unconscious || _state.KnockedDown || HeldStill || _engagementError is not null ||
                _state.Engagement!.Action == "flee" || Astray || !CanRun || GuardPursuitRange() is not null || !Notices(_records.RuntimeFormKey(0x14)) ||
                !_world.CanUseTravelPortal(_state.Reference, door)) return null;
            var away = _actor.GlobalPosition.DistanceTo(at);
            return away <= _records.NumericSettings.Float("fCombatSearchCheckDoorDistance") * _skeleton.UnitsToMetres ? away : null;
        }
        catch (Exception error) when (error is NotSupportedException or InvalidDataException or InvalidOperationException or KeyNotFoundException)
        {
            GD.Print($"OPENNV_PURSUER_STAYS reference={_state.Reference} door={door} {error.Message}");
            return null;
        }
    }
}
