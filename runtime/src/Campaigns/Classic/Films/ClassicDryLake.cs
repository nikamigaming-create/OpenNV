using Godot;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Films;

/// <summary>
/// A lake that dried out long ago: broken crust as far as one sees, dead shrubs on it, and rock towers in the haze.
/// The eye stands over its middle and looks along -Z.
/// </summary>
internal sealed partial class ClassicDryLake(ClassicFilmSet set) : Node3D
{
    private const float Tile = 5, Behind = -5, NearRow = .13f, Widens = 1.036f;
    private const int Rows = 172, Columns = 260;

    // Those near the eye frame the way; where they stand is chosen by eye. The others only make the plain wide.
    private static readonly (string Model, Vector2 At, float Turn, float Size)[] Shrubs =
    [
        ("shrub_low", new(-2.3f, -4.7f), 2.6f, 1.0f), ("shrub_broad", new(-4.1f, -6.6f), .4f, 1.15f), ("shrub_tall", new(2.7f, -4.6f), .9f, 1.15f), ("shrub_broad", new(4.9f, -7.4f), 2.2f, 1.2f),
        ("shrub_low", new(4.6f, -15), 1.1f, .8f), ("shrub_tall", new(-7.6f, -17), .3f, .9f), ("shrub_broad", new(9.8f, -24), 4, .9f), ("shrub_low", new(-13, -29), 5, 1),
        ("shrub_broad", new(-3.6f, -38), 1.9f, .8f), ("shrub_low", new(16, -43), 2.4f, 1.1f), ("shrub_broad", new(-22, -52), 3.3f, 1), ("shrub_low", new(7, -61), .8f, 1),
        ("shrub_broad", new(27, -74), 5.1f, 1.1f), ("shrub_low", new(-12, -83), 1.5f, 1.2f), ("shrub_broad", new(-41, -96), 2.8f, 1.2f), ("shrub_broad", new(14, -110), .2f, 1.2f),
    ];

    private static readonly (string Model, Vector2 At, float Turn, Vector3 Size)[] Towers =
    [
        ("tower_spire", new(-235, -1180), .4f, Vector3.One), ("tower_pair", new(330, -1240), 0, new(1, .95f, 1)), ("tower_table", new(560, -1330), .5f, new(1.2f, 1.1f, 1)),
        ("tower_table", new(-560, -1420), 2, new(2.6f, .8f, 1)), ("tower_table", new(-60, -1500), .9f, new(2.8f, .75f, 1)), ("tower_table", new(150, -1460), 3.4f, new(2.2f, .6f, 1)), ("tower_pair", new(880, -1380), 1, new(1.6f, .7f, 1)),
        ("tower_table", new(-1020, -1450), 1.2f, new(2.8f, .7f, 1)), ("tower_spire", new(1240, -1500), 2, new(1.5f, .6f, 1)),
    ];

    private readonly FastNoiseLite _swells = NativeHold.Keep(new FastNoiseLite { Seed = 11, Frequency = .035f, FractalOctaves = 2 });
    private readonly FastNoiseLite _lumps = NativeHold.Keep(new FastNoiseLite { Seed = 5, Frequency = .42f, FractalOctaves = 4 });

    public override void _Ready()
    {
        var pieces = set.Own("film_dry_lake");
        var crust = pieces.GetNode<MeshInstance3D>("crust");
        AddChild(Ground((BaseMaterial3D)crust.GetActiveMaterial(0)));
        foreach (var (model, at, turn, size) in Shrubs) Put(pieces.GetNode<Node3D>(model), Foot(new(at.X, 0, at.Y)), turn, Vector3.One * size);
        foreach (var (model, at, turn, size) in Towers) Put(pieces.GetNode<Node3D>(model), new(at.X, -6, at.Y), turn, size);
        pieces.QueueFree();
    }

    /// <summary>The ground below or above a place.</summary>
    internal Vector3 Foot(Vector3 at) => new(at.X, .55f * _swells.GetNoise2D(at.X, at.Z) - .55f * _swells.GetNoise2D(0, 0) + .10f * _lumps.GetNoise2D(at.X, at.Z), at.Z);

    private void Put(Node3D model, Vector3 at, float turn, Vector3 size)
    {
        var made = (Node3D)model.Duplicate();
        made.Transform = new(new Basis(Vector3.Up, turn) * Basis.FromScale(size), at);
        AddChild(made);
    }

    // The rows and columns of the net lie closer together the nearer they are to the eye.
    private MeshInstance3D Ground(BaseMaterial3D crust)
    {
        var made = new SurfaceTool();
        made.Begin(Mesh.PrimitiveType.Triangles);
        for (int row = 0, corner = 0; row < Rows; row++)
        {
            var far = Behind + NearRow * (MathF.Pow(Widens, row) - 1) / (Widens - 1);
            var half = 5 + 1.15f * Math.Max(0, far);
            for (var column = 0; column < Columns; column++, corner++)
            {
                var at = Foot(new(half * (2f * column / (Columns - 1) - 1), 0, -far));
                var patch = .80f + .42f * _swells.GetNoise2D(at.X * 5 + 90, at.Z * 9) + .30f * _lumps.GetNoise2D(at.X * .5f, at.Z * .9f + 40);
                made.SetColor(new(patch, patch * .97f, patch * .93f));
                made.SetUV(new Vector2(at.X, at.Z) / Tile);
                made.AddVertex(at);
                if (row == 0 || column == 0) continue;
                var (left, before, slant) = (corner - 1, corner - Columns, corner - Columns - 1);
                foreach (var index in new[] { slant, left, corner, slant, corner, before }) made.AddIndex(index);
            }
        }
        made.GenerateNormals();
        made.GenerateTangents();
        var look = (BaseMaterial3D)crust.Duplicate();
        (look.VertexColorUseAsAlbedo, look.CullMode, look.NormalScale, look.TextureFilter) = (true, BaseMaterial3D.CullModeEnum.Disabled, 1, BaseMaterial3D.TextureFilterEnum.LinearWithMipmapsAnisotropic);
        made.SetMaterial(NativeHold.Keep(look));
        return new() { Mesh = NativeHold.Keep(made.Commit()) };
    }
}
