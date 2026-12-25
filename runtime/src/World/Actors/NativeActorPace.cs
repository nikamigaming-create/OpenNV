using Godot;

namespace OpenNV.Runtime.World.Actors;

/// <summary>
/// How often somebody is worked out, by their distance from the eye. Whoever is far away and at peace takes every second or fourth step of the
/// clock with all the time that passed, and gets exactly as far. Near, fighting, falling or followed, everyone takes every step.
/// </summary>
internal static class NativeActorPace
{
    private const float Far = 45, VeryFar = 90;
    private static ulong _eyeStep = ulong.MaxValue;
    private static Vector3? _eye;

    internal static bool Due(CharacterBody3D actor, RuntimeNativeActorCombat? combat, ref double waited, ref double delta)
    {
        var interval = combat?.Unhurried == true ? Interval(actor) : 1;
        waited += delta;
        if ((Engine.GetPhysicsFrames() + actor.GetInstanceId()) % interval != 0) return false;
        delta = waited;
        waited = 0;
        return true;
    }

    /// <summary>
    /// Whether a body takes a new pose now. The clock may take several steps for one picture, of which only one pose can be seen, and from far
    /// away every second or fourth picture will do. Movement and decisions go on with every step.
    /// </summary>
    internal static bool PoseDue(Node3D actor, ref ulong lastPosed)
    {
        // Steps of the clock run ahead of the picture they belong to. The count starts at one, so that zero means never posed.
        var picture = Engine.GetProcessFrames() + 1;
        if (lastPosed != 0 && picture - lastPosed < Interval(actor)) return false;
        lastPosed = picture;
        return true;
    }

    private static ulong Interval(Node3D actor)
    {
        var step = Engine.GetPhysicsFrames();
        if (step != _eyeStep)
        {
            _eyeStep = step;
            _eye = actor.GetViewport()?.GetCamera3D()?.GlobalPosition;
        }
        if (_eye is not { } eye) return 1;
        return actor.GlobalPosition.DistanceSquaredTo(eye) switch
        {
            > VeryFar * VeryFar => 4,
            > Far * Far => 2,
            _ => 1
        };
    }
}
