using System.Numerics;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Content;

/// <summary>A mission in the shared east/south coordinates of the Midwest. The height reference is
/// the mission's own datum, not the average of roofs, gantries and tunnel floors.</summary>
internal sealed record TacticsDistrict(TacticsNode Node, Vector2 Centre, Vector2 Half, Vector3 Datum, bool Outdoors, float Level)
{
    internal Vector3 World(Vector3 local) =>
        local - Datum + new Vector3(Centre.X, Level, Centre.Y);

    internal Vector3 Local(Vector3 world) =>
        world + Datum - new Vector3(Centre.X, Level, Centre.Y);

    internal float Distance(Vector2 point)
    {
        Vector2 delta = Vector2.Abs(point - Centre) - Half;
        return Vector2.Max(delta, Vector2.Zero).Length() + Math.Min(0, Math.Max(delta.X, delta.Y));
    }
}

/// <summary>Physical characteristics measured on the campaign's possible encounter maps.</summary>
internal readonly record struct TacticsDistrictKind(float Rough, float Snow, float Paved, float Cover)
{
    internal static TacticsDistrictKind Measure(TacticsMap map)
    {
        int floor = 0, snow = 0, paved = 0, cover = 0;
        var levels = new List<int>();
        foreach (var piece in map.Placements)
        {
            var tile = map.Shapes[piece.Tile];
            if ((piece.Traits & TacticsTraits.Invisible) != 0 || (tile.Traits & TacticsTraits.Nothing) != 0) continue;
            var area = checked((piece.To.X - piece.From.X) * (piece.To.Z - piece.From.Z));
            if (tile.Kind == TacticsTileKind.Floor)
            {
                floor = checked(floor + area);
                if (tile.Matter == TacticsMatter.Snow) snow += area;
                if (tile.Matter is TacticsMatter.Stone or TacticsMatter.Metal) paved += area;
                if (tile.Matter is TacticsMatter.Earth or TacticsMatter.Snow) levels.Add(piece.To.Y);
            }
            else if (tile.Kind is TacticsTileKind.Wall or TacticsTileKind.Object) cover += area;
        }
        if (floor == 0) throw new InvalidDataException("A Tactics landscape contains no visible floor.");
        levels.Sort();
        float range = levels.Count < 2 ? 0 : (levels[(levels.Count - 1) * 19 / 20] - levels[(levels.Count - 1) / 20]) * TacticsPoint.Metres;
        return new(Math.Clamp(range / 9, 0, 1), (float)snow / floor, (float)paved / floor, Math.Min(1, (float)cover / floor));
    }

    internal Vector4 Values => new(Rough, Snow, Paved, Cover);
}

/// <summary>
/// One continuous, authored landscape for travel between the original missions. The coordinates,
/// encounter weights, materials, map bounds and coastline image come from the installed campaign.
/// Units per map dot and vertical relief are choices of this adaptation, not original game data.
/// Terrain is sampled globally so independently requested pieces share the same boundary.
/// </summary>
internal sealed class TacticsProvince
{
    internal const int Scale = 5;
    private const float Blend = 72;
    private readonly TacticsHighlands _land;
    private readonly Vector4[] _regions;
    private readonly int _columns, _rows;
    private readonly float _span;
    private readonly TacticsDistrict[][] _nearby;
    internal int Width { get; }
    internal int Depth { get; }
    internal TacticsDistrict[] Places { get; }
    internal int Unweighted { get; }
    internal int Squares => _regions.Length;

    internal static TacticsProvince Read(TacticsInstall install, TacticsCampaignContent chart)
    {
        var picture = chart.File.Ground;
        TacticsMap Map(string file) => TacticsMission.Read(install.Read(file), file).Map;
        var kinds = chart.File.Landscapes.Select(file => TacticsDistrictKind.Measure(Map(file))).ToArray();
        var plots = chart.Nodes.Where(node => node.Place is not null).Select(node =>
        {
            var map = Map(node.File);
            const float half = TacticsPoint.Metres / 2;
            var extent = new Vector2(map.To.X - map.From.X, map.To.Z - map.From.Z) * half;
            var datum = new Vector3(map.From.X + map.To.X, map.From.Y * 2, -map.From.Z - map.To.Z) * half;
            return new TacticsDistrict(node, Project(node.Place!.Value), extent, datum, new TacticsGround(map).UnderSky, 0);
        }).ToArray();
        var file = chart.File;
        return new(picture, file.Columns, file.Rows, file.SquareSide, file.Squares, kinds, plots);
    }

    internal TacticsProvince(TacticsCampaignMask picture, int columns, int rows, int side,
        IReadOnlyList<TacticsSquare> squares, IReadOnlyList<TacticsDistrictKind> kinds, TacticsDistrict[] places)
    {
        if (side <= 0 || columns <= 0 || rows <= 0 || squares.Count != checked(columns * rows))
            throw new InvalidDataException("The campaign grid is incomplete.");
        _land = new(picture);
        _columns = columns;
        _rows = rows;
        _span = checked(side * Scale);
        Width = checked(columns * side * Scale);
        Depth = checked(rows * side * Scale);
        _regions = new Vector4[squares.Count];
        var mean = kinds.Aggregate(Vector4.Zero, (sum, kind) => sum + kind.Values) / Math.Max(1, kinds.Count);
        for (int index = 0; index < squares.Count; index++)
        {
            var chances = squares[index].Landscapes;
            if (chances.Count != kinds.Count || chances.Any(chance => chance < 0))
                throw new InvalidDataException($"Invalid landscape table in Tactics square {index}.");
            var sum = chances.Sum();
            if (sum == 0)
            {
                // An empty encounter list is legal. It does not author a new encounter.
                Unweighted++;
                _regions[index] = mean;
                continue;
            }
            for (int kind = 0; kind < chances.Count; kind++) _regions[index] += kinds[kind].Values * ((float)chances[kind] / sum);
        }
        Places = [.. places.Select(place =>
        {
            if (!Contains(place.Centre - place.Half) || !Contains(place.Centre + place.Half) || place.Half.X <= 0 || place.Half.Y <= 0)
                throw new InvalidDataException($"Mission {place.Node.File} extends beyond the map.");
            var level = MathF.Round(MathF.Max(3, Raw(place.Centre).Height) * 8) / 8;
            return place with { Level = level };
        })];
        for (int i = 0; i < Places.Length; i++)
            for (int j = 0; j < i; j++)
            {
                var gap = Vector2.Abs(Places[i].Centre - Places[j].Centre) - Places[i].Half - Places[j].Half;
                if (gap.X <= 2 * Blend && gap.Y <= 2 * Blend) throw new InvalidDataException($"Overlapping campaign plots {Places[i].Node.File} and {Places[j].Node.File}");
            }
        _nearby = new TacticsDistrict[Squares][];
        for (int i = 0; i < Squares; i++)
        {
            var centre = new Vector2(i % columns + .5f, i / columns + .5f) * _span;
            _nearby[i] = [.. Places.Where(place => place.Distance(centre) <= Blend + _span * .708f)];
        }
    }

    internal static Vector2 Project(TacticsPlaceOnMap place) => new(place.X * Scale, place.Y * Scale);
    internal static TacticsPlaceOnMap Locate(Vector2 metres) => new(metres.X / Scale, metres.Y / Scale);
    internal bool Contains(Vector2 metres) => metres.X >= 0 && metres.Y >= 0 && metres.X <= Width && metres.Y <= Depth;

    private int Square(Vector2 point) =>
        Math.Min(_rows - 1, (int)(point.Y / _span)) * _columns + Math.Min(_columns - 1, (int)(point.X / _span));

    private Vector4 Region(Vector2 point)
    {
        var p = Vector2.Clamp(point / _span - new Vector2(.5f), Vector2.Zero, new(_columns - 1, _rows - 1));
        int i = (int)p.X, j = (int)p.Y;
        int a = i + j * _columns, b = i + Math.Min(j + 1, _rows - 1) * _columns;
        var dx = i + 1 == _columns ? 0 : 1;
        return Vector4.Lerp(Vector4.Lerp(_regions[a], _regions[a + dx], Ease(p.X - i)),
            Vector4.Lerp(_regions[b], _regions[b + dx], Ease(p.X - i)), Ease(p.Y - j));
    }

    internal readonly record struct Surface(float Height, float Snow, float Rough, float Paved, float Cover);

    internal Surface Sample(Vector2 point)
    {
        if (!Contains(point)) throw new ArgumentOutOfRangeException(nameof(point));
        var sample = Raw(point);
        foreach (var place in _nearby[Square(point)])
        {
            float distance = place.Outdoors ? place.Distance(point) : Vector2.Distance(place.Centre, point) - 10;
            if (distance >= Blend) continue;
            // A short shoulder leaves room for a transition from the source mission to open land.
            float reach = Ease((distance - 4) / (Blend - 4));
            return sample with { Height = float.Lerp(place.Level, sample.Height, reach) };
        }
        return sample;
    }

    private Surface Raw(Vector2 point)
    {
        float u = point.X / Width, v = point.Y / Depth;
        var (bed, high, coast) = _land.Sample(u, v);
        var soil = Region(point);
        var upland = (1 - soil.Z) * (.42f + .58f * soil.X);
        // Bend broad features around watersheds, then change azimuth on the finer
        // bands. Keeping one noise lattice made long rectangular terraces.
        static Vector2 Turn(Vector2 p) => new(.8f * p.X - .6f * p.Y, .6f * p.X + .8f * p.Y);
        var bend = new Vector2(Noise(point / 470, 72), Noise(point / 470, 561)) * 132;
        var inland = Turn(point + bend);
        var shelf = Turn(inland);
        var hills = Noise(inland / 681, 57) * 40 + Noise(shelf / 244, 173) * 18;
        float fold = .65f * Noise(shelf / 161, 853) + .3f * Noise(inland / 96, 235) + .05f * Noise(point / 47, 104);
        var crest = MathF.Max(0, 1 - 1.35f * MathF.Abs(fold));
        var ridge = crest * crest * (18 + high * 74) * (.5f + .5f * Noise(inland / 527, 904));
        var rise = Noise(inland / 53, 497) * 4.1f + Noise(shelf / 22, 39) * 1.34f + Noise(Turn(point) / 9, 42) * .37f;
        var riseAboveBed = high * 148 + (hills + ridge) * upland * (.67f + .33f * high) + rise * (.34f + upland);
        var level = bed + coast * MathF.Max(-9, riseAboveBed);
        return new(level, soil.Y, high * .7f + soil.X * .3f, soil.Z, soil.W);
    }

    private static float Ease(float t)
    {
        float f = Math.Clamp(t, 0, 1);
        return f * f * (3 - 2 * f);
    }

    private static float Noise(Vector2 point, uint seed)
    {
        static float Value(int a, int b, uint seed)
        {
            uint h = unchecked((uint)a * 0x9e3779b9 ^ (uint)b * 0x85ebca77 ^ seed);
            h ^= h >> 16;
            h = unchecked(h * 0x7feb352d);
            h ^= h >> 15;
            h = unchecked(h * 0x846ca68b);
            h ^= h >> 16;
            return h * (2f / uint.MaxValue) - 1;
        }
        int x = (int)MathF.Floor(point.X), y = (int)MathF.Floor(point.Y);
        float f = Ease(point.X - x);
        return float.Lerp(float.Lerp(Value(x, y, seed), Value(x + 1, y, seed), f),
            float.Lerp(Value(x, y + 1, seed), Value(x + 1, y + 1, seed), f), Ease(point.Y - y));
    }
}
