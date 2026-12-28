using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Fallout2.Native;
using OpenNV.Runtime.Content;
namespace OpenNV.Runtime.Tools;
/// <summary>Local check: our weapon and the later games' own one in the same light. Lines of match.txt are ours|theirs or ours| alone.</summary>
public sealed partial class WeaponMatch : Node3D
{
    public override async void _Ready()
    {
        var a = OS.GetCmdlineUserArgs();
        try
        {
            IFalloutClassicOwnedSource classic = Fo2NativeOwnedSource.LoadInstall(a[0]); var assets = new ClassicOwnedWorldAssets(a[1]); var art = new ClassicArtCache(p => classic.Read(p, out _)); assets.Picture = p => art.Frame(p).Texture.GetImage();
            if (a.Length > 3) { var source = ((System.Collections.IEnumerable)typeof(ClassicOwnedWorldAssets).GetField("_sources", System.Reflection.BindingFlags.NonPublic | System.Reflection.BindingFlags.Instance)!.GetValue(assets)!).Cast<RuntimeLiveContentSource>(); }
            GetViewport().Msaa3D = Viewport.Msaa.Msaa4X; var sky = new Sky { SkyMaterial = new ProceduralSkyMaterial { SkyTopColor = new("7f8b94"), SkyHorizonColor = new("cfc5ac"), GroundBottomColor = new("3a3226"), GroundHorizonColor = new("8c7d62") } };
            AddChild(new WorldEnvironment { Environment = new() { BackgroundMode = Godot.Environment.BGMode.Color, BackgroundColor = new("74705f"), Sky = sky, AmbientLightSource = Godot.Environment.AmbientSource.Sky, AmbientLightEnergy = .8f, ReflectedLightSource = Godot.Environment.ReflectionSource.Sky, TonemapMode = Godot.Environment.ToneMapper.Aces } });
            AddChild(new DirectionalLight3D { RotationDegrees = new(-44, 34, 0), LightEnergy = 1.35f, ShadowEnabled = true, LightColor = new("fff1d8") });
            var camera = new Camera3D { Projection = Camera3D.ProjectionType.Orthogonal, Size = 1.08f, Position = new(0, .16f, 3), Near = .1f }; AddChild(camera); camera.LookAt(Vector3.Zero); var stage = new Node3D(); AddChild(stage); var n = 0;
            foreach (var line in File.ReadAllLines(a[2] + "/match.txt"))
            {
                foreach (var c in stage.GetChildren()) c.Free(); var pair = line.Split('|'); var y = .27f;
                foreach (var name in pair.Where(p => p.Length > 0 && !int.TryParse(p, out _)))
                {
                    Node3D model; try { model = name.StartsWith("meshes") ? assets.Placed(name) : assets.OwnStation("own:" + name.TrimEnd('!'))!; } catch (Exception e) { GD.Print($"NO {name} {e.Message}"); continue; }
                    // The longest side along the page, the thinnest towards the viewer.
                    var spin = new Node3D(); spin.AddChild(model); var hold = new Node3D(); hold.AddChild(spin); stage.AddChild(hold); if (name.StartsWith("meshes")) ClassicDonorPresentation.BindEnvironment(model, new Vector3(.42f, .42f, .38f));
                    foreach (var turn in new[] { Vector3.Zero, new(0, 0, 90), new(0, 90, 0), new(90, 0, 0), new(90, 0, 90), new(90, 90, 0) }) { spin.RotationDegrees = turn; var t = ClassicSceneryPlacement.Bounds(hold).Size; if (t.X >= t.Y && t.Y >= t.Z) break; } if (name.EndsWith('!')) spin.RotationDegrees = new(0, int.Parse(pair[^1]), 0);
                    hold.Scale = Vector3.One * Math.Min(.95f / ClassicSceneryPlacement.Bounds(hold).Size.X, .46f / ClassicSceneryPlacement.Bounds(hold).Size.Y); hold.RotationDegrees = new(0, 14, 0); hold.Position = Vector3.Up * y - ClassicSceneryPlacement.Bounds(hold).GetCenter(); y -= .54f;
                }
                for (var f = 0; f < 4; f++) await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
                GetViewport().GetTexture().GetImage().SaveJpg($"{a[2]}/match{n++:00}.jpg", .92f);
            }
            GD.Print("MATCH_DONE");
        }
        catch (Exception e) { GD.PushError(e.ToString()); }
        GetTree().Quit();
    }
}
