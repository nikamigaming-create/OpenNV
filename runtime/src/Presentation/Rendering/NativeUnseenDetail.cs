using Godot;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Presentation.Rendering;

/// <summary>
/// Which triangles of a surface can be left out from afar without anybody seeing it. The surface keeps its points and gets a few shorter lists of
/// triangles, each with how far it strays from the whole shape. The engine takes a shorter list only where that is less than one dot of the screen.
/// </summary>
internal static class NativeUnseenDetail
{
    // Below this there is nothing to be won.
    private const int FewestTriangles = 32;
    // The engine's measure forgets thin bars and small parts, so it has to be this many times better than one dot.
    private const float Safety = 4;
    // Edges sharper than this, in degrees, stay edges.
    private const float Sharp = 60;

    /// <param name="arrays">The whole surface.</param>
    /// <returns>The shorter lists by how far each strays, in metres.</returns>
    internal static Godot.Collections.Dictionary Of(Godot.Collections.Array arrays)
    {
        var lists = new Godot.Collections.Dictionary();
        if (arrays[(int)Mesh.ArrayType.Index].AsInt32Array().Length < FewestTriangles * 3) return NativeHold.Keep(lists);
        using var shape = new Godot.Collections.Array();
        shape.Resize((int)Mesh.ArrayType.Max);
        foreach (var kept in new[] { Mesh.ArrayType.Vertex, Mesh.ArrayType.Normal, Mesh.ArrayType.TexUV, Mesh.ArrayType.Index }) shape[(int)kept] = arrays[(int)kept];
        using var importer = new ImporterMesh();
        importer.AddTriangles(shape);
        using var bones = new Godot.Collections.Array();
        importer.GenerateLods(Sharp, Sharp, bones);
        for (var list = 0; list < importer.GetSurfaceLodCount(0); list++) lists[importer.GetSurfaceLodSize(0, list) * Safety] = importer.GetSurfaceLodIndices(0, list);
        return NativeHold.Keep(lists);
    }

    /// <summary>The same for the twigs of a bush: the thinnest go first, each once it is far thinner than a dot among the leaves before it.</summary>
    /// <returns>The shorter lists by how thick the last twig left out is, in metres.</returns>
    internal static Godot.Collections.Dictionary OfTwigs(Godot.Collections.Array arrays)
    {
        var points = arrays[(int)Mesh.ArrayType.Vertex].AsVector3Array();
        var corners = arrays[(int)Mesh.ArrayType.Index].AsInt32Array();
        var thickest = corners.Chunk(3).Select(face => (Face: face, Thick: Thickness(points[face[0]], points[face[1]], points[face[2]]))).OrderByDescending(one => one.Thick).ToArray();
        var lists = new Godot.Collections.Dictionary();
        for (var left = thickest.Length / 2; left >= FewestTriangles / 4; left /= 2) lists[thickest[left].Thick * Safety] = thickest.Take(left).SelectMany(one => one.Face).ToArray();
        return NativeHold.Keep(lists);
    }

    // A twig is made of long narrow faces, about as wide as it is thick.
    private static float Thickness(Vector3 a, Vector3 b, Vector3 c)
    {
        var longest = Math.Max(a.DistanceTo(b), Math.Max(b.DistanceTo(c), c.DistanceTo(a)));
        return longest == 0 ? 0 : (b - a).Cross(c - a).Length() / longest;
    }
}
