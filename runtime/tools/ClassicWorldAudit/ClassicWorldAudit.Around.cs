using System.Text.Json;
using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;

namespace OpenNV.Runtime.Tools;

public sealed partial class ClassicWorldAudit
{
    /// <summary>
    /// Looks at every prop model from five sides: as the original view has it, from the right, from behind, from the left and from above.
    /// A second pass paints the inside of every surface red. Red that can be seen from outside is a hole or a face turned the wrong way.
    /// The list also says how far each use of a model is from its true proportions.
    /// </summary>
    private async Task Around(string assetsRoot, string output, string only)
    {
        const int across = 10, down = 12, cell = 160;
        var perPage = across / 5 * down;
        using var assets = new ClassicOwnedWorldAssets(assetsRoot);
        Directory.CreateDirectory(output);
        var recipe = JsonSerializer.Deserialize<ClassicMatchedRecipe>(Godot.FileAccess.GetFileAsString("res://config/classic-prop-models-v1.json"))!;
        // "try:model;model" looks at models that no prop uses yet.
        var tried = only.StartsWith("try:", StringComparison.Ordinal) ? only[4..].Split(';').Select(model => new ClassicMatchedProp("trial", model)).ToArray() : null;
        if (tried is not null) only = "";
        var uses = (tried ?? recipe.Props).Where(row => row.Model is not null && !row.Model.StartsWith("pile:", StringComparison.Ordinal) && (only.Length == 0 || System.Text.RegularExpressions.Regex.IsMatch(row.Model + " " + row.Art, only)))
            .GroupBy(row => row.Model!).OrderBy(group => group.Key, StringComparer.Ordinal).ToArray();
        var view = new SubViewport { Size = new(across * cell, down * cell), OwnWorld3D = true, RenderTargetUpdateMode = SubViewport.UpdateMode.Always, Msaa3D = Viewport.Msaa.Msaa4X };
        AddChild(view);
        view.AddChild(new WorldEnvironment { Environment = new() { BackgroundMode = Godot.Environment.BGMode.Color, BackgroundColor = new(.36f, .4f, .46f), AmbientLightSource = Godot.Environment.AmbientSource.Color, AmbientLightColor = Colors.White, AmbientLightEnergy = .6f } });
        view.AddChild(new DirectionalLight3D { Basis = Basis.LookingAt(new Vector3(.4f, -.7f, -1)), LightEnergy = 1.1f });
        view.AddChild(new Camera3D { Projection = Camera3D.ProjectionType.Orthogonal, Size = down, Far = 400, Current = true, Position = new(0, 0, 150) });
        var inside = new ShaderMaterial { Shader = new() { Code = "shader_type spatial; render_mode unshaded, cull_disabled; void fragment() { ALBEDO = FRONT_FACING ? vec3(1.) : vec3(1., 0., 0.); }" } };
        // How the prop is turned before it is looked at straight ahead.
        Basis Turned(float yaw, float pitch) => new Basis(Vector3.Right, Mathf.DegToRad(pitch)) * new Basis(Vector3.Up, Mathf.DegToRad(yaw));
        var sides = new[] { Turned(-30, 28), Turned(-90, 8), Turned(150, 28), Turned(90, 8), Turned(0, 89) };
        var stage = new Node3D();
        view.AddChild(stage);
        var report = new List<object>();
        for (var page = 0; page * perPage < uses.Length; page++)
        {
            var some = uses.Skip(page * perPage).Take(perPage).ToArray();
            var sizes = new List<Vector3>();
            for (var index = 0; index < some.Length; index++)
            {
                Node3D root;
                try
                {
                    (root, var live) = assets.Assembly(some[index].Key);
                    if (live)
                    {
                        sizes.Add(Vector3.Zero);
                        GD.Print("OPENNV_AROUND moving " + some[index].Key.Split('/')[^1] + ": " + string.Join(",", root.FindChildren("*", "", true, false).Where(node => node is not Node3D || node.GetType() != typeof(Node3D) && !(node is MeshInstance3D { Skin: null })).Select(node => node.GetType().Name + "/" + node.Name).Distinct().Take(6)));
                        continue;
                    }
                }
                catch (Exception error) when (error is IOException or InvalidDataException or NotSupportedException)
                {
                    sizes.Add(Vector3.Zero);
                    GD.Print($"OPENNV_AROUND {some[index].Key}: {error.Message}");
                    continue;
                }
                var bounds = ClassicSceneryPlacement.Bounds(root);
                sizes.Add(bounds.Size);
                var zoom = .82f / Math.Max(.01f, bounds.Size.Length());
                for (var side = 0; side < 5; side++)
                {
                    var middle = new Vector3(index % 2 * 5 + side + .5f - across / 2f, down / 2f - index / 2 - .55f, 0);
                    var holder = new Node3D { Transform = new(sides[side].Scaled(Vector3.One * zoom), middle) };
                    var copy = ClassicDonorPresentation.CloneStatic(root);
                    copy.Position = -bounds.GetCenter();
                    holder.AddChild(copy);
                    stage.AddChild(holder);
                }
                stage.AddChild(new Label3D { Text = $"{some[index].Key.Split('/')[^1]}  {bounds.Size.X:0.0} x {bounds.Size.Z:0.0} x {bounds.Size.Y:0.0} m", PixelSize = .006f, FontSize = 18, OutlineSize = 5, HorizontalAlignment = HorizontalAlignment.Left, Position = new(index % 2 * 5 + .05f - across / 2f, down / 2f - index / 2 - .07f, 60) });
            }
            for (var wait = 0; wait < 4; wait++) await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
            using (var picture = view.GetTexture().GetImage()) picture.SavePng(Path.Combine(output, $"around{page:00}.png"));
            foreach (var mesh in stage.FindChildren("*", "GeometryInstance3D", true, false).OfType<GeometryInstance3D>())
            {
                if (mesh is Label3D) mesh.Visible = false; else mesh.MaterialOverride = inside;
            }
            for (var wait = 0; wait < 4; wait++) await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
            using var check = view.GetTexture().GetImage();
            check.Convert(Image.Format.Rgba8);
            var data = check.GetData();
            for (var index = 0; index < some.Length; index++)
            {
                var worst = 0f;
                for (var side = 0; side < 5; side++)
                {
                    int red = 0, all = 0;
                    for (var y = 12; y < cell; y++) for (var x = 0; x < cell; x++)
                    {
                        var at = ((index / 2 * cell + y) * across * cell + (index % 2 * 5 + side) * cell + x) * 4;
                        if (data[at] < 200) continue;
                        all++;
                        if (data[at + 1] < 90) red++;
                    }
                    if (all > 40) worst = Math.Max(worst, red / (float)all);
                }
                report.Add(new
                {
                    Model = some[index].Key,
                    Size = new[] { sizes[index].X, sizes[index].Z, sizes[index].Y },
                    Inside = MathF.Round(worst, 3),
                    Uses = some[index].Select(row => new { row.Art, row.Scale, row.Match }).ToArray(),
                });
            }
            foreach (var node in stage.GetChildren()) node.Free();
        }
        File.WriteAllText(Path.Combine(output, "around.json"), JsonSerializer.Serialize(report));
        GD.Print($"OPENNV_AROUND models={uses.Length} pages={(uses.Length + perPage - 1) / perPage}");
    }
}
