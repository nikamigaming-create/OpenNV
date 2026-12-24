using System.Buffers.Binary;
using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.Gameplay.State;

namespace OpenNV.Runtime.Presentation.Rendering;

internal partial class RuntimeNativeExteriorEnvironment : Node
{
    private FalloutSkyLightingState _sky = null!;
    private FalloutPluginStack _records = null!;
    private Func<float> _hour = null!;
    private float _units;
    private RuntimeNativeSkyLayers _layers = null!;
    private DirectionalLight3D _sun = null!;
    private FalloutExteriorSun _sunSource = null!;
    private Godot.Environment _environment = null!;
    private readonly HashSet<GeometryInstance3D> _meshes = [];
    private Node _scene = null!;
    private Node? _sceneRoot;
    private SceneTree? _tree;
    private float _lastHour = -1;
    private Vector3 _ambient, _fog, _range, _above;
    private bool _lightingBound;
    private float? _sunlightDimmer;
    private float? _skyScale;
    private float _shadowDistance = 100;
    internal Compositor? Compositor { get; set; }
    internal FalloutImageSpace? ImageSpace { get; set; }
    internal int RegisteredSurfaces => _meshes.Count;
    internal object ShadowState => new
    {
        distance = _sun.DirectionalShadowMaxDistance,
        blendSplits = _sun.DirectionalShadowBlendSplits,
        fadeStart = _sun.DirectionalShadowFadeStart,
        mode = _sun.DirectionalShadowMode.ToString(),
        enabled = _sun.ShadowEnabled,
        sunlightDimmer = _sun.LightEnergy,
        composedSunlightBound = _sunlightDimmer is not null,
        rangeOwner = "resident-exterior-grid",
        boundary = "source-geometry-casters;retail-shadow-filtering-and-LOD-shadows-unmatched"
    };

    internal void Configure(FalloutPluginStack records, FalloutSkyLightingState sky, Func<float> hour, float units,
        Node? sceneRoot = null, float shadowDistance = 100)
    {
        if (!float.IsFinite(shadowDistance) || shadowDistance <= 0)
            throw new InvalidDataException("Exterior shadow distance must cover a positive finite region.");
        _records = records; _sky = sky; _hour = hour; _units = units; _sceneRoot = sceneRoot; _shadowDistance = shadowDistance;
        _sunSource = FalloutExteriorSun.Read(records);
    }

    internal void BindSunlightDimmer(float value)
    {
        if (!float.IsFinite(value) || value < 0)
            throw new NotSupportedException("Exterior sunlight requires a finite nonnegative composed source dimmer.");
        _sunlightDimmer = value;
        if (_sun is not null && IsInstanceValid(_sun)) _sun.LightEnergy = value;
    }

    internal void BindSkyScale(float value)
    {
        if (!float.IsFinite(value) || value < 0)
            throw new NotSupportedException("Exterior sky requires a finite nonnegative composed source scale.");
        if (_skyScale == value) return;
        _skyScale = value;
        if (_layers is not null) _layers.BindScale(value);
    }

    internal void Register(Node root)
    {
        BindAdded(root);
        foreach (var mesh in root.FindChildren("*", "", true, false).OfType<GeometryInstance3D>()) BindAdded(mesh);
    }

    private void BindAdded(Node node)
    {
        if (node is not GeometryInstance3D mesh || !_scene.IsAncestorOf(mesh) || mesh.GetViewport() != _scene.GetViewport() || InAnotherCell(mesh) || !_meshes.Add(mesh)) return;
        NativeNifMaterialEnvironment.BindExterior(mesh);
        // Whatever has no place in the far land still dissolves in at the edge of the full world.
        if (mesh is MeshInstance3D && mesh.GetInstanceShaderParameter(NativeExteriorDetailBlend.Kind) is { VariantType: Variant.Type.Int } kind && kind.AsInt32() == 0)
            mesh.SetInstanceShaderParameter(NativeExteriorDetailBlend.Kind, NativeExteriorDetailBlend.NearOnly);
    }

    // The room somebody is about to walk into is built while the land outside is still there, and is none of its business.
    private bool InAnotherCell(Node node)
    {
        var top = node; while (top.GetParent() is { } above && above != _scene) top = above;
        return top != GetParent() && top.Name.ToString().StartsWith(CellRoot, StringComparison.Ordinal);
    }
    internal const string CellRoot = "NativeCell_";

    private void RemoveSurface(Node node) { if (node is GeometryInstance3D mesh) _meshes.Remove(mesh); }

    public override void _Ready()
    {
        _scene = _sceneRoot ?? GetParent(); _tree = GetTree();
        _tree.NodeAdded += BindAdded; _tree.NodeRemoved += RemoveSurface;
        _layers = new RuntimeNativeSkyLayers { Name = "OwnedSkyLayers" };
        _layers.Build(_records, _sky, _units);
        AddChild(_layers);
        _environment = new Godot.Environment
        {
            BackgroundMode = Godot.Environment.BGMode.Color,
            BackgroundColor = Colors.Black,
            AmbientLightSource = Godot.Environment.AmbientSource.Color,
            AmbientLightEnergy = 1,
            TonemapMode = Godot.Environment.ToneMapper.Linear,
            FogEnabled = true,
            FogMode = Godot.Environment.FogModeEnum.Depth,
        };
        AddChild(new WorldEnvironment { Name = "OwnedExteriorEnvironment", Environment = _environment, Compositor = Compositor });
        _sun = new DirectionalLight3D
        {
            Name = "OwnedExteriorSun",
            ShadowEnabled = true,
            // The colours for shade were chosen for the side that faces away from the sun, in games where no house and no rock ever stood in its way.
            // Whoever stands behind one here keeps part of the sun, or they would be nearly black at noon. How much is our own.
            ShadowOpacity = .62f,
            DirectionalShadowMode = DirectionalLight3D.ShadowMode.Parallel4Splits,
            DirectionalShadowMaxDistance = _shadowDistance,
            DirectionalShadowBlendSplits = true
        };
        AddChild(_sun);
        Register(_scene);
        SetMeta("opennv_exterior_presentation_unverified", "clouds,celestial-projection,weather-transition,region-edge-blend,LOD,matched-pixels");
        Sample();
    }

    public override void _ExitTree()
    {
        if (_tree is not null) { _tree.NodeAdded -= BindAdded; _tree.NodeRemoved -= RemoveSurface; }
        _tree = null; _meshes.Clear();
    }

    public override void _Process(double delta)
    {
        if (Math.Abs(_hour() - _lastHour) > 1f / 3600) Sample();
    }

    internal string LightState => $"hour={_lastHour:f2} ambient={_ambient} fog={_fog} range={_range} sun={_sun.LightColor}*{_sun.LightEnergy} from={_sun.GlobalBasis.Z}";
    internal void Republish() => Sample(force: true);

    private void Sample(bool force = false)
    {
        var hour = _lastHour = _hour();
        var weather = _sky.ActiveWeather;
        var weights = FalloutWeatherTimeWeights.Sample(_sky.Climate, hour, _sky.DaytimeExtension, weather.TimeSamples);
        Color ColorAt(int kind) { var rgb = weather.Sample(weights, kind); return new(rgb[0], rgb[1], rgb[2]); }
        var ambient = ColorAt(3); var fog = ColorAt(1);
        _layers.Sample(_records, weather, weights, _skyScale ?? ImageSpace?.RawTraits[8] ?? 1f);
        var ray = _sunSource.RayDirection(_sky.Climate, hour);
        var direction = -GamebryoCoordinate.ConvertVector(new Vector3(ray.X, ray.Y, ray.Z));
        _sun.Basis = RetailLighting.DirectionalLightBasis(direction);
        _sun.LightColor = RetailLighting.GodotLightColor(ColorAt(4));
        _sun.LightEnergy = _sunlightDimmer ?? ImageSpace?.RawTraits[11] ?? 1;
        _environment.AmbientLightColor = ambient;
        _environment.FogLightColor = fog;
        var declaration = _records.GetEffective(weather.Form).ReadSubrecords().Single(field => field.Signature == "FNAM").Data;
        if (declaration.Length != 24) throw new InvalidDataException("Exterior weather fog declaration requires six floats.");
        var values = new float[6];
        for (var index = 0; index < values.Length; index++)
        {
            values[index] = BinaryPrimitives.ReadSingleLittleEndian(declaration.Span[(index * 4)..]);
            if (!float.IsFinite(values[index])) throw new InvalidDataException("Weather fog is non-finite.");
        }
        var night = (weights.First == 3 ? weights.FirstWeight : 0) + (weights.Second == 3 ? weights.SecondWeight : 0);
        var near = Mathf.Lerp(values[0], values[2], night);
        var far = Mathf.Lerp(values[1], values[3], night);
        var power = Mathf.Lerp(values[4], values[5], night);
        if (far <= near || power <= 0) throw new InvalidDataException("Weather fog interval is invalid.");
        _environment.FogDepthBegin = Math.Max(0, near * _units);
        _environment.FogDepthEnd = far * _units;
        _environment.FogDepthCurve = power;
        var nextAmbient = new Vector3(ambient.R, ambient.G, ambient.B);
        var nextFog = new Vector3(fog.R, fog.G, fog.B);
        var nextRange = new Vector3(near, far, power); var high = ColorAt(0); _above = new(high.R, high.G, high.B);
        if (force || !_lightingBound || _ambient != nextAmbient || _fog != nextFog || _range != nextRange)
        {
            _ambient = nextAmbient; _fog = nextFog; _range = nextRange; _lightingBound = true;
            NativeNifMaterialEnvironment.PublishExterior(_ambient, _fog, _range, _units, _above);
        }
        SetMeta("opennv_source_weather", weather.Form.ToString());
    }
}
