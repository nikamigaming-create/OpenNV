using Godot;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>A separate door cut out of a compound building. Coordinates are in the unscaled frame of the authored opening.</summary>
internal sealed record ClassicEntranceLeaf(string Model, float X, float Z, float Yaw, float[] Travel);

internal sealed partial class ClassicWorldPreview
{
    private sealed record EntrancePiece(string Whole, Vector3 At, ClassicEntranceLeaf Hinge, ClassicInteriorAssembly Leaf, Node3D Object);

    private readonly List<EntrancePiece> _entrances = [];
    private readonly Dictionary<int, (ClassicScenerySprite Sprite, ClassicInteriorAssembly Leaf)> _entranceDoors = [];

    private Node3D CompoundParent(string whole, Vector3 anchor, float reach)
    {
        var matches = GetChildren().OfType<Node3D>()
            .Where(node => node.HasMeta("matched_prop") && node.HasMeta("source_art") &&
                Path.GetFileNameWithoutExtension(node.GetMeta("source_art").AsString().Replace('\\', '/'))
                    .Equals(whole, StringComparison.OrdinalIgnoreCase))
            .Select(node => (Model: node, Distance: anchor.DistanceTo(node.Position)))
            .Where(item => item.Distance < reach).OrderBy(item => item.Distance).ToArray();
        if (matches.Length == 0 || matches.Length > 1 && Mathf.IsEqualApprox(matches[0].Distance, matches[1].Distance))
            throw new NotSupportedException($"Missing or ambiguous parent of compound scenery '{whole}'.");
        return matches[0].Model;
    }

    private ClassicInteriorAssembly Entrance(ClassicEntranceLeaf hinge, string whole, Vector3 at, int frame, int frames)
    {
        var leaf = new ClassicInteriorAssembly { Position = at };
        try
        {
            leaf.SetTravel(hinge.Travel, frames);
            var pivot = new Node3D();
            leaf.AddChild(pivot);
            leaf.AddPart(pivot, new ClassicMovingPart(hinge.Model, Yaw: hinge.Yaw));
            var part = _assets!.OwnStation(hinge.Model)
                ?? throw new InvalidDataException($"Missing entrance leaf '{hinge.Model}'.");
            pivot.AddChild(part);
            leaf.SetMeta("owned_model", hinge.Model);
            leaf.Pose(frame, frames);
            _entrances.Add(new(whole, at, hinge, leaf, part));
            return leaf;
        }
        catch { leaf.Free(); throw; }
    }

    // The two source positions establish the threshold, even at oblique angles.
    // Fit after wall and prop clearance. Only the building and the geometry
    // inside each pivot inherit the nonuniform fit. Rotation stays rigid.
    private void BindEntrances(float reach)
    {
        foreach (var pair in _entrances.GroupBy(piece => CompoundParent(piece.Whole, piece.At, reach)))
        {
            var owner = pair.Key;
            var both = pair.OrderBy(piece => piece.Hinge.X).ToArray();
            if (both.Length != 2 || both[0].Hinge.X >= both[1].Hinge.X)
                throw new InvalidDataException("A compound doorway needs two distinct hinge locations.");
            var held = owner.GetChild<Node3D>(0);
            var scale = held.Basis.Scale;
            var left = both[0];
            var right = both[1];
            var across = (right.At - left.At).Slide(Vector3.Up);
            if (!across.IsFinite() || across.LengthSquared() < .0001f || !scale.IsFinite() ||
                Math.Min(scale.X, Math.Min(scale.Y, scale.Z)) <= 0)
                throw new InvalidDataException("Degenerate source doorway.");
            var axis = across.Normalized();
            var heading = new Basis(axis, Vector3.Up, axis.Cross(Vector3.Up));
            var fit = heading * Basis.FromScale(scale);
            var centre = left.At.Lerp(right.At, .5f);
            centre.Y = owner.Position.Y;
            var midpoint = new Vector3(left.Hinge.X + right.Hinge.X, 0, left.Hinge.Z + right.Hinge.Z) * .5f;
            var building = new Transform3D(fit, centre - fit * midpoint);
            held.Transform = owner.Transform.AffineInverse() * building;
            foreach (var piece in both)
            {
                var pivot = building * new Vector3(piece.Hinge.X, .015f, piece.Hinge.Z);
                piece.Leaf.Transform = new(heading, pivot);
                piece.Object.Transform = new Transform3D(Basis.FromScale(scale), Vector3.Zero) * piece.Object.Transform;
            }
        }
        _entrances.Clear();
    }
}
