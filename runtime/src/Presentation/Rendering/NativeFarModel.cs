using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Presentation.Rendering.RayTracing;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Presentation.Rendering;

/// <summary>One kind of far thing. Its shape is on the card once, and drawn in one go wherever a thing of its kind is in view.</summary>
internal sealed class NativeFarModel(string path, bool tree, FalloutFormKey form, FalloutFormKey first)
{
    internal string Path { get; } = path;
    internal bool Tree { get; } = tree;
    internal FalloutFormKey Form { get; } = form;
    /// <summary>A tree grows after the one that stands somewhere; all of this kind have grown alike.</summary>
    internal FalloutFormKey First { get; } = first;

    // Finished on another thread, and only then handed over.
    /// <summary>Its shape for each step farther away. Where the next one would save too little it is the same again.</summary>
    internal ArrayMesh[] Shapes { get; set; } = [];
    internal NativeRayShape? Solid { get; set; }
    /// <summary>How far the shape reaches from the point it stands on.</summary>
    internal float Extent { get; set; }

    // One for each step, and each of them once.
    private Crowd[] _steps = [], _crowds = [];
    private float _arrived;
    internal bool Ready => _crowds.Length != 0;

    internal void Stand(Node3D land, bool arrived)
    {
        var crowds = Shapes.Distinct().ToDictionary(shape => shape, shape => new Crowd(land, shape));
        _steps = Array.ConvertAll(Shapes, shape => crowds[shape]); _crowds = [.. crowds.Values];
        _arrived = arrived ? 1 : 0;
        Arrive(0);
    }

    /// <summary>Dissolves in over the given share of the time that takes, and returns whether it is all there.</summary>
    internal bool Arrive(float share)
    {
        _arrived = Math.Min(1, _arrived + share);
        foreach (var crowd in _crowds) crowd.Arrive(_arrived);
        return _arrived >= 1;
    }

    /// <param name="light">The colour of light it has been given, or nothing (less than nought) if it keeps its own.</param>
    /// <param name="alone">Whether the full thing has not been loaded, so that nothing takes its place near by.</param>
    internal void Add(in Transform3D place, float reach, bool alone, Vector3 light, int step) => _steps[Math.Min(step, _steps.Length - 1)].Add(place, alone ? -reach : reach, light);

    /// <summary>Everything that was added since the last time is shown, and nothing else.</summary>
    internal int Show()
    {
        var shown = 0;
        foreach (var crowd in _crowds) shown += crowd.Show();
        return shown;
    }

    private sealed class Crowd
    {
        // Three rows of the place, then four numbers of our own: the thing's reach and the colour of light it has been given.
        private const int Numbers = 16;
        private static readonly Aabb Everywhere = new(new(-1e6f, -1e6f, -1e6f), new(2e6f, 2e6f, 2e6f));
        private readonly MultiMeshInstance3D _node;
        private readonly MultiMesh _crowd;
        private float[] _places = new float[Numbers * 4];
        private int _count, _shown;

        internal Crowd(Node3D land, Mesh mesh)
        {
            _crowd = NativeHold.Keep(new MultiMesh { TransformFormat = MultiMesh.TransformFormatEnum.Transform3D, UseCustomData = true, Mesh = mesh, CustomAabb = Everywhere });
            _node = new() { Multimesh = _crowd, Visible = false, CastShadow = GeometryInstance3D.ShadowCastingSetting.Off };
            NativeExteriorDetailBlend.Mark(_node, NativeExteriorDetailBlend.StandIn);
            _node.SetInstanceShaderParameter("source_exterior_environment", true);
            land.AddChild(_node);
        }

        internal void Arrive(float share) => _node.SetInstanceShaderParameter(NativeExteriorDetailBlend.Arrive, share);

        internal void Add(in Transform3D place, float reach, Vector3 light)
        {
            if ((_count + 1) * Numbers > _places.Length) Array.Resize(ref _places, _places.Length * 2);
            var to = _places.AsSpan(_count++ * Numbers, Numbers);
            for (var row = 0; row < 3; row++)
            {
                (to[row * 4], to[row * 4 + 1], to[row * 4 + 2]) = (place.Basis.X[row], place.Basis.Y[row], place.Basis.Z[row]);
                to[row * 4 + 3] = place.Origin[row];
            }
            (to[12], to[13], to[14], to[15]) = (reach, light.X, light.Y, light.Z);
        }

        internal int Show()
        {
            var count = _count; _count = 0;
            if (count == 0 && _shown == 0) return 0;
            if (count != 0)
            {
                if (_crowd.InstanceCount * Numbers != _places.Length) _crowd.InstanceCount = _places.Length / Numbers;
                RenderingServer.MultimeshSetBuffer(_crowd.GetRid(), _places);
            }
            if (count != _shown) { _crowd.VisibleInstanceCount = count; _node.Visible = count != 0; }
            return _shown = count;
        }
    }
}
