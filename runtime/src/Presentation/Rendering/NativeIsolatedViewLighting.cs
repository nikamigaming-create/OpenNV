using Godot;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Presentation.Rendering;

/// <summary>
/// Lights what is held up to the eye. It is drawn in a view of its own where none of the world's lamps shine, so they are written into a list
/// that its materials read.
/// </summary>
internal sealed partial class NativeIsolatedViewLighting : Node
{
    // What is held is never further from the eye than this. The lamps that can reach it are looked for now and then, with room for a few steps.
    private const float HeldWithin = 1.5f, Steps = 4;
    private const ulong ChooseEveryMilliseconds = 200, ShadeEveryMilliseconds = 100;
    private const float SunReach = 400, ShadeSeconds = .25f, LeastSeenChange = 1 / 512f;

    private Camera3D _worldCamera = null!, _viewCamera = null!;
    private Func<Node3D?> _model = null!;
    private Func<NativeNifPointLight>? _own;
    private float _worldUnits, _viewUnits;
    private uint _solid;
    private readonly HashSet<Light3D> _lights = [];
    private readonly NativeNifLightList _list = new();
    private readonly List<Light3D> _near = [];
    private readonly List<NativeNifPointLight> _points = [];
    private readonly List<NativeNifDirectionalLight> _directional = [];
    private Node3D? _boundModel;
    private ShaderMaterial[] _materials = [];
    private MeshInstance3D[] _meshes = [];
    private Vector3? _ambient;
    private bool _changed = true;
    private ulong _nextChoice, _nextShade;
    private float _sun = 1, _sunGoal = 1;
    private string? _error;

    internal object State => new
    {
        points = _points.Count,
        directional = _directional.Count,
        materials = _materials.Length,
        sunSeen = _sun,
        worldUnitsToMetres = _worldUnits,
        viewUnitsToMetres = _viewUnits,
        error = _error,
        owner = "live-world-light-state;world-camera-view-transform",
        unbound = "retail-light-selection;lamp-shadow-visibility;specular;first-person-fog;matched-pixels"
    };

    /// <param name="own">A light that only what is held has, such as a screen.</param>
    /// <param name="solid">What keeps the sun away from the eye. Nothing does when this is nothing.</param>
    internal void Configure(Camera3D worldCamera, Camera3D viewCamera, Func<Node3D?> model,
        float worldUnits, float viewUnits, Func<NativeNifPointLight>? own = null, uint solid = 0)
    {
        if (!float.IsFinite(worldUnits) || worldUnits <= 0 || !float.IsFinite(viewUnits) || viewUnits <= 0)
            throw new InvalidDataException("Isolated-view lighting requires positive source/view unit scales.");
        (_worldCamera, _viewCamera, _model, _worldUnits, _viewUnits, _own, _solid) = (worldCamera, viewCamera, model, worldUnits, viewUnits, own, solid);
        Name = "SourceWorldLightingBridge";
        ProcessMode = ProcessModeEnum.Always;
        // Source modifier clock90 -> composed light publication100 -> isolated light inputs101.
        ProcessPriority = 101;
    }

    public override void _Ready()
    {
        var tree = GetTree();
        foreach (var light in tree.Root.FindChildren("*", "Light3D", true, false).OfType<Light3D>()) _lights.Add(light);
        SceneTreeWatch.Observe(tree);
        SceneTreeWatch.Entered += Added;
        SceneTreeWatch.Left += Removed;
    }

    private void Added(Node node)
    {
        if (node is Light3D light)
        {
            _lights.Add(light);
            _nextChoice = 0;
        }
        // The view outlives equipment/appearance models. A SceneTree callback
        // must not dereference a retired model while its replacement is added.
        if (_boundModel is not { } model) return;
        if (!IsInstanceValid(model))
        {
            ClearModelBinding();
            return;
        }
        if (node is MeshInstance3D && model.IsAncestorOf(node)) _changed = true;
    }

    private void Removed(Node node)
    {
        if (node is Light3D light)
        {
            _lights.Remove(light);
            _near.Remove(light);
        }
        if (ReferenceEquals(node, _boundModel)) ClearModelBinding();
        else if (node is MeshInstance3D && _boundModel is { } model && IsInstanceValid(model) && model.IsAncestorOf(node)) _changed = true;
    }

    public override void _ExitTree()
    {
        SceneTreeWatch.Entered -= Added;
        SceneTreeWatch.Left -= Removed;
        _lights.Clear();
        _near.Clear();
        ClearModelBinding();
    }

    private void ClearModelBinding()
    {
        _boundModel = null;
        _meshes = [];
        _materials = [];
        _ambient = null;
        _changed = true;
        _points.Clear();
        _directional.Clear();
    }

    public override void _Process(double delta)
    {
        try
        {
            Publish((float)delta);
            _error = null;
            if (HasMeta("opennv_isolated_lighting_error")) RemoveMeta("opennv_isolated_lighting_error");
        }
        catch (Exception error)
        {
            if (_error != error.Message) GD.PushError("OPENNV_ISOLATED_LIGHTING_UNBOUND " + error.Message);
            _error = error.Message;
            SetMeta("opennv_isolated_lighting_error", error.Message);
        }
    }

    private void Publish(float delta)
    {
        var model = _model();
        if (model is null || !IsInstanceValid(model) || !model.IsInsideTree())
        {
            ClearModelBinding();
            return;
        }
        var environment = _worldCamera.GetWorld3D().Environment ?? throw new InvalidOperationException("World lighting has no current environment owner.");
        var ambient = new Vector3(environment.AmbientLightColor.R, environment.AmbientLightColor.G, environment.AmbientLightColor.B);
        if (Time.GetTicksMsec() >= _nextChoice)
        {
            _nextChoice = Time.GetTicksMsec() + ChooseEveryMilliseconds;
            Choose();
        }
        Shade(delta);
        Collect(model);
        var otherNumber = _list.Write(System.Runtime.InteropServices.CollectionsMarshal.AsSpan(_points),
            System.Runtime.InteropServices.CollectionsMarshal.AsSpan(_directional));
        var otherModel = _changed || _boundModel != model;
        if (otherModel) Take(model);
        if (otherModel || otherNumber)
            foreach (var material in _materials) NativeNifPointLighting.Bind(material, _list, _viewUnits, storeEncoded: true, isolatedWorld: true);
        if (!otherModel && _ambient is { } last && last.DistanceTo(ambient) < LeastSeenChange) return;
        _ambient = ambient;
        foreach (var mesh in _meshes) NativeNifMaterialEnvironment.Bind(mesh, ambient, Vector3.Zero, new(100000, 200000, 1), _viewUnits);
        foreach (var material in _materials)
            if (material.ResourceName == NativeFaceGenMaterial.ResourceIdentity) material.SetShaderParameter("source_ambient_rgb", ambient);
    }

    private void Take(Node3D model)
    {
        (_boundModel, _changed) = (model, false);
        _meshes = [.. NodeTraversal.SelfAndDescendants<MeshInstance3D>(model).Where(mesh => mesh.Mesh is not null)];
        _materials = [.. _meshes.SelectMany(mesh => Enumerable.Range(0, mesh.Mesh.GetSurfaceCount()).Select(mesh.GetActiveMaterial))
            .OfType<ShaderMaterial>().Where(material => material.ResourceName is NativeNifLightingMaterial.ResourceIdentity or NativeFaceGenMaterial.ResourceIdentity)
            .Distinct()];
    }

    /// <summary>The lights of either world that can reach what is held until the next choice.</summary>
    private void Choose()
    {
        var (world, view, eye) = (_worldCamera.GetWorld3D(), _viewCamera.GetWorld3D(), _worldCamera.GlobalPosition);
        _near.Clear();
        foreach (var light in _lights)
        {
            if (!IsInstanceValid(light) || !light.IsInsideTree() || light.IsQueuedForDeletion()) continue;
            var shines = light.GetWorld3D();
            // The muzzle flash of a gun that is held burns in its own view.
            if (shines != view && shines != world) continue;
            if (shines == world && light is OmniLight3D lamp && lamp.GlobalPosition.DistanceTo(eye) > lamp.OmniRange + HeldWithin + Steps) continue;
            _near.Add(light);
        }
    }

    private void Collect(Node3D model)
    {
        _points.Clear();
        _directional.Clear();
        var view = _viewCamera.GetWorld3D();
        var worldToView = _worldCamera.GetCameraTransform().Orthonormalized().AffineInverse();
        var targetToView = _viewCamera.GetCameraTransform().Orthonormalized().AffineInverse();
        foreach (var light in _near)
        {
            if (light.LightEnergy <= 0 || !light.IsVisibleInTree()) continue;
            var held = light.GetWorld3D() == view;
            if (held && !model.IsAncestorOf(light)) continue;
            // What is held already uses the units of its own view.
            var (toView, units, scale) = held ? (targetToView, _viewUnits, 1) : (worldToView, _worldUnits, _viewUnits / _worldUnits);
            // LightColor is an sRGB Godot property. Recover the encoded source
            // numeric constant that RetailLighting.GodotLightColor installed;
            // passing the property directly would apply that transfer twice.
            var color = light.LightColor.SrgbToLinear();
            var diffuse = new Vector3(color.R, color.G, color.B) * light.LightEnergy;
            if (light is OmniLight3D lamp) _points.Add(new(toView * lamp.GlobalPosition * scale, diffuse, lamp.OmniRange / units));
            else if (light is DirectionalLight3D) _directional.Add(new((toView.Basis * light.GlobalBasis.Z).Normalized(), diffuse * _sun));
            else throw new NotSupportedException($"Source light type {light.GetClass()} has no isolated-view binding.");
        }
        if (_own is not null) _points.Add(_own());
    }

    /// <summary>In the shade of a house the gun in the hand is in the shade too.</summary>
    private void Shade(float delta)
    {
        if (_solid == 0) return;
        if (Time.GetTicksMsec() >= _nextShade && _near.OfType<DirectionalLight3D>().FirstOrDefault() is { } sun && IsInstanceValid(sun))
        {
            _nextShade = Time.GetTicksMsec() + ShadeEveryMilliseconds;
            var eye = _worldCamera.GlobalPosition;
            using var ray = NativeRays.Between(eye, eye + sun.GlobalBasis.Z * SunReach, _solid);
            using var met = _worldCamera.GetWorld3D().DirectSpaceState.IntersectRay(ray);
            _sunGoal = met.Count == 0 ? 1 : 1 - RayTracing.RuntimeNativeRayLighting.Shade;
        }
        _sun = Mathf.MoveToward(_sun, _sunGoal, delta / ShadeSeconds);
    }
}
