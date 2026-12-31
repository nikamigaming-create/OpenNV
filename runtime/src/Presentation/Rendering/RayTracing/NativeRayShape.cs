using System.Runtime.InteropServices;
using Godot;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Presentation.Rendering.RayTracing;

/// <summary>
/// The solid shape of one mesh as rays meet it. It hangs on the mesh itself, so it lives exactly as long and every copy of a model shares it.
/// The graphics card gets it when the first copy is put up.
/// </summary>
internal sealed partial class NativeRayShape : RefCounted
{
    private static readonly StringName Name = "opennv_ray_shape";
    private static readonly RenderingDevice.BufferCreationBits Input = RenderingDevice.BufferCreationBits.DeviceAddressBit |
        RenderingDevice.BufferCreationBits.AccelerationStructureBuildInputReadOnlyBit;
    private Vector3[] _points = [];
    private int[] _corners = [];
    private Rid _vertices, _indices, _structure;

    internal static void Attach(Mesh mesh, Vector3[] points, int[] corners)
    {
        if (corners.Length == 0) return;
        // Where no ray is ever followed only the mark counts: this is solid.
        mesh.SetMeta(Name, NativeRayScene.Supported ? Of(points, corners) : NativeHold.Keep(new NativeRayShape()));
    }

    internal static NativeRayShape Of(Vector3[] points, int[] corners) => NativeHold.Keep(new NativeRayShape { _points = points, _corners = corners });

    internal static NativeRayShape? Of(Mesh? mesh) =>
        mesh is not null && mesh.HasMeta(Name) ? mesh.GetMeta(Name).AsGodotObject() as NativeRayShape : null;

    /// <summary>On the render thread only.</summary>
    internal Rid Structure(RenderingDevice device)
    {
        if (_structure.IsValid) return _structure;
        var points = MemoryMarshal.AsBytes(_points.AsSpan()).ToArray();
        var corners = MemoryMarshal.AsBytes(_corners.AsSpan()).ToArray();
        _vertices = device.VertexBufferCreate((uint)points.Length, points, Input);
        _indices = device.IndexBufferCreate((uint)_corners.Length, RenderingDevice.IndexBufferFormat.Uint32, corners, false, Input);
        using var geometry = new RDAccelerationStructureGeometry
        {
            Flags = RenderingDevice.AccelerationStructureGeometryFlagBits.OpaqueBit,
            VertexBuffer = _vertices,
            VertexCount = (uint)_points.Length,
            VertexStride = 3 * sizeof(float),
            VertexFormat = RenderingDevice.DataFormat.R32G32B32Sfloat,
            IndexBuffer = _indices,
            IndexCount = (uint)_corners.Length
        };
        _structure = device.BlasCreate([geometry], RenderingDevice.AccelerationStructureFlagBits.PreferFastTraceBit);
        device.BlasBuild(_structure);
        (_points, _corners) = ([], []);
        return _structure;
    }

    public override void _Notification(int what)
    {
        if (what != NotificationPredelete || !_structure.IsValid) return;
        var (structure, vertices, indices) = (_structure, _vertices, _indices);
        RenderingServer.CallOnRenderThread(Callable.From(() =>
        {
            if (RenderingServer.GetRenderingDevice() is not { } device) return;
            device.FreeRid(structure);
            device.FreeRid(vertices);
            device.FreeRid(indices);
        }));
    }
}
