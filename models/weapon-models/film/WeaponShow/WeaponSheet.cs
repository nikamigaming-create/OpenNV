using System.Text.Json;
using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Fallout2.Native;

namespace OpenNV.Runtime.Tools;

/// <summary>Local review sheet: the original's picture, our model from the same side, and two closer looks. Not part of the product.</summary>
public sealed partial class WeaponSheet : Node3D
{
    // Fallout 2, New Vegas Data, pictures folder, models folder, output folder, name,name,...
    public override async void _Ready()
    {
        var args = OS.GetCmdlineUserArgs(); var classic = Fo2NativeOwnedSource.LoadInstall(args[0]); var assets = new ClassicOwnedWorldAssets(args[1]);
        var show = typeof(ClassicOwnedWorldAssets).GetMethod("Finish", System.Reflection.BindingFlags.NonPublic | System.Reflection.BindingFlags.Instance, [typeof(Node3D)])!; var portray = typeof(ClassicOwnedWorldAssets).GetMethod("Portray", System.Reflection.BindingFlags.NonPublic | System.Reflection.BindingFlags.Instance, [typeof(string), typeof(Node3D), typeof(string)])!;
        var sky = new Sky { SkyMaterial = new ProceduralSkyMaterial { SkyTopColor = new("8ea0b4"), SkyHorizonColor = new("e6e2d6"), GroundBottomColor = new("3a342c"), GroundHorizonColor = new("9a9080"), SunAngleMax = 12 } };
        GetViewport().Msaa3D = Viewport.Msaa.Msaa4X; AddChild(new WorldEnvironment { Environment = new() { BackgroundMode = Godot.Environment.BGMode.Color, BackgroundColor = new("6f726c"), Sky = sky, AmbientLightSource = Godot.Environment.AmbientSource.Sky, AmbientLightEnergy = .55f, ReflectedLightSource = Godot.Environment.ReflectionSource.Sky, TonemapMode = Godot.Environment.ToneMapper.Aces, SsaoEnabled = true, SsaoRadius = .03f } });
        var rig = new Node3D(); AddChild(rig); rig.AddChild(new DirectionalLight3D { RotationDegrees = new(-46, 32, 0), LightEnergy = 1.5f, ShadowEnabled = true, DirectionalShadowMaxDistance = 4 }); rig.AddChild(new DirectionalLight3D { RotationDegrees = new(-12, -128, 0), LightEnergy = .55f, LightColor = new("dfe8ff") });
        var camera = new Camera3D { Near = .02f, Far = 20 }; AddChild(camera); var stage = new Node3D(); AddChild(stage);
        var page = new CanvasLayer(); AddChild(page); var old = new TextureRect { Position = new(0, 0), Size = new(960, 540), ExpandMode = TextureRect.ExpandModeEnum.IgnoreSize, StretchMode = TextureRect.StretchModeEnum.Scale, TextureFilter = CanvasItem.TextureFilterEnum.Nearest }; 
        foreach (var name in args[5].Split(','))
        {
            foreach (var node in stage.GetChildren()) node.Free(); using var info = JsonDocument.Parse(File.ReadAllText($"{args[3]}/{name}.json")); var i = info.RootElement; var pid = i.GetProperty("pid").GetInt32(); var left = i.GetProperty("left").GetBoolean(); var blade = i.GetProperty("blade").GetBoolean(); var tilt = Mathf.DegToRad(i.GetProperty("tilt").GetSingle());
            float real = i.GetProperty("real").GetSingle(), high = i.GetProperty("high").GetSingle();
            var document = new GltfDocument(); var state = new GltfState(); if (document.AppendFromFile($"{args[3]}/{name}.glb", state) != Error.Ok) throw new IOException(name); var model = (Node3D)document.GenerateScene(state); show.Invoke(assets, [model]);
            var picture = Image.LoadFromFile($"{args[2]}/o{pid}.png"); assets.Picture = _ => (Image)picture.Duplicate(); portray.Invoke(assets, [name + "|sheet", model, i.TryGetProperty("match", out var alike) && alike.GetDouble() == 0 ? "" : "x"]);
            GD.Print("STUFF " + string.Join(" ", model.FindChildren("*", "MeshInstance3D", true, false).OfType<MeshInstance3D>().SelectMany(m => Enumerable.Range(0, m.Mesh.GetSurfaceCount()).Select(s => m.Mesh.SurfaceGetMaterial(s).ResourceName + "=" + ((m.GetActiveMaterial(s) as ShaderMaterial)?.GetShaderParameter("stuff").ToString() ?? "plain")))));
            // Lay it as the picture shows it: a blade from standing to lying, then the picture's own slant.
            var turn = new Node3D(); if (blade) model.RotationDegrees = new(0, 0, -90); turn.AddChild(model); stage.AddChild(turn); var box = ClassicSceneryPlacement.Bounds(stage); turn.Position = -box.GetCenter(); var size = box.Size.Length();
            var shots = new List<Image>(); var face = left ? -1 : 1;
            foreach (var (yaw, pitch, near, fov, at) in new[] { (0f, 0f, 0f, 0f, 0f), (.55f, .3f, 1.0f, 26f, 0f), (.18f, .12f, .5f, 26f, -.17f), (-.35f, .2f, .5f, 26f, .2f), (2.5f, .35f, 1.0f, 26f, 0f) })
            {
                var from = new Vector3(Mathf.Sin(yaw) * Mathf.Cos(pitch), Mathf.Sin(pitch), Mathf.Cos(yaw) * Mathf.Cos(pitch)); from.X *= face; from.Z *= face; var look = new Vector3(at * box.Size.X, 0, 0); rig.Rotation = new(0, left ? Mathf.Pi : 0, 0);
                if (fov == 0) { camera.Projection = Camera3D.ProjectionType.Orthogonal; camera.Size = Math.Max(high, real * 540 / 960) * 1.04f; camera.Position = from * 3; camera.LookAt(Vector3.Zero); camera.RotateObjectLocal(Vector3.Back, tilt); }
                else { camera.Projection = Camera3D.ProjectionType.Perspective; camera.Fov = fov; camera.Position = look + from * size * near * 1.5f; camera.LookAt(look); }
                for (var frame = 0; frame < 3; frame++) await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw); shots.Add(GetViewport().GetTexture().GetImage());
            }
            // The page: the picture and our side view above, the closer looks below.
            int w = shots[0].GetWidth(), h = shots[0].GetHeight(); foreach (var shot in shots) shot.Convert(Image.Format.Rgb8); var sheet = Image.CreateEmpty(w * 2, h * 2 + h, false, Image.Format.Rgb8); sheet.Fill(new Color("6f726c"));
            var grow = Math.Min(w * .96f / picture.GetWidth(), h * .96f / picture.GetHeight()); picture.Convert(Image.Format.Rgba8); picture.Resize((int)(picture.GetWidth() * grow), (int)(picture.GetHeight() * grow), Image.Interpolation.Nearest); picture.Convert(Image.Format.Rgba8); sheet.Convert(Image.Format.Rgba8);
            foreach (var shot in shots) shot.Convert(Image.Format.Rgba8); sheet.BlendRect(picture, new(0, 0, picture.GetWidth(), picture.GetHeight()), new((w - picture.GetWidth()) / 2, (h - picture.GetHeight()) / 2)); sheet.BlitRect(shots[0], new(0, 0, w, h), new(w, 0)); sheet.BlitRect(shots[2], new(0, 0, w, h), new(0, h)); sheet.BlitRect(shots[3], new(0, 0, w, h), new(w, h)); sheet.BlitRect(shots[1], new(0, 0, w, h), new(0, h * 2)); sheet.BlitRect(shots[4], new(0, 0, w, h), new(w, h * 2));
            sheet.Convert(Image.Format.Rgb8); sheet.SaveJpg($"{args[4]}/{name}.jpg", .88f); GD.Print($"SHEET {name}");
        }
        GetTree().Quit();
    }
}
