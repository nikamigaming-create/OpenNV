using System.Numerics;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Content;

/// <summary>
/// A mission in the land. Its place is in metres east and south on the map; what stands in it keeps to the axes of the scene, which the
/// map is turned against. The height reference is the mission's own datum, not the average of roofs, gantries and tunnel floors.
/// </summary>
internal sealed record TacticsDistrict(TacticsNode Node, Vector2 Centre, Vector2 Half, Vector3 Datum, TacticsPlaceSurvey Survey, float Level)
{
    internal static TacticsDistrict Of(TacticsNode node, TacticsPlaceSurvey survey, Vector3 datum) =>
        new(node, TacticsProvince.Project(survey.Place), new Vector2(survey.Across, survey.Along) * TacticsPoint.Metres / 2, datum, survey, 0);

    // The hillock over the door of a place beneath the land, from its middle to its foot.
    private const float Hillock = 10;

    /// <summary>Whether only its door shows on the land, and the place itself lies below.</summary>
    internal bool IsBeneath => Survey.IsBeneath;

    /// <summary>What it takes up on the land, from its middle to its edges.</summary>
    internal Vector2 Yard => IsBeneath ? new(Hillock) : Half;

    /// <summary>Where its ways in lie on the land: at its edges, or its door in the middle.</summary>
    internal IEnumerable<Vector2> Doors => IsBeneath ? [Centre] : Survey.Ways.Select(way => Centre + TacticsProvince.ToMap(Edge(way)));

    /// <summary>The way out of the place at one of its doors.</summary>
    internal Vector2 Outward(int door) => IsBeneath ? Vector2.Zero : TacticsProvince.ToMap(Away(Survey.Ways[door].Side));

    /// <summary>From the mission's own metres to those of the land's scene.</summary>
    internal Vector3 World(Vector3 local)
    {
        var middle = TacticsProvince.ToScene(Centre);
        return local - Datum + new Vector3(middle.X, Level, middle.Y);
    }

    internal Vector3 Local(Vector3 world)
    {
        var middle = TacticsProvince.ToScene(Centre);
        return world + Datum - new Vector3(middle.X, Level, middle.Y);
    }

    /// <summary>How far a point of the map is outside of it. Inside the number is negative.</summary>
    internal float Distance(Vector2 point)
    {
        Vector2 delta = Vector2.Abs(TacticsProvince.ToScene(point - Centre)) - Yard;
        return Vector2.Max(delta, Vector2.Zero).Length() + Math.Min(0, Math.Max(delta.X, delta.Y));
    }

    // The north of a mission is where its Z ends, and that points against the Z of the scene.
    private static Vector2 Away(TacticsSide side) => side switch
    {
        TacticsSide.East => Vector2.UnitX,
        TacticsSide.North => -Vector2.UnitY,
        TacticsSide.South => Vector2.UnitY,
        _ => -Vector2.UnitX,
    };

    private Vector2 Edge(TacticsWay way)
    {
        var at = way.At * TacticsPoint.Metres;
        var along = way.Side is TacticsSide.North or TacticsSide.South ? new Vector2(at - Half.X, 0) : new(0, Half.Y - at);
        return Away(way.Side) * Half + along;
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
/// Units per map dot and vertical relief are choices of this adaptation, not original game data. At three
/// metres to a dot a dot is one cell of the lands of Fallout and Fallout 2, the way across the country is
/// shortened about as much as theirs, and every place of the campaign has room where the game puts it.
/// Terrain is sampled globally so independently requested pieces share the same boundary.
/// </summary>
internal sealed class TacticsProvince
{
    internal const int Scale = 3;
    // Missions keep to the axes of the scene, and the map lies turned under them, as those of Fallout and Fallout 2 do.
    private static readonly Vector2 East = new(.8660254f, .5f), South = new(-.5f, .8660254f);
    private static readonly Vector2[] Around = [new(1, 0), new(1, 1), new(0, 1), new(-1, 1), new(-1, 0), new(-1, -1), new(0, -1), new(1, -1)];
    // So far round a place the land comes up or down to it. No two places are nearer to each other.
    private const float Blend = 60;
    // People settle where the land is gentle. So far round a place it already keeps near to the height of it, and that much of the way.
    private const float Calm = 300, Calmed = .8f;
    // The doors of a place lie on its edge, and a road may touch them.
    private const float Edge = .5f;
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
            var survey = TacticsSurvey.Of(node.File);
            if (node.Place != survey.Place || map.To.X - map.From.X != survey.Across || map.To.Z - map.From.Z != survey.Along)
                throw new InvalidDataException($"{node.File} is not the mission that was surveyed.");
            var datum = new Vector3(map.From.X + map.To.X, survey.Ground * 2, -map.From.Z - map.To.Z) * TacticsPoint.Metres / 2;
            return TacticsDistrict.Of(node, survey, datum);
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
            var edge = Around.Select(way => place.Centre + ToMap(place.Yard * way)).ToArray();
            if (place.Half.X <= 0 || place.Half.Y <= 0 || !edge.All(Contains))
                throw new InvalidDataException($"Mission {place.Node.File} extends beyond the map.");
            var level = MathF.Round(MathF.Max(3, Raw(place.Centre).Height) * 8) / 8;
            return place with { Level = level };
        })];
        for (int i = 0; i < Places.Length; i++)
            for (int j = 0; j < i; j++)
            {
                var gap = Vector2.Abs(ToScene(Places[i].Centre - Places[j].Centre)) - Places[i].Yard - Places[j].Yard;
                if (gap.X <= Blend && gap.Y <= Blend) throw new InvalidDataException($"Overlapping campaign plots {Places[i].Node.File} and {Places[j].Node.File}");
            }
        _nearby = new TacticsDistrict[Squares][];
        for (int i = 0; i < Squares; i++)
        {
            var centre = new Vector2(i % columns + .5f, i / columns + .5f) * _span;
            _nearby[i] = [.. Places.Where(place => place.Distance(centre) <= Calm + _span * .708f)];
        }
    }

    internal static Vector2 Project(TacticsPlaceOnMap place) => new(place.X * Scale, place.Y * Scale);
    internal static TacticsPlaceOnMap Locate(Vector2 metres) => new(metres.X / Scale, metres.Y / Scale);
    /// <summary>From metres east and south on the map to metres along the axes of the scene, which missions keep to.</summary>
    internal static Vector2 ToScene(Vector2 map) => East * map.X + South * map.Y;
    internal static Vector2 ToMap(Vector2 scene) => new(Vector2.Dot(East, scene), Vector2.Dot(South, scene));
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
        var places = _nearby[Square(point)];
        if (places.Length == 0) return sample;
        var calm = Settled(point, sample.Height, places, Calm, Calmed);
        return sample with { Height = Settled(point, calm, places, Blend, 1) };
    }

    /// <summary>A height drawn towards that of the places round it. Between two of them the land goes from the height of one to that of the other.</summary>
    private static float Settled(Vector2 point, float height, TacticsDistrict[] places, float reach, float most)
    {
        // A short shoulder leaves room for a transition from the source mission to open land.
        const float Shoulder = 4;
        float strongest = 0, sum = 0, level = 0;
        foreach (var place in places)
        {
            float near = 1 - Ease((place.Distance(point) - Shoulder) / (reach - Shoulder));
            strongest = Math.Max(strongest, near);
            sum += near;
            level += near * place.Level;
        }
        return sum > 0 ? float.Lerp(height, level / sum, strongest * most) : height;
    }

    /// <summary>Whether a point lies in a place, where its own ground is and no road of the land goes.</summary>
    internal bool IsTaken(Vector2 point) => Contains(point) && _nearby[Square(point)].Any(place => !place.IsBeneath && place.Distance(point) < -Edge);

    /// <summary>Whether a road can go straight from one point to another: on dry ground, not too steep and past every place.</summary>
    internal bool IsPassable(Vector2 from, Vector2 to, out float steepest) => IsClear(from, to, throughPlaces: false, out steepest);

    internal bool IsPassable(Vector2 from, Vector2 to) => IsPassable(from, to, out _);

    internal bool IsClear(Vector2 from, Vector2 to, bool throughPlaces, out float steepest)
    {
        steepest = 0;
        if (!Contains(from) || !Contains(to)) return false;
        float run = Vector2.Distance(from, to);
        int slices = Math.Max(1, (int)MathF.Ceiling(run / 2.5f));
        float last = Sample(from).Height;
        if (last < TacticsRoads.WaterMargin) return false;
        for (int i = 1; i <= slices; i++)
        {
            var point = Vector2.Lerp(from, to, (float)i / slices);
            float height = Sample(point).Height;
            steepest = MathF.Max(steepest, MathF.Abs(height - last) * slices / MathF.Max(run, .001f));
            if (height < TacticsRoads.WaterMargin || steepest > TacticsRoads.GradeLimit || !throughPlaces && IsTaken(point)) return false;
            last = height;
        }
        return true;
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
