using Godot;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Tactics.Scenery;

/// <summary>What lies at a place of the land: how much of each stuff, and the colour it was painted in, as light.</summary>
internal struct TacticsSoil
{
    /// <summary>As many stuffs as one land can be made of.</summary>
    internal const int Most = 8;

    internal Vector4 First, Second;
    internal Vector3 Colour;

    internal static TacticsSoil Of(int stuff, Vector3 colour)
    {
        var soil = new TacticsSoil { Colour = colour };
        if (stuff < 4) soil.First[stuff] = 1;
        else soil.Second[stuff - 4] = 1;
        return soil;
    }

    internal static TacticsSoil Mixed(TacticsSoil one, TacticsSoil other, float share) => one * (1 - share) + other * share;

    public static TacticsSoil operator +(TacticsSoil a, TacticsSoil b) => new() { First = a.First + b.First, Second = a.Second + b.Second, Colour = a.Colour + b.Colour };
    public static TacticsSoil operator *(TacticsSoil soil, float share) => new() { First = soil.First * share, Second = soil.Second * share, Colour = soil.Colour * share };
}

/// <summary>Triangles of open ground, gathered away from the main thread. They share their corners, so the ground is smooth.</summary>
internal sealed class TacticsLandFabric
{
    private readonly List<Vector3> _points = [];
    private readonly List<TacticsSoil> _soils = [];
    private readonly List<int> _corners = [];

    internal int Count => _points.Count;
    internal Vector3 this[int point] => _points[point];
    internal TacticsSoil Soil(int point) => _soils[point];

    internal int Point(Vector3 point, TacticsSoil soil)
    {
        _points.Add(point);
        _soils.Add(soil);
        return _points.Count - 1;
    }

    /// <summary>Adds a square whose corners go round with the clock for whoever sees its front.</summary>
    internal void Square(int a, int b, int c, int d)
    {
        _corners.AddRange([a, b, c, a, c, d]);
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
        arrays[(int)Godot.Mesh.ArrayType.Index] = _corners.ToArray();
        var mesh = NativeHold.Keep(new ArrayMesh());
        const Mesh.ArrayFormat Shared = (Mesh.ArrayFormat)((ulong)Godot.Mesh.ArrayCustomFormat.Rgba8Unorm << (int)Godot.Mesh.ArrayFormat.FormatCustom0Shift
            | (ulong)Godot.Mesh.ArrayCustomFormat.Rgba8Unorm << (int)Godot.Mesh.ArrayFormat.FormatCustom1Shift);
        mesh.AddTriangles(arrays, Shared);
        mesh.SurfaceSetMaterial(0, material);
        return mesh;
    }

    private Vector3[] Normals()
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
