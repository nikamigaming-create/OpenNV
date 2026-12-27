using System.Runtime.InteropServices;
using Godot;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Tactics.Scenery;

/// <summary>What lies at a place of the land: how much of each stuff, and the colour it was painted in, as light.</summary>
internal struct TacticsSoil
{
    // One RGBA weight per custom mesh channel. Keep all four, including the
    // materials following the first eight in industrial and mixed terrain.
    internal const int Most = 16;

    internal Vector4 First, Second, Third, Fourth;

    internal readonly float Share(int index) => index switch
    {
        >= 0 and < 4 => First[index],
        >= 4 and < 8 => Second[index - 4],
        >= 8 and < 12 => Third[index - 8],
        >= 12 and < Most => Fourth[index - 12],
        _ => throw new ArgumentOutOfRangeException(nameof(index))
    };

    internal Vector3 Colour;

    internal static TacticsSoil Of(int stuff, Vector3 colour)
    {
        var soil = new TacticsSoil { Colour = colour };
        if (stuff is < 0 or >= Most) throw new ArgumentOutOfRangeException(nameof(stuff));
        if (stuff < 4) soil.First[stuff] = 1;
        else if (stuff < 8) soil.Second[stuff - 4] = 1;
        else if (stuff < 12) soil.Third[stuff - 8] = 1;
        else soil.Fourth[stuff - 12] = 1;
        return soil;
    }

    internal static TacticsSoil Mixed(TacticsSoil one, TacticsSoil other, float share) => one * (1 - share) + other * share;

    public static TacticsSoil operator +(TacticsSoil a, TacticsSoil b) => new()
    {
        First = a.First + b.First,
        Second = a.Second + b.Second,
        Third = a.Third + b.Third,
        Fourth = a.Fourth + b.Fourth,
        Colour = a.Colour + b.Colour
    };

    public static TacticsSoil operator *(TacticsSoil soil, float share) => new()
    {
        First = soil.First * share,
        Second = soil.Second * share,
        Third = soil.Third * share,
        Fourth = soil.Fourth * share,
        Colour = soil.Colour * share
    };
}

/// <summary>Triangles of open ground, gathered away from the main thread. They share their corners, so the ground is smooth.</summary>
internal sealed class TacticsLandFabric
{
    private readonly List<Vector3> _points = [];
    private readonly List<TacticsSoil> _soils = [];
    private readonly List<int> _corners = [];

    internal ReadOnlySpan<int> Indices => CollectionsMarshal.AsSpan(_corners);
    internal ReadOnlySpan<Vector3> Vertices => CollectionsMarshal.AsSpan(_points);
    internal int Count => _points.Count;
    private readonly HashSet<int> _cliff = [];
    internal bool IsCliff(int triangle) => _cliff.Contains(triangle);
    internal int Triangles => _corners.Count / 3;
    internal Vector3 Corner(int index) => _points[_corners[index]];
    internal Vector3 this[int point] => _points[point];
    internal TacticsSoil Soil(int point) => _soils[point];

    internal int Point(Vector3 point, TacticsSoil soil)
    {
        _points.Add(point);
        _soils.Add(soil);
        return _points.Count - 1;
    }

    /// <summary>Adds a square whose corners go round with the clock for whoever sees its front.</summary>
    internal void Square(int a, int b, int c, int d, bool cliff = false)
    {
        if (cliff)
        {
            _cliff.Add(Triangles);
            _cliff.Add(Triangles + 1);
        }
        _corners.AddRange([a, b, c, a, c, d]);
    }

    internal int SharedTriangles { get; private set; }

    // Separate source tiles can contribute colour or height to the same
    // welded face. Preserve every contribution, then emit that face once.
    // Cyclic reordering is the same surface. Opposite winding is distinct.
    internal void JoinFaces()
    {
        var corners = CollectionsMarshal.AsSpan(_corners);
        var seen = new Dictionary<(int A, int B, int C), int>(Triangles);
        var cliffs = new HashSet<int>();
        var used = 0;
        for (var i = 0; i < corners.Length; i += 3)
        {
            var (a, b, c) = (corners[i], corners[i + 1], corners[i + 2]);
            var key = a < b && a < c ? (a, b, c) : b < c ? (b, c, a) : (c, a, b);
            if (!seen.TryGetValue(key, out var triangle))
            {
                seen.Add(key, triangle = used / 3);
                corners[used++] = a;
                corners[used++] = b;
                corners[used++] = c;
            }
            if (_cliff.Contains(i / 3)) cliffs.Add(triangle);
        }
        SharedTriangles += (corners.Length - used) / 3;
        _corners.RemoveRange(used, corners.Length - used);
        _cliff.Clear();
        _cliff.UnionWith(cliffs);
    }

    internal ArrayMesh Mesh(Material material)
    {
        var arrays = new Godot.Collections.Array();
        arrays.Resize((int)Godot.Mesh.ArrayType.Max);
        arrays[(int)Godot.Mesh.ArrayType.Vertex] = _points.ToArray();
        arrays[(int)Godot.Mesh.ArrayType.Normal] = Normals();
        arrays[(int)Godot.Mesh.ArrayType.Color] = _soils.ConvertAll(soil => new Color(MathF.Sqrt(soil.Colour.X), MathF.Sqrt(soil.Colour.Y), MathF.Sqrt(soil.Colour.Z))).ToArray();
        arrays[(int)Godot.Mesh.ArrayType.Custom0] = Shares(soil => soil.First);
        arrays[(int)Godot.Mesh.ArrayType.Custom1] = Shares(soil => soil.Second);
        arrays[(int)Godot.Mesh.ArrayType.Custom2] = Shares(soil => soil.Third);
        arrays[(int)Godot.Mesh.ArrayType.Custom3] = Shares(soil => soil.Fourth);
        arrays[(int)Godot.Mesh.ArrayType.Index] = _corners.ToArray();
        var mesh = NativeHold.Keep(new ArrayMesh());
        const Mesh.ArrayFormat Shared = (Mesh.ArrayFormat)((ulong)Godot.Mesh.ArrayCustomFormat.Rgba8Unorm << (int)Godot.Mesh.ArrayFormat.FormatCustom0Shift
            | (ulong)Godot.Mesh.ArrayCustomFormat.Rgba8Unorm << (int)Godot.Mesh.ArrayFormat.FormatCustom1Shift
            | (ulong)Godot.Mesh.ArrayCustomFormat.Rgba8Unorm << (int)Godot.Mesh.ArrayFormat.FormatCustom2Shift
            | (ulong)Godot.Mesh.ArrayCustomFormat.Rgba8Unorm << (int)Godot.Mesh.ArrayFormat.FormatCustom3Shift);
        mesh.AddTriangles(arrays, Shared);
        mesh.SurfaceSetMaterial(0, material);
        return mesh;
    }

    internal Vector3[] Normals()
    {
        var normals = new Vector3[_points.Count];
        for (var corner = 0; corner < _corners.Count; corner += 3)
        {
            var (a, b, c) = (_corners[corner], _corners[corner + 1], _corners[corner + 2]);
            // Its length is twice the area, so large triangles count for more.
            var normal = (_points[c] - _points[a]).Cross(_points[b] - _points[a]);
            normals[a] += normal;
            normals[b] += normal;
            normals[c] += normal;
        }
        for (var point = 0; point < normals.Length; point++) normals[point] = normals[point].LengthSquared() > 0 ? normals[point].Normalized() : Vector3.Up;
        return normals;
    }

    private byte[] Shares(Func<TacticsSoil, Vector4> part)
    {
        var bytes = new byte[_soils.Count * 4];
        for (var point = 0; point < _soils.Count; point++)
        {
            var shares = part(_soils[point]);
            for (var share = 0; share < 4; share++) bytes[point * 4 + share] = (byte)MathF.Round(Math.Clamp(shares[share], 0, 1) * 255);
        }
        return bytes;
    }
}
