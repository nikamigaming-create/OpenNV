using System.Text.Json;
using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Fallout2.Native;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Tools;

/// <summary>Local film of people holding the weapons. Not part of the product.</summary>
public sealed partial class WeaponShow : Node3D
{
    private readonly List<(int Pid, string Name, string Note)> _list = [];
    private ClassicOwnedWorldAssets _assets = null!; private ClassicOwnedHumanoids _humans = null!; private RuntimeLiveContentSource _source = null!; private ClassicHumanRecipe _recipe = null!; private ClassicCharacterDraft[] _people = [];
    private Camera3D _camera = null!, _close = null!; private Node3D _stand = null!, _turn = null!; private TextureRect _old = null!; private Label _name = null!, _note = null!, _heldText = null!; private string[] _args = []; private int _index = -1, _frame, _long; private ClassicPlayerBody? _body; private float _span; private bool _stills;

    public override void _Ready()
    {
        _args = OS.GetCmdlineUserArgs(); _stills = _args.Length > 3; _long = _stills ? 6 : 126;
        IFalloutClassicOwnedSource classic = Fo2NativeOwnedSource.LoadInstall(_args[0]); var catalog = new ClassicMapCatalog(classic, "fallout-2");
        _assets = new ClassicOwnedWorldAssets(_args[1]); _source = ((System.Collections.IEnumerable)typeof(ClassicOwnedWorldAssets).GetField("_sources", System.Reflection.BindingFlags.NonPublic | System.Reflection.BindingFlags.Instance)!.GetValue(_assets)!).Cast<RuntimeLiveContentSource>().First(row => row.Game == RuntimeLiveContentSource.FalloutNewVegasGame); _humans = new ClassicOwnedHumanoids(_source, _assets.OwnWeapon);
        _recipe = JsonSerializer.Deserialize<ClassicHumanRecipe>(Godot.FileAccess.GetFileAsString("res://config/classic-humanoids-v1.json"))!;
        var art = new ClassicArtCache(path => classic.Read(path, out _)); _assets.Picture = path => art.Frame(path).Texture.GetImage();
        _people = ClassicPremadeReader.Load(catalog.Campaign, path => catalog.Read(path, out _)).Select(p => new ClassicCharacterDraft(ClassicCharacterDraft.CurrentSchema, catalog.Campaign, catalog.ProfileId, p.Id, p.GcdSha256, p.BiographySha256, p.PortraitSha256, p.Character, null)).ToArray();
        foreach (var line in File.ReadAllLines(_args[2] + "/show.txt")) { var w = line.Split('|'); _list.Add((int.Parse(w[0]), w[1], w[2])); }
        Godot.Environment Air() => new() { BackgroundMode = Godot.Environment.BGMode.Color, BackgroundColor = new Color("c9cbc1"), AmbientLightSource = Godot.Environment.AmbientSource.Color, AmbientLightColor = new Color("dfe3ea"), AmbientLightEnergy = .38f, TonemapMode = Godot.Environment.ToneMapper.Aces, SsaoEnabled = true };
        void Light(Node to) { to.AddChild(new DirectionalLight3D { RotationDegrees = new(-42, 38, 0), LightEnergy = 1.05f, ShadowEnabled = true }); to.AddChild(new DirectionalLight3D { RotationDegrees = new(-20, -120, 0), LightEnergy = .4f }); }
        AddChild(new WorldEnvironment { Environment = Air() }); Light(this);
        AddChild(new MeshInstance3D { Mesh = new PlaneMesh { Size = new(60, 60) }, MaterialOverride = new StandardMaterial3D { AlbedoColor = new Color("85867b"), Roughness = 1 } });
        _camera = new Camera3D { Fov = 26 }; AddChild(_camera); _stand = new Node3D(); AddChild(_stand);
        var layer = new CanvasLayer(); AddChild(layer); var side = new ColorRect { Color = new Color("dcddd6"), Size = new(760, 1080) }; layer.AddChild(side);
        Label Text(string text, float y, int size, Color colour) { var l = new Label { Text = text, Position = new(48, y), Size = new(690, 60), AutowrapMode = TextServer.AutowrapMode.WordSmart }; l.AddThemeFontSizeOverride("font_size", size); l.AddThemeColorOverride("font_color", colour); layer.AddChild(l); return l; }
        var ink = new Color("20241f"); var soft = new Color("55594f"); _name = Text("", 34, 50, ink); Text("The old picture", 122, 24, soft); _note = Text("", 482, 24, soft); _heldText = Text("", 960, 28, soft);
        _old = new TextureRect { Position = new(48, 158), Size = new(660, 310), ExpandMode = TextureRect.ExpandModeEnum.IgnoreSize, StretchMode = TextureRect.StretchModeEnum.KeepAspectCentered, TextureFilter = CanvasItem.TextureFilterEnum.Nearest }; layer.AddChild(_old);
        var box = new SubViewportContainer { Position = new(30, 520), Size = new(700, 420), Stretch = true }; layer.AddChild(box); var view = new SubViewport { OwnWorld3D = true, Msaa3D = Viewport.Msaa.Msaa4X, Size = new(700, 420) }; box.AddChild(view);
        var air = Air(); air.BackgroundColor = new Color("a9aba0"); air.AmbientLightEnergy = .3f; view.AddChild(new WorldEnvironment { Environment = air }); Light(view); _close = new Camera3D { Fov = 24 }; view.AddChild(_close); _turn = new Node3D(); view.AddChild(_turn);
        Next();
    }

    private void Next()
    {
        if (++_index >= _list.Count) { GD.Print("WEAPON_SHOW_DONE"); GetTree().Quit(); return; }
        foreach (var node in _stand.GetChildren()) node.Free(); foreach (var node in _turn.GetChildren()) node.Free(); _body = null; _frame = 0;
        var (pid, name, note) = _list[_index]; _name.Text = name; _note.Text = note; _old.Texture = ImageTexture.CreateFromImage(Image.LoadFromFile($"{_args[2]}/o{pid}.png"));
        var held = _recipe.HeldItems!.FirstOrDefault(row => row.Pid == pid); var row = _assets.Recipe.Props!.First(r => r.Pids?.Contains(pid) == true && (r.Campaigns is null || r.Campaigns.Contains("fallout-2"))); var model = held?.Model ?? row.Model;
        var shown = model.StartsWith("own:", StringComparison.Ordinal) ? _assets.OwnStation(model.Split('@')[0])! : _assets.Placed(model); var wrap = new Node3D(); wrap.AddChild(shown);
        if (!model.StartsWith("own:", StringComparison.Ordinal) && held is not null) wrap.RotationDegrees = new(90, 0, 0);
        _turn.AddChild(wrap); var b = ClassicSceneryPlacement.Bounds(_turn); if (b.Size.Y > b.Size.X * 1.4f) { var lay = new Node3D { RotationDegrees = new(0, 0, -90) }; wrap.Reparent(lay, false); _turn.AddChild(lay); b = ClassicSceneryPlacement.Bounds(_turn); }
        foreach (var node in _turn.GetChildren().OfType<Node3D>()) node.Position -= b.GetCenter(); _span = b.Size.Length();
        if (held is not null)
        {
            var person = _people[_index % _people.Length]; _body = _humans.Create(person.Character.Female ? "art/critters/hfcmbtaa.frm" : "art/critters/hmcmbtaa.frm", _ => new Node3D(), person)!; _stand.AddChild(_body); _body.BindHeldItem(_source, held, _assets.OwnWeapon); _heldText.Text = "";
        }
        else
        {
            var frame = new OpenNV.Runtime.Content.Fallout1NativeFrmFrame(4, 10, 1, 0, 0, 0, 20, 20, 0, 0, new byte[400]);
            var lying = _assets.Prop(row.ArtPattern.Trim('^', '$').Replace("\\", ""), frame, 32, sourcePid: pid, campaign: "fallout-2")!; _stand.AddChild(lying); _heldText.Text = "On the ground and in the bag";
        }
        Place(0);
    }

    private void Place(float t)
    {
        _turn.Rotation = new(0, -.5f + t * 1.4f, 0); _close.Position = new(0, _span * .22f, _span * 1.75f); _close.LookAt(Vector3.Zero); _body?.Publish(false, t * 2, Vector3.Back);
        var yaw = -.95f + t * 1.5f; var big = _body is not null; var at = big ? new Vector3(0, 1.2f, .1f) : new Vector3(0, .05f, 0); var far = big ? 3.3f : 1.5f; _camera.Position = at + new Vector3(Mathf.Sin(yaw) * far, far * (big ? .1f : .5f), Mathf.Cos(yaw) * far); _camera.LookAt(at);
        if (_body?.FindChild("ClassicHeldItemSocket", true, false) is Node3D socket && _recipe.HeldItems!.First(r => r.Pid == _list[_index].Pid) is { Pose: null })
        {
            var h = socket.GlobalTransform; var o = h.Basis.Orthonormalized(); at = h.Origin + o.X * .07f; var from = OS.GetEnvironment("SIDE") == "2" ? o.Y * .9f - o.Z * .25f - o.X * .25f : o.Z * .85f + o.Y * .5f - o.X * .2f;
            _camera.Fov = 26; _camera.Position = at + from.Normalized() * 1.15f; _camera.LookAt(at); _camera.HOffset = -.187f;
        }
    }

    public override void _Process(double delta)
    {
        if (_index >= _list.Count) return;
        Place(_stills ? .62f : _frame / (float)_long);
        if (_stills && _frame == _long - 1) GetViewport().GetTexture().GetImage().SaveJpg($"{_args[2]}/show{_list[_index].Pid}.jpg", .9f);
        if (++_frame >= _long) Next();
    }
}
