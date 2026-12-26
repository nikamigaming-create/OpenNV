using Godot;
using OpenNV.Runtime.World.Actors;

namespace OpenNV.Runtime.World.Guns;

/// <summary>A gun that is there to be seen: where it is, where its loose pieces are, and how they lie for what the hands have done to it.</summary>
internal abstract class GunBody
{
    /// <summary>The gun's own space in the world: X towards the muzzle, Y up.</summary>
    internal abstract Transform3D Frame { get; }
    /// <summary>What to light up for a piece that is still in the gun.</summary>
    internal abstract IEnumerable<Node3D> Piece(string name);
    /// <summary>What goes in, as a thing of its own with the place the hand has it at its middle. An empty one has no round on top.</summary>
    internal abstract Node3D Copy(bool full);
    /// <summary>Every surface of the gun, in its own space.</summary>
    internal abstract IEnumerable<(Mesh Mesh, Transform3D Place)> Surfaces { get; }
    internal abstract void Show(WorkedGun gun, float trigger, double seconds);
}

/// <summary>One of our own models. Its body is the mesh that holds the loose pieces, each a mesh of its own.</summary>
internal sealed class ModelGunBody : GunBody
{
    private readonly Node3D _model;
    private readonly GunHandling _how;
    private readonly Dictionary<string, (Node3D Node, Transform3D Home)> _pieces = [];

    internal ModelGunBody(Node3D model, GunHandling how)
    {
        var meshes = model.FindChildren("*", "MeshInstance3D", true, false).OfType<MeshInstance3D>().ToArray();
        _how = how;
        _model = meshes.FirstOrDefault(mesh => mesh.GetChildren().OfType<MeshInstance3D>().Any()) ?? throw new InvalidDataException("This gun has no loose pieces.");
        foreach (var name in how.Pieces)
        {
            var piece = meshes.SingleOrDefault(mesh => mesh.Name.ToString().Equals(name, StringComparison.OrdinalIgnoreCase)) ?? throw new InvalidDataException($"The gun has no {name}.");
            _pieces.Add(name, (piece, piece.Transform));
        }
    }

    internal override Transform3D Frame => _model.GlobalTransform.Orthonormalized();
    internal override IEnumerable<Node3D> Piece(string name) => [_pieces[name].Node];
    internal override IEnumerable<(Mesh Mesh, Transform3D Place)> Surfaces => RuntimeNativePlayerActor.MeshesIn(_model);

    internal override Node3D Copy(bool full)
    {
        var root = new Node3D();
        var grab = GunHandling.Three(_how.Feed.Grab);
        foreach (var name in _how.Feed.Kind == "magazine" && _how.Round is { } round && full ? new[] { _how.Feed.Piece, round } : [_how.Feed.Piece])
        {
            var (node, home) = _pieces[name];
            var copy = (Node3D)node.Duplicate();
            copy.Visible = true;
            copy.Transform = home;
            copy.Position -= grab;
            root.AddChild(copy);
        }
        return root;
    }

    private float _turned, _speed;

    internal override void Show(WorkedGun gun, float trigger, double seconds)
    {
        if (_how.Spin is { } spin)
        {
            // They take a moment to come up to speed, and run on for a while.
            var turning = trigger >= .5f && gun.Ready;
            _speed = Mathf.MoveToward(_speed, turning ? 60 : 0, (float)seconds * (turning ? 150 : 45));
            _turned = (_turned + _speed * (float)seconds) % MathF.Tau;
            var (node, home) = _pieces[spin.Piece];
            var line = GunHandling.Three(spin.Pivot);
            node.Transform = new Transform3D(new Basis(Vector3.Right, _turned), line) * new Transform3D(Basis.Identity, -line) * home;
        }
        if (_how.Work is { } work)
        {
            var (node, home) = _pieces[work.Piece];
            if (work.Degrees != 0)
            {
                var pivot = GunHandling.Three(work.Pivot!);
                var turn = new Transform3D(new Basis(GunHandling.Three(work.Axis!).Normalized(), Mathf.DegToRad(work.Degrees) * gun.Open), Vector3.Zero);
                node.Transform = new Transform3D(Basis.Identity, pivot) * turn * new Transform3D(Basis.Identity, -pivot) * home;
            }
            else if (work.Lift != 0)
            {
                // First the handle goes up, then the bolt comes back.
                var middle = GunHandling.Three(work.Pivot!);
                var turn = new Basis(Vector3.Right, Mathf.DegToRad(work.Lift) * Math.Min(1, gun.Open / GunWork.LiftShare));
                node.Transform = new Transform3D(Basis.Identity, middle + GunHandling.Three(work.Way) * Math.Max(0, (gun.Open - GunWork.LiftShare) / (1 - GunWork.LiftShare))) * new Transform3D(turn, Vector3.Zero) * new Transform3D(Basis.Identity, -middle) * home;
            }
            else node.Transform = home.Translated(GunHandling.Three(work.Way) * gun.Open);
        }
        if (_how.Trigger is { } pull)
        {
            var (node, home) = _pieces["trigger"];
            var pivot = GunHandling.Three(pull.Pivot);
            node.Transform = new Transform3D(Basis.Identity, pivot) * new Transform3D(new Basis(Vector3.Back, -Mathf.DegToRad(pull.Degrees) * Math.Clamp(trigger, 0, 1)), Vector3.Zero) * new Transform3D(Basis.Identity, -pivot) * home;
        }
        var magazine = _how.Feed.Kind == "magazine";
        if (magazine)
        {
            _pieces[_how.Feed.Piece].Node.Visible = gun.Seated;
            if (_how.Round is { } round) _pieces[round].Node.Visible = gun.Seated && gun.Rounds > (gun.Chambered ? 1 : 0);
        }
        // Loose rounds are drawn where they come to lie, but only the hand ever shows them. A lone rocket stays in sight.
        else _pieces[_how.Feed.Piece].Node.Visible = gun.Capacity == 1 && gun.Rounds > 0;
    }
}
