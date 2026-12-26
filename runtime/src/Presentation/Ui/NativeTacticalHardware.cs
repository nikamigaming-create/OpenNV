using Godot;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.World.Cells;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Presentation.Ui;

/// <summary>What the moving parts of the console show. Shares run from nothing to full.</summary>
internal sealed record TacticalReadings(int HitPoints, float Points, int ActionPoints, int Rads, float Heading, bool Danger);

/// <summary>A stretch of the game's own rusted sheet metal that the casing is cut from: its picture and the clean part of it.</summary>
internal sealed record TacticalMetal(Texture2D Picture, Rect2 Clean);

// The console as a real object: its own small room with a lamp over it, seen by one fixed eye. Number wheels roll, the compass
// tape turns, keys sink and the hatch slides open; a panel at rest keeps its last picture and costs nothing.
internal sealed partial class NativeTacticalHardware : SubViewport
{
    // The eye stands where the panel was modelled for it: 12.8 units wide, 2.2 tall, 60 degrees above the bed.
    internal const float Wide = 12.8f, Tall = 2.2f;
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
    private readonly TacticalMetal? _metal;
    private readonly Camera3D _eye;
    private TacticalReadings? _shown;
    private IReadOnlySet<TacticalAction> _ready = new HashSet<TacticalAction>();
    private TacticalAction? _focus, _held;
    private ulong _contactUntil;
    private int _paint;
    private Image? _shape;
    private bool _stale;

    /// <summary>The tube and the weapon plate in panel points, as the eye sees them.</summary>
    internal static readonly Vector2I MainPage = new(326, 122), WeaponPage = new(292, 100);
    internal SubViewport MainScreen { get; }
    internal SubViewport WeaponScreen { get; }

    internal NativeTacticalHardware(bool amber, TacticalMetal? metal)
    {
        _amber = amber;
        _metal = metal;
        Name = "FieldConsole";
        OwnWorld3D = true;
        TransparentBg = true;
        HandleInputLocally = false;
        GuiDisableInput = true;
        Msaa3D = Msaa.Msaa4X;
        MeshLodThreshold = 0;
        RenderTargetUpdateMode = UpdateMode.Disabled;
        PositionalShadowAtlasSize = 0;
        var up = new Vector3(0, MathF.Cos(Rise), -MathF.Sin(Rise));
        var ahead = new Vector3(0, -MathF.Sin(Rise), -MathF.Cos(Rise));
        var aim = new Vector3(0, 0, .12f) + up * (Tall / 2);
        AddChild(_eye = new Camera3D { Transform = new Transform3D(Basis.LookingAt(ahead, up), aim - ahead * Reach), KeepAspect = Camera3D.KeepAspectEnum.Width, Fov = Mathf.RadToDeg(2 * MathF.Atan(Wide / 2 / Reach)), Near = 18, Far = 34, Current = true });
        MainScreen = Page("Main", MainPage);
        WeaponScreen = Page("Weapon", WeaponPage);
        var model = NativeHold.Keep(GD.Load<PackedScene>($"res://assets/interface/{(amber ? "mojave" : "capital")}.glb")).Instantiate<Node3D>();
        AddChild(model);
        foreach (var node in model.FindChildren("*", "MeshInstance3D", true, false).Cast<MeshInstance3D>()) Fit(node);
        // The grid is set from the keyboard and the wheel; every other order has its own key.
        foreach (var action in Enum.GetValues<TacticalAction>().Where(action => action != TacticalAction.Grid))
        {
            var part = _parts.GetValueOrDefault($"key_{action}") ?? throw new InvalidDataException($"The console has no part for {action}.");
            _keys.Add(action, (part, Outline(part.Node, _parts.GetValueOrDefault($"cover_{action}")?.Node)));
            _hover.Add(action, NativeHold.Keep(new StandardMaterial3D { ShadingMode = BaseMaterial3D.ShadingModeEnum.Unshaded, BlendMode = BaseMaterial3D.BlendModeEnum.Add, AlbedoColor = Colors.Black }));
            part.Node.MaterialOverlay = _hover[action];
        }
        Light();
    }

    private SubViewport Page(string name, Vector2I size)
    {
        // Three dots to a panel point keep the lettering sharp on the largest screens.
        var page = new SubViewport { Name = name + "Page", Size = size * 3, Disable3D = true, TransparentBg = true, HandleInputLocally = false, GuiDisableInput = true, RenderTargetUpdateMode = UpdateMode.Disabled, CanvasItemDefaultTextureFilter = DefaultCanvasItemTextureFilter.Nearest };
        AddChild(page);
        return page;
    }

    private void Fit(MeshInstance3D node)
    {
        var name = node.Name.ToString();
        node.CastShadow = GeometryInstance3D.ShadowCastingSetting.DoubleSided;
        _parts.Add(name, new(node));
        if (name == "screen_weapon")
        {
            // Stencilled on the bare plate, lit by the same lamp as the metal.
            var print = NativeHold.Keep(new ShaderMaterial { Shader = NativeHold.Keep(new Shader() { Code = Print }) });
            print.SetShaderParameter("page", WeaponScreen.GetTexture());
            print.SetShaderParameter("pane", Pane(node));
            node.CastShadow = GeometryInstance3D.ShadowCastingSetting.Off;
            node.MaterialOverride = print;
            return;
        }
        if (name == "screen_main")
        {
            var glass = NativeHold.Keep(new ShaderMaterial { Shader = NativeHold.Keep(new Shader() { Code = Tube }) });
            glass.SetShaderParameter("page", MainScreen.GetTexture());
            glass.SetShaderParameter("pane", Pane(node));
            glass.SetShaderParameter("lines", MainScreen.Size.Y / 6f);
            glass.SetShaderParameter("tint", _amber ? new Color(.60f, .37f, .06f) : new Color(.05f, .42f, .10f));
            node.MaterialOverride = glass;
            return;
        }
        for (var i = 0; i < node.Mesh.GetSurfaceCount(); ++i)
        {
            if (node.Mesh.SurfaceGetMaterial(i) is not StandardMaterial3D source) continue;
            if (source.ResourceName == "worn" && _metal is not null)
            {
                node.SetSurfaceOverrideMaterial(i, _cut ??= Cut(source, _metal));
                continue;
            }
            if (!source.ResourceName.StartsWith("lamp", StringComparison.Ordinal)) continue;
            var glow = (StandardMaterial3D)source.Duplicate();
            var full = glow.AlbedoColor;
            glow.EmissionEnabled = true;
            glow.Emission = full;
            glow.AlbedoColor = full.Darkened(.45f);
            node.SetSurfaceOverrideMaterial(i, glow);
            if (name.StartsWith("lamp_ap_", StringComparison.Ordinal))
            {
                var place = int.Parse(name[8..], System.Globalization.CultureInfo.InvariantCulture);
                _lamps.Add((glow, () => Math.Clamp((_shown?.Points ?? 0) * 10 - place, 0, 1) * 1.15f));
            }
        }
    }

    // Where a page lies in the eye's own picture, so that its lettering stands upright however the glass is set.
    private Vector4 Pane(MeshInstance3D node)
    {
        var to = _eye.Transform.AffineInverse() * node.GlobalTransformOf(this);
        var box = node.GetAabb();
        Vector2 low = new(9, 9), high = new(-9, -9);
        for (var i = 0; i < 8; ++i)
        {
            var p = to * box.GetEndpoint(i);
            var at = new Vector2(p.X, -p.Y) * (Reach / -p.Z) / new Vector2(Wide / 2, Tall / 2);
            low = low.Min(at);
            high = high.Max(at);
        }
        return new(low.X, low.Y, high.X - low.X, high.Y - low.Y);
    }

    private ShaderMaterial? _cut;
    private static ShaderMaterial Cut(StandardMaterial3D baked, TacticalMetal metal)
    {
        var picture = metal.Picture.GetImage();
        if (picture.IsCompressed()) picture.Decompress();
        picture.Convert(Image.Format.Rgb8);
        var clean = new Rect2I((Vector2I)(metal.Clean.Position * picture.GetSize()), (Vector2I)(metal.Clean.Size * picture.GetSize()));
        picture = picture.GetRegion(clean);
        picture.Resize(8, 8, Image.Interpolation.Lanczos);
        var light = 0f;
        for (var y = 0; y < 8; ++y) for (var x = 0; x < 8; ++x) light += picture.GetPixel(x, y).SrgbToLinear().Luminance / 64;
        var cut = NativeHold.Keep(new ShaderMaterial { Shader = NativeHold.Keep(new Shader() { Code = Casing }) });
        cut.SetShaderParameter("colour", baked.AlbedoTexture);
        cut.SetShaderParameter("surface", baked.RoughnessTexture);
        cut.SetShaderParameter("relief", baked.NormalTexture);
        cut.SetShaderParameter("metal", metal.Picture);
        cut.SetShaderParameter("clean", new Vector4(metal.Clean.Position.X, metal.Clean.Position.Y, metal.Clean.Size.X, metal.Clean.Size.Y));
        cut.SetShaderParameter("mean", Math.Max(.004f, light));
        return cut;
    }

    private Node3D? _laid;
    private Transform3D _lie;
    /// <summary>Lays a real weapon on the plate, side up and fitted between the lettering; nothing clears it.</summary>
    internal void Lay(Node3D? weapon)
    {
        _laid?.QueueFree();
        _laid = null;
        Paint();
        if (weapon is null) return;
        var pivot = new Node3D { Name = "LaidWeapon" };
        pivot.AddChild(weapon);
        var plate = _parts["screen_weapon"];
        var middle = plate.Rest * plate.Node.GetAabb().GetCenter();
        Aabb Extent()
        {
            var box = new Aabb();
            foreach (var mesh in weapon.FindChildren("*", "MeshInstance3D", true, false).Cast<MeshInstance3D>().Where(mesh => mesh.Mesh is not null))
            {
                var part = mesh.GlobalTransformOf(pivot) * mesh.GetAabb();
                box = box.HasVolume() ? box.Merge(part) : part;
            }
            return box;
        }
        var box = Extent();
        if (!box.HasVolume())
        {
            pivot.Free();
            return;
        }
        // Every model is built around the hand that holds it, each with its own axes: the longest runs across the plate with the muzzle
        // at the right, the thinnest stands up from it, and the side the muzzle is on, above the grip, points away from the player.
        var muzzle = weapon.FindChildren("*", "Node3D", true, false).Cast<Node3D>().FirstOrDefault(node => World.Actors.NativeActorWeaponAttachment.MarksMuzzle(node.GetMeta("opennv_nif_source_name", "").AsString()));
        var ahead = muzzle is null ? box.GetCenter() : muzzle.GlobalTransformOf(pivot).Origin;
        var axes = new[] { 0, 1, 2 }.OrderByDescending(axis => box.Size[axis]).ToArray();
        Vector3 Along(int axis)
        {
            var way = Vector3.Zero;
            way[axis] = ahead[axis] < 0 ? -1 : 1;
            return way;
        }
        var right = Along(axes[0]);
        var away = Along(axes[1]);
        weapon.Transform = new Transform3D(new Basis(right, -away.Cross(right), -away).Transposed(), Vector3.Zero) * weapon.Transform;
        box = Extent();
        foreach (var mesh in weapon.FindChildren("*", "MeshInstance3D", true, false).Cast<MeshInstance3D>()) NativeNifMaterialEnvironment.Bind(mesh, Vector3.One * .34f, Vector3.Zero, new(100000, 200000, 1), 1);
        var fit = Math.Min(2.05f / box.Size.X, .62f / box.Size.Z);
        var centre = box.GetCenter();
        _lie = new Transform3D(Basis.Identity.Scaled(Vector3.One * fit), middle + new Vector3(.02f, .01f, .02f) - new Vector3(centre.X, box.Position.Y, centre.Z) * fit);
        pivot.Transform = _lie;
        _laid = pivot;
        AddChild(pivot);
    }

    private void Light()
    {
        // A dim room with two windows in it, for the metal and the glass to mirror.
        const int w = 128, h = 64;
        var room = Image.CreateEmpty(w, h, false, Image.Format.Rgbf);
        for (var y = 0; y < h; ++y) for (var x = 0; x < w; ++x)
        {
            var rise = 1 - y / (h * .5f);
            var c = rise > 0 ? new Color(.26f, .30f, .36f).Lerp(new Color(.52f, .58f, .66f), rise) : new Color(.13f, .105f, .08f).Lerp(new Color(.04f, .03f, .025f), -rise);
            float Window(float at, float high, float wide, float tall) => Mathf.SmoothStep(1f, .72f, MathF.Max(MathF.Abs(x / (float)w - at) / wide, MathF.Abs(rise - high) / tall));
            c += new Color(3.4f, 3.0f, 2.5f) * Window(.62f, .62f, .09f, .22f) + new Color(1.1f, 1.4f, 1.8f) * Window(.20f, .45f, .05f, .25f);
            room.SetPixel(x, y, c);
        }
        AddChild(new WorldEnvironment
        {
            Environment = NativeHold.Keep(new Godot.Environment
            {
                BackgroundMode = Godot.Environment.BGMode.Color,
                BackgroundColor = Colors.Transparent,
                Sky = NativeHold.Keep(new Sky { SkyMaterial = NativeHold.Keep(new PanoramaSkyMaterial { Panorama = NativeHold.Keep(ImageTexture.CreateFromImage(NativeHold.Keep(room))) }), RadianceSize = Sky.RadianceSizeEnum.Size128 }),
                AmbientLightSource = Godot.Environment.AmbientSource.Sky,
                AmbientLightEnergy = .22f,
                ReflectedLightSource = Godot.Environment.ReflectionSource.Sky,
                TonemapMode = Godot.Environment.ToneMapper.Aces,
                TonemapExposure = .92f,
                TonemapWhite = 5,
            })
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
        // The tube lights what hangs over it.
        var tint = _amber ? new Color(1, .55f, .14f) : new Color(.25f, 1, .36f);
        var box = _parts["screen_main"].Node.GlobalTransformOf(this) * _parts["screen_main"].Node.GetAabb();
        for (var i = -1; i <= 1; ++i) AddChild(new OmniLight3D { Position = box.GetCenter() + new Vector3(i * box.Size.X * .33f, .42f, .10f), LightColor = tint, LightEnergy = .30f, OmniRange = 1.3f, LightSpecular = 0 });
    }

    /// <summary>How many dots wide the panel is drawn. The picture follows the real screen, so that nothing is ever enlarged.</summary>
    internal void Fill(int width)
    {
        var size = new Vector2I(Math.Clamp(width, 640, 3840), 0);
        size.Y = (int)MathF.Round(size.X * Tall / Wide);
        if (size == Size) return;
        Size = size;
        _shape = null;
        Paint();
    }

    internal void Paint()
    {
        MainScreen.RenderTargetUpdateMode = WeaponScreen.RenderTargetUpdateMode = UpdateMode.Once;
        _paint = 3;
        SetProcess(true);
    }

    internal void Show(TacticalReadings next, IReadOnlySet<TacticalAction> ready)
    {
        if (_shown == next && _ready.SetEquals(ready)) return;
        _shown = next;
        _ready = ready;
        SetProcess(true);
    }

    internal void Press(TacticalAction? focus, TacticalAction? down)
    {
        if (_focus == focus && down is null && _held is null) return;
        _focus = focus;
        if (down is not null)
        {
            _held = down;
            _contactUntil = Time.GetTicksMsec() + 110;
        }
        else if (Time.GetTicksMsec() >= _contactUntil) _held = null;
        SetProcess(true);
    }

    /// <summary>The part under a place on the panel, both sides measured in shares of its picture.</summary>
    internal TacticalAction? Under(Vector2 at)
    {
        var point = at * new Vector2(Wide, Tall);
        foreach (var (action, (_, outline)) in _keys) if (Geometry2D.IsPointInPolygon(point, outline)) return action;
        return null;
    }

    /// <summary>The middle of a part, in shares of the panel, for whoever has to reach for it.</summary>
    internal Vector2 Middle(TacticalAction action)
    {
        var outline = _keys[action].Outline;
        return outline.Aggregate((a, b) => a + b) / outline.Length / new Vector2(Wide, Tall);
    }

    /// <summary>Whether there is metal at this place, or only air above the console's rim.</summary>
    internal bool Solid(Vector2 at)
    {
        if (at.X is < 0 or >= 1 || at.Y is < 0 or >= 1) return false;
        if (_paint != 0 && _shape is null) return true;
        if (_paint == 0 && _stale || _shape is null)
        {
            _stale = false;
            var picture = GetTexture()?.GetImage();
            if (picture is null || picture.IsEmpty()) return true;
            picture.Convert(Image.Format.Rgba8);
            picture.Resize(320, 55, Image.Interpolation.Nearest);
            _shape = picture;
        }
        return _shape.GetPixel((int)(at.X * _shape.GetWidth()), (int)(at.Y * _shape.GetHeight())).A > .4f;
    }

    private Vector2[] Outline(params MeshInstance3D?[] nodes)
    {
        var eye = _eye.Transform.AffineInverse();
        var points = new List<Vector2>();
        foreach (var node in nodes.OfType<MeshInstance3D>())
        {
            var to = eye * node.GlobalTransformOf(this);
            var box = node.GetAabb();
            for (var i = 0; i < 8; ++i)
            {
                var p = to * box.GetEndpoint(i);
                points.Add(new((p.X * Reach / -p.Z) + Wide / 2, Tall / 2 - p.Y * Reach / -p.Z));
            }
        }
        var hull = Geometry2D.ConvexHull([.. points]);
        var low = points.Aggregate((a, b) => a.Min(b));
        var high = points.Aggregate((a, b) => a.Max(b));
        var middle = (low + high) / 2;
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
        var seconds = (float)Math.Min(delta, .05);
        if (_held is not null && Time.GetTicksMsec() >= _contactUntil && !Input.IsMouseButtonPressed(MouseButton.Left)) _held = null;
        if (Move(seconds)) _paint = Math.Max(_paint, 2);
        if (_paint > 0) _stale = true;
        if (_paint > 0)
        {
            --_paint;
            RenderTargetUpdateMode = UpdateMode.Once;
        }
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
            if (MathF.Abs(goal - part.At) < .0006f && MathF.Abs(part.Speed) < .004f)
            {
                if (MathF.Abs(part.At - goal) > .00001f || part.Speed != 0)
                {
                    part.At = goal;
                    part.Speed = 0;
                    put(part);
                    moved = true;
                }
                return;
            }
            for (var i = 0; i < 4; ++i)
            {
                part.Speed += ((goal - part.At) * spring - part.Speed * drag) * seconds / 4;
                part.At += part.Speed * seconds / 4;
            }
            put(part);
            moved = true;
        }
        void Slide(string name, float goal, float speed, Action<Part> put)
        {
            if (!_parts.TryGetValue(name, out var part) || part.At == goal) return;
            part.At = Mathf.MoveToward(part.At, goal, speed * seconds);
            put(part);
            moved = true;
        }
        static void Turn(Part part, Vector3 axis, float angle) => part.Node.Transform = part.Rest * new Transform3D(new Basis(axis, angle), Vector3.Zero);
        void Wheels(string name, int count, int value)
        {
            value = Math.Clamp(value, 0, (int)Math.Pow(10, count) - 1);
            for (var i = count - 1; i >= 0; --i, value /= 10)
            {
                if (!_parts.TryGetValue($"{name}_{i}", out var wheel)) continue;
                // Whichever way round is shorter; the angle is kept small once it has arrived.
                var goal = value % 10 * Figure;
                goal = wheel.At + Mathf.Wrap(goal - wheel.At, -MathF.PI, MathF.PI);
                if (MathF.Abs(goal - wheel.At) < .0005f) continue;
                wheel.At = Mathf.MoveToward(wheel.At, goal, (3 + 9 * MathF.Abs(goal - wheel.At)) * seconds);
                Turn(wheel, Vector3.Right, wheel.At);
                moved = true;
            }
        }
        Wheels("drum_hp", 3, show.HitPoints);
        Wheels("drum_ap", 3, show.ActionPoints);
        Wheels("drum_rad", 3, show.Rads);
        if (_parts.TryGetValue("card_compass", out var card))
        {
            var goal = card.At + Mathf.Wrap(show.Heading - card.At, -MathF.PI, MathF.PI);
            Swing("card_compass", goal, part => Turn(part, Vector3.Back, part.At), 38, 7.5f);
        }
        foreach (var (action, (part, _)) in _keys)
        {
            var name = part.Node.Name.ToString();
            var ready = _ready.Contains(action);
            var down = _held == action;
            // The weapon plate is a key too: it gives a little, with everything printed on it.
            var wide = action == TacticalAction.Use;
            Slide(name, down ? wide ? .06f : .10f : ready || wide ? 0 : .02f, down ? 3.2f : 1.1f, key =>
            {
                var sunk = new Transform3D(Basis.Identity, Vector3.Down * key.At);
                key.Node.Transform = key.Rest * sunk;
                if (wide && _parts.TryGetValue("screen_weapon", out var print))
                {
                    print.Node.Transform = print.Rest * sunk;
                    if (_laid is not null) _laid.Transform = sunk * _lie;
                }
            });
            var light = _focus == action && ready ? .055f : 0;
            if (_hover[action].AlbedoColor.R != light)
            {
                _hover[action].AlbedoColor = new(light, light * .92f, light * .75f);
                moved = true;
            }
        }
        // The hatch drops clear of its frame and runs off into the casing.
        Slide("cover_Vats", _ready.Contains(TacticalAction.Vats) && (_focus == TacticalAction.Vats || _held == TacticalAction.Vats || show.Danger) ? 1 : 0, 3.4f, door => door.Node.Transform = door.Rest * new Transform3D(Basis.Identity, new(Math.Max(0, door.At - .1f) * 1.4f, -.09f * Math.Min(1, door.At * 10), 0)));
        foreach (var (glow, level) in _lamps)
        {
            var goal = level();
            if (glow.EmissionEnergyMultiplier == goal) continue;
            glow.EmissionEnergyMultiplier = Mathf.MoveToward(glow.EmissionEnergyMultiplier, goal, 14 * seconds);
            moved = true;
        }
        return moved;
    }

    private const string Casing = """
        shader_type spatial;
        uniform sampler2D colour : source_color, filter_linear_mipmap_anisotropic;
        uniform sampler2D surface : filter_linear_mipmap_anisotropic;
        uniform sampler2D relief : hint_normal, filter_linear_mipmap_anisotropic;
        uniform sampler2D metal : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
        uniform vec4 clean;
        uniform float mean;
        varying vec3 place;
        varying vec3 facing;
        void vertex() { place = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz; facing = abs(normalize(MODEL_NORMAL_MATRIX * NORMAL)); }
        void fragment() {
            vec3 wear = texture(colour, UV).rgb; vec3 hand = texture(surface, UV).rgb;
            vec2 q = facing.y > .5 ? place.xz : facing.z > facing.x ? place.xy : place.zy;
            vec2 turn = abs(fract(q * .055 / clean.zw + vec2(.31, .17)) * 2.0 - 1.0);
            vec3 sheet = texture(metal, clean.xy + clean.zw * turn).rgb / mean * .64;
            float grime = clamp(dot(sheet, vec3(.2126, .7152, .0722)), .25, 2.6);
            sheet = mix(vec3(dot(sheet, vec3(.2126, .7152, .0722))), sheet, .72);
            float body = dot(wear, vec3(.2126, .7152, .0722));
            ALBEDO = mix(wear, mix(wear * sheet, body * sheet, .55), hand.r);
            ROUGHNESS = clamp(hand.g + (1.0 - grime) * .16 * hand.r, .2, 1.0); METALLIC = hand.b;
            NORMAL_MAP = texture(relief, UV).rgb;
        }
        """;
    private const string Print = """
        shader_type spatial;
        render_mode depth_draw_never, shadows_disabled;
        uniform sampler2D page : source_color, filter_linear, repeat_disable;
        uniform vec4 pane;
        varying vec2 seen;
        void vertex() { vec4 p = PROJECTION_MATRIX * MODELVIEW_MATRIX * vec4(VERTEX, 1.0); seen = (p.xy / p.w - pane.xy) / pane.zw; }
        void fragment() {
            vec4 ink = texture(page, seen);
            ALBEDO = ink.a > .003 ? ink.rgb / ink.a : vec3(0.0); EMISSION = ALBEDO * .30; ALPHA = ink.a;
            ROUGHNESS = .8; SPECULAR = .1;
        }
        """;
    private const string Tube = """
        shader_type spatial;
        uniform sampler2D page : source_color, filter_linear, repeat_disable;
        uniform vec3 tint : source_color;
        uniform float lines;
        uniform vec4 pane;
        varying vec2 seen;
        void vertex() { vec4 p = PROJECTION_MATRIX * MODELVIEW_MATRIX * vec4(VERTEX, 1.0); seen = (p.xy / p.w - pane.xy) / pane.zw; }
        void fragment() {
            vec2 q = UV * 2.0 - 1.0;
            vec2 at = seen;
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
        var to = node.Transform;
        for (var up = node.GetParent(); up is Node3D parent && up != root; up = up.GetParent()) to = parent.Transform * to;
        return to;
    }
}
