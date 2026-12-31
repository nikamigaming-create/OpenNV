using Godot;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>
/// The way across the world map, in the round: the original map raised into hills, with the car or the player going
/// along the straight line to the destination. A key or a click cuts it short. What happens on arrival is not
/// decided here.
/// </summary>
internal sealed partial class ClassicWorldDrive : SubViewportContainer
{
    // One unit is one pixel of the original map.
    private const float Mesh = 5, Rise = 22, CarScale = 2.6f, BodyScale = 7f, CarPace = 46, FootPace = 24;
    private Image _map = null!;
    private float[] _heights = [];
    private int _across, _down;
    private Vector2 _from, _to;
    private float _handover, _gone, _length;
    private Node3D? _car, _walker;
    private ClassicPlayerBody? _body;
    private Node3D[] _wheels = [];
    private Camera3D _camera = null!;
    private CpuParticles3D _dust = null!;
    private Label _notice = null!;
    private Action _arrived = null!;
    private bool _over;
    private double _seconds;

    internal void Configure(ImageTexture[] tiles, int columns, Vector2 from, Vector2 to, float carShare, ClassicPlayerBody? body,
        IEnumerable<(string Name, Vector2 At)> towns, Action arrived)
    {
        Name = "ClassicWorldDrive";
        ProcessMode = ProcessModeEnum.Always;
        Stretch = true;
        MouseFilter = MouseFilterEnum.Stop;
        SetAnchorsAndOffsetsPreset(LayoutPreset.FullRect);
        (_from, _to, _handover, _body, _arrived) = (from, to, carShare, body, arrived);
        _length = Math.Max(1, from.DistanceTo(to));
        var view = new SubViewport { OwnWorld3D = true, Msaa3D = Viewport.Msaa.Msaa4X, RenderTargetUpdateMode = SubViewport.UpdateMode.Always };
        AddChild(view);
        Vector2I size = (Vector2I)tiles[0].GetSize();
        _map = Image.CreateEmpty(size.X * columns, size.Y * (tiles.Length / columns), false, Image.Format.Rgba8);
        for (var index = 0; index < tiles.Length; index++)
        {
            using var tile = tiles[index].GetImage();
            tile.ClearMipmaps();
            tile.Convert(Image.Format.Rgba8);
            _map.BlitRect(tile, new(Vector2I.Zero, size), new(index % columns * size.X, index / columns * size.Y));
        }
        ClearGrid();
        Raise();
        view.AddChild(Land());
        var haze = new Color(.60f, .47f, .32f);
        view.AddChild(new WorldEnvironment
        {
            Environment = NativeHold.Keep(new Godot.Environment()
            {
                BackgroundMode = Godot.Environment.BGMode.Sky,
                Sky = NativeHold.Keep(new Sky() { SkyMaterial = NativeHold.Keep(new ProceduralSkyMaterial { SkyTopColor = new(.24f, .34f, .46f), SkyHorizonColor = haze, GroundHorizonColor = haze, GroundBottomColor = haze, SkyCurve = .12f }) }),
                AmbientLightSource = Godot.Environment.AmbientSource.Color,
                AmbientLightColor = new(.62f, .64f, .70f),
                AmbientLightEnergy = .42f,
                TonemapMode = Godot.Environment.ToneMapper.Filmic,
                FogEnabled = true,
                FogLightColor = haze,
                FogDensity = .0016f,
                FogSkyAffect = 0,
            })
        });
        view.AddChild(new DirectionalLight3D { RotationDegrees = new(-32, -52, 0), LightEnergy = 1.15f, LightColor = new(1, .90f, .76f), ShadowEnabled = true, DirectionalShadowMaxDistance = 260 });
        foreach (var (name, at) in towns)
        {
            if (at.DistanceTo(from) < 12) continue;
            var spot = Ground(at);
            view.AddChild(new MeshInstance3D
            {
                Mesh = NativeHold.Keep(new TorusMesh { InnerRadius = 9, OuterRadius = 10.4f, Rings = 40, RingSegments = 6 }),
                Position = spot + Vector3.Up * .8f,
                MaterialOverride = NativeHold.Keep(new StandardMaterial3D { AlbedoColor = new(.35f, 1, .35f), EmissionEnabled = true, Emission = new(.15f, .8f, .15f), ShadingMode = BaseMaterial3D.ShadingModeEnum.Unshaded }),
            });
            view.AddChild(new Label3D { Text = name, Position = spot + Vector3.Up * 17, PixelSize = .11f, FontSize = 64, OutlineSize = 16, Modulate = new(.65f, 1, .6f), Billboard = BaseMaterial3D.BillboardModeEnum.Enabled, NoDepthTest = true });
        }
        if (carShare > 0)
        {
            _car = NativeHold.Keep(GD.Load<PackedScene>("res://assets/classic/vehicles/highwayman_whole.glb")).Instantiate<Node3D>();
            _car.Scale = Vector3.One * CarScale;
            view.AddChild(_car);
            foreach (var part in _car.FindChildren("*", "MeshInstance3D", true, false).OfType<MeshInstance3D>()) part.MaterialOverride = Weathered();
            _wheels = [.. _car.FindChildren("wheel*", "Node3D", true, false).Cast<Node3D>()];
        }
        if (body is not null)
        {
            _walker = new Node3D { Scale = Vector3.One * BodyScale, Visible = _car is null };
            _walker.AddChild(body);
            view.AddChild(_walker);
        }
        _dust = new CpuParticles3D
        {
            Amount = 90,
            Lifetime = 1.6,
            Mesh = NativeHold.Keep(new QuadMesh { Size = new(3.4f, 3.4f) }),
            EmissionShape = CpuParticles3D.EmissionShapeEnum.Box,
            EmissionBoxExtents = new(2.4f, .3f, 2.4f),
            Direction = Vector3.Up,
            Spread = 35,
            InitialVelocityMin = 1.5f,
            InitialVelocityMax = 4,
            Gravity = Vector3.Up * .4f,
            ScaleAmountMin = .4f,
            ScaleAmountMax = 1.5f,
            LocalCoords = false,
            Emitting = _car is not null,
            MaterialOverride = NativeHold.Keep(new StandardMaterial3D
            {
                BillboardMode = BaseMaterial3D.BillboardModeEnum.Particles,
                Transparency = BaseMaterial3D.TransparencyEnum.Alpha,
                AlbedoColor = new(.68f, .54f, .38f, .22f),
                AlbedoTexture = NativeHold.Keep(new GradientTexture2D { Fill = GradientTexture2D.FillEnum.Radial, FillFrom = new(.5f, .5f), FillTo = new(.5f, 0), Gradient = NativeHold.Keep(new Gradient { Colors = [Colors.White, new(1, 1, 1, 0)] }) }),
                ShadingMode = BaseMaterial3D.ShadingModeEnum.Unshaded,
            }),
        };
        view.AddChild(_dust);
        _camera = new Camera3D { Fov = 52, Far = 1400, Current = true };
        view.AddChild(_camera);
        _notice = new Label { Visible = false, Text = "The car is out of power. You go on on foot.", HorizontalAlignment = HorizontalAlignment.Center };
        _notice.AddThemeFontSizeOverride("font_size", 28);
        _notice.AddThemeColorOverride("font_outline_color", Colors.Black);
        _notice.AddThemeConstantOverride("outline_size", 8);
        AddChild(_notice);
        _notice.SetAnchorsAndOffsetsPreset(LayoutPreset.BottomWide, LayoutPresetMode.Minsize, 60);
        Pose(0);
    }

    // The original rules its map into squares with thin yellow lines. They would lie across the land like roads.
    private void ClearGrid()
    {
        var data = _map.GetData();
        int width = _map.GetWidth(), height = _map.GetHeight();
        var clean = (byte[])data.Clone();
        bool Line(int at) => data[at] > 90 && data[at + 1] > 70 && data[at + 2] < data[at] * .42f && data[at + 1] > data[at] * .62f;
        for (var y = 0; y < height; y++)
            for (var x = 0; x < width; x++)
            {
                var at = (y * width + x) * 4;
                if (!Line(at)) continue;
                int red = 0, green = 0, blue = 0, count = 0;
                for (var v = -3; v <= 3; v++)
                    for (var u = -3; u <= 3; u++)
                    {
                        if (x + u < 0 || y + v < 0 || x + u >= width || y + v >= height) continue;
                        var near = ((y + v) * width + x + u) * 4;
                        if (Line(near)) continue;
                        red += data[near];
                        green += data[near + 1];
                        blue += data[near + 2];
                        count++;
                    }
                if (count > 0)
                {
                    clean[at] = (byte)(red / count);
                    clean[at + 1] = (byte)(green / count);
                    clean[at + 2] = (byte)(blue / count);
                }
            }
        _map.Dispose();
        _map = Image.CreateFromData(width, height, false, Image.Format.Rgba8, clean);
    }

    // The painted hills are lit from one side. What stands out from the land around it is taken as high.
    private void Raise()
    {
        _across = (int)(_map.GetWidth() / Mesh) + 1;
        _down = (int)(_map.GetHeight() / Mesh) + 1;
        var light = new float[_across * _down];
        var data = _map.GetData();
        int width = _map.GetWidth(), height = _map.GetHeight();
        for (var y = 0; y < _down; y++)
            for (var x = 0; x < _across; x++)
            {
                float sum = 0;
                var count = 0;
                for (var v = -2; v <= 2; v++)
                    for (var u = -2; u <= 2; u++)
                    {
                        var at = (Math.Clamp((int)(y * Mesh) + v, 0, height - 1) * width + Math.Clamp((int)(x * Mesh) + u, 0, width - 1)) * 4;
                        sum += .3f * data[at] + .59f * data[at + 1] + .11f * data[at + 2];
                        count++;
                    }
                light[y * _across + x] = sum / count / 255;
            }
        float[] Soft(float[] from, int reach)
        {
            foreach (var step in new[] { 1, _across })
            {
                var next = new float[from.Length];
                var last = step == 1 ? _across : _down;
                for (var index = 0; index < from.Length; index++)
                {
                    var at = step == 1 ? index % _across : index / _across;
                    float sum = 0;
                    var count = 0;
                    for (var move = Math.Max(-reach, -at); move <= Math.Min(reach, last - 1 - at); move++)
                    {
                        sum += from[index + move * step];
                        count++;
                    }
                    next[index] = sum / count;
                }
                from = next;
            }
            return from;
        }
        var near = Soft(light, 1);
        var far = Soft(Soft(light, 9), 9);
        _heights = Soft([.. near.Select((value, index) => Math.Clamp((value - far[index]) * 3.2f, -.35f, 1) * Rise)], 2);
        // The way itself follows the land gently, with open ground to both sides of it.
        var way = (_to - _from) / _length;
        var profile = new float[(int)(_length / Mesh) + 1];
        for (var step = 0; step < profile.Length; step++) profile[step] = Ground(_from + way * step * Mesh).Y;
        var level = Enumerable.Range(0, profile.Length).Select(step => Enumerable.Range(step - 6, 13).Select(at => profile[Math.Clamp(at, 0, profile.Length - 1)]).Average()).ToArray();
        for (var y = 0; y < _down; y++)
            for (var x = 0; x < _across; x++)
            {
                var from = new Vector2(x, y) * Mesh - _from;
                var along = Math.Clamp(from.Dot(way), 0, _length);
                var off = from.DistanceTo(way * along);
                if (off < 48) _heights[y * _across + x] = Mathf.Lerp(level[Math.Min(level.Length - 1, (int)MathF.Round(along / Mesh))] - .6f, _heights[y * _across + x], Mathf.SmoothStep(9, 48, off));
            }
    }

    private float Height(int x, int y) => _heights[Math.Clamp(y, 0, _down - 1) * _across + Math.Clamp(x, 0, _across - 1)];

    private Vector3 Ground(Vector2 at)
    {
        float x = at.X / Mesh, y = at.Y / Mesh;
        int column = (int)MathF.Floor(x), row = (int)MathF.Floor(y);
        float u = x - column, v = y - row;
        return new(at.X, Mathf.Lerp(Mathf.Lerp(Height(column, row), Height(column + 1, row), u), Mathf.Lerp(Height(column, row + 1), Height(column + 1, row + 1), u), v), at.Y);
    }

    private MeshInstance3D Land()
    {
        var points = new Vector3[_across * _down];
        var normals = new Vector3[points.Length];
        var picture = new Vector2[points.Length];
        var order = new List<int>(points.Length * 6);
        for (var y = 0; y < _down; y++)
            for (var x = 0; x < _across; x++)
            {
                var index = y * _across + x;
                points[index] = new(x * Mesh, Height(x, y), y * Mesh);
                normals[index] = new Vector3(Height(x - 1, y) - Height(x + 1, y), 2 * Mesh, Height(x, y - 1) - Height(x, y + 1)).Normalized();
                picture[index] = new(x * Mesh / _map.GetWidth(), y * Mesh / _map.GetHeight());
                if (x + 1 < _across && y + 1 < _down) order.AddRange([index, index + 1, index + _across + 1, index, index + _across + 1, index + _across]);
            }
        using var arrays = new Godot.Collections.Array();
        arrays.Resize((int)Godot.Mesh.ArrayType.Max);
        arrays[(int)Godot.Mesh.ArrayType.Vertex] = points;
        arrays[(int)Godot.Mesh.ArrayType.Normal] = normals;
        arrays[(int)Godot.Mesh.ArrayType.TexUV] = picture;
        arrays[(int)Godot.Mesh.ArrayType.Index] = order.ToArray();
        var mesh = NativeHold.Keep(new ArrayMesh());
        mesh.AddTriangles(arrays);
        _map.GenerateMipmaps();
        var shader = NativeHold.Keep(new Shader
        {
            Code = """
                shader_type spatial;
                uniform sampler2D map : source_color, filter_linear_mipmap_anisotropic;
                uniform vec2 from;
                uniform vec2 to;
                varying vec3 place;
                float spot(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
                float grain(vec2 p) {
                    vec2 cell = floor(p), part = fract(p); part = part * part * (3. - 2. * part);
                    return mix(mix(spot(cell), spot(cell + vec2(1, 0)), part.x), mix(spot(cell + vec2(0, 1)), spot(cell + vec2(1, 1)), part.x), part.y);
                }
                void vertex() { place = VERTEX; }
                void fragment() {
                    // The map has one pixel to the unit; the ground close by needs finer stuff than that.
                    float rough = grain(place.xz * .9) * .5 + grain(place.xz * 2.7) * .3 + grain(place.xz * 7.) * .2;
                    float near = 1. - smoothstep(45., 190., length(VERTEX));
                    float stones = smoothstep(.62, .78, grain(place.xz * 1.6)) * smoothstep(.45, .6, grain(place.xz * .23));
                    vec3 broad = textureLod(map, UV, 3.).rgb * (.45 + rough * 1.15) * (1. - stones * .35);
                    ALBEDO = mix(texture(map, UV).rgb * 1.15, broad, near * .85);
                    // Two worn tracks in packed dirt along the way.
                    vec2 way = normalize(to - from), here = place.xz - from; float along = clamp(dot(here, way), 0., length(to - from));
                    float off = length(here - way * along) + (grain(place.xz * .35) - .5) * 1.6;
                    vec3 dirt = vec3(.34, .255, .165) * (.62 + rough * .7);
                    dirt *= 1. - .35 * (smoothstep(1.3, .5, abs(off - 2.3)));
                    ALBEDO = mix(ALBEDO, dirt, smoothstep(6.8, 4.2, off) * .88);
                    ROUGHNESS = 1.; SPECULAR = .1;
                }
                """
        });
        var material = NativeHold.Keep(new ShaderMaterial { Shader = shader });
        material.SetShaderParameter("from", _from);
        material.SetShaderParameter("to", _to);
        material.SetShaderParameter("map", NativeHold.Keep(ImageTexture.CreateFromImage(_map)));
        return new() { Name = "Land", Mesh = mesh, MaterialOverride = material };
    }

    private static ShaderMaterial? _paint;
    internal static ShaderMaterial Paint => _paint ??= Weathered();
    private static ShaderMaterial Weathered() => NativeHold.Keep(new ShaderMaterial()
    {
        Shader = NativeHold.Keep(new Shader
        {
            Code = """
                shader_type spatial;
                varying vec3 place;
                float spot(vec3 p) { return fract(sin(dot(p, vec3(127.1, 311.7, 74.7))) * 43758.5453); }
                float grain(vec3 p) {
                    vec3 c = floor(p), f = fract(p); f = f * f * (3. - 2. * f);
                    return mix(mix(mix(spot(c), spot(c + vec3(1, 0, 0)), f.x), mix(spot(c + vec3(0, 1, 0)), spot(c + vec3(1, 1, 0)), f.x), f.y),
                        mix(mix(spot(c + vec3(0, 0, 1)), spot(c + vec3(1, 0, 1)), f.x), mix(spot(c + vec3(0, 1, 1)), spot(c + vec3(1, 1, 1)), f.x), f.y), f.z);
                }
                void vertex() { place = VERTEX; }
                void fragment() {
                    float worn = grain(place * vec3(5., 2.5, 5.)) * .6 + grain(place * 17.) * .4;
                    vec3 paint = pow(COLOR.rgb, vec3(1.25)) * .62;
                    ALBEDO = mix(paint * (.6 + worn * .8), vec3(.13, .065, .035), smoothstep(.56, .72, worn) * step(.05, paint.r) * .75);
                    ROUGHNESS = .55 + worn * .35; METALLIC = .25;
                }
                """
        })
    });

    private void Pose(double delta)
    {
        var share = Math.Clamp(_gone / _length, 0, 1);
        var at = _from.Lerp(_to, share);
        var ground = Ground(at);
        var way = (_to - _from) / _length;
        var ahead = new Vector3(way.X, 0, way.Y);
        var side = ahead.Cross(Vector3.Up);
        var driving = _car is not null && share < _handover;
        if (_car is not null && (driving || delta == 0))
        {
            // The car leans with the ground under its wheels, and its front is at -X.
            var nose = Ground(at + way * 7) - Ground(at - way * 7);
            var tilt = Ground(at + new Vector2(side.X, side.Z) * 3) - Ground(at - new Vector2(side.X, side.Z) * 3);
            var up = tilt.Cross(nose).Normalized();
            var forward = nose.Normalized();
            var target = new Quaternion(new Basis(-forward, up, (-forward).Cross(up).Normalized()).Orthonormalized());
            var turn = delta == 0 ? target : new Quaternion(_car.Basis.Orthonormalized()).Slerp(target, (float)Math.Min(1, delta * 7));
            _car.Basis = new Basis(turn).Scaled(Vector3.One * CarScale);
            _car.Position = ground + up * .15f;
            foreach (var wheel in _wheels) wheel.RotateObjectLocal(Vector3.Back, (float)delta * CarPace / (.42f * CarScale));
        }
        if (_walker is not null && !driving)
        {
            _walker.Visible = true;
            _walker.Position = ground;
            _notice.Visible = _car is not null;
            _body!.Publish(true, _gone / 11 % 1, ahead);
        }
        _dust.Position = ground - ahead * 7 + Vector3.Up;
        _dust.Emitting = driving;
        var eye = driving ? ground - ahead * 34 + side * 13 + Vector3.Up * 15 : ground - ahead * 22 + side * 8 + Vector3.Up * 13;
        eye.Y = Math.Max(eye.Y, Ground(new(eye.X, eye.Z)).Y + 8);
        var place = delta == 0 ? eye : _camera.Position.Lerp(eye, (float)Math.Min(1, delta * 2.6));
        _camera.LookAtFromPosition(place, ground + ahead * 9 + Vector3.Up * 3);
    }

    public override void _Process(double delta)
    {
        if (_over) return;
        _seconds += delta;
        var driving = _car is not null && _gone / _length < _handover;
        // Long ways go faster, so that none takes longer than a few seconds.
        var pace = Math.Max(driving ? CarPace : FootPace, _length / 11);
        _gone += (float)delta * pace * Math.Min(1, .25f + Math.Min(_gone, _length - _gone) / 26);
        if (_gone >= _length)
        {
            Finish();
            return;
        }
        Pose(delta);
    }

    public override void _Input(InputEvent input)
    {
        // The press that chose the destination is not one that cuts the way short.
        if (_over || _seconds < .4 || input is not (InputEventKey { Pressed: true, Echo: false } or InputEventMouseButton { Pressed: true })) return;
        GetViewport().SetInputAsHandled();
        Finish();
    }

    private void Finish()
    {
        if (_over) return;
        _over = true;
        QueueFree();
        _arrived();
    }
}
