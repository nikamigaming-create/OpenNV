using Godot;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Presentation.Rendering;

/// <summary>All things of one kind in one part of the country, drawn in one go. What lies behind the eye is left out a whole crowd at a time.</summary>
internal sealed class NativeFarCrowd
{
    // Three rows of the place, then four numbers of our own: what is to be said about the place and the colour of light it has been given.
    private const int Numbers = 16;
    private readonly IReadOnlyList<NativeFarThing> _things;
    private readonly MultiMeshInstance3D _node;
    private readonly MultiMesh _crowd;
    private readonly float[] _places;

    internal NativeFarCrowd(Node3D country, IReadOnlyList<NativeFarThing> things, Func<int, Vector3> light)
    {
        _things = things;
        _places = new float[things.Count * Numbers];
        var model = things[0].Model;
        _crowd = NativeHold.Keep(new MultiMesh
        {
            TransformFormat = MultiMesh.TransformFormatEnum.Transform3D,
            UseCustomData = true,
            Mesh = model.Shape,
            CustomAabb = Bounds(things),
            InstanceCount = things.Count
        });
        // The largest of them says how much of its detail can be seen.
        _node = new() { Multimesh = _crowd, CastShadow = GeometryInstance3D.ShadowCastingSetting.Off, LodBias = things.Max(thing => thing.Place.Basis.X.Length()) };
        NativeExteriorDetailBlend.Mark(_node, NativeExteriorDetailBlend.StandIn);
        _node.SetInstanceShaderParameter("source_exterior_environment", true);
        country.AddChild(_node);
        Stand(light);
    }

    internal int Count { get; private set; }

    /// <summary>Puts up whatever stands now, each in the light it has now.</summary>
    /// <param name="light">The colour of light a thing has been given, or nothing (less than nought) if it keeps its own.</param>
    internal void Stand(Func<int, Vector3> light)
    {
        Count = 0;
        foreach (var thing in _things)
        {
            if (!thing.Stands) continue;
            var to = _places.AsSpan(Count++ * Numbers, Numbers);
            var (place, color) = (thing.Place, light(thing.Light));
            for (var row = 0; row < 3; row++)
            {
                (to[row * 4], to[row * 4 + 1], to[row * 4 + 2]) = (place.Basis.X[row], place.Basis.Y[row], place.Basis.Z[row]);
                to[row * 4 + 3] = place.Origin[row];
            }
            (to[12], to[13], to[14], to[15]) = (thing.Beside, color.X, color.Y, color.Z);
        }
        RenderingServer.MultimeshSetBuffer(_crowd.GetRid(), _places);
        _crowd.VisibleInstanceCount = Count;
        _node.Visible = Count != 0;
    }

    private static Aabb Bounds(IReadOnlyList<NativeFarThing> things)
    {
        var bounds = new Aabb(things[0].Place.Origin, Vector3.Zero);
        foreach (var thing in things) bounds = bounds.Merge(new Aabb(thing.Place.Origin, Vector3.Zero).Grow(thing.Extent));
        return bounds;
    }
}
