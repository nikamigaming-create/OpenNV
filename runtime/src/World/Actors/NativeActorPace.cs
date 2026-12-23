using Godot;

namespace OpenNV.Runtime.World.Actors;

/// <summary>
/// Whoever is far from the eye and at peace takes every second or fourth step of the clock, with all the time that passed: they get exactly
/// as far, and nobody can tell from there. Near, fighting, falling or followed, everyone takes every step.
/// </summary>
internal static class NativeActorPace
{
    private const float Far = 45, VeryFar = 90;
    private static ulong _looked = ulong.MaxValue; private static Vector3 _eye; private static bool _seen;

    internal static bool Due(CharacterBody3D actor, RuntimeNativeActorCombat? combat, ref double waited, ref double delta)
    {
        var tick = Engine.GetPhysicsFrames();
        if (tick != _looked)
        {
            _looked = tick; var camera = actor.GetViewport()?.GetCamera3D(); _seen = camera is not null; if (camera is not null) _eye = camera.GlobalPosition;
        }
        var away = _seen && combat?.Unhurried == true ? actor.GlobalPosition.DistanceSquaredTo(_eye) : 0;
        var every = away > VeryFar * VeryFar ? 4ul : away > Far * Far ? 2ul : 1ul;
        waited += delta;
        if (every != 1 && (tick + actor.GetInstanceId()) % every != 0) return false;
        delta = waited; waited = 0; return true;
    }
}
