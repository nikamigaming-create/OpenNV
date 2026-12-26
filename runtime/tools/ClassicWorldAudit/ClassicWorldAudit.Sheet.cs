using System.Text.Json;
using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Tools;

public sealed partial class ClassicWorldAudit
{
    /// <summary>
    /// Puts the 3D form of each named object beside its original picture: the picture, the form from the original view,
    /// and the form from behind.
    /// </summary>
    private async Task Sheet(IFalloutClassicOwnedSource source, string assetsRoot, string output, string[] names)
    {
        var columns = names.Length > 20 ? 5 : names.Length > 6 ? 3 : 2;
        var cell = 55f / columns;
        using var assets = new ClassicOwnedWorldAssets(assetsRoot);
        var policy = JsonSerializer.Deserialize<ClassicBlockoutPolicy>(Godot.FileAccess.GetFileAsString("res://config/classic-blockout-v1.json"))!;
        var art = new ClassicArtCache(path => source.Read(path, out _));
        var shapes = new ClassicDrawnProps(art, policy, assets);
        var people = new ClassicDrawnActors(art, policy);
        using var authored = new ClassicAuthoredScenery();
        // The original view as a level camera: what it calls across and down.
        var across = ClassicSceneryPlacement.ScreenX.Normalized();
        var down = new Vector3(-4 * MathF.Sqrt(3), 0, 12).Normalized();
        var tilt = MathF.Asin(ClassicSceneryPlacement.ScreenY(0).Length() / ClassicSceneryPlacement.ScreenX.Length());
        var toward = down * MathF.Cos(tilt) + Vector3.Up * MathF.Sin(tilt);
        var view = new Basis(across, toward.Cross(across), toward);
        // The original draws a metre of height longer than this camera would.
        var stretch = new Vector3(1, policy.PixelsPerMeter / (ClassicSceneryPlacement.ScreenX.Length() * MathF.Cos(tilt)), 1);
        // Creatures are named by their six-letter family and two-letter pose.
        string Art(string name) => (name.StartsWith('%') ? "art/walls/" + name[1..] : name.StartsWith('@') ? "art/critters/" + name[1..] : name.Contains('/') ? "art/" + name : "art/scenery/" + name) + ".frm";
        bool Present(string name)
        {
            try
            {
                _ = source.Read(Art(name), out _);
                return true;
            }
            catch (IOException)
            {
                GD.Print("OPENNV_SHEET absent " + name);
                return false;
            }
        }
        names = [.. names.Where(Present)];
        var rows = (names.Length + columns - 1) / columns;
        var size = new Vector2I(1600, Math.Min(2000, rows * 880 / columns));
        GetWindow().Size = size;
        GetWindow().ContentScaleSize = size;
        AddChild(new WorldEnvironment { Environment = new() { BackgroundMode = Godot.Environment.BGMode.Color, BackgroundColor = new(.36f, .4f, .46f), AmbientLightSource = Godot.Environment.AmbientSource.Color, AmbientLightColor = Colors.White, AmbientLightEnergy = .55f } });
        AddChild(new DirectionalLight3D { RotationDegrees = new(-50, 70, 0), LightEnergy = 1.1f });
        var camera = new Camera3D { Projection = Camera3D.ProjectionType.Orthogonal, KeepAspect = Camera3D.KeepAspectEnum.Width, Size = columns * cell, Far = 400, Current = true, Basis = view };
        var height = rows * cell * .55f;
        for (var index = 0; index < names.Length; index++)
        {
            var path = Art(names[index]);
            var person = names[index].StartsWith('@');
            var frame = art.Frame(path, person ? 2 : 0);
            var place = view.X * ((index % columns + .17f) * cell) - view.Y * ((index / columns + .85f) * cell * .55f);
            Node3D Form()
            {
                if (names[index].StartsWith('%'))
                {
                    var stood = new Node3D();
                    var drawn = new ClassicDrawnWall(policy, (material, _) => material);
                    drawn.Add(path, frame.Frame, frame.Texture, Vector3.Zero, solid => stood.AddChild(solid));
                    drawn.Build();
                    return stood;
                }
                if (person)
                {
                    // The body the game itself uses, where there is one for this family.
                    try
                    {
                        var stand = new Fallout1NativeMapObject(index, 0, "", 0, 20100, 0, 0, 0, 2, 0x01000000, 0, 0, 0, uint.MaxValue, 0, 0, [], 0, null!, []);
                        if (assets.Creature(path, art, stand, policy) is { } body)
                        {
                            var pen = new Node3D();
                            pen.AddChild(body);
                            body.Position = Vector3.Zero;
                            return pen;
                        }
                    }
                    catch (Exception error) when (error is IOException or InvalidDataException or NotSupportedException)
                    {
                        GD.Print($"OPENNV_SHEET {names[index]}: {error.Message}");
                    }
                    var pose = new ClassicDrawnActor();
                    pose.Configure(people);
                    var held = new Node3D();
                    held.AddChild(pose);
                    pose.Show(path, 0, true, ClassicDrawnActors.Ahead.Rotated(Vector3.Up, -2 * Mathf.Pi / 3));
                    return held;
                }
                Node3D? model = null;
                try
                {
                    model = authored.Prop(path, art, frame.Frame, policy.PixelsPerMeter, assets) ?? assets.Prop(path, frame.Frame, policy.PixelsPerMeter);
                }
                catch (Exception error) when (error is IOException or InvalidDataException or NotSupportedException)
                {
                    GD.Print($"OPENNV_SHEET {names[index]}: {error.Message}");
                }
                if (model is not null)
                {
                    model.Position = ClassicSceneryPlacement.ArtOffset(model, frame.Frame, policy.PixelsPerMeter);
                    var holder = new Node3D();
                    holder.AddChild(model);
                    return holder;
                }
                return new MeshInstance3D { Mesh = shapes.Shape(path, 0, 0).Mesh };
            }
            var sprite = new Sprite3D { Texture = frame.Texture, PixelSize = 1 / 32f, Position = place, Basis = view, Offset = new(frame.Frame.DirectionX, frame.Frame.Height / 2f - frame.Frame.DirectionY), TextureFilter = BaseMaterial3D.TextureFilterEnum.Nearest };
            AddChild(sprite);
            var front = Form();
            front.Scale = stretch;
            front.Position = place + view.X * cell * .33f;
            AddChild(front);
            var turned = Form();
            turned.Scale = stretch;
            turned.Position = place + view.X * cell * .66f;
            turned.RotationDegrees = new(0, 130, 0);
            AddChild(turned);
            AddChild(new Label3D { Text = names[index], PixelSize = .02f, FontSize = 24, Position = place + view.X * cell * .1f + view.Y * cell * .5f + view.Z * 30, Basis = view });
        }
        camera.Position = view.X * (columns * cell / 2) - view.Y * (height / 2) + view.Z * 150;
        AddChild(camera);
        for (var wait = 0; wait < 6; wait++) await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
        GetViewport().GetTexture().GetImage().SavePng(output);
    }
}
