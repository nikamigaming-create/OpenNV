using Godot;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.World.Actors;

namespace OpenNV.Runtime.World.Guns;

/// <summary>
/// A gun of Fallout 3 or New Vegas in tracked hands. Its loose pieces take the places its own loading movement gives them, as far along that
/// movement as the hands have worked it. While the hands do nothing to it, the gun's ordinary animations have it to themselves.
/// </summary>
internal sealed class SourceGunBody : GunBody
{
    private readonly NativeActorWeaponAttachment _weapon;
    private readonly RuntimeNativeNifSkeleton _skeleton;
    private readonly GunMotion _motion;
    private readonly GunMovement _movement;
    private readonly Node3D[] _nodes;
    private readonly bool[] _seen;
    private readonly Transform3D[] _before;
    private bool _posed, _hidden;
    /// <summary>An animation of the original's own is loading it, drawing it or putting it away.</summary>
    internal bool Busy { get; set; }

    internal SourceGunBody(NativeActorWeaponAttachment weapon, RuntimeNativeNifSkeleton skeleton, GunMotion motion, GunMovement movement)
    {
        (_weapon, _skeleton, _motion, _movement) = (weapon, skeleton, motion, movement);
        _nodes = [.. motion.Names.Select(name => weapon.Named(name) ?? throw new InvalidDataException($"The gun has no {name}."))];
        _seen = [.. movement.Feed.Select(piece => _nodes[piece].Visible)];
        _before = new Transform3D[_nodes.Length];
    }

    internal override Transform3D Frame => (_weapon.ReleaseTransform(_skeleton) * _motion.Upright.AffineInverse()).Orthonormalized();
    internal override IEnumerable<Node3D> Piece(string name) => name == _movement.How.Feed.Piece ? _movement.Feed.Select(piece => _nodes[piece]) : [_nodes[Array.IndexOf(_motion.Names, name)]];
    private Transform3D Within(Node3D node)
    {
        var place = Transform3D.Identity;
        for (Node? up = node; up is Node3D step && step != _weapon.Root; up = up.GetParent()) place = step.Transform * place;
        return place;
    }
    private bool Shown(Node3D node)
    {
        for (Node? up = node; up is Node3D step && step != _weapon.Root; up = up.GetParent()) if (!step.Visible) return false;
        return true;
    }

    // What hangs on the back or the hip is not in the hand.
    internal override IEnumerable<(Mesh Mesh, Transform3D Place)> Surfaces => _weapon.Root.FindChildren("*", "MeshInstance3D", true, false).OfType<MeshInstance3D>()
        .Where(mesh => mesh.Mesh is not null && Shown(mesh) && mesh.GetActiveMaterial(0)?.HasMeta("opennv_nif_no_render_shader") != true).Select(mesh => (mesh.Mesh, _motion.Upright * Within(mesh)));

    internal override Node3D Copy(bool full)
    {
        var root = new Node3D();
        var grab = GunHandling.Three(_movement.How.Feed.Grab);
        var homes = _motion.At(_movement.In);
        foreach (var piece in _movement.Feed)
        {
            if (_movement.Feed.Any(other => other != piece && _nodes[other].IsAncestorOf(_nodes[piece]))) continue;
            foreach (var mesh in _nodes[piece].FindChildren("*", "MeshInstance3D", true, false).OfType<MeshInstance3D>().Concat(_nodes[piece] is MeshInstance3D own ? [own] : []))
            {
                var place = Transform3D.Identity;
                for (Node3D up = mesh; up != _nodes[piece]; up = (Node3D)up.GetParent()) place = up.Transform * place;
                var copy = new MeshInstance3D { Mesh = mesh.Mesh, MaterialOverride = mesh.MaterialOverride, Transform = homes[piece] * place, Layers = mesh.Layers, CastShadow = mesh.CastShadow };
                copy.Position -= grab;
                root.AddChild(copy);
            }
        }
        return root;
    }

    internal override void Show(WorkedGun gun, float trigger, double seconds)
    {
        var away = !Busy && _movement.Lies && !gun.Seated;
        if (away || _hidden) for (var row = 0; row < _seen.Length; row++) _nodes[_movement.Feed[row]].Visible = !away && _seen[row];
        _hidden = away;
        if (Busy)
        {
            _posed = false;
            return;
        }
        // A shot throws the slide back by the gun's own firing movement.
        var open = gun.Kicked ? 0 : gun.Open;
        if (_movement.Work is null || open <= 0 && !_posed) return;
        if (!_posed) for (var piece = 0; piece < _nodes.Length; piece++) _before[piece] = _nodes[piece].Transform;
        _posed = open > 0;
        var places = _motion.At(_movement.TimeAt(_motion, open));
        for (var piece = 0; piece < _nodes.Length; piece++)
        {
            if (_movement.Feed.Contains(piece)) continue;
            _nodes[piece].Transform = _posed ? Within((Node3D)_nodes[piece].GetParent()).AffineInverse() * _motion.Upright.AffineInverse() * places[piece] : _before[piece];
        }
    }
}
