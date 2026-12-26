using Godot;
using OpenNV.Runtime.Campaigns.Tactics.Bodies;
using OpenNV.Runtime.Campaigns.Tactics.Content;
using OpenNV.Runtime.Campaigns.Tactics.Play;

namespace OpenNV.Runtime.Campaigns.Tactics.People;

/// <summary>Everything that stands and lies around in a mission without moving by itself.</summary>
internal sealed partial class TacticsFittings : Node3D
{
    // Marks that only the makers of the missions saw, and traps nobody has found yet, stay away. Doors move and stand elsewhere.
    private static readonly HashSet<string> Unseen = ["Light", "WayPoint", "SpawnPoint", "Radiation", "Trap", "Alarm", "Door", "RotatingDoor"];

    private readonly Dictionary<int, Node3D> _things = [];
    private float _highest = float.PositiveInfinity;

    /// <summary>Says where the ground really lies under a place of the mission, for that counts only in steps.</summary>
    internal Func<Vector3, Vector3> Ground { get; set; } = place => place;

    internal void Add(TacticsBodyMaker maker, TacticsFixture fixture)
    {
        if (fixture.Placed is { Sprite.Length: > 0, Stand: { } stand } && !Unseen.Contains(fixture.Placed.Kind)) Stand(maker.ForFixture(fixture), stand);
    }

    /// <summary>Lays down what lies around, and takes away what somebody has taken up.</summary>
    internal void Show(TacticsBodyMaker maker, TacticsPlay play)
    {
        foreach (var slot in _things.Keys.Where(slot => play.Store(slot) is not { Lies: true }).ToArray())
        {
            _things[slot].QueueFree();
            _things.Remove(slot);
        }
        foreach (var store in play.Stores.Where(store => store is { Lies: true, Items.Count: > 0 } && !_things.ContainsKey(store.Slot)))
        {
            if (store.Items[0].Kind.Sprite.Length == 0) continue;
            var thing = maker.ForItem(store.Items[0]);
            thing.Position = store.Spot.Metres();
            // Things that fell do not all lie the same way.
            thing.RotateY(store.Slot);
            _things[store.Slot] = thing;
            Add(thing);
        }
    }

    /// <summary>Leaves out everything above a height, as the walls are left out.</summary>
    internal void CutAbove(float? height)
    {
        var highest = height ?? float.PositiveInfinity;
        if (highest == _highest) return;
        _highest = highest;
        foreach (var thing in GetChildren().OfType<Node3D>()) thing.Visible = thing.Position.Y < highest;
    }

    private void Stand(Node3D thing, TacticsStand stand)
    {
        thing.Position = new(stand.Place.X, stand.Place.Y, -stand.Place.Z);
        var ahead = new Vector3(stand.Ahead.X, 0, -stand.Ahead.Z);
        if (ahead.LengthSquared() > 0) thing.Basis = Basis.LookingAt(ahead);
        Add(thing);
    }

    private void Add(Node3D thing)
    {
        thing.Position = Ground(thing.Position);
        thing.Visible = thing.Position.Y < _highest;
        AddChild(thing);
    }
}
