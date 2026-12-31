using System.Text.Json;
using Godot;
using OpenNV.Runtime.Campaigns.Classic;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Fallout1;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Tools;

public sealed partial class ClassicWorldAudit
{
    /// <summary>
    /// People and creatures beside their own pictures, doing what the picture does: a row for each "art:letters" with the original first,
    /// then the body at the same moment. "mamtnt:aa,ab,la" shows it standing, walking and holding a minigun.
    /// </summary>
    private async Task People(IFalloutClassicOwnedSource source, string assetsRoot, string output, string wanted)
    {
        var big = wanted.StartsWith("big;", StringComparison.Ordinal);
        int columns = big ? 4 : 10, rows = big ? 2 : 7;
        const float wide = 5.6f, tall = 3.6f;
        using var assets = new ClassicOwnedWorldAssets(assetsRoot);
        Directory.CreateDirectory(output);
        var policy = JsonSerializer.Deserialize<ClassicBlockoutPolicy>(Godot.FileAccess.GetFileAsString("res://config/classic-blockout-v1.json"))!;
        var art = new ClassicArtCache(path => source.Read(path, out _));
        // The second letter says what is done, the first what is held.
        static uint Fid(string letters)
        {
            var action = letters[0] switch
            {
                'a' => letters[1] switch { >= 'a' and <= 't' => letters[1] - 'a', _ => 0 },
                'b' => letters[1] - 'a' + 20,
                'c' => letters[1] - 'a' + 36,
                'r' => letters[1] - 'a' + 48,
                _ => letters[1] switch { 'a' => 0, 'b' => 1, _ => letters[1] - 'c' + 38 },
            };
            return (uint)(1 << 24 | action << 16 | (letters[0] is >= 'd' and <= 'm' ? letters[0] - 'c' : 0) << 12);
        }
        var across = ClassicSceneryPlacement.ScreenX.Normalized();
        var down = new Vector3(-4 * MathF.Sqrt(3), 0, 12).Normalized();
        var tilt = MathF.Asin(ClassicSceneryPlacement.ScreenY(0).Length() / ClassicSceneryPlacement.ScreenX.Length());
        var toward = down * MathF.Cos(tilt) + Vector3.Up * MathF.Sin(tilt);
        var view = new Basis(across, toward.Cross(across), toward);
        var stretch = new Vector3(1, policy.PixelsPerMeter / (ClassicSceneryPlacement.ScreenX.Length() * MathF.Cos(tilt)), 1);
        var page = new SubViewport { Size = big ? new(columns * 475, rows * 310) : new(columns * 190, rows * 124), OwnWorld3D = true, RenderTargetUpdateMode = SubViewport.UpdateMode.Always, Msaa3D = Viewport.Msaa.Msaa4X };
        AddChild(page);
        page.AddChild(new WorldEnvironment { Environment = new() { BackgroundMode = Godot.Environment.BGMode.Color, BackgroundColor = new(.36f, .4f, .46f), AmbientLightSource = Godot.Environment.AmbientSource.Color, AmbientLightColor = Colors.White, AmbientLightEnergy = .6f } });
        page.AddChild(new DirectionalLight3D { Basis = Basis.LookingAt(new Vector3(.75f, -1, -.35f)), LightEnergy = 1.1f });
        page.AddChild(new Camera3D { Projection = Camera3D.ProjectionType.Orthogonal, Size = rows * tall, Far = 600, Current = true, Basis = view, Position = view.Z * 250 });
        var stage = new Node3D();
        page.AddChild(stage);
        var slot = 0;
        var pages = 0;
        var shown = 0;
        async Task Print()
        {
            for (var wait = 0; wait < 4; wait++) await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
            using (var picture = page.GetTexture().GetImage()) picture.SavePng(Path.Combine(output, $"people{pages++:00}.png"));
            foreach (var node in stage.GetChildren()) node.Free();
            slot = 0;
        }
        foreach (var part in wanted.Replace("big;", "").Split(';', StringSplitOptions.RemoveEmptyEntries))
        {
            var name = part.Split(':')[0];
            foreach (var word in part.Split(':')[1].Split(','))
            {
                var letters = word[..2];
                var turn = word.Length > 2 ? word[2] - '0' : 2;
                var path = $"art/critters/{name}{letters}.frm";
                try { _ = source.Read(path, out _); }
                catch (IOException)
                {
                    GD.Print($"OPENNV_PEOPLE no picture {name}{letters}");
                    continue;
                }
                if (slot == columns * rows) await Print();
                var frames = art.Frame(path, turn, 0).Frame.FramesPerDirection;
                var still = letters[1] == 'a' || letters[0] == 'r';
                var at = letters[0] == 'r' ? frames - 1 : still ? 0 : frames / 2;
                if (letters[0] == 'b') at = frames - 1;
                var (texture, frame) = art.Frame(path, turn, at);
                var fid = Fid(letters);
                var middle = view.X * (slot % columns * wide - columns * wide / 2) + view.Y * (rows * tall / 2 - slot / columns * tall);
                slot++;
                stage.AddChild(new Sprite3D { Texture = texture, PixelSize = 1f / 32, Position = middle + view.X * wide * .25f - view.Y * tall * .55f, Basis = view, TextureFilter = BaseMaterial3D.TextureFilterEnum.Nearest });
                var prototype = new Fallout1NativePrototypeDetail(0x01000001, 1, null, null, null, null);
                Node3D? body;
                try
                {
                    var placed = new Fallout1NativeMapObject(shown, 0, "", -1, 20100, 0, 0, at, turn, fid, 0, 0, 0x01000001 + shown, 0, 0, 0, [], 0, prototype, []);
                    body = assets.Creature(path, art, placed, policy) as Node3D ?? assets.Humanoid(path, placed: placed);
                }
                catch (Exception error) when (error is IOException or InvalidDataException or NotSupportedException or ArgumentException)
                {
                    GD.Print($"OPENNV_PEOPLE {name}{letters}: {error.GetType().Name} {error.Message}");
                    continue;
                }
                if (body is null)
                {
                    GD.Print($"OPENNV_PEOPLE {name}{letters}: no body");
                    continue;
                }
                var holder = new Node3D { Position = middle + view.X * wide * .72f - view.Y * tall * .86f, Scale = stretch };
                stage.AddChild(holder);
                holder.AddChild(body);
                body.SetProcess(false);
                var facing = Fo1HexMath.Center(ClassicHexGrid.Neighbor(20100, turn)) - Fo1HexMath.Center(20100);
                var action = (int)((fid >> 16) & 0xff);
                double phase = letters[0] == 'b' ? 1 : .5;
                if (body is ClassicCreatureBody creature)
                {
                    creature.PublishPhase(still ? null : action, phase);
                    creature.Face(facing);
                }
                if (body is ClassicPlayerBody person)
                {
                    person.Act(still || action == 1 ? null : action, phase);
                    person.Publish(action == 1, .3, facing);
                }
                if (big) foreach (var mesh in body.FindChildren("*", "GeometryInstance3D", true, false).OfType<MeshInstance3D>())
                    GD.Print($"OPENNV_PEOPLE_PART {name}{letters} {body.GetPathTo(mesh)} {mesh.Position} skin={mesh.Skin is not null} box={mesh.GetAabb().GetCenter()} parent={(mesh.GetParent() is BoneAttachment3D bone ? bone.BoneName + "#" + bone.BoneIdx + (bone.GetUseExternalSkeleton() ? "ext" : "") : mesh.GetParent().GetClass())}");
                stage.AddChild(new Label3D { Text = name + letters, PixelSize = .012f, FontSize = 32, Basis = view, Position = middle + view.X * wide * .5f - view.Y * .15f + view.Z * 5 });
                shown++;
            }
        }
        if (slot > 0) await Print();
        GD.Print($"OPENNV_PEOPLE shown={shown}");
    }
}
