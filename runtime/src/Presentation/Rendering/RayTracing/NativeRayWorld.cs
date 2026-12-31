using System.Diagnostics;
using Godot;
using OpenNV.Runtime.Diagnostics;

namespace OpenNV.Runtime.Presentation.Rendering.RayTracing;

/// <summary>
/// Solid shapes and where they stand, as the graphics card follows rays through them. The card puts all of it together anew for every change,
/// however small. So what changes often and what hardly ever does belong into worlds of their own.
/// </summary>
internal sealed class NativeRayWorld
{
    /// <summary>One solid shape standing somewhere.</summary>
    internal sealed class Piece(NativeRayShape shape, RDAccelerationStructureInstance instance)
    {
        internal NativeRayShape Shape { get; } = shape;
        internal RDAccelerationStructureInstance Instance { get; } = instance;
        /// <summary>Where it is in the list, or less than nothing while it is not in it.</summary>
        internal int Place { get; set; } = -1;
        internal bool Left { get; set; }
    }

    // How long one picture may spend on shapes the card has not seen before. The rest of them follow with the next pictures.
    private const double ShapesMilliseconds = 1;
    private List<Piece> _arriving = [], _leaving = [];
    // The first of them come all together, while the loading screen still hides them.
    private bool _empty = true;
    private volatile bool _unfinished;
    // These belong to the render thread.
    private readonly Queue<Piece> _toStand = new();
    private readonly List<Piece> _standing = [];
    private readonly Godot.Collections.Array<RDAccelerationStructureInstance> _instances = [];
    private Rid _world;
    private int _room;

    /// <summary>What rays are followed through, or nothing while it is empty. On the render thread only.</summary>
    internal Rid Id => _standing.Count == 0 ? default : _world;

    /// <summary>Puts up a shape. Whoever does so takes it away again with <see cref="Leave"/>.</summary>
    /// <param name="kind">What rays tell it apart by.</param>
    internal Piece Stand(NativeRayShape shape, Transform3D place, byte kind)
    {
        var piece = new Piece(shape, new RDAccelerationStructureInstance
        {
            Transform = place,
            Mask = kind,
            Flags = RenderingDevice.AccelerationStructureInstanceFlagBits.TriangleFacingCullDisableBit
        });
        _arriving.Add(piece);
        return piece;
    }

    internal void Leave(Piece piece) => _leaving.Add(piece);

    /// <summary>Hands what changed to the render thread. Called once for each frame, before it is drawn.</summary>
    internal void Publish()
    {
        if (_arriving.Count == 0 && _leaving.Count == 0 && !_unfinished) return;
        var (arriving, leaving, atOnce) = (_arriving, _leaving, _empty || FreeFlight.Settling);
        (_arriving, _leaving, _empty) = ([], [], false);
        RenderingServer.CallOnRenderThread(Callable.From(() => Change(arriving, leaving, atOnce)));
    }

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
            _standing[piece.Place] = last;
            _instances[piece.Place] = last.Instance;
            last.Place = piece.Place;
            _standing.RemoveAt(_standing.Count - 1);
            _instances.RemoveAt(_instances.Count - 1);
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
            _standing.Add(piece);
            _instances.Add(piece.Instance);
        }
        _unfinished = _toStand.Count != 0;
    }

    /// <summary>Everything that stood here is gone.</summary>
    internal void Retire() => RenderingServer.CallOnRenderThread(Callable.From(() =>
    {
        if (_world.IsValid) RenderingServer.GetRenderingDevice()?.FreeRid(_world);
        _world = default;
        _room = 0;
        _standing.Clear();
        _instances.Clear();
        _toStand.Clear();
    }));
}
