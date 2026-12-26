using System.Runtime.InteropServices;
using Godot;
using OpenNV.Runtime.Presentation.Rendering;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>The shape of one kind of thing on the open land, all of it in one mesh, with what has to be known to stand it on the ground.</summary>
internal sealed class ClassicCountryModel
{
    internal ArrayMesh Shape { get; }
    internal Aabb Box { get; }
    /// <summary>How far it reaches to the side from the point it stands on.</summary>
    internal float Half { get; }

    internal ClassicCountryModel((Mesh Mesh, Transform3D At)[] parts)
    {
        Shape = NativeHold.Keep(new ArrayMesh());
        foreach (var (mesh, at) in parts) for (var surface = 0; surface < mesh.GetSurfaceCount(); surface++) Add(mesh, surface, at);
        Box = Shape.GetAabb();
        Half = Math.Max(Math.Max(-Box.Position.X, Box.End.X), Math.Max(-Box.Position.Z, Box.End.Z));
    }

    private void Add(Mesh mesh, int surface, Transform3D at)
    {
        using var arrays = mesh.SurfaceGetArrays(surface);
        var turn = at.Basis.Orthonormalized();
        arrays[(int)Mesh.ArrayType.Vertex] = arrays[(int)Mesh.ArrayType.Vertex].AsVector3Array().Select(point => at * point).ToArray();
        arrays[(int)Mesh.ArrayType.Normal] = arrays[(int)Mesh.ArrayType.Normal].AsVector3Array().Select(normal => turn * normal).ToArray();
        var tangents = arrays[(int)Mesh.ArrayType.Tangent].AsFloat32Array();
        for (var one = 0; one + 3 < tangents.Length; one += 4)
        {
            var along = turn * new Vector3(tangents[one], tangents[one + 1], tangents[one + 2]);
            (tangents[one], tangents[one + 1], tangents[one + 2]) = (along.X, along.Y, along.Z);
        }
        if (tangents.Length != 0) arrays[(int)Mesh.ArrayType.Tangent] = tangents;
        using var coarser = Known(mesh, surface) ?? NativeUnseenDetail.Of(arrays);
        Shape.AddTriangles(arrays, ((ArrayMesh)mesh).SurfaceGetFormat(surface) & CustomFormats, coarser: coarser);
        Shape.SurfaceSetMaterial(Shape.GetSurfaceCount() - 1, mesh.SurfaceGetMaterial(surface));
    }

    // The shorter lists of triangles a surface already has.
    private static Godot.Collections.Dictionary? Known(Mesh mesh, int surface)
    {
        using var data = RenderingServer.MeshGetSurface(mesh.GetRid(), surface);
        if (!data.TryGetValue("lods", out var lods)) return null;
        var lists = new Godot.Collections.Dictionary();
        var wide = data["vertex_count"].AsInt32() >= 65536;
        foreach (var list in lods.AsGodotArray().Select(list => list.AsGodotDictionary()))
        {
            var bytes = list["index_data"].AsByteArray();
            lists[list["edge_length"]] = wide ? MemoryMarshal.Cast<byte, int>(bytes).ToArray() : Array.ConvertAll(MemoryMarshal.Cast<byte, ushort>(bytes).ToArray(), corner => (int)corner);
        }
        return NativeHold.Keep(lists);
    }

    // What a surface keeps in its four free channels has to be said again; the rest follows from the arrays.
    private const Mesh.ArrayFormat CustomFormats = (Mesh.ArrayFormat)(
        (ulong)Mesh.ArrayFormat.FormatCustomMask << (int)Mesh.ArrayFormat.FormatCustom0Shift | (ulong)Mesh.ArrayFormat.FormatCustomMask << (int)Mesh.ArrayFormat.FormatCustom1Shift |
        (ulong)Mesh.ArrayFormat.FormatCustomMask << (int)Mesh.ArrayFormat.FormatCustom2Shift | (ulong)Mesh.ArrayFormat.FormatCustomMask << (int)Mesh.ArrayFormat.FormatCustom3Shift);
}
