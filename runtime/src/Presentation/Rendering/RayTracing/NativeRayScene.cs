using Godot;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Presentation.Rendering.RayTracing;

/// <summary>
/// Everything solid and still that stands in one loaded place, as rays meet it: what is near, and the land around it that goes along from place
/// to place. What moves, and what has holes in its picture such as leaves and wire, keeps casting its shadow into the shadow maps instead.
/// </summary>
internal sealed class NativeRayScene
{
    // The rays tell them apart: the distant ground and what stands on it are still there underneath the full world and do not count within it,
    // and the shipped far things are still there where our own take their place.
    internal const byte Near = 1, Far = 2, Horizon = 16, Standing = 32;
    private const byte Fitting = 4, Shell = 8;
    private static readonly StringName FittingMark = "opennv_lamp_fitting";
    // Tables, lockers and beds are smaller than this; walls, floors and whole houses are larger.
    private const float LargestThing = 3.5f;
    /// <summary>What the rays meet is drawn on layers of its own, so that the shadow maps can leave it out: things, and the walls and houses around them.</summary>
    internal const uint ThingLayer = 1u << 10, ShellLayer = 1u << 11, Layers = ThingLayer | ShellLayer;

    private sealed class Owner(NativeRayScene scene, NativeRayWorld world, Node3D root, byte kind, bool shell, MeshInstance3D[] meshes)
    {
        private NativeRayWorld.Piece[] _standing = [];
        private bool _shown;
        internal bool GoesAlong => world != scene.NearWorld;

        internal void Show(bool shown)
        {
            _shown = shown;
            // While a place is being put together nothing in it stands anywhere yet.
            if (shown && !root.IsInsideTree()) scene._waiting.Add(this);
            else Settle();
        }

        internal void StandAnew()
        {
            if (!_shown) return;
            Show(false);
            Show(true);
        }

        /// <summary>Whether there is nothing more to wait for.</summary>
        internal bool Arrived()
        {
            if (_shown && !root.IsInsideTree()) return false;
            Settle();
            return true;
        }

        private void Settle()
        {
            var shown = _shown;
            if (shown == (_standing.Length != 0)) return;
            foreach (var piece in _standing) world.Leave(piece);
            _standing = shown ? [.. meshes.Where(mesh => GodotObject.IsInstanceValid(mesh) && ShownBelow(mesh)).Select(Stand)] : [];
        }

        // A place may still be hidden as a whole while it is being put up. That is no concern of what stands in it.
        private bool ShownBelow(MeshInstance3D mesh)
        {
            for (Node3D? node = mesh; node is not null && node != root; node = node.GetParent() as Node3D) if (!node.Visible) return false;
            return true;
        }

        private NativeRayWorld.Piece Stand(MeshInstance3D mesh) => world.Stand(NativeRayShape.Of(mesh.Mesh)!, mesh.GlobalTransform,
            kind != Near ? kind : mesh.HasMeta(FittingMark) ? Fitting : shell ? Shell : Near);
    }

    private static readonly Dictionary<Node, Owner> Owners = new(ReferenceEqualityComparer.Instance);
    private static bool _givenUp;
    private static readonly Lazy<bool> Able = new(() =>
    {
        if (RenderingServer.GetRenderingDevice() is not { } device || !device.HasFeature(RenderingDevice.Features.RayQuery) ||
            !device.HasFeature(RenderingDevice.Features.RaytracingPipeline)) return false;
        SceneTreeWatch.Left += node =>
        {
            if (Owners.TryGetValue(node, out var owner) && !owner.GoesAlong) Drop(node);
        };
        return true;
    });

    /// <summary>Whether this graphics card can follow rays. Where it cannot, everything casts into the shadow maps.</summary>
    internal static bool Supported => Able.Value && !_givenUp;

    /// <summary>The graphics card refused after all. The shadow maps have to take everything in again.</summary>
    internal static event Action? GivenUp;
    internal static void GiveUp()
    {
        if (_givenUp) return;
        _givenUp = true;
        Owners.Clear();
        GivenUp?.Invoke();
    }

    private readonly HashSet<Owner> _waiting = [];

    /// <summary>What stands here and nowhere else.</summary>
    internal NativeRayWorld NearWorld { get; } = new();
    /// <summary>The land around this place, if there is any. It belongs to whoever set it.</summary>
    internal NativeRayWorld? Land { get; set; }

    /// <summary>Takes in whatever is solid below something that never moves. Showing, hiding and freeing it is noticed from then on.</summary>
    internal static void Admit(Node3D root, byte kind, bool shown)
    {
        if (PlaceOf(root) is not { } scene || (kind == Near ? scene.NearWorld : scene.Land) is not { } world) return;
        Drop(root);
        var meshes = NodeTraversal.SelfAndDescendants<MeshInstance3D>(root).Where(mesh => NativeRayShape.Of(mesh.Mesh) is not null).ToArray();
        if (meshes.Length == 0) return;
        // The shadow maps of lamps need to tell them apart as well, where there are no rays.
        var shell = SizeOf(root, meshes) > LargestThing;
        foreach (var mesh in meshes) mesh.Layers = shell ? ShellLayer : ThingLayer;
        if (!Supported) return;
        var owner = new Owner(scene, world, root, kind, shell, meshes);
        Owners.Add(root, owner);
        owner.Show(shown);
    }

    /// <summary>The longest side of everything together.</summary>
    private static float SizeOf(Node3D root, MeshInstance3D[] meshes)
    {
        var whole = default(Aabb?);
        foreach (var mesh in meshes)
        {
            var place = Transform3D.Identity;
            for (Node3D? node = mesh; node is not null; node = node == root ? null : node.GetParent() as Node3D) place = node.Transform * place;
            var part = place * mesh.Mesh.GetAabb();
            whole = whole?.Merge(part) ?? part;
        }
        return whole?.GetLongestAxisSize() ?? 0;
    }

    internal static void Show(Node3D root, bool shown)
    {
        if (Owners.TryGetValue(root, out var owner)) owner.Show(shown);
    }

    internal static void Drop(Node root)
    {
        if (!Owners.Remove(root, out var owner)) return;
        owner.Show(false);
    }

    /// <summary>What holds a lamp keeps the sun away like anything else, but not the light of lamps.</summary>
    internal static void MarkFitting(MeshInstance3D mesh)
    {
        if (mesh.HasMeta(FittingMark)) return;
        mesh.SetMeta(FittingMark, true);
        for (Node? above = mesh; above is not null; above = above.GetParent())
            if (Owners.TryGetValue(above, out var owner))
            {
                owner.StandAnew();
                return;
            }
    }

    /// <summary>The rays of the loaded place something belongs to.</summary>
    internal static NativeRayScene? PlaceOf(Node node)
    {
        for (var above = node.GetParent(); above is not null; above = above.GetParent()) if (above is NativeCellRoot place) return place.Rays;
        return null;
    }

    /// <summary>Hands what changed to the render thread. Called once for each frame, before it is drawn.</summary>
    internal void Publish()
    {
        // Behind the loading screen nobody sees any of it before the last change.
        if (NativePublicationBudget.Loading) return;
        _waiting.RemoveWhere(owner => owner.Arrived());
        NearWorld.Publish();
        Land?.Publish();
    }

    /// <summary>The place is gone, and everything that stood in it.</summary>
    internal void Retire() => NearWorld.Retire();
}
