using System.Text.Json;
using Godot;
using OpenNV.Runtime.Campaigns.Classic;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Fallout1;
using OpenNV.Runtime.Campaigns.Fallout2.Native;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Tools;

/// <summary>Local film: one place of Fallout 2 as its own pictures draw it, and the same place in OpenNV. Not part of the product.</summary>
public sealed partial class WeaponPlace : Node3D
{
    private readonly List<(int Pid, string Name)> _list = [];
    private ClassicOwnedWorldAssets _assets = null!; private ClassicOwnedHumanoids _humans = null!; private RuntimeLiveContentSource _source = null!; private ClassicHumanRecipe _recipe = null!; private ClassicCharacterDraft[] _people = [];
    private ClassicWorldPreview _world = null!; private ClassicArtCache _art = null!; private Camera3D _old = null!, _new = null!; private TextureRect _sprite = null!; private Label _name = null!;
    private int[] _spots = []; private int _index = -1, _frame, _long, _action, _count; private string _path = ""; private string[] _args = []; private Node3D? _thing; private ClassicPlayerBody? _body; private bool _stills; private Vector3 _at; private TextureRect _bag = null!; private Node3D _turn = null!; private Camera3D _close = null!; private float _span;
    private const int Turn = 2, Wide = 320, Tall = 360;

    private Node2D _paint = null!; private Vector2 _foot; private Fallout1NativeMap _map = null!; private Fallout1NativeObjectGraph _graph = null!; private int _floor; private IReadOnlyList<string> _tiles = []; private IFalloutClassicOwnedSource _classic = null!;

    // The original's own rules for where a hex and a floor square lie on the screen.
    private static Vector2 Hex(int tile) { int x = 199 - tile % 200, y = tile / 200; return new(48 * (x / 2) + (x & 1) * 32 + 16 * y, -12 * (x / 2) + 12 * y); }
    private static Vector2 Square(int square) { int x = 99 - square % 100, y = square / 100; return new(48 * x + 32 * y - 16, -12 * x + 24 * y - 2); }
    private void Paint(int spot)
    {
        foreach (var node in _paint.GetChildren()) { if (node == _sprite) _paint.RemoveChild(node); else node.Free(); }
        _foot = new(Wide / 2, Tall / 2 + 40); var shift = _foot - Hex(spot) - new Vector2(16, 8); var squares = _map.Elevations[_floor]; int own = (199 - spot % 200) / 2, under = spot / 400 * 100 + 99 - own;
        bool Seen(Vector2 at, Vector2 size) => at.X < Wide && at.Y < Tall && at.X + size.X > 0 && at.Y + size.Y > 0;
        TextureRect? Put(Texture2D picture, Vector2 at) { if (!Seen(at, picture.GetSize())) return null; var node = new TextureRect { Texture = picture, Position = at.Round(), TextureFilter = CanvasItem.TextureFilterEnum.Nearest }; _paint.AddChild(node); return node; }
        void Cover(int square, int id, float up) { if (id > 1 && Seen(Square(square) + shift - new Vector2(0, up), new(80, 36))) Put(_art.Frame("art/tiles/" + _tiles[id]).Texture, Square(square) + shift - new Vector2(0, up)); }
        for (var square = 0; square < 10000; square++) Cover(square, (int)(squares[square] & 0xfff), 0);
        // Whoever stands under a roof has it taken off.
        var open = new HashSet<int>(); var next = new Queue<int>(); bool Roof(int at) => (int)(squares[at] >> 16 & 0xfff) > 1; if (Roof(under)) { next.Enqueue(under); open.Add(under); }
        while (next.TryDequeue(out var at)) foreach (var by in new[] { at - 1, at + 1, at - 100, at + 100 }) if (by is >= 0 and < 10000 && Roof(by) && open.Add(by)) next.Enqueue(by);
        var done = false; var person = new Rect2(_foot.X - 22, _foot.Y - 74, 44, 74);
        foreach (var (thing, flat) in _graph.TopLevelObjects.Where(o => o.Elevation == _floor && o.Tile >= 0 && (o.Flags & 1) == 0 && o.Prototype.ObjectType != 5).Select(o => (o, (o.Flags & 8) != 0)).OrderBy(o => o.Item2 ? 0 : 1).ThenBy(o => o.o.Tile))
        {
            if (!done && !flat && thing.Tile > spot) { _paint.AddChild(_sprite); done = true; }
            try
            {
                var still = thing.Frame; string path; if ((thing.Fid >> 24 & 15) == 1) (path, still) = _art.Critter(thing.Fid, thing.Frame); else path = Fallout1NativePrototypeReader.ResolveArt(_classic, thing.Fid); if (path.Contains("block", StringComparison.OrdinalIgnoreCase)) continue; var (picture, frame) = _art.Frame(path, thing.Rotation, still);
                var at = Hex(thing.Tile) + shift + new Vector2(16 - frame.Width / 2 + frame.DirectionX + frame.FrameX, 8 - frame.Height + 1 + frame.DirectionY + frame.FrameY); var node = Put(picture, at);
                if (node is not null && done && person.Intersects(new(at, picture.GetSize()))) node.Modulate = new(1, 1, 1, .3f);
            }
            catch (Exception e) when (e is IOException or InvalidDataException or NotSupportedException) { if (thing.Prototype.ObjectType == 1) GD.Print("LOST " + e.Message); }
        }
        if (!done) _paint.AddChild(_sprite);
        for (var square = 0; square < 10000; square++) if (!open.Contains(square)) Cover(square, (int)(squares[square] >> 16 & 0xfff), 96);
    }

    public override void _Ready()
    {
        _args = OS.GetCmdlineUserArgs(); _stills = _args.Length > 5; _long = _stills ? 10 : 96; var classic = Fo2NativeOwnedSource.LoadInstall(_args[0]); var catalog = new ClassicMapCatalog(classic, "fallout-2");
        AddChild(new OpenNV.Runtime.Formats.Gamebryo.RuntimeNifApplicationClock()); _assets = new ClassicOwnedWorldAssets(_args[1]);
        _source = ((System.Collections.IEnumerable)typeof(ClassicOwnedWorldAssets).GetField("_sources", System.Reflection.BindingFlags.NonPublic | System.Reflection.BindingFlags.Instance)!.GetValue(_assets)!).Cast<RuntimeLiveContentSource>().First(row => row.Game == RuntimeLiveContentSource.FalloutNewVegasGame); _humans = new ClassicOwnedHumanoids(_source, _assets.OwnWeapon);
        _recipe = JsonSerializer.Deserialize<ClassicHumanRecipe>(Godot.FileAccess.GetFileAsString("res://config/classic-humanoids-v1.json"))!; _art = new ClassicArtCache(path => classic.Read(path, out _));
        _people = ClassicPremadeReader.Load(catalog.Campaign, path => catalog.Read(path, out _)).Select(p => new ClassicCharacterDraft(ClassicCharacterDraft.CurrentSchema, catalog.Campaign, catalog.ProfileId, p.Id, p.GcdSha256, p.BiographySha256, p.PortraitSha256, p.Character, null)).ToArray();
        foreach (var line in File.ReadAllLines(_args[2] + "/show.txt")) { var w = line.Split('|'); _list.Add((int.Parse(w[0]), w[1])); }
        var where = _args[3].Split(':'); _classic = classic; _floor = int.Parse(where[1]); var level = catalog.Load($"maps/{where[0]}.map"); _map = level.Map; _graph = level.Objects; _tiles = Fallout1NativeLists.Read(_art.Read("art/tiles/tiles.lst")); _world = ClassicWorldPreview.Build(this, classic, $"maps/{where[0]}.map", int.Parse(where[1]), sharedAssets: _assets); if (!_world.ShowModels) _world.ToggleRepresentation();
        _world.ShowPresentationChrome(false); foreach (var layer in _world.FindChildren("*", "CanvasLayer", true, false).OfType<CanvasLayer>()) layer.Visible = false;
        var things = _world.FindChildren("*", "Node3D", true, false).OfType<Node3D>().Where(n => n.HasMeta("source_tile") && n.HasMeta("source_art")).Select(n => (Art: n.GetMeta("source_art").AsString(), At: Fo1HexMath.Center(n.GetMeta("source_tile").AsInt32()))).Distinct().ToArray();
        var free = _world.Navigation; var chosen = new List<int>();
        if (_args[4] == "auto")
        {
            foreach (var tile in Enumerable.Range(0, 40000).Where(t => free.Walkable.Contains(t) && things.All(o => o.At.DistanceTo(Fo1HexMath.Center(t)) > 2.2f)).OrderByDescending(t => things.Count(o => o.At.DistanceTo(Fo1HexMath.Center(t)) < 8)))
                if (chosen.Count < 8 && chosen.All(o => Fo1HexMath.Center(o).DistanceTo(Fo1HexMath.Center(tile)) > 9)) chosen.Add(tile);
        }
        else chosen.AddRange(_args[4].Split(',').Select(int.Parse));
        _spots = [.. chosen]; GD.Print("SPOTS " + string.Join(',', _spots));
        var across = ClassicSceneryPlacement.ScreenX.Normalized(); var down = new Vector3(-4 * MathF.Sqrt(3), 0, 12).Normalized(); var tilt = MathF.Asin(ClassicSceneryPlacement.ScreenY(0).Length() / ClassicSceneryPlacement.ScreenX.Length());
        var toward = down * MathF.Cos(tilt) + Vector3.Up * MathF.Sin(tilt); var view = new Basis(across, toward.Cross(across), toward);
        var page = new CanvasLayer { Layer = 100 }; AddChild(page); page.AddChild(new ColorRect { Color = Colors.Black, Size = new(1920, 1080) });
        var flat = new SubViewport { Size = new(Wide, Tall), Disable3D = true, RenderTargetUpdateMode = SubViewport.UpdateMode.Always }; AddChild(flat);
        _old = new Camera3D { Basis = view }; AddChild(_old); flat.AddChild(new ColorRect { Color = Colors.Black, Size = new(Wide, Tall) }); _paint = new Node2D(); flat.AddChild(_paint); _sprite = new TextureRect { TextureFilter = CanvasItem.TextureFilterEnum.Nearest };
        page.AddChild(new TextureRect { Texture = flat.GetTexture(), Size = new(956, 1080), ExpandMode = TextureRect.ExpandModeEnum.IgnoreSize, StretchMode = TextureRect.StretchModeEnum.KeepAspectCovered, TextureFilter = CanvasItem.TextureFilterEnum.Nearest });
        var deep = new SubViewport { Size = new(956, 1080), World3D = GetViewport().World3D, RenderTargetUpdateMode = SubViewport.UpdateMode.Always, Msaa3D = Viewport.Msaa.Msaa4X }; AddChild(deep);
        _new = new Camera3D { Fov = 34, Near = .1f, Current = true, CullMask = _world.EyeMask }; deep.AddChild(_new); page.AddChild(new TextureRect { Texture = deep.GetTexture(), Position = new(964, 0), Size = new(956, 1080) });
        Label Text(string text, float x, float y, int size) { var l = new Label { Text = text, Position = new(x, y) }; l.AddThemeFontSizeOverride("font_size", size); l.AddThemeColorOverride("font_color", Colors.White); l.AddThemeColorOverride("font_outline_color", Colors.Black); l.AddThemeConstantOverride("outline_size", 12); page.AddChild(l); return l; }
        // The weapon itself: the bag picture of the original and our model, turning.
        page.AddChild(new ColorRect { Color = new Color("14160f", .82f), Position = new(516, 800), Size = new(420, 260) }); _bag = new TextureRect { Position = new(536, 815), Size = new(380, 230), ExpandMode = TextureRect.ExpandModeEnum.IgnoreSize, StretchMode = TextureRect.StretchModeEnum.KeepAspectCentered, TextureFilter = CanvasItem.TextureFilterEnum.Nearest }; page.AddChild(_bag);
        var near = new SubViewport { Size = new(560, 330), OwnWorld3D = true, RenderTargetUpdateMode = SubViewport.UpdateMode.Always, Msaa3D = Viewport.Msaa.Msaa4X }; AddChild(near); var sky = new Sky { SkyMaterial = new ProceduralSkyMaterial { SkyTopColor = new("8ea0b4"), SkyHorizonColor = new("e6e2d6"), GroundBottomColor = new("3a342c"), GroundHorizonColor = new("9a9080"), SunAngleMax = 12 } };
        near.AddChild(new WorldEnvironment { Environment = new() { BackgroundMode = Godot.Environment.BGMode.Color, BackgroundColor = new("3a3d37"), Sky = sky, AmbientLightSource = Godot.Environment.AmbientSource.Sky, AmbientLightEnergy = .6f, ReflectedLightSource = Godot.Environment.ReflectionSource.Sky, TonemapMode = Godot.Environment.ToneMapper.Aces } });
        near.AddChild(new DirectionalLight3D { RotationDegrees = new(-46, 32, 0), LightEnergy = 1.5f, ShadowEnabled = true, DirectionalShadowMaxDistance = 6 }); near.AddChild(new DirectionalLight3D { RotationDegrees = new(-12, -128, 0), LightEnergy = .6f, LightColor = new("dfe8ff") });
        _turn = new Node3D(); near.AddChild(_turn); _close = new Camera3D { Fov = 24, Near = .02f }; near.AddChild(_close); page.AddChild(new TextureRect { Texture = near.GetTexture(), Position = new(1346, 736), Size = new(560, 330) });
        GetTree().Root.Disable3D = true; Text("Fallout 2, 1998", 36, 28, 40); Text("OpenNV", 1000, 28, 40); _name = Text("", 36, 990, 48); Next();
    }

    private void Next()
    {
        if (++_index >= _list.Count) { GD.Print("WEAPON_SHOW_DONE"); GetTree().Quit(); return; }
        _thing?.Free(); _body = null; _frame = 0; var (pid, name) = _list[_index]; _name.Text = name; var tile = _spots[_index % _spots.Length]; _at = Fo1HexMath.Center(tile);
        Paint(tile); _bag.Texture = ImageTexture.CreateFromImage(Image.LoadFromFile($"{_args[2]}/o{pid}.png")); foreach (var node in _turn.GetChildren()) node.Free(); var recipe = _assets.Recipe.Props!.First(r => r.Pids?.Contains(pid) == true && (r.Campaigns is null || r.Campaigns.Contains("fallout-2")));
        var shown = _assets.OwnStation(recipe.Model.Split('@')[0])!; var lay = new Node3D(); lay.AddChild(shown); _turn.AddChild(lay); _turn.Rotation = default; var box = ClassicSceneryPlacement.Bounds(_turn); if (box.Size.Y > box.Size.X * 1.8f) { lay.RotationDegrees = new(0, 0, -90); box = ClassicSceneryPlacement.Bounds(_turn); } lay.Position -= box.GetCenter(); _span = MathF.Max(box.Size.X, box.Size.Y * 1.6f);
        var held = _recipe.HeldItems!.FirstOrDefault(row => row.Pid == pid); _action = 0; _count = 1;
        if (held is not null)
        {
            var person = _people[_index % _people.Length]; var who = person.Character.Female ? "hfcmbt" : "hmcmbt"; var bare = held.WeaponAnimation == 0; var letter = bare ? 'a' : (char)('c' + held.WeaponAnimation); var thrown = bare && _list[_index].Pid is not (21 or 234 or 235 or 407 or 292 or 293); _path = $"art/critters/{who}{letter}";
            foreach (var one in new[] { who, "hmcmbt" }) foreach (var (code, action) in bare ? (thrown ? new[] { ('s', 18), ('q', 16) } : new[] { ('q', 16), ('q', 16) }) : letter is >= 'd' and <= 'g' ? new[] { ('g', 42), ('f', 41) } : new[] { ('j', 45), ('k', 46), ('l', 47) })
                try { if (_action != 0) break; _count = _art.Frame($"art/critters/{one}{letter}{code}.frm", Turn, 0).Frame.FramesPerDirection; _path = $"art/critters/{one}{letter}{code}.frm"; _action = action; if (one != who) { person = _people.First(p => !p.Character.Female); who = one; } } catch (Exception e) when (e is IOException or InvalidDataException) { }
            if (_action == 0) throw new InvalidDataException(_path);
            _body = _humans.Create($"art/critters/{who}aa.frm", _ => new Node3D(), person)!; _thing = _body; _world.AddChild(_body); _body.BindHeldItem(_source, held, _assets.OwnWeapon); _body.SetProcess(false);
        }
        else
        {
            var row = _assets.Recipe.Props!.First(r => r.Pids?.Contains(pid) == true && (r.Campaigns is null || r.Campaigns.Contains("fallout-2"))); _path = row.ArtPattern.Trim('^', '$').Replace("\\", ""); if (!_path.Contains('/')) _path = $"art/items/{_path}"; if (!_path.EndsWith(".frm")) _path += ".frm";
            _thing = _assets.Prop(_path, _art.Frame(_path).Frame, 32, sourcePid: pid, campaign: "fallout-2")!; _world.AddChild(_thing);
        }
        _thing.Position = _at; ClassicWorldPreview.Layer(_thing, ClassicWorldPreview.ModelLayer); GD.Print($"SHOW {name} {tile} {_path} {_count}"); Place(0);
    }

    private void Place(float t)
    {
        // Two strikes in each shot, at the ten pictures a second of the original.
        var seconds = t * 3.2f; var length = _count / 10f; float into = seconds < .8f ? -1 : (seconds - .8f) % (length + 1.4f); var going = _body is not null && into >= 0 && into < length; var step = going ? Math.Min(_count - 1, (int)(into * 10)) : 0; if (_stills) step = _count / 2;
        var (texture, frame) = _art.Frame(going || _stills || _body is null ? _path : _path[..^5] + "a.frm", _body is null ? 0 : Turn, step); _sprite.Texture = texture; _sprite.Size = new(frame.Width, frame.Height); var foot = _foot;
        _sprite.Position = new Vector2(foot.X - frame.Width / 2 + frame.DirectionX + frame.FrameX, foot.Y - frame.Height + frame.DirectionY + frame.FrameY).Round();
        var facing = Fo1HexMath.Center(ClassicHexGrid.Neighbor(20100, Turn)) - Fo1HexMath.Center(20100);
        if (_body is not null) { _body.Act(going || _stills ? _action : null, _stills ? .5 : Math.Clamp(into / length, 0, 1)); _body.Publish(false, 0, facing, 1 / 30.0); }
        _turn.Rotation = new(.12f, Mathf.Lerp(-.75f, .6f, t), 0); _close.Position = new(0, 0, _span * 1.55f + .02f);
        // Begins where the original looks from and comes down to the person.
        var near = 1f; var start = _old.Basis.Z; var low = new Vector3(start.X, .22f, start.Z).Normalized().Rotated(Vector3.Up, -.35f + (_stills ? .5f : t) * .5f); if (_body is null) low = new Vector3(start.X, .75f, start.Z).Normalized();
        var way = start.Lerp(low, near).Normalized(); var fist = _body is not null && _path[^6] == 'a'; var look = _at + Vector3.Up * (_body is null ? .08f : fist ? 1.12f : 1.05f); if (fist) { way = way.Rotated(Vector3.Up, .5f); look -= way.Cross(Vector3.Up).Normalized() * .1f; } _new.Position = look + way * Mathf.Lerp(9f, _body is null ? 1.5f : _path[^6] is 'h' ? 2.7f : _path[^6] == 'a' ? 2.25f : 3.5f, near); _new.LookAt(look);
    }

    public override void _Process(double delta)
    {
        if (_index >= _list.Count) return;
        Place(_frame / (float)_long);
        if (_stills && _frame == _long - 1) GetViewport().GetTexture().GetImage().SaveJpg($"{_args[2]}/place{_index:00}.jpg", .9f);
        if (++_frame >= _long) Next();
    }
}
