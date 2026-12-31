using System.Text.Json;
using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Tools;

public sealed partial class ClassicWorldAudit
{
    /// <summary>
    /// Every original picture next to the model that stands for it, from the original view and as large as fits, page after page.
    /// The outline says how well a model fits. Only looking at the two side by side says whether it is the right thing.
    /// </summary>
    private async Task Pairs(IFalloutClassicOwnedSource source, string assetsRoot, string output, string only)
    {
        const int columns = 8, rows = 12;
        const float wide = 10, tall = 8;
        using var assets = new ClassicOwnedWorldAssets(assetsRoot);
        Directory.CreateDirectory(output);
        var policy = JsonSerializer.Deserialize<ClassicBlockoutPolicy>(Godot.FileAccess.GetFileAsString("res://config/classic-blockout-v1.json"))!;
        var recipe = JsonSerializer.Deserialize<ClassicMatchedRecipe>(Godot.FileAccess.GetFileAsString("res://config/classic-prop-models-v1.json"))!;
        var art = new ClassicArtCache(path => source.Read(path, out _));
        var shapes = new ClassicDrawnProps(art, policy, assets, source.EffectiveLogicalPaths("maps/", ".map").Any(path => path.EndsWith("arcaves.map", StringComparison.OrdinalIgnoreCase)));
        var found = new List<(ClassicMatchedProp Row, string Path)>();
        foreach (var row in recipe.Props.Where(row => row.With is null && !row.Hidden && (only.Length == 0 || System.Text.RegularExpressions.Regex.IsMatch(row.Art + " " + row.Model, only))).OrderBy(row => row.Model, StringComparer.Ordinal).ThenBy(row => row.Art, StringComparer.Ordinal))
            foreach (var folder in new[] { "scenery", "items", "misc", "walls" })
            {
                var path = $"art/{folder}/{row.Art.Split('#')[0]}.frm";
                try { _ = source.Read(path, out _); } catch (IOException) { continue; }
                var frame = art.Frame(path).Frame;
                if (row.Art.Contains('#') && row.Art.Split('#')[1] != $"{frame.Width}x{frame.Height}") continue;
                found.Add((row, path));
                break;
            }
        var across = ClassicSceneryPlacement.ScreenX.Normalized();
        var down = new Vector3(-4 * MathF.Sqrt(3), 0, 12).Normalized();
        var tilt = MathF.Asin(ClassicSceneryPlacement.ScreenY(0).Length() / ClassicSceneryPlacement.ScreenX.Length());
        var toward = down * MathF.Cos(tilt) + Vector3.Up * MathF.Sin(tilt);
        var view = new Basis(across, toward.Cross(across), toward);
        var stretch = new Vector3(1, policy.PixelsPerMeter / (ClassicSceneryPlacement.ScreenX.Length() * MathF.Cos(tilt)), 1);
        var page = new SubViewport { Size = new(columns * 200, rows * 160), OwnWorld3D = true, RenderTargetUpdateMode = SubViewport.UpdateMode.Always, Msaa3D = Viewport.Msaa.Msaa4X };
        AddChild(page);
        page.AddChild(new WorldEnvironment { Environment = new() { BackgroundMode = Godot.Environment.BGMode.Color, BackgroundColor = new(.36f, .4f, .46f), AmbientLightSource = Godot.Environment.AmbientSource.Color, AmbientLightColor = Colors.White, AmbientLightEnergy = .55f } });
        page.AddChild(new DirectionalLight3D { Basis = Basis.LookingAt(new Vector3(.75f, -1, -.35f)), LightEnergy = 1.1f });
        page.AddChild(new Camera3D { Projection = Camera3D.ProjectionType.Orthogonal, Size = rows * tall, Far = 600, Current = true, Basis = view, Position = view.Z * 250 });
        var stage = new Node3D();
        page.AddChild(stage);
        for (var first = 0; first < found.Count; first += columns * rows)
        {
            for (var index = first; index < Math.Min(found.Count, first + columns * rows); index++)
            {
                var (row, path) = found[index];
                GD.Print($"OPENNV_CELL {index} {row.Art}");
                var (texture, frame) = art.Frame(path);
                var slot = index - first;
                var zoom = Math.Min(wide * .47f / (frame.Width / 32f), tall * .8f / (frame.Height / 32f));
                var whole = recipe.Props.Any(other => other.With == row.Art);
                if (whole && assets.Prop(path, frame, policy.PixelsPerMeter) is { } big)
                {
                    // One picture of many: the model shows the whole thing, so it sets the size.
                    var size = ClassicSceneryPlacement.Bounds(big).Size * big.Scale;
                    big.Free();
                    zoom = Math.Min(zoom, Math.Min(wide * .47f / ((27.7f * size.X + 16 * size.Z) / 32), tall * .8f / ((6.93f * size.X + 12 * size.Z + 43.1f * size.Y) / 32)));
                }
                var corner = view.X * (slot % columns * wide - columns * wide / 2) + view.Y * (rows * tall / 2 - slot / columns * tall);
                // Where the middle of the picture lies from its own hex.
                var middle = new Vector2(frame.DirectionX + frame.FrameX, frame.DirectionY + frame.FrameY - frame.Height / 2f) / 32 * zoom;
                Vector3 Set(float x) => corner + view.X * (x * wide - middle.X) - view.Y * (tall * .56f - -middle.Y * -1);
                stage.AddChild(new Sprite3D { Texture = texture, PixelSize = zoom / 32, Position = corner + view.X * (wide * .25f) - view.Y * (tall * .56f), Basis = view, TextureFilter = BaseMaterial3D.TextureFilterEnum.Nearest });
                Node3D form;
                try
                {
                    if (assets.Prop(path, frame, policy.PixelsPerMeter) is { } model)
                    {
                        model.Position = ClassicSceneryPlacement.ArtOffset(model, frame, policy.PixelsPerMeter);
                        form = new Node3D();
                        form.AddChild(model);
                        if (!whole) Compare(row.Art, model, texture, frame);
                    }
                    else form = new MeshInstance3D { Mesh = shapes.Shape(path, 0, 0).Mesh };
                }
                catch (Exception error) when (error is IOException or InvalidDataException or NotSupportedException)
                {
                    GD.Print($"OPENNV_PAIRS {row.Art}: {error.Message}");
                    continue;
                }
                form.Scale = stretch * zoom;
                form.Position = Set(.75f);
                stage.AddChild(form);
                stage.AddChild(new Label3D { Text = $"{row.Art} = {row.Model?.Split('/')[^1].Replace("own:", "")}"[..Math.Min(34, $"{row.Art} = {row.Model?.Split('/')[^1].Replace("own:", "")}".Length)], PixelSize = .05f, FontSize = 14, OutlineSize = 5, HorizontalAlignment = HorizontalAlignment.Left, Position = corner + view.X * .2f - view.Y * .5f + view.Z * 100, Basis = view });
            }
            for (var wait = 0; wait < 4; wait++) await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
            using (var picture = page.GetTexture().GetImage()) picture.SavePng(Path.Combine(output, $"pairs{first / (columns * rows):00}.png"));
            foreach (var node in stage.GetChildren()) node.Free();
        }
        GD.Print($"OPENNV_PAIRS props={found.Count}");
    }

    /// <summary>Says how the model's outline lies over its picture: how wide and high it is against it, and how far its middle is off.</summary>
    private static void Compare(string art, Node3D model, ImageTexture texture, Fallout1NativeFrmFrame frame)
    {
        Vector2 low = new(float.MaxValue, float.MaxValue), high = -low;
        Vector3 least = Vector3.One * float.MaxValue, most = -least;
        void Take(Node3D node, Transform3D parent)
        {
            var here = parent * node.Transform;
            if (node is MeshInstance3D { Mesh: { } mesh, Visible: true })
                for (var surface = 0; surface < mesh.GetSurfaceCount(); surface++)
                    foreach (var vertex in mesh.SurfaceGetArrays(surface)[(int)Mesh.ArrayType.Vertex].AsVector3Array())
                    {
                        var at = here * vertex;
                        least = least.Min(at);
                        most = most.Max(at);
                        var seen = new Vector2(27.713f * at.X + 16 * at.Z, -6.928f * at.X + 12 * at.Z - 43.1f * at.Y);
                        low = low.Min(seen);
                        high = high.Max(seen);
                    }
            foreach (var child in node.GetChildren().OfType<Node3D>()) Take(child, here);
        }
        Take(model, Transform3D.Identity);
        var mask = ClassicDrawnProps.Unshadowed(texture, frame);
        int left = frame.Width, right = -1, top = frame.Height, bottom = -1;
        for (var index = 0; index < mask.Length; index++) if (mask[index])
        {
            left = Math.Min(left, index % frame.Width);
            right = Math.Max(right, index % frame.Width);
            top = Math.Min(top, index / frame.Width);
            bottom = Math.Max(bottom, index / frame.Width);
        }
        if (right < 0 || high.X <= low.X) return;
        float width = right - left + 1, tall = bottom - top + 1;
        var x = frame.DirectionX + frame.FrameX - frame.Width / 2f + (left + right + 1) / 2f;
        var y = frame.DirectionY + frame.FrameY - frame.Height + (top + bottom + 1) / 2f;
        var middle = (low + high) / 2;
        GD.Print(FormattableString.Invariant($"OPENNV_FIT {art} {(high.X - low.X) / width:F2} {(high.Y - low.Y) / tall:F2} {middle.X - x:F0} {middle.Y - y:F0} {width:F0} {tall:F0} {most.X - least.X:F2} {most.Y - least.Y:F2} {most.Z - least.Z:F2} {least.Y:F2}"));
    }
}
