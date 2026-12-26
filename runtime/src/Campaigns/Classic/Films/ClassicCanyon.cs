using Godot;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Films;

/// <summary>Bare eroded rock, made from ridges of noise: as a range of mountains or, set upright, as a cliff.</summary>
internal static class ClassicCanyon
{
    private const int Steps = 260;

    /// <param name="wide">The side of the square of land, in metres.</param>
    /// <param name="height">Shapes the land: the place from -1 to 1 on both ways, and the ridges there from 0 to 1, become a height in metres.</param>
    internal static MeshInstance3D Rock(float wide, int seed, float ridges, Func<Vector2, float, float> height)
    {
        using var noise = new FastNoiseLite
        {
            Seed = seed,
            NoiseType = FastNoiseLite.NoiseTypeEnum.SimplexSmooth,
            FractalType = FastNoiseLite.FractalTypeEnum.Ridged,
            FractalOctaves = 6,
            FractalGain = .52f,
            Frequency = ridges / wide,
        };
        var points = new Vector3[(Steps + 1) * (Steps + 1)];
        for (var row = 0; row <= Steps; row++)
            for (var column = 0; column <= Steps; column++)
            {
                var at = new Vector2(column, row) * 2 / Steps - Vector2.One;
                var place = at * wide / 2;
                points[row * (Steps + 1) + column] = new(place.X, height(at, noise.GetNoise2D(place.X, place.Y) * .5f + .5f), place.Y);
            }
        var arrays = new Godot.Collections.Array();
        arrays.Resize((int)Mesh.ArrayType.Max);
        arrays[(int)Mesh.ArrayType.Vertex] = points;
        arrays[(int)Mesh.ArrayType.Normal] = Normals(points);
        arrays[(int)Mesh.ArrayType.Index] = Triangles();
        var mesh = NativeHold.Keep(new ArrayMesh());
        mesh.AddSurfaceFromArrays(Mesh.PrimitiveType.Triangles, arrays);
        mesh.SurfaceSetMaterial(0, Stone(wide));
        return new() { Mesh = mesh };
    }

    private static Vector3[] Normals(Vector3[] points)
    {
        var normals = new Vector3[points.Length];
        for (var row = 0; row <= Steps; row++)
            for (var column = 0; column <= Steps; column++)
            {
                var across = Point(row, column + 1) - Point(row, column - 1);
                var along = Point(row + 1, column) - Point(row - 1, column);
                normals[row * (Steps + 1) + column] = along.Cross(across).Normalized();
            }
        return normals;

        Vector3 Point(int row, int column) => points[Math.Clamp(row, 0, Steps) * (Steps + 1) + Math.Clamp(column, 0, Steps)];
    }

    private static int[] Triangles()
    {
        var corners = new List<int>(Steps * Steps * 6);
        for (var row = 0; row < Steps; row++)
            for (var column = 0; column < Steps; column++)
            {
                var first = row * (Steps + 1) + column;
                corners.AddRange([first, first + 1, first + Steps + 1, first + 1, first + Steps + 2, first + Steps + 1]);
            }
        return [.. corners];
    }

    private static StandardMaterial3D Stone(float wide)
    {
        var grain = NativeHold.Keep(new NoiseTexture2D
        {
            Width = 512,
            Height = 512,
            Seamless = true,
            AsNormalMap = true,
            BumpStrength = 9,
            Noise = NativeHold.Keep(new FastNoiseLite { Frequency = .02f, FractalOctaves = 5 }),
        });
        return NativeHold.Keep(new StandardMaterial3D
        {
            AlbedoColor = new("8c8781"),
            Roughness = 1,
            MetallicSpecular = .1f,
            NormalEnabled = true,
            NormalTexture = grain,
            Uv1Triplanar = true,
            Uv1Scale = Vector3.One * 24 / wide,
        });
    }
}
