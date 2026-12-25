using System.Diagnostics;
using Godot;
using OpenNV.Runtime.Diagnostics;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Presentation.Rendering.RayTracing;

/// <summary>
/// Everything solid and still that stands in one loaded place, as rays meet it: what is near, and the distant land that stands in for the
/// rest. What moves, and what has holes in its picture such as leaves and wire, keeps casting its shadow into the shadow maps instead.
/// </summary>
internal sealed class NativeRayScene
{
    // The rays tell them apart: the distant land is still there underneath the full world and does not count within it, and the shipped
    // far things are still there where stand-ins of our own take their place.
    internal const byte Near = 1, Far = 2, Horizon = 16;
    private const byte Fitting = 4, Shell = 8;
    private static readonly StringName FittingMark = "opennv_lamp_fitting";
    // Tables, lockers and beds are smaller than this; walls, floors and whole houses are larger.
    private const float LargestThing = 3.5f;
    /// <summary>What the rays meet is drawn on layers of its own, so that the shadow maps can leave it out: things, and the walls and houses around them.</summary>
    internal const uint ThingLayer = 1u << 10, ShellLayer = 1u << 11, Layers = ThingLayer | ShellLayer;

    /// <summary>One solid shape standing somewhere.</summary>
    internal sealed class Piece(NativeRayShape shape, RDAccelerationStructureInstance instance)
    {
        internal NativeRayShape Shape { get; } = shape;
        internal RDAccelerationStructureInstance Instance { get; } = instance;
        /// <summary>Where it is in the list, or less than nothing while it is not in it.</summary>
        internal int Place { get; set; } = -1;
        internal bool Left { get; set; }
    }

    private sealed class Owner(NativeRayScene scene, Node3D root, byte kind, bool shell, MeshInstance3D[] meshes)
    {
        private Piece[] _standing = [];
        private bool _shown;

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
            Show(false); Show(true);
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
            scene._leaving.AddRange(_standing);
            _standing = shown ? [.. meshes.Where(mesh => GodotObject.IsInstanceValid(mesh) && ShownBelow(mesh)).Select(Stand)] : [];
            scene._arriving.AddRange(_standing);
        }

        // A place may still be hidden as a whole while it is being put up. That is no concern of what stands in it.
        private bool ShownBelow(MeshInstance3D mesh)
        {
            for (Node3D? node = mesh; node is not null && node != root; node = node.GetParent() as Node3D) if (!node.Visible) return false;
            return true;
        }

        private Piece Stand(MeshInstance3D mesh) => PieceOf(NativeRayShape.Of(mesh.Mesh)!, mesh.GlobalTransform,
            kind != Near ? kind : mesh.HasMeta(FittingMark) ? Fitting : shell ? Shell : Near);
    }

    private static Piece PieceOf(NativeRayShape shape, Transform3D place, byte kind) => new(shape, new RDAccelerationStructureInstance
    {
        Transform = place,
        Mask = kind,
        Flags = RenderingDevice.AccelerationStructureInstanceFlagBits.TriangleFacingCullDisableBit
    });

    private static readonly Dictionary<Node, Owner> Owners = new(ReferenceEqualityComparer.Instance);
    private static bool _givenUp;
    private static readonly Lazy<bool> Able = new(() =>
    {
        if (RenderingServer.GetRenderingDevice() is not { } device || !device.HasFeature(RenderingDevice.Features.RayQuery) ||
            !device.HasFeature(RenderingDevice.Features.RaytracingPipeline)) return false;
        SceneTreeWatch.Left += Drop;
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
    private List<Piece> _arriving = [], _leaving = [];
    // The first of a place come all together, while the loading screen still hides them.
    private bool _empty = true;
    private volatile bool _unfinished;
    // How long one picture may spend on shapes the card has not seen before. The rest of them follow with the next pictures.
    private const double ShapesMilliseconds = 1;
    // These belong to the render thread.
    private readonly Queue<Piece> _toStand = new();
    private readonly List<Piece> _standing = [];
    private readonly Godot.Collections.Array<RDAccelerationStructureInstance> _instances = [];
    private Rid _world;
    private int _room;

    /// <summary>Takes in whatever is solid below something that never moves. Showing, hiding and freeing it is noticed from then on.</summary>
    internal static void Admit(Node3D root, byte kind, bool shown)
    {
        if (PlaceOf(root) is not { } scene) return;
        Drop(root);
        var meshes = NodeTraversal.SelfAndDescendants<MeshInstance3D>(root).Where(mesh => NativeRayShape.Of(mesh.Mesh) is not null).ToArray();
        if (meshes.Length == 0) return;
        // The shadow maps of lamps need to tell them apart as well, where there are no rays.
        var shell = SizeOf(root, meshes) > LargestThing;
        foreach (var mesh in meshes) mesh.Layers = shell ? ShellLayer : ThingLayer;
        if (!Supported) return;
        var owner = new Owner(scene, root, kind, shell, meshes);
        Owners.Add(root, owner);
        owner.Show(shown);
    }

    /// <summary>Puts up a shape that has no node of its own. Whoever does so takes it away again with <see cref="Leave"/>.</summary>
    internal Piece Stand(NativeRayShape shape, Transform3D place, byte kind)
    {
        var piece = PieceOf(shape, place, kind);
        _arriving.Add(piece);
        return piece;
    }

    internal void Leave(Piece piece) => _leaving.Add(piece);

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
            if (Owners.TryGetValue(above, out var owner)) { owner.StandAnew(); return; }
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
        // The whole world is put together anew for every change, however small. Behind the loading screen nobody sees it before the last one.
        if (NativePublicationBudget.Loading) return;
        _waiting.RemoveWhere(owner => owner.Arrived());
        if (_arriving.Count == 0 && _leaving.Count == 0 && !_unfinished) return;
        var (arriving, leaving, atOnce) = (_arriving, _leaving, _empty || FreeFlight.Settling);
        (_arriving, _leaving, _empty) = ([], [], false);
        RenderingServer.CallOnRenderThread(Callable.From(() => Change(arriving, leaving, atOnce)));
    }

    /// <summary>What rays are followed through, or nothing while the place is empty. On the render thread only.</summary>
    internal Rid World => _standing.Count == 0 ? default : _world;

    private void Change(List<Piece> arriving, List<Piece> leaving, bool atOnce)
    {
        var device = RenderingServer.GetRenderingDevice();
        foreach (var piece in arriving) _toStand.Enqueue(piece);
        foreach (var piece in leaving) piece.Left = true;
        using (RuntimeFrameWork.Measure(RuntimeFrameWork.Owner.RayShapes)) StandUp(device, atOnce);
        foreach (var piece in leaving)
        {
            if (piece.Place < 0) continue;
            // The last one takes the place of the one that goes.
            var last = _standing[^1];
            _standing[piece.Place] = last; _instances[piece.Place] = last.Instance; last.Place = piece.Place;
            _standing.RemoveAt(_standing.Count - 1); _instances.RemoveAt(_instances.Count - 1);
        }
        using var frameWork = RuntimeFrameWork.Measure(RuntimeFrameWork.Owner.RayWorld);
        if (_standing.Count > _room)
        {
            if (_world.IsValid) device.FreeRid(_world);
            _room = Math.Max(1024, _standing.Count * 2);
            _world = device.TlasCreate((uint)_room, RenderingDevice.AccelerationStructureFlagBits.PreferFastTraceBit);
        }
        if (_standing.Count != 0) device.TlasBuild(_world, _instances);
    }

    private void StandUp(RenderingDevice device, bool atOnce)
    {
        var started = Stopwatch.GetTimestamp();
        while ((atOnce || Stopwatch.GetElapsedTime(started).TotalMilliseconds < ShapesMilliseconds) && _toStand.TryDequeue(out var piece))
        {
            // It may have gone again before its turn came.
            if (piece.Left) continue;
            piece.Instance.Blas = piece.Shape.Structure(device);
            piece.Instance.HitSbtRange = NativeRayHitTable.Entry(device);
            piece.Place = _standing.Count;
            _standing.Add(piece); _instances.Add(piece.Instance);
        }
        _unfinished = _toStand.Count != 0;
    }

    /// <summary>The place is gone, and everything that stood in it.</summary>
    internal void Retire() => RenderingServer.CallOnRenderThread(Callable.From(() =>
    {
        if (_world.IsValid) RenderingServer.GetRenderingDevice()?.FreeRid(_world);
        _world = default; _room = 0; _standing.Clear(); _instances.Clear(); _toStand.Clear();
    }));
}
