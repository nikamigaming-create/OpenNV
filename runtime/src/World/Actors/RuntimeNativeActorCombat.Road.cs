using Godot;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.World.Actors;

/// <summary>Travellers whose journey no fight interrupts: they walk on, and strike at whoever is within reach in between.</summary>
internal sealed partial class RuntimeNativeActorCombat
{
    // How long they walk on and how long they stand to strike, in turn. Both are our own.
    private const double OnFoot = 3, Strikes = 3, ThroughTheDoor = 6;
    private double _roadClock, _passing;
    private Vector3? _road;

    /// <summary>Whether now is the time to walk on. Whoever cannot strike anybody from here always does.</summary>
    private bool Onward(double delta, bool attackable)
    {
        _road = null;
        try
        {
            if ((_actor switch { RuntimeNativeNpc npc => npc.RoadInCombat(), RuntimeNativeCreature creature => creature.RoadInCombat(), _ => null }) is not { } road) return false;
            if (_actor.GlobalPosition.DistanceTo(road.To) <= Math.Max(road.Radius, _radius * 2)) return false;
            _roadClock = (_roadClock + delta) % (OnFoot + Strikes);
            if (attackable && _roadClock >= OnFoot) return false;
            _road = road.To;
            return true;
        }
        catch (Exception error) when (error is NotSupportedException or InvalidDataException or InvalidOperationException)
        {
            // Without a way on they fight like everybody else.
            return false;
        }
    }

    /// <summary>A door on the way is gone through: the fight stays behind.</summary>
    private bool LeavesThroughDoor()
    {
        try
        {
            if ((_actor switch { RuntimeNativeNpc npc => npc.RoadInCombat(), RuntimeNativeCreature creature => creature.RoadInCombat(), _ => null }) is not { Door: true } road ||
                _actor.GlobalPosition.DistanceTo(road.To) > Math.Max(road.Radius, _radius * 2)) return false;
        }
        catch (Exception error) when (error is NotSupportedException or InvalidDataException or InvalidOperationException) { return false; }
        StopCombat();
        _passing = ThroughTheDoor;
        return true;
    }
}
