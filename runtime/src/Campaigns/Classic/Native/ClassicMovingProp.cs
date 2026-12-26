using System.Globalization;
using Godot;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>
/// Doors, lids and curtains of our own props. The model names each moving part after what it does: "swing_up_105" turns 105 degrees
/// about the upright line through its own origin, "slide_side_150" moves 150 cm, "gather_side_16" draws together to 16 percent,
/// "shown" and "hidden" are only there when the thing is open or shut. The original's frame says how far along it is.
/// </summary>
internal sealed class ClassicMovingProp
{
    private readonly List<(Node3D Node, Transform3D Still, string Way, Vector3 Axis, float Far)> _parts = [];

    internal static ClassicMovingProp? Find(Node3D model)
    {
        var found = new ClassicMovingProp();
        foreach (var node in model.FindChildren("*", "Node3D", true, false).OfType<Node3D>())
        {
            var words = node.Name.ToString().Split('_');
            if (words[0] is "shown" or "hidden")
            {
                found._parts.Add((node, node.Transform, words[0], Vector3.Zero, 0));
                continue;
            }
            if (words.Length < 3 || words[0] is not ("swing" or "slide" or "gather" or "spin") || !float.TryParse(words[2], CultureInfo.InvariantCulture, out var far)) continue;
            Vector3? axis = words[1] switch { "up" => Vector3.Up, "side" => Vector3.Right, "front" => Vector3.Back, _ => null };
            if (axis is { } line) found._parts.Add((node, node.Transform, words[0], line, far));
        }
        return found._parts.Count == 0 ? null : found;
    }

    internal void Pose(int frame, int count)
    {
        var share = count <= 1 ? 0 : Math.Clamp(frame / (count - 1f), 0, 1);
        foreach (var (node, rest, way, axis, far) in _parts)
        {
            if (!GodotObject.IsInstanceValid(node)) continue;
            switch (way)
            {
                case "shown":
                    node.Visible = share > 0;
                    break;
                case "hidden":
                    node.Visible = share == 0;
                    break;
                case "swing":
                    node.Transform = rest * new Transform3D(new Basis(axis, Mathf.DegToRad(far * share)), Vector3.Zero);
                    break;
                case "spin":
                    node.Transform = rest * new Transform3D(new Basis(axis, Mathf.DegToRad(far * frame / Math.Max(1, count))), Vector3.Zero);
                    break;
                case "slide":
                    node.Transform = rest * new Transform3D(Basis.Identity, axis * far * share / 100);
                    break;
                case "gather":
                    node.Transform = rest * new Transform3D(Basis.FromScale(Vector3.One + axis * (far / 100 - 1) * share), Vector3.Zero);
                    break;
            }
        }
    }
}
