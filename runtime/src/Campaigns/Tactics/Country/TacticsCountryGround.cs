using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Tactics.Content;
using OpenNV.Runtime.Campaigns.Tactics.Play;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Country;

/// <summary>
/// A piece of the land of Tactics, one cell for each dot of the world map: the hills of the whole country, the roads in them, and the way the
/// ground comes up or down to the rims of the towns that stand here. Beyond the piece the country goes on as it is on the map.
/// </summary>
internal sealed class TacticsCountryGround : ClassicCountryTerrain
{
    /// <summary>How much lower this land counts heights than the country does, so that all its water lies at the level of the sea.</summary>
    internal const float Lowered = -Sea;
    /// <summary>So many metres round a town the ground goes over from its rim into the land.</summary>
    internal const float Seam = 24;
    /// <summary>The ground of a town and its seam cover the land there, which lies so much lower.</summary>
    private const float Beneath = 1.6f;
    private const int RoadReach = 16;

    private readonly TacticsProvince _province;
    private readonly Vector2I _corner;
    private readonly TacticsTown[] _towns;
    private readonly IReadOnlyList<TacticsLot> _lots;

    /// <summary>The dot of the map at which it begins.</summary>
    internal Vector2I Corner => _corner;

    /// <summary>The cells over which the ground of a town or its seam lies.</summary>
    internal bool[] Covered { get; }

    /// <param name="corner">The dot of the map at which it begins.</param>
    /// <param name="side">How many dots it goes on, to the east and to the south.</param>
    /// <param name="painted">The colours of the painted map there: red, green, blue and a fourth for each dot.</param>
    /// <param name="doors">The places that lie beneath the land here.</param>
    /// <param name="lots">What is kept level and free.</param>
    internal TacticsCountryGround(TacticsRoads roads, Vector2I corner, int side, byte[] painted, TacticsTown[] towns, IEnumerable<TacticsDistrict> doors, IReadOnlyList<TacticsLot> lots)
    {
        (_province, _corner, _towns, _lots, Width, Height, Colours) = (roads.Country, corner, towns, lots, side, side, painted);
        CheckTowns();
        var cells = side * side;
        if (painted.Length != cells * 4) throw new InvalidDataException("The painted map does not cover the land.");
        (Heights, Rugged, Road, Water, Washes, Hollow) = (new float[cells], new float[cells], new float[cells], new bool[cells], new float[cells], new float[cells]);
        Parallel.For(0, cells, cell =>
        {
            var surface = Sample(cell % side, cell / side);
            (Heights[cell], Rugged[cell]) = (surface.Height - Lowered, surface.Rough);
            Water[cell] = Heights[cell] < Sea;
        });
        Array.Fill(Road, RoadReach);
        var courses = roads.Links.Select(link => link.Course).Concat(roads.WaysOut.Select(way => way.Course)).Select(course => course.Select(Dot).ToArray()).ToArray();
        foreach (var course in courses) Pave(course);
        Covered = new bool[cells];
        var settled = new bool[cells];
        Parallel.For(0, cells, cell =>
        {
            var near = towns.Length == 0 ? float.PositiveInfinity : towns.Min(town => town.Distance(Ground(new(cell % side, cell / side))));
            (Covered[cell], settled[cell]) = (near < Seam, near < Seam + 2 * Metres);
        });
        foreach (var lot in lots) Level(lot, settled);
        ClassicRoadProfile.Grade(Width, Metres, Heights, Road, settled);
        Places = [.. doors.Select(DoorOf)];
        foreach (var door in Places) Open(door, courses);
    }

    // Each has its rim to itself, so that a seam never has to reach two heights at once.
    private void CheckTowns()
    {
        foreach (var (one, other) in from one in _towns from other in _towns where one != other select (one.Field, other.Field))
        {
            var apart = (one.Position - other.End).Max(other.Position - one.End).Max(Vector2.Zero).Length();
            if (apart < Seam) throw new InvalidDataException($"Two towns stand {apart:0.0} metres apart, and no ground fits between them.");
        }
    }

    private ClassicCountryPlace DoorOf(TacticsDistrict district)
    {
        var at = Dot(district.Centre);
        return new(0, district.Survey.Mission, at, []) { Under = true, Level = Heights[Index((int)MathF.Round(at.X), (int)MathF.Round(at.Y))] };
    }

    /// <summary>The spot of this land that a point of the map lies at, whose metres go east and south.</summary>
    internal Vector2 Dot(System.Numerics.Vector2 metres) => new Vector2(metres.X, metres.Y) / TacticsProvince.Scale - _corner;

    /// <summary>Where on the world map a place of this land lies.</summary>
    internal TacticsPlaceOnMap Located(Vector2 ground)
    {
        var dot = Map(ground) + _corner;
        return new(dot.X, dot.Y);
    }

    private TacticsProvince.Surface Sample(int x, int y)
    {
        var metres = new System.Numerics.Vector2(_corner.X + x, _corner.Y + y) * TacticsProvince.Scale;
        return _province.Sample(System.Numerics.Vector2.Clamp(metres, System.Numerics.Vector2.Zero, new(_province.Width, _province.Depth)));
    }

    private void Pave(Vector2[] course)
    {
        foreach (var (from, to) in course.Zip(course.Skip(1)))
        {
            var along = to - from;
            var (low, high) = (from.Min(to) - Vector2.One * RoadReach, from.Max(to) + Vector2.One * RoadReach);
            for (var y = Math.Max(0, (int)low.Y); y <= Math.Min(Height - 1, high.Y); y++)
                for (var x = Math.Max(0, (int)low.X); x <= Math.Min(Width - 1, high.X); x++)
                {
                    var spot = new Vector2(x, y);
                    var share = along.LengthSquared() > 0 ? Math.Clamp((spot - from).Dot(along) / along.LengthSquared(), 0, 1) : 0;
                    Road[y * Width + x] = Math.Min(Road[y * Width + x], spot.DistanceTo(from + along * share));
                }
        }
    }

    /// <summary>Lays a lot at the height its ground has on the whole, before the road beside it is graded.</summary>
    private void Level(TacticsLot lot, bool[] settled)
    {
        // The ground bends between cells, so that those next to the lot have to be level too.
        const float Rim = 1.5f * Metres;
        var near = Enumerable.Range(0, Heights.Length).AsParallel().AsOrdered()
            .Select(cell => (Cell: cell, Metres: lot.Distance(Ground(new(cell % Width, cell / Width)), _corner))).Where(spot => spot.Metres < Rim + TacticsLot.Apron).ToArray();
        var level = near.Where(spot => spot.Metres == 0).Average(spot => Heights[spot.Cell]);
        foreach (var (cell, metres) in near)
        {
            var share = 1 - Mathf.SmoothStep(Rim, Rim + TacticsLot.Apron, metres);
            Heights[cell] = Mathf.Lerp(Heights[cell], level, share);
            Rugged[cell] *= 1 - share;
            settled[cell] |= metres <= Rim;
        }
    }

    private bool IsWithin(int x, int y) => x >= 0 && y >= 0 && x < Width && y < Height;

    /// <summary>The land as it is drawn. Under the towns and their seams it only has to stay out of sight.</summary>
    internal override float Cell(int x, int y)
    {
        var height = Bare(x, y);
        return IsWithin(x, y) && Covered[y * Width + x] ? height - Beneath : height;
    }

    private float Bare(int x, int y) => IsWithin(x, y) ? Heights[y * Width + x] : Sample(x, y).Height - Lowered;

    /// <summary>The land as if no town stood there.</summary>
    private float BareAt(Vector2 at)
    {
        int x = Mathf.FloorToInt(at.X), y = Mathf.FloorToInt(at.Y);
        return Between(at.X - x, at.Y - y, Bare(x, y), Bare(x + 1, y), Bare(x, y + 1), Bare(x + 1, y + 1));
    }

    /// <summary>The ground one walks on outside of the towns.</summary>
    internal override float HeightAt(Vector2 at) => HeightOn(Ground(at));

    /// <summary>The same for a spot in metres of the scene.</summary>
    internal float HeightOn(Vector2 ground)
    {
        var bare = BareAt(Map(ground));
        var height = bare;
        foreach (var town in _towns)
        {
            var share = Near(town, ground);
            if (share > 0) height += share * (town.Rim.HeightAt(town.OnRim(ground)) + town.Metres.Y - bare);
        }
        return height;
    }

    /// <summary>How much of the ground at a spot belongs to a town: all of it at its rim, nothing where the seam ends.</summary>
    internal static float Near(TacticsTown town, Vector2 ground) => 1 - Mathf.SmoothStep(0, Seam, town.Distance(ground));

    internal TacticsTown? TownNearest(Vector2 ground) => _towns.MinBy(town => town.Distance(ground));

    internal TacticsTown? TownAt(Vector2 ground)
    {
        foreach (var town in _towns)
            if (town.Field.HasPoint(ground)) return town;
        return null;
    }

    internal override bool IsTaken(Vector2 at, float room) => _towns.Any(town => town.Distance(Ground(at)) < room) || _lots.Any(lot => lot.Distance(Ground(at), _corner) < room);
}
