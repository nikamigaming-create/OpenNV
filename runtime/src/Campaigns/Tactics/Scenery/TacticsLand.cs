using Godot;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Scenery;

/// <summary>
/// Makes one smooth land of all floors that are open ground. Where two of them meet, height, stuff and colour are those of both, so no
/// square of the game shows. Where ground ends above lower ground, it goes down as a rough cliff.
/// </summary>
internal sealed class TacticsLand
{
    private const int Cell = TacticsGround.Cell;
    // A tile has corners in its middle too, three units apart.
    private const int Halves = 2, Half = Cell / Halves;
    // Ground so little lower or higher is the same ground.
    private const int Step = 2;
    // Pieces of 48 metres, a whole number of cells.
    private const int PieceSide = 32 * Cell;

    private readonly record struct Floor(TacticsPlacement Placed, TacticsGroundRow Row);

    /// <summary>What one floor says about a corner it touches.</summary>
    private readonly record struct Say(int Height, TacticsSoil Soil);

    private readonly TacticsSceneryTable _table;
    private readonly IReadOnlyDictionary<int, TacticsTile> _tiles;
    private readonly Dictionary<(int X, int Z), List<Floor>> _floors = [];
    private readonly Dictionary<(int X, int Z), List<Say>> _said = [];
    private Dictionary<(int X, int Z), TacticsLandJoint[]> _joints = [];
    private readonly Dictionary<(int Tile, int Row), TacticsSoil[]> _soils = [];
    private readonly Dictionary<(int, int), (TacticsLandFabric Fabric, Dictionary<Vector3, int> Points)> _pieces = [];

    /// <summary>What the land is made of, in the order in which its corners count it.</summary>
    internal List<string> Stuffs { get; } = [];

    internal IEnumerable<TacticsLandFabric> Fabrics => _pieces.Values.Select(piece => piece.Fabric);

    internal TacticsLand(TacticsSceneryTable table, IReadOnlyDictionary<int, TacticsTile> tiles) => (_table, _tiles) = (table, tiles);

    internal void Add(TacticsPlacement placed, TacticsGroundRow row)
    {
        for (var x = placed.From.X / Cell; x <= (placed.To.X - 1) / Cell; x++)
            for (var z = placed.From.Z / Cell; z <= (placed.To.Z - 1) / Cell; z++)
            {
                if (!_floors.TryGetValue((x, z), out var here)) _floors[(x, z)] = here = [];
                here.Add(new(placed, row));
            }
    }

    /// <param name="bottom">How deep a cliff goes where the mission has nothing below it.</param>
    internal void Build(int bottom)
    {
        foreach (var (cell, floors) in _floors)
            foreach (var floor in floors) Tell(cell, floor);
        foreach (var (corner, said) in _said) _joints[corner] = Agree(corner, said);
        _said.Clear();
        _joints = new TacticsLandForm(_joints, Stuffs.ConvertAll(stuff => _table.Rows.Stuffs[stuff].Paved), Step, Half).Made();
        foreach (var (cell, floors) in _floors)
            foreach (var floor in floors)
            {
                Cover(cell, floor.Placed.To.Y);
                foreach (var (outX, outZ) in ((int, int)[])[(1, 0), (-1, 0), (0, 1), (0, -1)]) Fall(cell, floor, outX, outZ, bottom);
            }
    }

    /// <summary>From where to where the land reaches, counted in half cells. Null when there is none.</summary>
    internal Rect2I? Bounds
    {
        get
        {
            if (_joints.Count == 0) return null;
            var (least, most) = (new Vector2I(int.MaxValue, int.MaxValue), new Vector2I(int.MinValue, int.MinValue));
            foreach (var (x, z) in _joints.Keys) (least, most) = (least.Min(new Vector2I(x, z)), most.Max(new Vector2I(x, z)));
            return new(least, most - least);
        }
    }

    /// <summary>What the land is like at a place counted in half cells. Where it has a gap, it is as on the way to its middle.</summary>
    internal (Vector3 Place, TacticsSoil Soil) Nearest(int x, int z, Rect2I bounds)
    {
        var (from, middle) = (new Vector2(x, z), (Vector2)bounds.GetCenter());
        var steps = Math.Max(bounds.Size.X, bounds.Size.Y);
        for (var step = 0; step <= steps; step++)
        {
            var at = (Vector2I)from.Lerp(middle, step / (float)steps).Round();
            if (!_joints.TryGetValue((at.X, at.Y), out var joints)) continue;
            return (TacticsWorldShape.Metres(x * Half, 0, z * Half) with { Y = joints[^1].Place.Y }, joints[^1].Soil);
        }
        throw new InvalidDataException("The land of the mission has no middle.");
    }

    /// <summary>How high the land lies near a place somebody stands on, or null where they stand on something else.</summary>
    internal float? Height(Vector3 near)
    {
        // Less than the lowest thing somebody could stand on.
        const float Near = .45f;
        var (x, z) = (near.X / TacticsPoint.Metres / Half, -near.Z / TacticsPoint.Metres / Half);
        var (left, front) = (Mathf.FloorToInt(x), Mathf.FloorToInt(z));
        if (At(0, 0) is not { } a || At(1, 0) is not { } b || At(0, 1) is not { } c || At(1, 1) is not { } d) return null;
        return Mathf.Lerp(Mathf.Lerp(a, b, x - left), Mathf.Lerp(c, d, x - left), z - front);

        float? At(int right, int back)
        {
            if (!_joints.TryGetValue((left + right, front + back), out var joints)) return null;
            var nearest = joints.MinBy(joint => Math.Abs(joint.Place.Y - near.Y));
            return Math.Abs(nearest.Place.Y - near.Y) <= Near ? nearest.Place.Y : null;
        }
    }

    /// <summary>The number of a stuff in this land. One too many counts as the first.</summary>
    internal int NumberOf(string stuff)
    {
        var known = Stuffs.IndexOf(stuff);
        if (known >= 0) return known;
        if (Stuffs.Count == TacticsSoil.Most) return 0;
        Stuffs.Add(stuff);
        return Stuffs.Count - 1;
    }

    /// <summary>Says what a floor knows about the nine corners of one cell.</summary>
    private void Tell((int X, int Z) cell, Floor floor)
    {
        var quarters = Quarters(cell, floor);
        for (var x = 0; x <= Halves; x++)
            for (var z = 0; z <= Halves; z++)
            {
                var (sum, beside) = (default(TacticsSoil), 0);
                for (var along = Math.Max(0, x - 1); along <= Math.Min(Halves - 1, x); along++)
                    for (var across = Math.Max(0, z - 1); across <= Math.Min(Halves - 1, z); across++)
                    {
                        sum += quarters[across * Halves + along];
                        beside++;
                    }
                var corner = (cell.X * Halves + x, cell.Z * Halves + z);
                if (!_said.TryGetValue(corner, out var said)) _said[corner] = said = [];
                said.Add(new(floor.Placed.To.Y, sum * (1f / beside)));
            }
    }

    /// <summary>What lies on each quarter of a cell, as its floor was painted there.</summary>
    private TacticsSoil[] Quarters((int X, int Z) cell, Floor floor)
    {
        var (from, size) = (floor.Placed.From, floor.Placed.To - floor.Placed.From);
        // Only floors larger than a cell look different in each.
        var part = size is { X: Cell, Z: Cell } ? 0 : (cell.X * Cell - from.X) * 1024 + cell.Z * Cell - from.Z + 1;
        if (_soils.TryGetValue((floor.Placed.Tile, part), out var known)) return known;
        var view = new TacticsTileView(_tiles[floor.Placed.Tile]);
        var quarters = new TacticsSoil[Halves * Halves];
        for (var z = 0; z < Halves; z++)
            for (var x = 0; x < Halves; x++)
            {
                var (atX, atZ) = (Math.Clamp(cell.X * Cell + x * Half - from.X, 0, Math.Max(0, size.X - Half)), Math.Clamp(cell.Z * Cell + z * Half - from.Z, 0, Math.Max(0, size.Z - Half)));
                quarters[z * Halves + x] = SoilOf(floor.Row, view.Top(atX, atZ, Half));
            }
        return _soils[(floor.Placed.Tile, part)] = quarters;
    }

    private TacticsSoil SoilOf(TacticsGroundRow row, Vector3? painted)
    {
        var first = UsualColour(row.Stuffs[0]);
        var colour = painted ?? first;
        var soil = TacticsSoil.Of(NumberOf(row.Stuffs[0]), colour);
        if (row.Stuffs.Length == 1) return soil;
        var way = UsualColour(row.Stuffs[1]) - first;
        var share = way.LengthSquared() > 0 ? Math.Clamp((colour - first).Dot(way) / way.LengthSquared(), 0, 1) : .5f;
        return TacticsSoil.Mixed(soil, TacticsSoil.Of(NumberOf(row.Stuffs[1]), colour), share);
    }

    private Vector3 UsualColour(string stuff)
    {
        var colour = Color.FromHtml(_table.Rows.Stuffs[stuff].Colour ?? throw new InvalidDataException($"{stuff} lies on open ground and has no colour.")).SrgbToLinear();
        return new(colour.R, colour.G, colour.B);
    }

    /// <summary>Floors that meet at a corner in small steps agree on one height. Others above them stay by themselves.</summary>
    private static TacticsLandJoint[] Agree((int X, int Z) corner, List<Say> said)
    {
        said.Sort((one, other) => one.Height.CompareTo(other.Height));
        var joints = new List<TacticsLandJoint>();
        for (var first = 0; first < said.Count;)
        {
            var last = first;
            while (last + 1 < said.Count && said[last + 1].Height - said[last].Height <= Step) last++;
            var (height, soil, share) = (0f, default(TacticsSoil), 1f / (last - first + 1));
            for (var one = first; one <= last; one++)
            {
                height += said[one].Height * share;
                soil += said[one].Soil * share;
            }
            joints.Add(new(said[first].Height, said[last].Height, TacticsWorldShape.Metres(corner.X * Half, height, corner.Z * Half), soil));
            first = last + 1;
        }
        return [.. joints];
    }

    private TacticsLandJoint JointAt(int x, int z, int height) => Array.Find(_joints[(x, z)], joint => joint.Lowest <= height && height <= joint.Highest);

    private (TacticsLandFabric Fabric, Dictionary<Vector3, int> Points) PieceOf((int X, int Z) cell)
    {
        var piece = (cell.X * Cell / PieceSide, cell.Z * Cell / PieceSide);
        return _pieces.TryGetValue(piece, out var known) ? known : _pieces[piece] = (new(), []);
    }

    private static int Weld((TacticsLandFabric Fabric, Dictionary<Vector3, int> Points) piece, Vector3 place, TacticsSoil soil) =>
        piece.Points.TryGetValue(place, out var known) ? known : piece.Points[place] = piece.Fabric.Point(place, soil);

    private void Cover((int X, int Z) cell, int height)
    {
        var piece = PieceOf(cell);
        for (var x = cell.X * Halves; x < (cell.X + 1) * Halves; x++)
            for (var z = cell.Z * Halves; z < (cell.Z + 1) * Halves; z++)
            {
                int At(int right, int back)
                {
                    var joint = JointAt(x + right, z + back, height);
                    return Weld(piece, joint.Place, joint.Soil);
                }
                piece.Fabric.Square(At(0, 0), At(0, 1), At(1, 1), At(1, 0));
            }
    }

    /// <summary>Lets the ground go down where nothing as high lies beside it.</summary>
    private void Fall((int X, int Z) cell, Floor floor, int outX, int outZ, int bottom)
    {
        var height = floor.Placed.To.Y;
        var beside = _floors.GetValueOrDefault((cell.X + outX, cell.Z + outZ));
        if (beside is not null && beside.Exists(other => Math.Abs(other.Placed.To.Y - height) <= Step)) return;
        // The edge of the whole mission goes on as open land.
        if (beside is null && !_floors.ContainsKey((cell.X + 2 * outX, cell.Z + 2 * outZ))) return;
        var foot = beside?.Where(other => other.Placed.To.Y < height).Select(other => other.Placed.To.Y).DefaultIfEmpty(bottom).Max() ?? bottom;
        if (foot >= height) return;
        // Seen from outside, right is where Z turned by a quarter points.
        var (alongX, alongZ) = (-outZ, outX);
        var (startX, startZ) = (cell.X * Halves + (outX > 0 || alongX < 0 ? Halves : 0), cell.Z * Halves + (outZ > 0 || alongZ < 0 ? Halves : 0));
        var piece = PieceOf(cell);
        var stone = NumberOf(floor.Row.Cliff);
        for (var part = 0; part < Halves; part++)
        {
            var left = JointAt(startX + alongX * part, startZ + alongZ * part, height);
            var right = JointAt(startX + alongX * (part + 1), startZ + alongZ * (part + 1), height);
            Cliff(piece, left, right, foot * TacticsPoint.Metres, stone);
        }
    }

    private static void Cliff((TacticsLandFabric Fabric, Dictionary<Vector3, int> Points) piece, TacticsLandJoint left, TacticsLandJoint right, float foot, int stone)
    {
        const int Across = 2;
        const float Rise = .45f;
        var rows = Math.Max(2, Mathf.CeilToInt((left.Place.Y - foot) / Rise));
        for (var row = 0; row < rows; row++)
            for (var part = 0; part < Across; part++)
                piece.Fabric.Square(At(part, row), At(part + 1, row), At(part + 1, row + 1), At(part, row + 1));

        int At(int part, int row)
        {
            var top = left.Place.Lerp(right.Place, part / (float)Across);
            var soil = TacticsSoil.Mixed(left.Soil, right.Soil, part / (float)Across);
            if (row == 0) return Weld(piece, top, soil);
            // It goes on a little into the ground below.
            var place = top with { Y = Mathf.Lerp(top.Y, foot - .3f, row / (float)rows) };
            var rough = new Vector3(TacticsRoughness.Waves(place * .8f, 21), TacticsRoughness.Wave(place * .9f, 31) * .35f, TacticsRoughness.Waves(place * .8f, 41));
            return Weld(piece, place + rough * .55f, TacticsSoil.Of(stone, soil.Colour * .8f));
        }
    }
}
