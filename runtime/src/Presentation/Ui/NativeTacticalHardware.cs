using Godot;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime.Presentation.Ui;

/// <summary>What the moving parts of the console show. Shares run from nothing to full.</summary>
internal sealed record TacticalReadings(float Health, int HitPoints, float Points, int ActionPoints, float Rads, float Condition,
    int Loaded, int Reserve, float Heading, float Thirst, float Hunger, float Tiredness, float Grid, bool Linked, bool Danger);

// The console as a real object: its own small room with a lamp over it, seen by one fixed eye. Needles swing, number wheels
// roll, keys sink and the guard lifts; a panel at rest keeps its last picture and costs nothing.
internal sealed partial class NativeTacticalHardware : SubViewport
{
    // The eye stands where the panel was modelled for it: 12.8 units wide, 2.7 tall, 60 degrees above the bed.
    internal const float Wide = 12.8f, Tall = 2.7f;
    private const float Reach = 26, Rise = MathF.PI / 3, Figure = MathF.Tau / 10, Finger = .46f;

    private sealed class Part(MeshInstance3D node)
    {
        internal readonly MeshInstance3D Node = node;
        internal readonly Transform3D Rest = node.Transform;
        internal float At, Speed;
    }

    private readonly Dictionary<string, Part> _parts = [];
    private readonly Dictionary<TacticalAction, (Part Part, Vector2[] Outline)> _keys = [];
    private readonly List<(StandardMaterial3D Glow, Func<float> Level)> _lamps = [];
    private readonly Dictionary<TacticalAction, StandardMaterial3D> _hover = [];
    private readonly bool _amber;
    private readonly Camera3D _eye;
    private TacticalReadings? _shown;
    private IReadOnlySet<TacticalAction> _ready = new HashSet<TacticalAction>();
    private TacticalAction? _focus, _held;
    private ulong _contactUntil;
    private int _paint;
    private Image? _shape;
    private bool _stale;

    internal SubViewport MainScreen { get; }
    internal SubViewport WeaponScreen { get; }

    internal NativeTacticalHardware(bool amber)
    {
        _amber = amber; Name = "FieldConsole"; OwnWorld3D = true; TransparentBg = true; HandleInputLocally = false; GuiDisableInput = true;
        Msaa3D = Msaa.Msaa4X; MeshLodThreshold = 0; RenderTargetUpdateMode = UpdateMode.Disabled; PositionalShadowAtlasSize = 0;
        var up = new Vector3(0, MathF.Cos(Rise), -MathF.Sin(Rise)); var ahead = new Vector3(0, -MathF.Sin(Rise), -MathF.Cos(Rise)); var aim = new Vector3(0, 0, .12f) + up * (Tall / 2);
        AddChild(_eye = new Camera3D { Transform = new Transform3D(Basis.LookingAt(ahead, up), aim - ahead * Reach), KeepAspect = Camera3D.KeepAspectEnum.Width, Fov = Mathf.RadToDeg(2 * MathF.Atan(Wide / 2 / Reach)), Near = 18, Far = 34, Current = true });
        MainScreen = Page("Main", amber ? new(378, 104) : new(298, 118)); WeaponScreen = Page("Weapon", amber ? new(205, 53) : new(264, 72));
        var model = GD.Load<PackedScene>($"res://assets/interface/{(amber ? "mojave" : "capital")}.glb").Instantiate<Node3D>(); AddChild(model);
        foreach (var node in model.FindChildren("*", "MeshInstance3D", true, false).Cast<MeshInstance3D>()) Fit(node);
        foreach (var action in Enum.GetValues<TacticalAction>())
        {
            var part = _parts.GetValueOrDefault($"key_{action}") ?? _parts.GetValueOrDefault($"knob_{action}") ?? _parts.GetValueOrDefault($"lever_{action}") ??
                throw new InvalidDataException($"The console has no part for {action}.");
            _keys.Add(action, (part, Outline(part.Node, _parts.GetValueOrDefault($"cover_{action}")?.Node)));
            _hover.Add(action, new StandardMaterial3D { ShadingMode = BaseMaterial3D.ShadingModeEnum.Unshaded, BlendMode = BaseMaterial3D.BlendModeEnum.Add, AlbedoColor = Colors.Black });
            part.Node.MaterialOverlay = _hover[action];
        }
        Light();
    }

    private SubViewport Page(string name, Vector2I size)
    {
        // Three dots to a panel point keep the lettering sharp on the largest screens.
        var page = new SubViewport { Name = name + "Page", Size = size * 3, Disable3D = true, TransparentBg = true, HandleInputLocally = false, GuiDisableInput = true, RenderTargetUpdateMode = UpdateMode.Disabled, CanvasItemDefaultTextureFilter = DefaultCanvasItemTextureFilter.Nearest };
        AddChild(page); return page;
    }

    private void Fit(MeshInstance3D node)
    {
        var name = node.Name.ToString(); node.CastShadow = GeometryInstance3D.ShadowCastingSetting.DoubleSided; _parts.Add(name, new(node));
        if (name.StartsWith("lens_", StringComparison.Ordinal)) { node.CastShadow = GeometryInstance3D.ShadowCastingSetting.Off; node.MaterialOverride = new ShaderMaterial { Shader = new() { Code = Pane } }; return; }
        if (name.StartsWith("screen_", StringComparison.Ordinal))
        {
            var glass = new ShaderMaterial { Shader = new() { Code = Tube } }; var page = name == "screen_main" ? MainScreen : WeaponScreen;
            glass.SetShaderParameter("page", page.GetTexture()); glass.SetShaderParameter("lines", page.Size.Y / 6f); glass.SetShaderParameter("tint", _amber ? new Color(.60f, .37f, .06f) : new Color(.05f, .42f, .10f));
            node.MaterialOverride = glass; return;
        }
        for (var i = 0; i < node.Mesh.GetSurfaceCount(); ++i)
        {
            if (node.Mesh.SurfaceGetMaterial(i) is not StandardMaterial3D source || !(source.ResourceName.StartsWith("lamp", StringComparison.Ordinal) || source.ResourceName.StartsWith("lit_", StringComparison.Ordinal))) continue;
            var glow = (StandardMaterial3D)source.Duplicate(); var full = glow.AlbedoColor; glow.EmissionEnabled = true; glow.Emission = full; glow.AlbedoColor = full.Darkened(.45f); node.SetSurfaceOverrideMaterial(i, glow);
            if (name.StartsWith("lamp_ap_", StringComparison.Ordinal)) { var place = int.Parse(name[8..], System.Globalization.CultureInfo.InvariantCulture); _lamps.Add((glow, () => Math.Clamp((_shown?.Points ?? 0) * 10 - place, 0, 1) * 2.6f)); }
            else if (name == "lamp_ready") _lamps.Add((glow, () => _shown?.Linked == true ? 2.2f : 0));
            else if (name == "lamp_danger") _lamps.Add((glow, () => _shown?.Danger == true ? 2.8f : 0));
            else if (Enum.TryParse<TacticalAction>(name.AsSpan(4), out var action)) _lamps.Add((glow, () => !_ready.Contains(action) ? 0 : _held == action ? 1.5f : _focus == action ? 1.05f : .55f));
        }
    }

    private void Light()
    {
        // A dim room with two windows in it, for the metal and the glass to mirror.
        const int w = 128, h = 64; var room = Image.CreateEmpty(w, h, false, Image.Format.Rgbf);
        for (var y = 0; y < h; ++y) for (var x = 0; x < w; ++x)
        {
            var rise = 1 - y / (h * .5f); var c = rise > 0 ? new Color(.26f, .30f, .36f).Lerp(new Color(.52f, .58f, .66f), rise) : new Color(.13f, .105f, .08f).Lerp(new Color(.04f, .03f, .025f), -rise);
            float Window(float at, float high, float wide, float tall) => Mathf.SmoothStep(1f, .72f, MathF.Max(MathF.Abs(x / (float)w - at) / wide, MathF.Abs(rise - high) / tall));
            c += new Color(3.4f, 3.0f, 2.5f) * Window(.62f, .62f, .09f, .22f) + new Color(1.1f, 1.4f, 1.8f) * Window(.20f, .45f, .05f, .25f); room.SetPixel(x, y, c);
        }
        AddChild(new WorldEnvironment
        {
            Environment = new Godot.Environment
            {
                BackgroundMode = Godot.Environment.BGMode.Color,
                BackgroundColor = Colors.Transparent,
                Sky = new Sky { SkyMaterial = new PanoramaSkyMaterial { Panorama = ImageTexture.CreateFromImage(room) }, RadianceSize = Sky.RadianceSizeEnum.Size128 },
                AmbientLightSource = Godot.Environment.AmbientSource.Sky,
                AmbientLightEnergy = .22f,
                ReflectedLightSource = Godot.Environment.ReflectionSource.Sky,
                TonemapMode = Godot.Environment.ToneMapper.Aces,
                TonemapExposure = .92f,
                TonemapWhite = 5,
            }
        });
        AddChild(new DirectionalLight3D
        {
            Basis = Basis.LookingAt(new(.42f, -.92f, .62f), Vector3.Up),
            LightColor = new Color(1, .93f, .82f),
            LightEnergy = 1.3f,
            LightAngularDistance = 1.5f,
            ShadowEnabled = true,
            ShadowBias = .02f,
            ShadowNormalBias = .6f,
            ShadowBlur = 1.1f,
            DirectionalShadowMode = DirectionalLight3D.ShadowMode.Orthogonal,
            DirectionalShadowMaxDistance = 34,
            DirectionalShadowFadeStart = 1
        });
        AddChild(new DirectionalLight3D { Basis = Basis.LookingAt(new(-.7f, -.5f, -.45f), Vector3.Up), LightColor = new Color(.62f, .76f, 1), LightEnergy = .22f });
        // The screens and the bulbs light what hangs over them.
        var tint = _amber ? new Color(1, .55f, .14f) : new Color(.25f, 1, .36f);
        foreach (var name in new[] { "screen_main", "screen_weapon" })
        {
            var box = _parts[name].Node.GlobalTransformOf(this) * _parts[name].Node.GetAabb();
            for (var i = -1; i <= 1; ++i) AddChild(new OmniLight3D { Position = box.GetCenter() + new Vector3(i * box.Size.X * .33f, .42f, .10f), LightColor = tint, LightEnergy = .55f, OmniRange = 1.5f, LightSpecular = 0 });
        }
    }

    /// <summary>How many dots wide the panel is drawn. The picture follows the real screen, so that nothing is ever enlarged.</summary>
    internal void Fill(int width)
    {
        var size = new Vector2I(Math.Clamp(width, 640, 3840), 0); size.Y = (int)MathF.Round(size.X * Tall / Wide); if (size == Size) return;
        Size = size; _shape = null; Paint();
    }

    internal void Paint() { MainScreen.RenderTargetUpdateMode = WeaponScreen.RenderTargetUpdateMode = UpdateMode.Once; _paint = 3; SetProcess(true); }

    internal void Show(TacticalReadings next, IReadOnlySet<TacticalAction> ready)
    {
        if (_shown == next && _ready.SetEquals(ready)) return;
        _shown = next; _ready = ready; SetProcess(true);
    }

    internal void Press(TacticalAction? focus, TacticalAction? down)
    {
        if (_focus == focus && down is null && _held is null) return;
        _focus = focus; if (down is not null) { _held = down; _contactUntil = Time.GetTicksMsec() + 110; } else if (Time.GetTicksMsec() >= _contactUntil) _held = null;
        SetProcess(true);
    }

    /// <summary>The part under a place on the panel, both sides measured in shares of its picture.</summary>
    internal TacticalAction? Under(Vector2 at)
    {
        var point = at * new Vector2(Wide, Tall); foreach (var (action, (_, outline)) in _keys) if (Geometry2D.IsPointInPolygon(point, outline)) return action;
        return null;
    }

    /// <summary>Whether there is metal at this place, or only air above the console's crooked skyline.</summary>
    internal bool Solid(Vector2 at)
    {
        if (at.X is < 0 or >= 1 || at.Y is < 0 or >= 1) return false;
        if (_paint != 0 && _shape is null) return true;
        if (_paint == 0 && _stale || _shape is null)
        {
            _stale = false;
            var picture = GetTexture()?.GetImage(); if (picture is null || picture.IsEmpty()) return true;
            picture.Convert(Image.Format.Rgba8); picture.Resize(320, 68, Image.Interpolation.Nearest); _shape = picture;
        }
        return _shape.GetPixel((int)(at.X * _shape.GetWidth()), (int)(at.Y * _shape.GetHeight())).A > .4f;
    }

    private Vector2[] Outline(params MeshInstance3D?[] nodes)
    {
        var eye = _eye.Transform.AffineInverse(); var points = new List<Vector2>();
        foreach (var node in nodes.OfType<MeshInstance3D>())
        {
            var to = eye * node.GlobalTransformOf(this); var box = node.GetAabb();
            for (var i = 0; i < 8; ++i) { var p = to * box.GetEndpoint(i); points.Add(new((p.X * Reach / -p.Z) + Wide / 2, Tall / 2 - p.Y * Reach / -p.Z)); }
        }
        var hull = Geometry2D.ConvexHull([.. points]); var low = points.Aggregate((a, b) => a.Min(b)); var high = points.Aggregate((a, b) => a.Max(b)); var middle = (low + high) / 2;
        // The smallest switch still gets as much room as a fingertip.
        var grow = new Vector2(Math.Max(1, Finger / (high.X - low.X)), Math.Max(1, Finger / (high.Y - low.Y)));
        return [.. hull.Select(point => middle + (point - middle) * grow)];
    }

    public override void _Ready()
    {
        foreach (var page in new[] { MainScreen, WeaponScreen }) page.CanvasTransform = Transform2D.Identity.Scaled(new Vector2(3, 3));
        SetProcess(true);
    }

    public override void _Process(double delta)
    {
        var seconds = (float)Math.Min(delta, .05); if (_held is not null && Time.GetTicksMsec() >= _contactUntil && !Input.IsMouseButtonPressed(MouseButton.Left)) _held = null;
        if (Move(seconds)) _paint = Math.Max(_paint, 2); if (_paint > 0) _stale = true;
        if (_paint > 0) { --_paint; RenderTargetUpdateMode = UpdateMode.Once; }
        else SetProcess(_held is not null);
    }

    private bool Move(float seconds)
    {
        if (_shown is not { } show) return false;
        var moved = false;
        // A needle has weight: it overshoots a little and settles.
        void Swing(string name, float goal, Action<Part> put, float spring = 90, float drag = 11)
        {
            if (!_parts.TryGetValue(name, out var part)) return;
            if (MathF.Abs(goal - part.At) < .0006f && MathF.Abs(part.Speed) < .004f) { if (MathF.Abs(part.At - goal) > .00001f || part.Speed != 0) { part.At = goal; part.Speed = 0; put(part); moved = true; } return; }
            for (var i = 0; i < 4; ++i) { part.Speed += ((goal - part.At) * spring - part.Speed * drag) * seconds / 4; part.At += part.Speed * seconds / 4; }
            put(part); moved = true;
        }
        void Slide(string name, float goal, float speed, Action<Part> put)
        {
            if (!_parts.TryGetValue(name, out var part) || part.At == goal) return;
            part.At = Mathf.MoveToward(part.At, goal, speed * seconds); put(part); moved = true;
        }
        static void Turn(Part part, Vector3 axis, float angle) => part.Node.Transform = part.Rest * new Transform3D(new Basis(axis, angle), Vector3.Zero);
        void Dial(string name, float share) => Swing(name, Mathf.DegToRad(125 - 250 * Math.Clamp(share, 0, 1)), part => Turn(part, Vector3.Up, part.At));
        void Wheels(string name, int count, int value)
        {
            value = Math.Clamp(value, 0, (int)Math.Pow(10, count) - 1);
            for (var i = count - 1; i >= 0; --i, value /= 10)
            {
                if (!_parts.TryGetValue($"{name}_{i}", out var wheel)) continue;
                // Whichever way round is shorter; the angle is kept small once it has arrived.
                var goal = value % 10 * Figure; goal = wheel.At + Mathf.Wrap(goal - wheel.At, -MathF.PI, MathF.PI); if (MathF.Abs(goal - wheel.At) < .0005f) continue;
                wheel.At = Mathf.MoveToward(wheel.At, goal, (3 + 9 * MathF.Abs(goal - wheel.At)) * seconds); Turn(wheel, Vector3.Right, wheel.At); moved = true;
            }
        }
        void Level(string name, float goal, bool across, float span) => Swing(name, (Math.Clamp(goal, 0, 1) - .5f) * span, part => part.Node.Transform = part.Rest * new Transform3D(Basis.Identity, across ? new(part.At, 0, 0) : new(0, 0, -part.At)), 60, 13);
        Dial("needle_hp", show.Health); Dial("needle_rad", show.Rads / 1000);
        Wheels("drum_hp", 3, show.HitPoints); Wheels("drum_ap", 3, show.ActionPoints); Wheels("drum_loaded", 3, show.Loaded); Wheels("drum_reserve", 4, show.Reserve);
        Level("slide_cnd", show.Condition, _amber, _amber ? .54f : .52f); Level("slide_h2o", show.Thirst, false, .42f); Level("slide_fod", show.Hunger, false, .42f); Level("slide_slp", show.Tiredness, false, .42f);
        if (_parts.TryGetValue("card_compass", out var card))
        {
            var goal = card.At + Mathf.Wrap(show.Heading - card.At, -MathF.PI, MathF.PI);
            Swing("card_compass", goal, part => Turn(part, _amber ? Vector3.Up : Vector3.Back, part.At), 38, 7.5f);
        }
        Swing("knob_Grid", Mathf.DegToRad(120 - 240 * show.Grid), part => Turn(part, Vector3.Up, part.At), 260, 26);
        foreach (var (action, (part, _)) in _keys)
        {
            var name = part.Node.Name.ToString(); var ready = _ready.Contains(action); var down = _held == action;
            if (name.StartsWith("key_", StringComparison.Ordinal)) Slide(name, down ? .115f : ready ? 0 : .03f, down ? 3.2f : 1.1f, key => key.Node.Transform = key.Rest * new Transform3D(Basis.Identity, Vector3.Down * key.At));
            else if (name.StartsWith("lever_", StringComparison.Ordinal)) Swing(name, down ? Mathf.DegToRad(action == TacticalAction.Vats ? 74 : 48) : 0, lever => Turn(lever, Vector3.Right, lever.At), down ? 420 : 130, down ? 30 : 13);
            var light = _focus == action && ready ? .055f : 0; if (_hover[action].AlbedoColor.R != light) { _hover[action].AlbedoColor = new(light, light * .92f, light * .75f); moved = true; }
        }
        Swing("cover_Vats", _ready.Contains(TacticalAction.Vats) && (_focus == TacticalAction.Vats || show.Danger) ? Mathf.DegToRad(-112) : 0, part => Turn(part, Vector3.Right, part.At), 110, 12);
        foreach (var (glow, level) in _lamps)
        {
            var goal = level(); if (glow.EmissionEnergyMultiplier == goal) continue;
            glow.EmissionEnergyMultiplier = Mathf.MoveToward(glow.EmissionEnergyMultiplier, goal, 14 * seconds); moved = true;
        }
        return moved;
    }

    private const string Pane = """
        shader_type spatial;
        render_mode blend_add, depth_draw_never, shadows_disabled;
        void fragment() {
            ALBEDO = vec3(0.0); ROUGHNESS = .05; SPECULAR = .14; METALLIC = 0.0;
        }
        """;
    private const string Tube = """
        shader_type spatial;
        uniform sampler2D page : source_color, filter_linear, repeat_disable;
        uniform vec3 tint : source_color;
        uniform float lines;
        void fragment() {
            vec2 q = UV * 2.0 - 1.0;
            vec2 at = UV;
            float edge = smoothstep(1.0, .80, abs(q.x)) * smoothstep(1.0, .72, abs(q.y));
            vec2 dot_ = 1.0 / vec2(textureSize(page, 0));
            vec3 ink = texture(page, at).rgb;
            vec3 halo = (texture(page, at + dot_ * vec2(4.0, 0.0)).rgb + texture(page, at - dot_ * vec2(4.0, 0.0)).rgb
                + texture(page, at + dot_ * vec2(0.0, 4.0)).rgb + texture(page, at - dot_ * vec2(0.0, 4.0)).rgb) * .25;
            float scan = .80 + .20 * cos(UV.y * lines * 6.2831853);
            ALBEDO = tint * .02;
            EMISSION = (tint * (.07 + .15 * edge) + ink * 1.25 + halo * .40) * scan * (.35 + .65 * edge);
            ROUGHNESS = .2; SPECULAR = .06;
        }
        """;
}

file static class ConsoleParts
{
    // The room is measured before it is ever put in a tree.
    internal static Transform3D GlobalTransformOf(this Node3D node, Node root)
    {
        var to = node.Transform; for (var up = node.GetParent(); up is Node3D parent && up != root; up = up.GetParent()) to = parent.Transform * to;
        return to;
    }
}
