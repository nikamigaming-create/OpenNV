namespace OpenNV.Runtime.World.Actors;

internal sealed partial class RuntimeNativeActorCombat
{
    /// <summary>The files of the movements this body shows now, or none while neither a fight nor a routine moves it.</summary>
    private IReadOnlyList<string?> PlayedMovements => Dead ? [] : OwnsPose ? [_state.Engagement?.Animation] :
        PackageOwnsPose ? [(_packageMovementLayer ?? _packageIdleLayer)?.Clip.Path ?? _state.PackageMotion?.Animation] : [];

    /// <summary>Whether this person or creature is in a movement of this kind now; without a name, in a gesture.</summary>
    internal bool Plays(string? group) => _actor switch
    {
        RuntimeNativeNpc person => PlaysGroup(group, person.GestureShown, person.StandingMovement),
        RuntimeNativeCreature creature => PlaysGroup(group, creature.GestureShown, creature.StandingMovement),
        _ => false,
    };

    /// <summary>A body that lies there or is held by a fight shows no gesture.</summary>
    private bool PlaysGroup(string? group, bool gesture, string? standing) => !Dead && NativeActorAnimationGroups.Answers(group, gesture && !OwnsPose,
        OwnsPose || PackageOwnsPose ? PlayedMovements : [standing]);
}
