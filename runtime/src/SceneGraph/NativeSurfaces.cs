using Godot;

namespace OpenNV.Runtime.SceneGraph;

/// <summary>
/// Sends surfaces to the card. Whatever is left out of the engine's own call its C# layer replaces with something empty made on the spot, which
/// nobody holds while the call runs. Tidied away at that moment, its memory may already belong to something else when the engine is done with it,
/// and that is damaged. So nothing is ever left out here.
/// </summary>
internal static class NativeSurfaces
{
    private static readonly Godot.Collections.Array<Godot.Collections.Array> NoMorphs = [];
    private static readonly Godot.Collections.Dictionary NoCoarser = [];

    /// <summary>Adds triangles as a surface of their own.</summary>
    /// <param name="coarser">Shorter lists of its triangles by how far they stray from the whole.</param>
    internal static void AddTriangles(this ArrayMesh mesh, Godot.Collections.Array arrays, Mesh.ArrayFormat format = 0,
        Godot.Collections.Array<Godot.Collections.Array>? morphs = null, Godot.Collections.Dictionary? coarser = null) => mesh.Add(Mesh.PrimitiveType.Triangles, arrays, format, morphs, coarser);

    internal static void Add(this ArrayMesh mesh, Mesh.PrimitiveType kind, Godot.Collections.Array arrays, Mesh.ArrayFormat format = 0,
        Godot.Collections.Array<Godot.Collections.Array>? morphs = null, Godot.Collections.Dictionary? coarser = null)
    {
        mesh.AddSurfaceFromArrays(kind, arrays, morphs ?? NoMorphs, coarser ?? NoCoarser, format);
        GC.KeepAlive(morphs);
        GC.KeepAlive(coarser);
        GC.KeepAlive(arrays);
        GC.KeepAlive(mesh);
    }

    /// <summary>The same for a mesh that is still to be made coarser.</summary>
    internal static void AddTriangles(this ImporterMesh mesh, Godot.Collections.Array arrays)
    {
        mesh.AddSurface(Mesh.PrimitiveType.Triangles, arrays, NoMorphs, NoCoarser);
        GC.KeepAlive(arrays);
        GC.KeepAlive(mesh);
    }
}
