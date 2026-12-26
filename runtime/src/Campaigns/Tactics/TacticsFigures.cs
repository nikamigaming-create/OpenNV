using Godot;
using OpenNV.Runtime.Formats.Tactics;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Tactics;

/// <summary>Stands the things of a mission in their places. Each turns the side towards the viewer that was painted from there.</summary>
internal sealed partial class TacticsFigures : Node3D
{
    private const int MostSteps = 128;
    private static readonly StringName Ahead = "ahead", Begun = "begun", Shown = "shown";

    private readonly Dictionary<int, MeshInstance3D> _nodes = [];

    private static readonly Shader Program = new()
    {
        Code = """
            shader_type spatial;
            render_mode cull_disabled, specular_disabled;
            uniform sampler2D sheet : source_color, filter_linear_mipmap, repeat_disable;
            uniform int directions;
            uniform int frames;
            uniform int order[128];
            uniform int steps;
            instance uniform vec2 ahead;
            instance uniform float begun;
            // The picture to show, or less than nothing for one after another.
            instance uniform float shown = -1.;
            const float STEPS_PER_SECOND = 10.;
            varying flat vec2 cell;

            void vertex() {
                vec3 foot = MODEL_MATRIX[3].xyz;
                vec2 view = normalize(foot.xz - CAMERA_POSITION_WORLD.xz);
                vec2 right = vec2(-view.y, view.x);
                VERTEX = vec3(right.x * VERTEX.x, VERTEX.y, right.y * VERTEX.x);
                // The first picture looks away and half to the left. The others follow with the clock, seen from above.
                float turned = atan(dot(ahead, right), dot(ahead, view)) + PI / 4.;
                int direction = int(round(turned / TAU * float(directions)) + float(directions)) % directions;
                int step = shown < 0. ? int(TIME * STEPS_PER_SECOND + begun) % steps : min(int(shown), steps - 1);
                cell = vec2(float(direction), float(order[step]));
            }

            void fragment() {
                vec4 dot = texture(sheet, (cell + UV) / vec2(float(directions), float(frames)));
                ALBEDO = dot.rgb;
                ALPHA = dot.a;
                ALPHA_SCISSOR_THRESHOLD = .5;
            }
            """,
    };

    internal TacticsFigures(IReadOnlyList<TacticsFigure> figures)
    {
        Name = "Figures";
        foreach (var alike in figures.GroupBy(figure => figure.Sheet, ReferenceEqualityComparer.Instance))
        {
            var card = Card(alike.First().Sheet, alike.First().Size);
            foreach (var figure in alike)
            {
                var node = Stand(figure, card, GetChildCount());
                _nodes[figure.Slot] = node;
                AddChild(node);
            }
        }
    }

    /// <summary>Takes something away that somebody has taken up, or puts it back.</summary>
    internal void Show(int slot, bool isThere)
    {
        if (_nodes.TryGetValue(slot, out var node)) node.Visible = isThere;
    }

    /// <summary>Turns somebody painted, and shows one picture of what they do. Less than nothing lets the pictures run by themselves.</summary>
    internal static void Pose(MeshInstance3D node, Vector3 ahead, float shown)
    {
        node.SetInstanceShaderParameter(Ahead, new Vector2(ahead.X, ahead.Z));
        node.SetInstanceShaderParameter(Shown, shown);
    }

    private static MeshInstance3D Stand(TacticsFigure figure, ArrayMesh card, int number)
    {
        var node = new MeshInstance3D { Mesh = card, Position = figure.Place, ExtraCullMargin = figure.Size.Y };
        node.SetInstanceShaderParameter(Ahead, new Vector2(figure.Ahead.X, figure.Ahead.Z));
        // Not everybody breathes at the same time.
        node.SetInstanceShaderParameter(Begun, (float)(number * 7 % figure.Sheet.Order.Length));
        return node;
    }

    /// <summary>An upright card whose lower edge is the lowest dot anybody painted, so that nobody sinks into the ground.</summary>
    internal static ArrayMesh Card(TacticsFigureSheet sheet, Vector3 size)
    {
        // Along the ground a unit is the root of 72 dots wide when it lies across the view.
        const float DotsAcross = 8.485281f;
        // The figure stands on the middle of its box, which is painted that far to the right of the box's nearest corner.
        var middle = sheet.FootX + TacticsCamera.Dot(size.X / 2 / TacticsPoint.Metres, 0, size.Z / 2 / TacticsPoint.Metres).Right;
        var (left, right) = (-middle / DotsAcross * TacticsPoint.Metres, (sheet.Width - middle) / DotsAcross * TacticsPoint.Metres);
        var bottom = -TacticsFigureSheet.Margin / TacticsCamera.Up * TacticsPoint.Metres;
        var top = bottom + sheet.Height / TacticsCamera.Up * TacticsPoint.Metres;
        var arrays = new Godot.Collections.Array();
        arrays.Resize((int)Mesh.ArrayType.Max);
        arrays[(int)Mesh.ArrayType.Vertex] = new Vector3[] { new(left, bottom, 0), new(left, top, 0), new(right, top, 0), new(right, bottom, 0) };
        arrays[(int)Mesh.ArrayType.Normal] = new[] { Vector3.Up, Vector3.Up, Vector3.Up, Vector3.Up };
        arrays[(int)Mesh.ArrayType.TexUV] = new Vector2[] { new(0, 1), new(0, 0), new(1, 0), new(1, 1) };
        arrays[(int)Mesh.ArrayType.Index] = new[] { 0, 1, 2, 0, 2, 3 };
        var card = NativeHold.Keep(new ArrayMesh());
        card.AddSurfaceFromArrays(Mesh.PrimitiveType.Triangles, arrays);
        card.SurfaceSetMaterial(0, Painted(sheet));
        return card;
    }

    private static ShaderMaterial Painted(TacticsFigureSheet sheet)
    {
        using var image = Image.CreateFromData(sheet.Width * sheet.Directions, sheet.Height * sheet.Frames, false, Image.Format.Rgba8, sheet.Rgba);
        image.GenerateMipmaps();
        var material = NativeHold.Keep(new ShaderMaterial { Shader = Program });
        material.SetShaderParameter("sheet", NativeHold.Keep(ImageTexture.CreateFromImage(image)));
        material.SetShaderParameter("directions", sheet.Directions);
        material.SetShaderParameter("frames", sheet.Frames);
        var order = new int[MostSteps];
        sheet.Order.AsSpan(0, Math.Min(sheet.Order.Length, MostSteps)).CopyTo(order);
        material.SetShaderParameter("order", order);
        material.SetShaderParameter("steps", Math.Min(sheet.Order.Length, MostSteps));
        return material;
    }
}
