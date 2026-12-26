using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Tactics;

/// <summary>Stands the solid people and things of a mission in their places, and keeps the people near the player breathing.</summary>
internal sealed partial class TacticsBodies : Node3D
{
    // Farther away nobody can see a chest rise.
    private const float SeenBreathing = 40;

    private readonly List<(ClassicPlayerBody Body, Vector3 Ahead)> _people = [];
    private readonly RuntimeLiveContentSource? _source;
    private readonly ClassicOwnedHumanoids? _humanoids;

    internal TacticsBodies(IReadOnlyList<TacticsBody> bodies, string? newVegasRoot)
    {
        Name = "Bodies";
        if (bodies.Any(body => body.Person is not null))
        {
            _source = RuntimeLiveContentSource.Open(newVegasRoot!, RuntimeLiveContentSource.FalloutNewVegasGame,
                activePlugins: RuntimeLiveContentSource.ResolveVanillaPlugins(newVegasRoot!), includeImplicitPlugins: false);
            _humanoids = new(_source);
        }
        var taken = new HashSet<uint>();
        foreach (var body in bodies)
        {
            var (place, ahead) = (TacticsFigure.PlaceOf(body.Entity), TacticsFigure.AheadOf(body.Entity));
            if (body.Person is { } person)
            {
                var stranger = _humanoids!.Stranger(person.Binding, body.Entity.Slot, taken);
                stranger.Position = place;
                _people.Add((stranger, ahead));
                AddChild(stranger);
                stranger.Publish(false, 0, ahead);
            }
            else
            {
                var thing = ClassicAuthoredScenery.LoadModel($"res://assets/tactics/{body.Thing!.Model}.glb");
                thing.Transform = new(Basis.LookingAt(ahead, Vector3.Up), place);
                AddChild(thing);
            }
            AddChild(Solid(place));
        }
    }

    public override void _Process(double delta)
    {
        if (GetViewport().GetCamera3D() is not { } camera) return;
        foreach (var (body, ahead) in _people)
            if (camera.GlobalPosition.DistanceSquaredTo(body.GlobalPosition) < SeenBreathing * SeenBreathing) body.Publish(false, 0, ahead);
            else body.Wait(delta);
    }

    public override void _ExitTree()
    {
        _humanoids?.Dispose();
        _source?.Dispose();
    }

    private static StaticBody3D Solid(Vector3 place)
    {
        const float Tall = 1.8f, Wide = .35f;
        var body = new StaticBody3D { Position = place + Vector3.Up * (Tall / 2) };
        body.AddChild(new CollisionShape3D { Shape = NativeHold.Keep(new CapsuleShape3D { Height = Tall, Radius = Wide }) });
        return body;
    }
}
