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
    // How high the floors lie that somebody built. The land ends on them.
    private readonly Dictionary<(int X, int Z), List<int>> _built = [];
    private readonly Dictionary<(int X, int Z), List<Say>> _said = [];
    private Dictionary<(int X, int Z), TacticsLandJoint[]> _joints = [];
    private readonly Dictionary<(int Tile, int Row), TacticsSoil[]> _soils = [];
    private readonly Dictionary<(int, int), (TacticsLandFabric Fabric, Dictionary<Vector3, int> Points)> _pieces = [];

    /// <summary>What the land is made of, in the order in which its corners count it.</summary>
    internal List<string> Stuffs { get; } = [];

    internal IEnumerable<TacticsLandFabric> Fabrics => _pieces.Values.Select(piece => piece.Fabric);

    internal TacticsLand(TacticsSceneryTable table, IReadOnlyDictionary<int, TacticsTile> tiles) => (_table, _tiles) = (table, tiles);

    internal TacticsCraters Craters { get; } = new();

    /// <summary>Whether somebody can walk under the land somewhere.</summary>
    internal bool HasCellars => _floors.Values.Any(floors => floors.Max(floor => floor.Placed.To.Y) - floors.Min(floor => floor.Placed.To.Y) > Storey);
    // Refine only the quarter-tiles which intersect a crater. The outside
    // edge remains on the original straight terrain edge at every vertex.
    private const int Divisions = 6;
    // How far apart two floors are at least when one is the cellar of the other, in units.
    private const int Storey = 8;
    private readonly Dictionary<(int X, int Z), List<float[,]>> _detail = [];

    private void Bases()
    {
        Craters.Assemble(Half);
        // Floor tiles are occasionally offset by one unit. Select the
        // largest footprint at a shared level rather than drawing that cell
        // four times. A buried substrate under a rim is not a second slab.
        foreach (var ((x, z), floors) in _floors)
        {
            if (floors.Count < 2 || !Craters.Near(x * Halves, z * Halves)) continue;
            int Area(Floor part)
            {
                var at = part.Placed;
                return (Math.Min(at.To.X, (x + 1) * Cell) - Math.Max(at.From.X, x * Cell)) *
                    (Math.Min(at.To.Z, (z + 1) * Cell) - Math.Max(at.From.Z, z * Cell));
            }
            var levels = floors.GroupBy(part => part.Placed.To.Y).Select(row => row.MaxBy(Area)).ToArray();
            floors.Clear();
            foreach (var part in levels)
                if (!levels.Any(other => Craters.RisesToRim(x * Halves + 1, z * Halves + 1, part.Placed.To.Y, other.Placed.To.Y)))
                    floors.Add(part);
        }
        // Sometimes the object itself is the only floor of the depression.
        // Keep its real footprint. Do not introduce a floor for partial cells.
        foreach (var patch in Craters.Bases)
            for (int x = (patch.From.X + Cell - 1) / Cell; x < patch.To.X / Cell; x++)
                for (int z = (patch.From.Z + Cell - 1) / Cell; z < patch.To.Z / Cell; z++)
                {
                    if (!_floors.TryGetValue((x, z), out var layers)) _floors[(x, z)] = layers = [];
                    if (layers.Exists(f => Math.Abs(f.Placed.To.Y - patch.To.Y) <= Step)) continue;
                    layers.Add(new(patch, new([], ["gravel"])));
                }
    }

    private void Refine((TacticsLandFabric Fabric, Dictionary<Vector3, int> Points) piece, int x, int z, int height) =>
        Divide(piece, x, z, height, (joint, _, _) => Craters.Sculpt(x, z, joint, true));

    /// <summary>
    /// Asphalt and paving end in hard edges, ragged where they are broken. There the land takes what lies on it from the
    /// picture itself instead of from the corners of the tile.
    /// </summary>
    private void Pave((TacticsLandFabric Fabric, Dictionary<Vector3, int> Points) piece, int x, int z, int height, Floor[] level)
    {
        Divide(piece, x, z, height, (joint, across, back) => joint with { Soil = Painted(level, (x + across) * Half, (z + back) * Half) });
    }

    /// <summary>What the picture of the floor that covers a place shows there, or of the nearest where none does.</summary>
    private TacticsSoil Painted(Floor[] level, float x, float z)
    {
        const float Look = Half / (float)Divisions;
        static float Beyond(float at, int from, int to) => Math.Max(0, Math.Max(from - at, at - to));
        var (placed, row) = level.MinBy(floor => Beyond(x, floor.Placed.From.X, floor.Placed.To.X) + Beyond(z, floor.Placed.From.Z, floor.Placed.To.Z));
        var size = placed.To - placed.From;
        return SoilOf(row, new TacticsTileView(_tiles[placed.Tile]).Top(
            Math.Clamp(x - placed.From.X - Look / 2, 0, size.X - Look), Math.Clamp(z - placed.From.Z - Look / 2, 0, size.Z - Look), Look), true);
    }

    private bool IsPaved(string stuff) => _table.Rows.Stuffs[stuff].Paved;

    /// <summary>Whether something people laid ends on a floor or at its side, or two kinds of ground meet sharply.</summary>
    private bool ShowsAnEdge((int X, int Z) cell, TacticsGroundRow row)
    {
        if (row.Ragged) return true;
        if (!row.Stuffs.Any(IsPaved)) return false;
        if (!row.Stuffs.All(IsPaved)) return true;
        (int X, int Z)[] beside = [(cell.X + 1, cell.Z), (cell.X - 1, cell.Z), (cell.X, cell.Z + 1), (cell.X, cell.Z - 1)];
        return beside.Any(near => _floors.TryGetValue(near, out var floors) && floors.Exists(floor => floor.Row != row));
    }

    /// <summary>Makes many small squares of one quarter of a tile, each corner of which may be changed.</summary>
    private void Divide((TacticsLandFabric Fabric, Dictionary<Vector3, int> Points) piece, int x, int z, int height, Func<TacticsLandJoint, float, float, TacticsLandJoint> change)
    {
        var a = JointAt(x, z, height);
        var b = JointAt(x + 1, z, height);
        var c = JointAt(x, z + 1, height);
        var d = JointAt(x + 1, z + 1, height);
        float[,] heights = new float[Divisions + 1, Divisions + 1];
        int[,] corners = new int[Divisions + 1, Divisions + 1];
        for (int i = 0; i <= Divisions; i++)
            for (int j = 0; j <= Divisions; j++)
            {
                var u = (float)i / Divisions;
                var v = (float)j / Divisions;
                // Preserve the coarse mesh diagonal outside the displaced area.
                float wa = 1 - Math.Max(u, v), wd = Math.Min(u, v);
                float wb = u - wd, wc = v - wd;
                var point = TacticsWorldShape.Metres(x * Half + u * Half,
                    (a.Place.Y * wa + b.Place.Y * wb + c.Place.Y * wc + d.Place.Y * wd) / TacticsPoint.Metres,
                    z * Half + v * Half);
                var soil = a.Soil * wa + b.Soil * wb + c.Soil * wc + d.Soil * wd;
                var result = change(a with { Place = point, Soil = soil }, u, v);
                heights[i, j] = result.Place.Y;
                corners[i, j] = Weld(piece, result.Place, result.Soil);
                if (i == 0 || j == 0) continue;
                piece.Fabric.Square(corners[i - 1, j - 1], corners[i - 1, j], corners[i, j], corners[i, j - 1]);
            }
        if (!_detail.TryGetValue((x, z), out var layers)) _detail[(x, z)] = layers = [];
        layers.Add(heights);
    }

    internal static float Sample(float[,] heights, float across, float back)
    {
        var u = across * Divisions;
        var v = back * Divisions;
        var i = Math.Clamp(Mathf.FloorToInt(u), 0, Divisions - 1);
        var j = Math.Clamp(Mathf.FloorToInt(v), 0, Divisions - 1);
        u -= i;
        v -= j;
        var low = heights[i, j];
        var high = heights[i + 1, j + 1];
        return low * (1 - Math.Max(u, v)) + high * Math.Min(u, v)
            + (u > v ? heights[i + 1, j] * (u - v) : heights[i, j + 1] * (v - u));
    }

    internal void Add(TacticsPlacement placed, TacticsGroundRow row)
    {
        foreach (var cell in Cells(placed))
        {
            if (!_floors.TryGetValue(cell, out var here)) _floors[cell] = here = [];
            here.Add(new(placed, row));
        }
    }

    /// <summary>Tells the land of a floor that is no part of it, such as the roof some snow lies on.</summary>
    internal void Meet(TacticsPlacement built)
    {
        foreach (var cell in Cells(built))
        {
            if (!_built.TryGetValue(cell, out var here)) _built[cell] = here = [];
            here.Add(built.To.Y);
        }
    }

    private static IEnumerable<(int X, int Z)> Cells(TacticsPlacement placed)
    {
        for (var x = placed.From.X / Cell; x <= (placed.To.X - 1) / Cell; x++)
            for (var z = placed.From.Z / Cell; z <= (placed.To.Z - 1) / Cell; z++) yield return (x, z);
    }

    /// <param name="bottom">How deep a cliff goes where the mission has nothing below it.</param>
    internal void Build(int bottom)
    {
        Bases();
        foreach (var (cell, floors) in _floors)
            foreach (var floor in floors) Tell(cell, floor);
        foreach (var (corner, said) in _said) _joints[corner] = Agree(corner, said);
        _said.Clear();
        _joints = new TacticsLandForm(_joints, Stuffs.ConvertAll(stuff => _table.Rows.Stuffs[stuff].Paved), Step, Half).Made();
        Craters.Aprons(_joints, Half);
        _perimeter = null;
        foreach (var (cell, floors) in _floors)
            foreach (var level in floors.GroupBy(floor => floor.Placed.To.Y))
            {
                Cover(cell, level.Key, [.. level]);
                foreach (var (outX, outZ) in ((int, int)[])[(1, 0), (-1, 0), (0, 1), (0, -1)]) Fall(cell, level.First(), outX, outZ, bottom);
            }
        foreach (var fabric in Fabrics) fabric.JoinFaces();
        Craters.Finish();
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

    private TacticsPerimeter? _perimeter;

    /// <summary>Continue the closest actual land height and material beyond a missing edge cell.</summary>
    internal (Vector3 Place, TacticsSoil Soil) Nearest(int x, int z)
    {
        if (!_joints.TryGetValue((x, z), out var joints))
        {
            _perimeter ??= new TacticsPerimeter(_joints.Keys);
            joints = _joints[_perimeter.Closest(x, z)];
        }
        return (TacticsWorldShape.Metres(x * Half, 0, z * Half) with { Y = joints[^1].Place.Y }, joints[^1].Soil);
    }

<<<<<<< HEAD
    /// <summary>The highest ground at a corner, or null where there is none.</summary>
    internal (Vector3 Place, TacticsSoil Soil)? Corner(int x, int z) => _joints.TryGetValue((x, z), out var joints) ? (joints[^1].Place, joints[^1].Soil) : null;
=======
    /// <summary>Goes on over the empty cells between the ragged edge of the mission and the straight line at which <see cref="TacticsBeyond"/> begins.</summary>
    internal void Continue(Predicate<(int X, int Z)> isFloor)
    {
        if (Bounds is not { } bounds) return;
        var open = TacticsMargin.Open((bounds.Position.X / Halves, bounds.Position.Y / Halves), (bounds.End.X / Halves - 1, bounds.End.Y / Halves - 1), isFloor);
        var corners = open.SelectMany(cell => from x in Enumerable.Range(cell.X * Halves, Halves + 1) from z in Enumerable.Range(cell.Z * Halves, Halves + 1) select (X: x, Z: z)).ToHashSet();
        bool OnTheLine((int X, int Z) at) => at.X == bounds.Position.X || at.X == bounds.End.X || at.Z == bounds.Position.Y || at.Z == bounds.End.Y;
        var known = corners.Where(at => _joints.ContainsKey(at) || OnTheLine(at)).ToDictionary(at => at, at => Nearest(at.X, at.Z));
        TacticsMargin.Spread(known, corners);
        foreach (var cell in open)
        {
            var piece = PieceOf(cell);
            int At(int x, int z)
            {
                var (place, soil) = known[(x, z)];
                return Weld(piece, TacticsWorldShape.Metres(x * Half, 0, z * Half) with { Y = place.Y }, soil);
            }
            for (var x = cell.X * Halves; x < (cell.X + 1) * Halves; x++)
                for (var z = cell.Z * Halves; z < (cell.Z + 1) * Halves; z++) piece.Fabric.Square(At(x, z), At(x, z + 1), At(x + 1, z + 1), At(x + 1, z));
        }
    }
>>>>>>> claude/bespoke-towns

    /// <summary>How high the land lies near a place somebody stands on, or null where they stand on something else.</summary>
    internal float? Height(Vector3 near)
    {
        // Less than the lowest thing somebody could stand on.
        const float Near = .45f;
        var (x, z) = (near.X / TacticsPoint.Metres / Half, -near.Z / TacticsPoint.Metres / Half);
        var (left, front) = (Mathf.FloorToInt(x), Mathf.FloorToInt(z));
        if (_detail.TryGetValue((left, front), out var layers))
        {
            var at = layers.Select(layer => Sample(layer, x - left, z - front)).MinBy(y => Math.Abs(near.Y - y));
            return Math.Abs(near.Y - at) <= Near ? at : null;
        }
        if (At(0, 0) is not { } a || At(1, 0) is not { } b || At(0, 1) is not { } c || At(1, 1) is not { } d) return null;
        return Mathf.Lerp(Mathf.Lerp(a, b, x - left), Mathf.Lerp(c, d, x - left), z - front);

        float? At(int right, int back)
        {
            if (!_joints.TryGetValue((left + right, front + back), out var joints)) return null;
            var nearest = joints.MinBy(joint => Math.Abs(joint.Place.Y - near.Y));
            return Math.Abs(nearest.Place.Y - near.Y) <= Near ? nearest.Place.Y : null;
        }
    }

    /// <summary>Index in the terrain texture array. Each material must retain its own weights; those that differ in colour alone share one.</summary>
    internal int NumberOf(string stuff)
    {
        var known = Stuffs.IndexOf(stuff);
        if (known < 0) known = Stuffs.FindIndex(other => _table.Rows.Stuffs[other].IsLike(_table.Rows.Stuffs[stuff]));
        if (known >= 0) return known;
        if (Stuffs.Count == TacticsSoil.Most)
            throw new InvalidDataException($"Terrain cannot represent {stuff} alongside {string.Join(", ", Stuffs)}.");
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

    /// <param name="hard">Whether one of two stuffs lies there alone, but for a narrow edge.</param>
    private TacticsSoil SoilOf(TacticsGroundRow row, Vector3? painted, bool hard = false)
    {
        var first = UsualColour(row.Stuffs[0]);
        var colour = painted ?? first;
        var soil = TacticsSoil.Of(NumberOf(row.Stuffs[0]), colour);
        if (row.Stuffs.Length == 1) return soil;
        var way = UsualColour(row.Stuffs[1]) - first;
        var share = way.LengthSquared() > 0 ? Math.Clamp((colour - first).Dot(way) / way.LengthSquared(), 0, 1) : .5f;
        if (hard) share = Mathf.SmoothStep(.3f, .7f, share);
        return TacticsSoil.Mixed(soil, TacticsSoil.Of(NumberOf(row.Stuffs[1]), colour), share);
    }

    private Vector3 UsualColour(string stuff)
    {
        var colour = Color.FromHtml(_table.Rows.Stuffs[stuff].Colour ?? throw new InvalidDataException($"{stuff} lies on open ground and has no colour.")).SrgbToLinear();
        return new(colour.R, colour.G, colour.B);
    }

    /// <summary>Floors that meet at a corner in small steps agree on one height. Others above them stay by themselves.</summary>
    private TacticsLandJoint[] Agree((int X, int Z) corner, List<Say> said)
    {
        said.Sort((one, other) => one.Height.CompareTo(other.Height));
        var joints = new List<TacticsLandJoint>();
        for (var first = 0; first < said.Count;)
        {
            var last = first;
            while (last + 1 < said.Count && (said[last + 1].Height - said[last].Height <= Step ||
                Craters.RisesToRim(corner.X, corner.Z, said[last].Height, said[last + 1].Height))) last++;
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

    /// <param name="level">All floors that lie in the cell at this height. Where the tiles are laid off the cells, they share it.</param>
    private void Cover((int X, int Z) cell, int height, Floor[] level)
    {
        var piece = PieceOf(cell);
        var edged = level.Any(floor => ShowsAnEdge(cell, floor.Row));
        for (var x = cell.X * Halves; x < (cell.X + 1) * Halves; x++)
            for (var z = cell.Z * Halves; z < (cell.Z + 1) * Halves; z++)
            {
                if (Craters.Near(x, z))
                {
                    Refine(piece, x, z, height);
                    continue;
                }
                if (edged)
                {
                    Pave(piece, x, z, height, level);
                    continue;
                }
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
        var built = _built.GetValueOrDefault((cell.X + outX, cell.Z + outZ)) ?? [];
        if (built.Exists(level => level >= height && level <= height + Step)) return;
        // The edge of the whole mission goes on as open land.
        if (beside is null && built.Count == 0 && !_floors.ContainsKey((cell.X + 2 * outX, cell.Z + 2 * outZ))) return;
        var foot = (beside ?? []).Select(other => other.Placed.To.Y).Concat(built).Where(level => level < height).DefaultIfEmpty(bottom).Max();
        if (foot >= height) return;
        // Seen from outside, right is where Z turned by a quarter points.
        var (alongX, alongZ) = (-outZ, outX);
        var (startX, startZ) = (cell.X * Halves + (outX > 0 || alongX < 0 ? Halves : 0), cell.Z * Halves + (outZ > 0 || alongZ < 0 ? Halves : 0));
        // The lip of a blast and its bed share one sloping surface, even when
        // the nominal level difference exceeds the usual ground step.
        if (beside is not null && beside.Exists(other => Craters.RisesToRim(startX, startZ, other.Placed.To.Y, height) &&
            Craters.RisesToRim(startX + alongX * Halves, startZ + alongZ * Halves, other.Placed.To.Y, height))) return;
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
                piece.Fabric.Square(At(part, row), At(part + 1, row), At(part + 1, row + 1), At(part, row + 1), cliff: true);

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
