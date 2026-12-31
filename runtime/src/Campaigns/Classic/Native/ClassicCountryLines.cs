using Godot;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>
/// The poles beside the roads and the pylons across the country, with what is left of their wires. Every one of them follows from the spot it
/// stands at: some lean, some have fallen, and a wire hangs only between two that stand.
/// </summary>
internal sealed partial class ClassicCountryLines : Node3D
{
    /// <summary>A kind of mast: how far apart they stand, how deep they are sunk, and where their wires are held.</summary>
    private sealed record Mast(string Model, float Every, float Foot, Vector3[] Holds, float Sag, float Lost);

    private static readonly Mast Pole = new("meshes/architecture/urban/streetdressing/utilitypolewsingle01.nif", 42, 0, [new(-.85f, 7.3f, 0), new(.85f, 7.3f, 0)], 1.1f, .22f);
    private static readonly Mast Pylon = new("meshes/architecture/wasteland/electricitypylon01.nif", 118, 13.6f, [new(0, 7.1f, -5.3f), new(0, 7.1f, 5.3f)], 5.5f, .12f);
    // Beside a road, so far from its middle.
    private const float Verge = 9;
    // So many spans are drawn in one go.
    private const int Spans = 16;
    private const int Bends = 12;

    private sealed record Standing(Transform3D Place, Vector2 At, bool Whole);
    private readonly HashSet<Vector2I> _feet = [];
    private ClassicCountryMap _map = null!;
    private ShaderMaterial _wire = null!;

    internal void Configure(ClassicCountryMap map, ClassicOwnedWorldAssets assets, ClassicPowerLine[] lines)
    {
        Name = "ClassicCountryLines";
        _map = map;
        _wire = NativeHold.Keep(new ShaderMaterial { Shader = NativeHold.Keep(new Shader { Code = WireProgram }) });
        var pole = new ClassicCountryModel(assets.Parts(Pole.Model, plant: false));
        var pylon = new ClassicCountryModel(assets.Parts(Pylon.Model, plant: false));
        for (var road = 0; road < map.Roads.Count; road++) Raise(Pole, pole, new(map.Roads[road]), road % 2 == 0 ? Verge : -Verge, road);
        for (var line = 0; line < lines.Length; line++) Raise(Pylon, pylon, new(lines[line].Way.Select(spot => new Vector2(spot[0], spot[1]))), 0, 100 + line);
    }

    /// <summary>Whether a mast stands where somebody wants to walk.</summary>
    internal bool Blocks(Vector2 at) => _feet.Contains(Foot(ClassicCountryMap.Ground(at)));
    private static Vector2I Foot(Vector2 ground) => (Vector2I)(ground / .6f).Round();

    private void Raise(Mast mast, ClassicCountryModel model, ClassicCountryWalk walk, float aside, int seed)
    {
        var masts = new List<Standing?>();
        for (var step = 0; step * mast.Every < walk.Length; step++) masts.Add(Stand(mast, walk, step * mast.Every, aside, seed * 1000 + step));
        for (var first = 0; first < masts.Count; first += Spans)
        {
            var some = masts.Skip(first).Take(Spans).OfType<Standing>().ToArray();
            if (some.Length > 0) AddChild(Crowd(model, some));
            if (Wires(mast, [.. masts.Skip(first).Take(Spans + 1)]) is { } wires) AddChild(wires);
        }
    }

    private Standing? Stand(Mast mast, ClassicCountryWalk walk, float far, float aside, int seed)
    {
        float Dice(int number) => ClassicCountryMap.Hash(seed, number, 67);
        var right = walk.Right(far);
        var ground = walk.At(far) + right * aside;
        var at = ClassicCountryMap.Map(ground);
        if (!_map.Dry(at) || !_map.ClearOfRoad(at, mast == Pole ? .5f : 3) || _map.Places.Any(place => ClassicCountryMap.Outside(place, at) < 14) || _map.Sites.Any(site => site.Holds(at, 1.5f))) return null;
        var foot = _map.HeightAt(at);
        var whole = Dice(0) >= mast.Lost;
        var lean = whole ? .035f : Dice(1) < .5f ? .3f : 1.45f;
        var turn = Mathf.Atan2(-right.Y, right.X) + (mast == Pylon ? Mathf.Pi / 2 : 0);
        var way = Vector2.FromAngle(Dice(2) * Mathf.Tau);
        var tilt = new Basis(new Vector3(way.Y, 0, -way.X), lean * (.4f + .6f * Dice(3)));
        var basis = tilt * new Basis(Vector3.Up, turn);
        _feet.Add(Foot(ground));
        return new(new(basis, new Vector3(ground.X, foot, ground.Y) + basis * new Vector3(0, mast.Foot, 0)), at, whole);
    }

    private static MultiMeshInstance3D Crowd(ClassicCountryModel model, Standing[] masts)
    {
        var crowd = NativeHold.Keep(new MultiMesh { TransformFormat = MultiMesh.TransformFormatEnum.Transform3D, Mesh = model.Shape, InstanceCount = masts.Length });
        for (var mast = 0; mast < masts.Length; mast++) crowd.SetInstanceTransform(mast, masts[mast].Place);
        return new() { Multimesh = crowd, Layers = ClassicWorldPreview.PresentationLayer };
    }

    private MeshInstance3D? Wires(Mast mast, Standing?[] masts)
    {
        var (points, ways, sides, order) = (new List<Vector3>(), new List<Vector3>(), new List<Vector2>(), new List<int>());
        for (var span = 0; span + 1 < masts.Length; span++)
        {
            if (masts[span] is not { Whole: true } from || masts[span + 1] is not { Whole: true } to) continue;
            foreach (var hold in mast.Holds) Hang(from.Place * hold, to.Place * hold, mast.Sag);
        }
        if (points.Count == 0) return null;
        using var arrays = new Godot.Collections.Array();
        arrays.Resize((int)Mesh.ArrayType.Max);
        (arrays[(int)Mesh.ArrayType.Vertex], arrays[(int)Mesh.ArrayType.Normal]) = (points.ToArray(), ways.ToArray());
        (arrays[(int)Mesh.ArrayType.TexUV], arrays[(int)Mesh.ArrayType.Index]) = (sides.ToArray(), order.ToArray());
        var mesh = NativeHold.Keep(new ArrayMesh());
        mesh.AddTriangles(arrays);
        return new() { Mesh = mesh, MaterialOverride = _wire, CastShadow = GeometryInstance3D.ShadowCastingSetting.Off, Layers = ClassicWorldPreview.PresentationLayer };

        void Hang(Vector3 one, Vector3 other, float sag)
        {
            for (var bend = 0; bend <= Bends; bend++)
            {
                var share = bend / (float)Bends;
                var drop = 4 * share * (1 - share) * sag;
                var way = (other - one + Vector3.Down * (4 * (1 - 2 * share) * sag)).Normalized();
                foreach (var side in new[] { -1f, 1 })
                {
                    points.Add(one.Lerp(other, share) + Vector3.Down * drop);
                    ways.Add(way);
                    sides.Add(new(side, 0));
                }
                if (bend == Bends) continue;
                var at = points.Count - 2;
                order.AddRange([at, at + 1, at + 2, at + 1, at + 3, at + 2]);
            }
        }
    }

    // A wire is a ribbon that always faces whoever looks. It never gets finer than a dot of the screen; it only grows fainter.
    private const string WireProgram = """
        shader_type spatial;
        render_mode unshaded, cull_disabled, depth_draw_never, shadows_disabled;
        varying float seen;
        void vertex() {
            vec3 at = (MODELVIEW_MATRIX * vec4(VERTEX, 1.)).xyz, way = normalize((MODELVIEW_MATRIX * vec4(NORMAL, 0.)).xyz);
            float far = length(at), thick = .014, finest = far / (PROJECTION_MATRIX[1][1] * VIEWPORT_SIZE.y); float half_wide = max(thick, finest); seen = clamp(thick / half_wide * 1.6, 0., 1.);
            at += normalize(cross(way, at)) * UV.x * half_wide; POSITION = PROJECTION_MATRIX * vec4(at, 1.);
        }
        void fragment() { ALBEDO = vec3(.045, .042, .04); ALPHA = seen * exp(-length(VERTEX) / 1400.); }
        """;
}
