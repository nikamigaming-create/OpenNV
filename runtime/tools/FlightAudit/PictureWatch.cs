using Godot;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Tools;

/// <summary>
/// Looks at finished pictures instead of asking the game what it believes to show. Below the horizon there must be something everywhere, and
/// where full things give way to their stand-ins both sides must look alike. Whoever watches the game sees nothing of this.
/// </summary>
internal sealed class PictureWatch(Node host)
{
    // Marks each dot of the picture by what lies behind it: red for nothing at all although it looks down at the land, green for the last
    // metres of the full world and blue for the first metres after it.
    private const string Marks = """
        shader_type spatial;
        render_mode unshaded, depth_test_disabled, cull_disabled, shadows_disabled, fog_disabled;
        global uniform vec4 opennv_stand_region;
        uniform sampler2D depth : hint_depth_texture, repeat_disable, filter_nearest;
        void vertex() { POSITION = vec4(VERTEX.xy * 2.0, 1.0, 1.0); }
        void fragment() {
            float there = texture(depth, SCREEN_UV).r;
            vec4 seen = INV_PROJECTION_MATRIX * vec4(SCREEN_UV * 2.0 - 1.0, max(there, 0.0001), 1.0);
            vec3 world = (INV_VIEW_MATRIX * vec4(seen.xyz / seen.w, 1.0)).xyz;
            float away = length(world.xz - opennv_stand_region.xy);
            ALBEDO = vec3(0.0);
            if (there <= 0.0) ALBEDO.r = normalize(world - CAMERA_POSITION_WORLD).y < -0.03 ? 1.0 : 0.0;
            else if (away > opennv_stand_region.z - 12.0 && away < opennv_stand_region.z) ALBEDO.g = 1.0;
            else if (away > opennv_stand_region.w && away < opennv_stand_region.w + 12.0) ALBEDO.b = 1.0;
        }
        """;
    private const float MostEmpty = .0005f;
    private readonly ShaderMaterial _marks = NativeHold.Keep(new ShaderMaterial { Shader = NativeHold.Keep(new Shader { Code = Marks }), RenderPriority = 127 });
    // Only the hidden picture shows what lies on this layer.
    private const int MarksLayer = 20;
    private bool _trusted;

    /// <summary>How many pictures had holes in them.</summary>
    internal int Holed { get; private set; }

    /// <summary>Judges the picture that is on the screen now.</summary>
    internal async Task Look(string name)
    {
        // Whoever finds nothing has to show first that they would.
        if (!_trusted) await Prove();
        var marks = await Marked();
        var picture = Dots(host.GetViewport());
        var empty = Share(marks, 0);
        if (empty > MostEmpty) Holed++;
        var (inside, outside) = (Look(picture, marks, 1), Look(picture, marks, 2));
        GD.Print($"OPENNV_PICTURE {(empty > MostEmpty ? "HOLES" : "whole")} {name} empty={empty:p2} edge={(inside.Dots < 500 || outside.Dots < 500 ? "unseen" :
            $"color {inside.Color.DistanceTo(outside.Color):f1} of 255, detail {outside.Detail / Math.Max(.01f, inside.Detail):p0}")}");
    }

    private async Task Prove()
    {
        if (host.GetTree().Root.FindChild("OwnedExteriorLod", true, false) is not Node3D land) throw new InvalidOperationException("There is no distant land to look at.");
        land.Visible = false;
        var empty = Share(await Marked(), 0);
        land.Visible = true;
        GD.Print($"OPENNV_PICTURE proof emptyWithoutLand={empty:p2}");
        if (empty <= MostEmpty) throw new InvalidOperationException("The check for holes does not see that the whole distant land is missing.");
        _trusted = true;
    }

    // The same view once more, off the screen and with the marks over it.
    private async Task<(byte[] Dots, int Wide)> Marked()
    {
        var shown = host.GetViewport();
        var eye = shown.GetCamera3D();
        eye.SetCullMaskValue(MarksLayer, false);
        var hidden = new SubViewport { Size = (Vector2I)shown.GetVisibleRect().Size, World3D = shown.FindWorld3D(), RenderTargetUpdateMode = SubViewport.UpdateMode.Always };
        // The marks are to arrive as they were made, not graded and glowing.
        var camera = new Camera3D { Fov = eye.Fov, Near = eye.Near, Far = eye.Far, KeepAspect = eye.KeepAspect, Environment = new(), Compositor = new() };
        camera.AddChild(new MeshInstance3D
        {
            Mesh = new QuadMesh(),
            MaterialOverride = _marks,
            ExtraCullMargin = 16384,
            Position = new(0, 0, -1),
            Layers = 1u << MarksLayer - 1,
            CastShadow = GeometryInstance3D.ShadowCastingSetting.Off
        });
        hidden.AddChild(camera);
        host.AddChild(hidden);
        camera.GlobalTransform = eye.GlobalTransform;
        for (var frame = 0; frame < 2; frame++) await host.ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
        var marks = Dots(hidden);
        hidden.Free();
        return marks;
    }

    private static (byte[] Dots, int Wide) Dots(Viewport view)
    {
        using var picture = view.GetTexture().GetImage();
        picture.Convert(Image.Format.Rgba8);
        return (picture.GetData(), picture.GetWidth());
    }

    private static bool Marked(byte[] marks, int at, int channel) =>
        marks[at + channel] > 90 && marks[at + channel] > marks[at + (channel + 1) % 3] * 1.5f && marks[at + channel] > marks[at + (channel + 2) % 3] * 1.5f;

    private static float Share((byte[] Dots, int Wide) marks, int channel)
    {
        var count = 0;
        for (var at = 0; at < marks.Dots.Length; at += 4) if (Marked(marks.Dots, at, channel)) count++;
        return count * 4f / marks.Dots.Length;
    }

    /// <summary>The colour of a strip, and how much neighbouring dots in it differ.</summary>
    private static (int Dots, Vector3 Color, float Detail) Look((byte[] Dots, int Wide) picture, (byte[] Dots, int Wide) marks, int channel)
    {
        var (dots, wide) = picture;
        var count = 0;
        var color = Vector3.Zero;
        double detail = 0;
        for (var at = 0; at + 4 < dots.Length; at += 4)
        {
            if (at / 4 % wide == wide - 1 || !Marked(marks.Dots, at, channel) || !Marked(marks.Dots, at + 4, channel)) continue;
            count++;
            color += new Vector3(dots[at], dots[at + 1], dots[at + 2]);
            detail += Math.Abs(dots[at + 1] - dots[at + 5]);
        }
        return count == 0 ? default : (count, color / count, (float)(detail / count));
    }
}
