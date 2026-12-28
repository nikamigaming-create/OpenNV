using Godot;
using OpenNV.Runtime.Campaigns.Tactics.Play;
using OpenNV.Runtime.Campaigns.Tactics.Scenery;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Country;

/// <summary>
/// The field a mission stands on, up to its four straight sides: how high it lies there and what it is made of. The floors of a mission do
/// not end in straight lines. What they leave out along the sides is made up, so that the land has something to join. Spots are counted in
/// steps as wide as the corners of the ground lie apart, along the mission's own axes.
/// </summary>
internal sealed class TacticsRim
{
    /// <summary>How many units there are to a step.</summary>
    internal const int Step = TacticsGround.Cell / 2;
    internal const float StepMetres = Step * TacticsPoint.Metres;
    // Ground that was made up is this thick, in units.
    private const int Thick = 12;

    private readonly int _corners;
    private readonly float[] _heights;
    private readonly TacticsSoil[] _soils;
    private readonly List<Vector2I> _madeUp = [];

    /// <summary>The field, from its first corner to its last.</summary>
    internal Rect2I Bounds { get; }

    /// <summary>The squares of ground the mission left out, by their first corners.</summary>
    internal IReadOnlyList<Vector2I> MadeUp => _madeUp;

    internal TacticsRim(TacticsLand land, TacticsMap map)
    {
        var floors = map.Placements.Where(placed => map.Shapes[placed.Tile].Kind == TacticsTileKind.Floor && (placed.Traits & (TacticsTraits.Invisible | TacticsTraits.Nothing)) == 0).ToArray();
        var ground = land.Bounds ?? throw new InvalidDataException("A mission without ground cannot stand in open land.");
        Bounds = floors.Select(Under).Aggregate(ground, (all, floor) => all.Merge(floor));
        _corners = Bounds.Size.X + 1;
        _heights = new float[_corners * (Bounds.Size.Y + 1)];
        _soils = new TacticsSoil[_heights.Length];
        Array.Fill(_heights, float.NaN);
        var covered = new bool[_heights.Length];
        foreach (var floor in floors) Cover(land, floor, covered);
        FindGaps(covered);
        Fill();
    }

    private static Rect2I Under(TacticsPlacement floor)
    {
        var (from, to) = (new Vector2I(floor.From.X / Step, floor.From.Z / Step), new Vector2I((floor.To.X + Step - 1) / Step, (floor.To.Z + Step - 1) / Step));
        return new(from, to - from);
    }

    private int Index(int x, int z) => (z - Bounds.Position.Y) * _corners + x - Bounds.Position.X;

    private void Cover(TacticsLand land, TacticsPlacement floor, bool[] covered)
    {
        var under = Under(floor);
        for (var z = under.Position.Y; z <= under.End.Y; z++)
            for (var x = under.Position.X; x <= under.End.X; x++)
            {
                var corner = Index(x, z);
                if (x < under.End.X && z < under.End.Y) covered[corner] = true;
                if (land.Corner(x, z) is { } open) (_heights[corner], _soils[corner]) = (open.Place.Y, open.Soil);
                // Of floors above each other the lowest lies on the ground.
                else _heights[corner] = Math.Min(float.IsNaN(_heights[corner]) ? float.PositiveInfinity : _heights[corner], floor.To.Y * TacticsPoint.Metres);
            }
    }

    /// <summary>Whatever can be reached from the sides without crossing a floor was left out. What lies within the floors is the mission's own affair.</summary>
    private void FindGaps(bool[] covered)
    {
        var known = new bool[covered.Length];
        var open = new Queue<Vector2I>();
        var last = Bounds.End - Vector2I.One;
        void Look(int x, int z)
        {
            if (x < Bounds.Position.X || z < Bounds.Position.Y || x > last.X || z > last.Y) return;
            var square = Index(x, z);
            if (covered[square] || known[square]) return;
            known[square] = true;
            open.Enqueue(new(x, z));
        }
        for (var x = Bounds.Position.X; x <= last.X; x++) foreach (var z in new[] { Bounds.Position.Y, last.Y }) Look(x, z);
        for (var z = Bounds.Position.Y; z <= last.Y; z++) foreach (var x in new[] { Bounds.Position.X, last.X }) Look(x, z);
        while (open.TryDequeue(out var square))
        {
            _madeUp.Add(square);
            foreach (var (x, z) in Beside(square)) Look(x, z);
        }
    }

    private static IEnumerable<Vector2I> Beside(Vector2I at) => [at + Vector2I.Right, at + Vector2I.Left, at + Vector2I.Down, at + Vector2I.Up];

    /// <summary>Gives the corners of such ground the height and the soil of the nearest floor, and then lets the heights go over into each other.</summary>
    private void Fill()
    {
        const int Smoothings = 60;
        var missing = _madeUp.SelectMany(square => new[] { square, square + Vector2I.Right, square + Vector2I.Down, square + Vector2I.One })
            .Where(corner => float.IsNaN(_heights[Index(corner.X, corner.Y)])).ToHashSet();
        var all = missing.ToArray();
        var edge = new Queue<Vector2I>(all.SelectMany(Beside).Where(corner => IsWithin(corner) && !float.IsNaN(_heights[Index(corner.X, corner.Y)])).Distinct());
        while (edge.TryDequeue(out var from))
            foreach (var corner in Beside(from).Where(missing.Remove))
            {
                var (to, source) = (Index(corner.X, corner.Y), Index(from.X, from.Y));
                (_heights[to], _soils[to]) = (_heights[source], _soils[source]);
                edge.Enqueue(corner);
            }
        for (var time = 0; time < Smoothings; time++)
            foreach (var corner in all)
                _heights[Index(corner.X, corner.Y)] = Beside(corner).Where(IsWithin).Select(beside => _heights[Index(beside.X, beside.Y)]).Where(float.IsFinite).DefaultIfEmpty().Average();
    }

    /// <summary>Whether a corner belongs to the field, the last ones included.</summary>
    internal bool IsWithin(Vector2I corner) => corner.X >= Bounds.Position.X && corner.Y >= Bounds.Position.Y && corner.X <= Bounds.End.X && corner.Y <= Bounds.End.Y;

    /// <summary>One corner of the field: its height in the mission's own metres, and what lies there.</summary>
    internal (float Height, TacticsSoil Soil) this[Vector2I corner] => (_heights[Index(corner.X, corner.Y)], _soils[Index(corner.X, corner.Y)]);

    /// <summary>What was made up, as something to walk on, in the mission's own units.</summary>
    internal IEnumerable<TacticsBox> Fillings() => _madeUp.Select(square =>
    {
        var top = (this[square].Height + this[square + Vector2I.One].Height) / 2 / TacticsPoint.Metres;
        return new TacticsBox(new(square.X * Step, top - Thick, square.Y * Step), new((square.X + 1) * Step, top, (square.Y + 1) * Step));
    });

    /// <summary>The spot of the four sides that is nearest to another.</summary>
    internal Vector2 Nearest(Vector2 spot)
    {
        var at = spot.Clamp(Bounds.Position, Bounds.End);
        var (before, behind) = (at - Bounds.Position, Bounds.End - at);
        var nearest = Math.Min(Math.Min(before.X, before.Y), Math.Min(behind.X, behind.Y));
        if (nearest == before.X) return at with { X = Bounds.Position.X };
        if (nearest == behind.X) return at with { X = Bounds.End.X };
        return at with { Y = nearest == before.Y ? Bounds.Position.Y : Bounds.End.Y };
    }

    /// <summary>The height at a spot of the sides, in the mission's own metres.</summary>
    internal float HeightAt(Vector2 spot)
    {
        var first = (Vector2I)spot.Floor();
        var alongX = spot.Y == Bounds.Position.Y || spot.Y == Bounds.End.Y;
        var share = alongX ? spot.X - first.X : spot.Y - first.Y;
        var here = this[first].Height;
        return share <= 0 ? here : Mathf.Lerp(here, this[first + (alongX ? Vector2I.Right : Vector2I.Down)].Height, share);
    }

    internal TacticsSoil SoilAt(Vector2 spot) => this[(Vector2I)spot.Round()].Soil;
}
