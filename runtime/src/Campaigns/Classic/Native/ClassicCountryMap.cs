using Godot;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>A town, vault or other place standing in the land. Its own map, laid square to the hexes, fills the level ground around it.</summary>
internal sealed record ClassicCountryPlace(int Area, string Name, Vector2 At, ClassicTravelStop[] Ways)
{
    /// <summary>Original campaign marker, independent of the fitted physical plot.</summary>
    internal Vector2 Address { get; init; } = At;
    internal float Level;
    /// <summary>It stands out at sea, where neither road nor foot goes.</summary>
    internal bool AtSea;
    /// <summary>What lies there is under the ground; only a way in shows.</summary>
    internal bool Under { get; init; }
    /// <summary>The streets a road may lead to, for a town that stands in the open.</summary>
    internal ClassicCountryStreets? Streets { get; init; }
    /// <summary>Where the way in opens to, on the ground of the scene.</summary>
    internal Vector2 Opens = Vector2.Down;
    internal Vector2 Half => Under ? new(9, 9) : new(ClassicCountryMap.HalfAcross, ClassicCountryMap.HalfAlong);
}

/// <summary>
/// The whole world map as one piece of land: its painted hills raised, its sea sunk, the towns on level ground and roads
/// between them. One cell is one pixel of the map and <see cref="Metres"/> long. Holds no nodes, so any thread may read it.
/// </summary>
internal sealed class ClassicCountryMap
{
    internal const float Metres = 3, Sea = -4;
    internal const float HalfAcross = 87, HalfAlong = 101;
    // East and south of the world map as the hexes of every map lie.
    internal static readonly Vector2 East = new(.8660254f, .5f), South = new(-.5f, .8660254f);
    internal int Width { get; }
    internal int Height { get; }
    internal float[] Heights { get; }
    internal float[] Rugged { get; }
    /// <summary>How far each cell is from the middle of a road, in cells, up to sixteen.</summary>
    internal float[] Road { get; }
    internal bool[] Water { get; }
    /// <summary>How near each cell is to a wash: one in the middle of its bed, a half at the edge of that, nought where its damp ends.</summary>
    internal float[] Washes { get; }
    /// <summary>How far each cell lies below the land around it, in metres.</summary>
    internal float[] Hollow { get; }
    internal byte[] Colours { get; }
    internal ClassicCountryPlace[] Places { get; }
    internal List<Vector2[]> Roads { get; } = [];

    /// <summary>From the map to the ground, in metres from the map's corner.</summary>
    // Rounding both rotated axes before multiplying by the scale costs several
    // millimetres of vertical agreement on a steep face kilometres from the origin.
    // Round once when handing each coordinate to the single-precision scene.
    private const double Cosine = .86602540378443864676, Sine = .5;
    internal static Vector2 Ground(Vector2 at) => new((float)((Cosine * at.X - Sine * at.Y) * Metres), (float)((Sine * at.X + Cosine * at.Y) * Metres));
    internal static Vector2 Map(Vector2 ground) => new((float)((Cosine * ground.X + Sine * ground.Y) / Metres), (float)((Cosine * ground.Y - Sine * ground.X) / Metres));

    /// <param name="colours">The painted map: red, green, blue and a fourth for each cell, which says from now on how little of its ground is burnt.</param>
    internal ClassicCountryMap(byte[] colours, int width, int height, ClassicOverland land, ClassicCountryPlace[] places, ClassicSiteRecipe[]? sites = null, ClassicCrater[]? craters = null, ClassicCountryPlan? plan = null)
    {
        Width = width;
        Height = height;
        Places = places;
        Colours = colours;
        if (Colours.Length < Width * Height * 4) throw new InvalidDataException("The world map cannot be raised into land.");
        CleanDiscs();
        CleanLines();
        Water = Shore();
        Strike();
        foreach (var place in places) place.AtSea = Away(place.At);
        Rugged = Roughness(land);
        _shore = Soft(Soft([.. Water.Select(wet => wet ? 1f : 0)], 6), 6);
        for (var cell = 0; cell < _shore.Length; cell++) _shore[cell] += (Fractal(cell % Width * .05f, cell / Width * .05f, 4, 71) - .5f) * 3.2f * _shore[cell] * (1 - _shore[cell]);
        // Smooth the short waves of the shoreline before building both the water mask and
        // the floor. A single jagged sample otherwise cuts a whole three metre bite out of a beach.
        _shore = Soft(_shore, 1);
        Water = [.. _shore.Select(wet => wet > .5f)];
        _painted = Painted();
        _ranges = new(Width, Height, Outskirts, Rise, Sunk);
        _landforms = new(plan?.Forms ?? [], (x, y) => Coast(_ranges.At(x, y), Shore(x, y), x, y));
        Heights = Raise();
        Road = new float[Width * Height];
        Array.Fill(Road, 16);
        Level();
        Lay(new(Width, Height, sites ?? [], plan?.Foundations));
        foreach (var street in plan?.Streets ?? []) Pave(street);
        Level();
        foreach (var crater in craters ?? []) Blast(crater);
        Settle(sites ?? []);
        foreach (var place in places.Where(place => place.Under)) Open(place);
        Washes = ClassicCountryWashes.Of(Heights, Water, Width, Height);
        Parallel.For(0, Washes.Length, cell =>
        {
            if (Washes[cell] > 0) foreach (var place in Places) if (!place.Under) Washes[cell] *= Mathf.SmoothStep(5, 70, Outside(place, new(cell % Width, cell / Width)) * (.45f + 1.1f * Fractal(cell % Width * .05f, cell / Width * .05f, 3, 91)));
        });
        Dig();
        var fixedGround = new bool[Heights.Length];
        if (plan?.Foundations is { Count: > 0 } foundations) ClassicFootprint.Grade(this, foundations, fixedGround);
        GradeRoads(fixedGround);
        var around = Soft(Soft(Heights, 9), 9);
        Hollow = [.. around.Zip(Heights, (whole, here) => whole - here)];
    }

    private void GradeRoads(bool[] fixedGround)
    {
        // Keep the planes under towns, entrances and building floors. A set built around a survey
        // mark also keeps its pad. The ground between that pad and the road is free to slope.
        foreach (var site in Sites.Where(site => !site.Recipe.Follow))
        {
            var reach = site.Recipe.Clear / Metres;
            for (var y = Math.Max(0, (int)(site.At.Y - reach)); y <= Math.Min(Height - 1, site.At.Y + reach); y++)
                for (var x = Math.Max(0, (int)(site.At.X - reach)); x <= Math.Min(Width - 1, site.At.X + reach); x++)
                    if (site.Far(new(x, y)) <= site.Recipe.Clear) fixedGround[y * Width + x] = true;
        }
        for (var i = 0; i < Heights.Length; i++)
        {
            if (fixedGround[i] || Road[i] > 7) continue;
            var spot = new Vector2(i % Width, i / Width);
            foreach (var place in Places)
                if (Outside(place, spot) <= Metres)
                {
                    fixedGround[i] = true;
                    break;
                }
        }
        ClassicRoadProfile.Grade(Width, Metres, Heights, Road, fixedGround);
    }

    // Running water has cut each wash into the ground: a bank at both sides, a flat bed, and a deeper line where the last of it ran.
    private void Dig() => Parallel.For(0, Washes.Length, cell =>
    {
        const float bank = 1.5f, line = .7f;
        if (Washes[cell] < .2f) return;
        int x = cell % Width, y = cell / Width;
        var wash = Washes[cell] + (Fractal(x * .12f, y * .12f, 3, 97) - .5f) * .12f;
        var depth = bank * Mathf.SmoothStep(.3f, .48f, wash) + line * Mathf.SmoothStep(.55f, 1, wash);
        // A road goes down into it and up again, but not so far.
        depth *= Mathf.Lerp(.25f, 1, Mathf.SmoothStep(2, 8, Road[cell]));
        foreach (var site in Sites) depth *= Mathf.SmoothStep(site.Recipe.Clear, site.Recipe.Clear * 2, site.Far(new(x, y)));
        Heights[cell] = Math.Max(Math.Min(Heights[cell], Sea + .5f), Heights[cell] - depth);
    });

    // The ground was thrown out of the middle and lies around it as a broken rim, which the road was cut through. What is left is burnt, less and less outwards.
    private void Blast(ClassicCrater crater)
    {
        var middle = new Vector2(crater.At[0], crater.At[1]);
        var reach = crater.Rim * 2.6f / Metres;
        Parallel.For(Math.Max(0, (int)(middle.Y - reach)), Math.Min(Height, (int)(middle.Y + reach)), y =>
        {
            for (var x = Math.Max(0, (int)(middle.X - reach)); x < Math.Min(Width, middle.X + reach); x++)
            {
                var off = new Vector2(x, y) - middle;
                var way = off.Normalized() * 2.3f;
                var ragged = Fractal(way.X + 9, way.Y + 9, 4, 83);
                var far = off.Length() * Metres / (crater.Rim * (.86f + .28f * ragged));
                if (far > 2.4f) continue;
                var index = y * Width + x;
                var rim = far < 1 ? MathF.Pow(far, 5) : MathF.Exp((1 - far) * 3.4f);
                var level = Places.Min(place => Outside(place, new(x, y)));
                rim *= Mathf.SmoothStep(3, 34, level) * Mathf.Lerp(.12f, 1, Mathf.SmoothStep(2, 13, Road[index]));
                Heights[index] += crater.High * (.45f + 1.1f * Fractal(way.X * 1.9f, way.Y * 1.9f, 3, 87)) * rim + 5 * rim * (Fractal(x * .11f, y * .11f, 4, 95) - .5f);
                Colours[index * 4 + 3] = (byte)(255 * Mathf.SmoothStep(.5f, 2, far + (Fractal(x * .07f, y * .07f, 4, 91) - .5f) * 1.3f));
            }
        });
    }

    /// <summary>A stretch of ground somebody was met on, level for as long as the party is there.</summary>
    internal ClassicCountryPlace? Clearing { get; private set; }
    internal void Clear(Vector2? at) => Clearing = at is { } spot ? new(-1, "", spot, []) { Level = HeightAt(spot) } : null;

    /// <summary>The spots made by hand, and those that found no place.</summary>
    internal List<ClassicCountrySite> Sites { get; } = [];
    internal List<string> Lost { get; } = [];
    private void Settle(ClassicSiteRecipe[] recipes)
    {
        var siting = new ClassicCountrySiting(this);
        foreach (var recipe in recipes)
        {
            var (site, lost) = siting.Settle(recipe);
            if (site is not null) Sites.Add(site);
            if (lost is not null) Lost.Add(lost);
        }
    }

    // The ground climbs behind a way in, and the road comes up to its front.
    private void Open(ClassicCountryPlace place)
    {
        var road = Roads.SelectMany(way => way).Where(spot => spot.DistanceTo(place.At) is > 5 and < 30).ToArray();
        var ground = Ground(place.At);
        place.Opens = road.Length == 0 ? Vector2.Down : road.Aggregate(Vector2.Zero, (sum, spot) => sum + (Ground(spot) - ground).Normalized()).Normalized();
        if (!place.Opens.IsNormalized()) place.Opens = Vector2.Down;
        const int reach = 45;
        for (var y = Math.Max(0, (int)place.At.Y - reach); y < Math.Min(Height, place.At.Y + reach); y++)
            for (var x = Math.Max(0, (int)place.At.X - reach); x < Math.Min(Width, place.At.X + reach); x++)
            {
                var off = Ground(new(x, y)) - ground;
                var back = -off.Dot(place.Opens);
                var aside = off.Dot(place.Opens.Orthogonal());
                // A rocky spur: steep where the way in is, its face bending back to both sides, and running out behind in folds.
                var wild = Mathf.SmoothStep(7, 24, Math.Abs(aside));
                var face = back - aside * aside / 58 + wild * 22 * (Fractal(x * .13f, y * .13f, 3, 41) - .5f);
                var far = new Vector2(aside / 62, (back - 30) / 88).Length() / (.6f + .8f * Fractal(x * .05f + 7, y * .05f, 3, 43));
                var rise = Mathf.SmoothStep(5, 15 + 14 * wild, face) * (1 - Mathf.SmoothStep(.3f, 1, far));
                if (rise <= 0) continue;
                var fold = 1 - Math.Abs(2 * Fractal(x * .075f, y * .075f, 4, 19) - 1);
                var index = y * Width + x;
                Heights[index] = Math.Max(Heights[index], Mathf.Lerp(Heights[index], place.Level + 14 + 15 * fold * fold, rise));
            }
    }

    private int Index(int x, int y) => Math.Clamp(y, 0, Height - 1) * Width + Math.Clamp(x, 0, Width - 1);

    /// <summary>The height of the ground at a spot of the map, over the same two triangles that are drawn there.</summary>
    internal float HeightAt(Vector2 at)
    {
        int x = Mathf.FloorToInt(at.X), y = Mathf.FloorToInt(at.Y);
        float u = at.X - x, v = at.Y - y;
        float a = Cell(x, y), b = Cell(x + 1, y), c = Cell(x, y + 1), d = Cell(x + 1, y + 1);
        return u + v <= 1 ? a + (b - a) * u + (c - a) * v : d + (c - d) * (1 - u) + (b - d) * (1 - v);
    }

    /// <summary>The height of a cell. Beyond the edges of the map the land goes on and climbs into mountains nobody crosses, or it is the open sea.</summary>
    internal float Cell(int x, int y)
    {
        var beyond = Math.Max(Math.Max(-x, x - Width + 1), Math.Max(-y, y - Height + 1));
        if (beyond <= 0)
        {
            var height = Heights[y * Width + x];
            return Clearing is { } here && Outside(here, new(x, y)) is < 70 and var off ? Mathf.Lerp(here.Level, height, Mathf.SmoothStep(4, 70, off)) : height;
        }
        // Whatever roads and levelled ground did to the edge fades out behind it.
        int inX = Math.Clamp(x, 0, Width - 1), inY = Math.Clamp(y, 0, Height - 1);
        var made = beyond < 40 ? (Heights[inY * Width + inX] - Untouched(inX, inY)) * (1 - Mathf.SmoothStep(0, 40, beyond)) : 0;
        return Untouched(x, y) + made;
    }

    // The land as rain and time left it, without the smallest valleys.
    private float Untouched(int x, int y)
    {
        var wild = Mathf.SmoothStep(.36f, .9f, Along(Rugged, x, y));
        wild = Math.Max(wild, Mathf.SmoothStep(60, 420, Past(x, y, Width, Height)));
        return _landforms.Shape(Coast(Bedded(_ranges.At(x, y), x, y, wild) + Fine(x, y, wild), Shore(x, y), x, y), x, y);
    }

    internal float Slope(Vector2 at) => new Vector2(HeightAt(at + Vector2.Right * .5f) - HeightAt(at - Vector2.Right * .5f), HeightAt(at + Vector2.Down * .5f) - HeightAt(at - Vector2.Down * .5f)).Length() / Metres;
    /// <summary>Clearance from the paved line, including the radius of the object.
    /// Distance to a polyline changes by at most the distance travelled. Subtract the
    /// actual offset to each cell corner before accepting an off-centre position.</summary>
    internal bool ClearOfRoad(Vector2 at, float radius)
    {
        int x = Mathf.FloorToInt(at.X), y = Mathf.FloorToInt(at.Y);
        for (var i = x; i <= x + 1; i++)
            for (var j = y; j <= y + 1; j++)
                if ((Road[Index(i, j)] - at.DistanceTo(new(i, j))) * Metres >= radius + 1.05f) return true;
        return false;
    }

    internal bool Dry(Vector2 at) => HeightAt(at) > Sea + .35f;

    /// <summary>How far a spot is from the level ground of a place, in metres.</summary>
    internal static float Outside(ClassicCountryPlace place, Vector2 at)
    {
        var off = (Ground(at) - Ground(place.At)).Abs() - place.Half;
        return off.Max(Vector2.Zero).Length();
    }

    internal static float Hash(int x, int y, int seed)
    {
        unchecked
        {
            var value = (uint)(x * 374761393 + y * 668265263 + seed * 974634777);
            value = (value ^ value >> 13) * 1274126177u;
            value ^= value >> 16;
            return (value & 0xffffff) / 16777216f;
        }
    }

    internal static float Noise(float x, float y, int seed)
    {
        int column = Mathf.FloorToInt(x), row = Mathf.FloorToInt(y);
        float u = x - column, v = y - row;
        u = u * u * u * (u * (u * 6 - 15) + 10);
        v = v * v * v * (v * (v * 6 - 15) + 10);
        return Mathf.Lerp(Mathf.Lerp(Hash(column, row, seed), Hash(column + 1, row, seed), u), Mathf.Lerp(Hash(column, row + 1, seed), Hash(column + 1, row + 1, seed), u), v);
    }

    internal static float Fractal(float x, float y, int octaves, int seed)
    {
        float sum = 0, whole = 0, share = 1;
        for (var octave = 0; octave < octaves; octave++)
        {
            sum += Noise(x, y, seed + octave) * share;
            whole += share;
            share *= .5f;
            (x, y) = (x * 1.62f - y * 1.18f + 13.7f, x * 1.18f + y * 1.62f - 7.1f);
        }
        return sum / whole;
    }

    /// <summary>How many printed discs were taken off the map.</summary>
    internal int Discs { get; private set; }
    // The first game prints a green disc with a bright rim over every place. It is ink: left there, every town would stand on
    // a green lawn. The wash is lifted out by the colour of the land around it and the rim is filled from just outside.
    private void CleanDiscs()
    {
        const int square = ClassicOverland.Square;
        const float wash = 20.5f, rim = 26;
        for (var middleY = square / 2; middleY < Height; middleY += square)
            for (var middleX = square / 2; middleX < Width; middleX += square)
            {
                Vector3 Mean(float from, float to)
                {
                    var sum = Vector3.Zero;
                    var count = 0;
                    for (var y = Math.Max(0, middleY - (int)to); y <= Math.Min(Height - 1, middleY + (int)to); y++)
                        for (var x = Math.Max(0, middleX - (int)to); x <= Math.Min(Width - 1, middleX + (int)to); x++)
                        {
                            if (x % square is 0 or 1 or square - 1 || y % square is 0 or 1 or square - 1) continue;
                            var far = new Vector2(x - middleX, y - middleY).Length();
                            if (far < from || far >= to) continue;
                            var at = (y * Width + x) * 4;
                            sum += new Vector3(Colours[at], Colours[at + 1], Colours[at + 2]);
                            count++;
                        }
                    return sum / Math.Max(1, count);
                }
                static float Green(Vector3 colour) => colour.Y / Math.Max(1, (colour.X + colour.Z) / 2);
                Vector3 inside = Mean(0, 19), edge = Mean(22, 24), around = Mean(28, 35);
                if (Green(inside) < 1.15f * Green(around) || Green(edge) < 1.5f * Green(around)) continue;
                Discs++;
                var lift = new Vector3(around.X / Math.Max(1, inside.X), around.Y / Math.Max(1, inside.Y), around.Z / Math.Max(1, inside.Z));
                for (var y = Math.Max(0, middleY - (int)rim); y <= Math.Min(Height - 1, middleY + (int)rim); y++)
                    for (var x = Math.Max(0, middleX - (int)rim); x <= Math.Min(Width - 1, middleX + (int)rim); x++)
                    {
                        var away = new Vector2(x - middleX, y - middleY);
                        var far = away.Length();
                        if (far >= rim) continue;
                        var at = (y * Width + x) * 4;
                        if (far < wash)
                        {
                            for (var part = 0; part < 3; part++) Colours[at + part] = (byte)Math.Clamp(Colours[at + part] * lift[part], 0, 255);
                            continue;
                        }
                        var from = new Vector2(middleX, middleY) + away * ((2 * rim - far) / far);
                        var source = Index((int)MathF.Round(from.X), (int)MathF.Round(from.Y)) * 4;
                        Buffer.BlockCopy(Colours, source, Colours, at, 3);
                    }
            }
    }

    // The original rules its map into squares with thin lines. They would lie across the land like roads.
    private void CleanLines()
    {
        var clean = (byte[])Colours.Clone();
        const int square = ClassicOverland.Square;
        Parallel.For(0, Height, y =>
        {
            for (var x = 0; x < Width; x++)
            {
                int across = x % square, down = y % square;
                bool Near(int at) => at <= 1 || at >= square - 1;
                var at = (y * Width + x) * 4;
                var yellow = Colours[at] > 90 && Colours[at + 1] > 70 && Colours[at + 2] < Colours[at] * .42f && Colours[at + 1] > Colours[at] * .62f;
                if (!Near(across) && !Near(down) && !yellow) continue;
                int red = 0, green = 0, blue = 0, count = 0;
                for (var v = -4; v <= 4; v++)
                    for (var u = -4; u <= 4; u++)
                    {
                        int column = x + u, row = y + v;
                        if (column < 0 || row < 0 || column >= Width || row >= Height || Near(column % square) || Near(row % square)) continue;
                        var from = (row * Width + column) * 4;
                        red += Colours[from];
                        green += Colours[from + 1];
                        blue += Colours[from + 2];
                        count++;
                    }
                if (count > 0)
                {
                    clean[at] = (byte)(red / count);
                    clean[at + 1] = (byte)(green / count);
                    clean[at + 2] = (byte)(blue / count);
                }
            }
        });
        Buffer.BlockCopy(clean, 0, Colours, 0, clean.Length);
    }

    private float[] Soft(float[] from, int reach)
    {
        foreach (var across in new[] { true, false })
        {
            var next = new float[from.Length];
            var source = from;
            int lines = across ? Height : Width, length = across ? Width : Height, step = across ? 1 : Width;
            Parallel.For(0, lines, line =>
            {
                var start = across ? line * Width : line;
                float sum = 0;
                var count = 0;
                for (var at = 0; at < Math.Min(reach, length); at++)
                {
                    sum += source[start + at * step];
                    count++;
                }
                for (var at = 0; at < length; at++)
                {
                    if (at + reach < length)
                    {
                        sum += source[start + (at + reach) * step];
                        count++;
                    }
                    if (at - reach - 1 >= 0)
                    {
                        sum -= source[start + (at - reach - 1) * step];
                        count--;
                    }
                    next[start + at * step] = sum / count;
                }
            });
            from = next;
        }
        return from;
    }

    // The sea is the smooth stretch of one colour that runs in from the western edge.
    private bool[] Shore()
    {
        const int block = 4;
        int columns = Width / block, rows = Height / block;
        var colour = new Vector3[columns * rows];
        var rough = new float[columns * rows];
        Parallel.For(0, rows, row =>
        {
            for (var column = 0; column < columns; column++)
            {
                var sum = Vector3.Zero;
                float light = 0, square = 0;
                var count = 0;
                for (var v = -2; v < block + 2; v++)
                    for (var u = -2; u < block + 2; u++)
                    {
                        var at = Index(column * block + u, row * block + v) * 4;
                        var one = new Vector3(Colours[at], Colours[at + 1], Colours[at + 2]);
                        sum += one;
                        var value = one.X * .3f + one.Y * .59f + one.Z * .11f;
                        light += value;
                        square += value * value;
                        count++;
                    }
                colour[row * columns + column] = sum / count;
                rough[row * columns + column] = MathF.Sqrt(Math.Max(0, square / count - light / count * (light / count)));
            }
        });
        // The south-western corner is open sea on both maps.
        var seeds = Enumerable.Range(rows * 3 / 4, rows / 4 - 2).Select(row => row * columns + 1).ToArray();
        var mean = seeds.Aggregate(Vector3.Zero, (sum, at) => sum + colour[at]) / seeds.Length;
        var still = seeds.Average(at => rough[at]);
        bool Open(int at) => (colour[at] - mean).Length() < 26 && rough[at] < still + 7;
        var sea = new bool[columns * rows];
        var pending = new Queue<int>();
        foreach (var at in seeds.Where(Open)) if (!sea[at])
        {
            sea[at] = true;
            pending.Enqueue(at);
        }
        while (pending.TryDequeue(out var cell))
            foreach (var next in new[] { cell % columns > 0 ? cell - 1 : -1, cell % columns < columns - 1 ? cell + 1 : -1, cell - columns, cell + columns })
                if (next >= 0 && next < sea.Length && !sea[next] && Open(next))
                {
                    sea[next] = true;
                    pending.Enqueue(next);
                }
        var fine = new float[Width * Height];
        Parallel.For(0, Height, y =>
        {
            for (var x = 0; x < Width; x++) fine[y * Width + x] = sea[Math.Min(rows - 1, y / block) * columns + Math.Min(columns - 1, x / block)] ? 1 : 0;
        });
        fine = Soft(Soft(fine, 4), 4);
        return [.. fine.Select((share, index) => share + (Fractal(index % Width * .06f, index / Width * .06f, 3, 5) - .5f) * .5f > .55f)];
    }

    // Whatever is drawn upon the sea and is no small rock is ink: a scale, a compass, a platform's mark.
    private void Strike()
    {
        var seen = new bool[Water.Length];
        var parts = new List<List<int>>();
        for (var start = 0; start < Water.Length; start++)
        {
            if (Water[start] || seen[start]) continue;
            var part = new List<int> { start };
            seen[start] = true;
            for (var at = 0; at < part.Count; at++)
            {
                var cell = part[at];
                int x = cell % Width;
                foreach (var next in new[] { x > 0 ? cell - 1 : -1, x < Width - 1 ? cell + 1 : -1, cell - Width, cell + Width })
                    if (next >= 0 && next < Water.Length && !Water[next] && !seen[next])
                    {
                        seen[next] = true;
                        part.Add(next);
                    }
            }
            parts.Add(part);
        }
        var most = parts.Max(part => part.Count);
        foreach (var part in parts.Where(part => part.Count != most && part.Count > 700)) foreach (var cell in part) Water[cell] = true;
        Parallel.For(0, Water.Length, index =>
        {
            if (Water[index])
            {
                Colours[index * 4] = 40;
                Colours[index * 4 + 1] = 52;
                Colours[index * 4 + 2] = 50;
            }
        });
    }

    private bool Away(Vector2 at)
    {
        for (var turn = 0; turn < 24; turn++) if (!Water[Index((int)(at.X + 70 * MathF.Cos(turn * Mathf.Tau / 24)), (int)(at.Y + 70 * MathF.Sin(turn * Mathf.Tau / 24)))]) return false;
        return true;
    }

    private float[] Roughness(ClassicOverland land)
    {
        var rough = new float[Width * Height];
        Parallel.For(0, Height, y =>
        {
            for (var x = 0; x < Width; x++)
                rough[y * Width + x] = land.Ground(Math.Min(x, land.Columns * ClassicOverland.Square - 1), Math.Min(y, land.Rows * ClassicOverland.Square - 1)) switch { "Mountain" => 1, "City" => .12f, "Coast" or "Ocean" => .3f, _ => .28f };
        });
        return Soft(Soft(rough, 26), 26);
    }

    /// <summary>How far the land goes on beyond the map, in cells of the map.</summary>
    internal const int Outskirts = 1920;
    private readonly ClassicCountryRanges _ranges;
    private readonly ClassicCountryLandforms _landforms;
    /// <summary>How much of the ground of a cell is the crust of a dry lake, and how much blown sand.</summary>
    internal (float Crust, float Sand) Cover(int x, int y) => _landforms.Cover(x, y);
    // How deep in the sea each cell lies: a half on the shore, one far out, nought well inland.
    private readonly float[] _shore;
    // Where the painted map shows hills. They are lit from one side, so whatever stands out from the land around it is taken as high.
    private readonly float[] _painted;

    private float[] Painted()
    {
        var light = new float[Width * Height];
        Parallel.For(0, light.Length, index => light[index] = (.3f * Colours[index * 4] + .59f * Colours[index * 4 + 1] + .11f * Colours[index * 4 + 2]) / 255);
        var near = Soft(Soft(light, 12), 12);
        var far = Soft(Soft(light, 45), 45);
        return [.. near.Zip(far, (here, around) => Math.Clamp((here - around) * 9, 0, 1))];
    }

    // What the edge of the map is like next to a spot beyond it: the farther out the spot, the longer the stretch of edge that counts.
    private float Along(float[] of, float x, float y)
    {
        float inX = Math.Clamp(x, 0, Width - 1), inY = Math.Clamp(y, 0, Height - 1);
        var beyond = Math.Max(Math.Abs(x - inX), Math.Abs(y - inY));
        if (beyond < 1) return of[(int)inY * Width + (int)inX];
        const int halves = 8;
        float sum = 0;
        for (var turn = -halves; turn <= halves; turn++)
        {
            var at = Edge(inX, inY, turn * beyond * .8f / halves);
            sum += of[at.Y * Width + at.X];
        }
        return sum / (2 * halves + 1);
    }

    // So many cells farther along the edge of the map, round its corners.
    private Vector2I Edge(float x, float y, float along)
    {
        int right = Width - 1, bottom = Height - 1, whole = 2 * (right + bottom);
        var at = y <= 0 ? x : x >= right ? right + y : y >= bottom ? right + bottom + right - x : whole - y;
        at = Mathf.PosMod(at + along, whole);
        return at < right ? new((int)at, 0) : at < right + bottom ? new(right, (int)at - right) : at < 2 * right + bottom ? new(2 * right + bottom - (int)at, bottom) : new(0, whole - (int)at);
    }

    private static float Past(float x, float y, int width, int height) => Math.Max(Math.Max(-x, x - width + 1), Math.Max(-y, y - height + 1));

    private float Shore(float x, float y) => Along(_shore, x, y) + (Fractal(x * .011f, y * .011f, 4, 5) - .5f) * .5f * Mathf.SmoothStep(0, 80, Past(x, y, Width, Height));
    private bool Sunk(float x, float y) => Shore(x, y) > .5f;

    /// <summary>By how much the ground rises in an age: hardly on the plains, more where hills are painted, most in the mountains, and fast beyond the map, where nobody crosses.</summary>
    private float Rise(float x, float y)
    {
        var wild = Mathf.SmoothStep(.36f, .9f, Along(Rugged, x, y));
        var beyond = Mathf.SmoothStep(60, 420, Past(x, y, Width, Height));
        wild = Math.Max(wild, beyond * Fractal(x * .004f, y * .004f, 3, 77) * 1.4f);
        // A range is nowhere of one height, and it does not end along a line.
        var swell = Fractal(x * .0065f + 3, y * .0065f, 3, 21);
        var uneven = Mathf.SmoothStep(.3f, .72f, swell);
        var rise = .35f + 1.1f * Fractal(x * .012f, y * .012f, 3, 3) + Along(_painted, x, y) * (1.3f + 2.2f * wild) + wild * (1.2f + 6.5f * uneven);
        // People settled in the open, and the mountains stand back from them.
        foreach (var place in Places) if (!place.Under && !place.AtSea) rise *= Mathf.Lerp(.4f, 1, Mathf.SmoothStep(0, 340, Outside(place, new(x, y))));
        return rise;
    }

    // Small stones and gullies, the coarser the wilder the land is.
    private static float Fine(float x, float y, float wild) => (Fractal(x * .09f, y * .09f, 4, 9) - .5f) * (1.4f + 7 * wild) - Math.Abs(Fractal(x * .034f, y * .034f, 4, 12) - .5f) * 34 * wild;

    // Hard layers in the hills stand out as steps with steep faces between them, here and there and never all round.
    private static float Bedded(float height, float x, float y, float wild)
    {
        const float thick = 31;
        var hard = Mathf.SmoothStep(.1f, .6f, wild) * Mathf.SmoothStep(.5f, .64f, Fractal(x * .013f, y * .013f, 3, 61));
        if (hard <= 0) return height;
        var layer = (height + (Fractal(x * .021f, y * .021f, 3, 44) - .5f) * 30) / thick;
        var whole = MathF.Floor(layer);
        var within = layer - whole;
        return height + (Mathf.SmoothStep(.36f, .64f, within) - within) * thick * hard * .8f;
    }

    // Towards the sea the land falls away, here as a cliff and there as a wide flat beach.
    private static float Coast(float height, float shore, float x, float y)
    {
        var inland = (.5f - shore) * 2;
        if (inland <= -.36f) return Sea - 9 * MathF.Pow(-inland, .8f);
        var steep = Mathf.Lerp(.3f, 1.7f, Mathf.SmoothStep(.3f, .7f, Fractal(x * .011f, y * .011f, 3, 17)));
        var rise = Math.Max(2.4f, height - Sea);
        var relief = inland < 0 ? -9 * MathF.Pow(-inland, .8f) : rise * MathF.Pow(inland, steep);
        // Use a common tangent on both sides of the water line. A flat beach against
        // a steep underwater shelf otherwise makes the edge follow individual triangles.
        var tangent = Math.Clamp(rise * MathF.Pow(.32f, steep - 1), 1.8f, 18);
        return Sea + Mathf.Lerp(tangent * inland, relief, Mathf.SmoothStep(.09f, .36f, Math.Abs(inland)));
    }

    private float[] Raise()
    {
        var land = _ranges.Closer(Width, Height, Rise, Sunk);
        Parallel.For(0, land.Length, index =>
        {
            int x = index % Width, y = index / Width;
            var wild = Mathf.SmoothStep(.36f, .9f, Rugged[index]);
            land[index] = _landforms.Shape(Coast(Bedded(land[index], x, y, wild) + Fine(x, y, wild), _shore[index], x, y), x, y);
        });
        return land;
    }

    private void Level()
    {
        foreach (var place in Places)
        {
            if (place.AtSea)
            {
                place.Level = Sea + 4;
                continue;
            }
            // A place is as high as the land around it lies on the whole, and never in the sea.
            if (place.Level == 0)
            {
                float sum = 0;
                var count = 0;
                for (var v = -30; v <= 30; v += 3) for (var u = -30; u <= 30; u += 3)
                {
                    sum += Heights[Index((int)place.At.X + u, (int)place.At.Y + v)];
                    count++;
                }
                place.Level = Math.Max(Sea + 3, sum / count + 1.5f); // The rain runs off it.
            }
        }
        // Between two that stand close by the ground is a slope one can walk.
        for (var turn = 0; turn < 8; turn++)
            foreach (var one in Places)
                foreach (var other in Places)
                {
                    if (one == other || one.AtSea || other.AtSea) continue;
                    var gap = ((Ground(one.At) - Ground(other.At)).Abs() - one.Half - other.Half).Max(Vector2.Zero).Length();
                    var most = Math.Max(.6f, gap * .16f);
                    var apart = one.Level - other.Level;
                    if (gap < 150 && Math.Abs(apart) > most)
                    {
                        var give = (Math.Abs(apart) - most) / 2 * Math.Sign(apart);
                        one.Level -= give;
                        other.Level += give;
                    }
                }
        Flatten(4, 75, true);
    }

    // The ground of a place is level to its edge, whatever stands near it; beyond, all that are near have their share in the slope.
    private void Flatten(float from, float to, bool dry)
    {
        const int reach = 130;
        var shares = new Dictionary<int, (float Sum, float Weight, float Least)>();
        foreach (var place in Places.Where(place => !place.AtSea))
            for (var y = Math.Max(0, (int)place.At.Y - reach); y < Math.Min(Height, place.At.Y + reach); y++)
                for (var x = Math.Max(0, (int)place.At.X - reach); x < Math.Min(Width, place.At.X + reach); x++)
                {
                    // The higher the land stands there, the farther off the slope begins, and it follows no ruler.
                    var off = Outside(place, new(x, y));
                    var step = Math.Abs(Heights[y * Width + x] - place.Level);
                    off -= Math.Max(0, off - from) * .55f * Fractal(x * .035f, y * .035f, 3, 88);
                    var share = Mathf.SmoothStep(from, Math.Min(to + step * 2.4f, 230), off);
                    if (share >= 1) continue;
                    var weight = (1 - share) / Math.Max(share, 1e-5f);
                    var had = shares.GetValueOrDefault(y * Width + x, (0, 0, 1));
                    shares[y * Width + x] = (had.Item1 + weight * place.Level, had.Item2 + weight, Math.Min(had.Item3, share));
                }
        foreach (var (index, (sum, weight, least)) in shares)
        {
            Heights[index] = (sum + Heights[index]) / (weight + 1);
            if (dry && least < .6f) Water[index] = false;
        }
    }

    // Every place is joined to the rest by the shortest set of roads, and to near neighbours besides.
    private void Lay(ClassicStreetLots lots)
    {
        var ashore = Enumerable.Range(0, Places.Length).Where(at => !Places[at].AtSea).ToArray();
        foreach (var place in ashore.Select(i => Places[i]).Where(place => place.Streets is { Sealed: true }))
            Lost.Add($"No open street approach to {place.Name}");
        // The campaign markers decide which towns connect. The physical
        // plots decide where each road starts and how its surface bends.
        var joined = new HashSet<int> { ashore[0] };
        var ways = new HashSet<(int, int)>();
        while (joined.Count < ashore.Length)
        {
            var (from, to) = (from one in joined from other in ashore where !joined.Contains(other) select (one, other)).MinBy(pair => Places[pair.one].Address.DistanceTo(Places[pair.other].Address));
            joined.Add(to);
            ways.Add((Math.Min(from, to), Math.Max(from, to)));
        }
        foreach (var one in ashore)
            foreach (var other in ashore.Where(other => other > one))
            {
                var direct = Places[one].Address.DistanceTo(Places[other].Address);
                if (direct < 330 && !Enumerable.Range(0, Places.Length).Any(by => by != one && by != other && Places[one].Address.DistanceTo(Places[by].Address) + Places[by].Address.DistanceTo(Places[other].Address) < direct * 1.25f)) ways.Add((one, other));
            }
        var laid = new Vector2[ways.Count][];
        var list = ways.ToArray();
        Parallel.For(0, list.Length, index => laid[index] = Joined(Way(Places[list[index].Item1].At, Places[list[index].Item2].At, lots), Places[list[index].Item1], Places[list[index].Item2]));
        for (var i = 0; i < laid.Length; i++)
            if (laid[i].Length < 2) Lost.Add($"No clear crossing from {Places[list[i].Item1].Name} to {Places[list[i].Item2].Name}");
        // Where stretches of road lie near each other each has its say in the height of the ground, the more the nearer it is, so that no step is left between two.
        const float wide = 16;
        var beds = new float[Heights.Length];
        var says = new float[Heights.Length];
        foreach (var way in laid.Where(way => way.Length > 1))
        {
            Roads.Add(way);
            int first = Places.Any(place => place.Streets is not null && place.At == way[0]) ? 1 : 0, last = way.Length - 1 - (Places.Any(place => place.Streets is not null && place.At == way[^1]) ? 1 : 0);
            var profile = way.Select(at => Heights[Index((int)at.X, (int)at.Y)]).ToArray();
            var gentle = profile.Select((_, at) => Enumerable.Range(at - 14, 29).Average(near => profile[Math.Clamp(near, 0, profile.Length - 1)])).ToArray();
            for (var at = first; at < last; at++)
            {
                Vector2 from = way[at], to = way[at + 1];
                var low = from.Min(to) - Vector2.One * 16;
                var high = from.Max(to) + Vector2.One * 16;
                var along = to - from;
                var length = along.LengthSquared();
                if (length == 0) continue;
                for (var y = Math.Max(0, (int)low.Y); y <= Math.Min(Height - 1, high.Y); y++)
                    for (var x = Math.Max(0, (int)low.X); x <= Math.Min(Width - 1, high.X); x++)
                    {
                        var spot = new Vector2(x, y);
                        var share = Math.Clamp((spot - from).Dot(along) / length, 0, 1);
                        var off = spot.DistanceTo(from + along * share);
                        var index = y * Width + x;
                        if (off >= wide) continue;
                        var say = (1 - off / wide) / (off * off + .25f);
                        say *= say;
                        beds[index] += Mathf.Lerp(gentle[at], gentle[at + 1], share) * say;
                        says[index] += say;
                        Road[index] = Math.Min(Road[index], off);
                    }
            }
        }
        for (var index = 0; index < says.Length; index++)
        {
            if (says[index] == 0) continue;
            Heights[index] = Math.Max(Math.Min(Heights[index], Sea + 1.2f), Mathf.Lerp(beds[index] / says[index], Heights[index], Mathf.SmoothStep(1.6f, 14, Road[index])));
            if (Road[index] < 3)
            {
                Heights[index] = Math.Max(Heights[index], Sea + 1.2f);
                Water[index] = false;
            }
        }
    }

    // A street lies on the ground as it is; the city was built on a plain.
    private void Pave(ClassicCountryStreet street)
    {
        const int wide = 16;
        var way = street.Way.Select(spot => new Vector2(spot[0], spot[1])).ToArray();
        foreach (var (from, to) in way.Zip(way.Skip(1)))
        {
            var along = to - from;
            var low = from.Min(to) - Vector2.One * wide;
            var high = from.Max(to) + Vector2.One * wide;
            for (var y = Math.Max(0, (int)low.Y); y <= Math.Min(Height - 1, high.Y); y++)
                for (var x = Math.Max(0, (int)low.X); x <= Math.Min(Width - 1, high.X); x++)
                {
                    var spot = new Vector2(x, y);
                    var share = Math.Clamp((spot - from).Dot(along) / along.LengthSquared(), 0, 1);
                    Road[y * Width + x] = Math.Min(Road[y * Width + x], spot.DistanceTo(from + along * share));
                }
        }
    }

    // A road does not run at the middle of a town but in where there is room, and on to a street. Its first and last leg, from
    // there to the middle, are streets already and not laid.
    private static Vector2[] Joined(Vector2[] way, ClassicCountryPlace from, ClassicCountryPlace to)
    {
        if (way.Length < 2) return [];
        const float before = 26;
        int first = Array.FindIndex(way, spot => Outside(from, spot) > before), last = Array.FindLastIndex(way, spot => Outside(to, spot) > before);
        if (first < 0 || last < 0 || first > last)
        {
            // Two that lie side by side are joined where their ways in come nearest to each other.
            Vector2[] near = from.Streets?.From(to.At).Reverse().ToArray() ?? [from.At], far = to.Streets?.From(from.At) ?? [to.At];
            var crossings = from a in Enumerable.Range(0, near.Length)
                            from b in Enumerable.Range(0, far.Length)
                            orderby near[a].DistanceTo(far[b]) * 1.5f + (a + far.Length - b) * .4f
                            select (a, b);
            foreach (var (one, other) in crossings)
            {
                if (from.Streets?.ClearChord(near[one], far[other]) == false ||
                    to.Streets?.ClearChord(near[one], far[other]) == false) continue;
                return [from.At, .. near[..(one + 1)], .. far[other..], to.At];
            }
            return [];
        }
        Vector2[] head = from.Streets is { } away ? [from.At, .. away.From(way[first]).Reverse()] : way[..first], tail = to.Streets is { } in_ ? [.. in_.From(way[last]), to.At] : way[(last + 1)..];
        return [.. head, .. way[first..(last + 1)], .. tail];
    }

    private Vector2[] Way(Vector2 start, Vector2 goal, ClassicStreetLots lots)
    {
        const int grid = ClassicStreetLots.Step;
        int columns = Width / grid, rows = Height / grid;
        int Node(Vector2 at) => Math.Clamp((int)at.Y / grid, 0, rows - 1) * columns + Math.Clamp((int)at.X / grid, 0, columns - 1);
        int from = Node(start), to = Node(goal);
        var cost = new float[columns * rows];
        Array.Fill(cost, float.MaxValue);
        var before = new int[cost.Length];
        Array.Fill(before, -1);
        var open = new PriorityQueue<int, float>();
        cost[from] = 0;
        open.Enqueue(from, 0);
        float High(int node) => Heights[Index(node % columns * grid + 2, node / columns * grid + 2)];
        while (open.TryDequeue(out var node, out _))
        {
            if (node == to) break;
            int x = node % columns, y = node / columns;
            for (var v = -1; v <= 1; v++)
                for (var u = -1; u <= 1; u++)
                {
                    if ((u, v) == (0, 0) || x + u < 0 || y + v < 0 || x + u >= columns || y + v >= rows) continue;
                    if (lots.Shut(node, u, v)) continue;
                    var next = (y + v) * columns + x + u;
                    var length = MathF.Sqrt(u * u + v * v);
                    var climb = Math.Abs(High(next) - High(node)) / (length * grid * Metres);
                    var price = cost[node] + length * (1 + 14 * climb + 40 * climb * climb + (Water[Index((x + u) * grid + 2, (y + v) * grid + 2)] ? 30 : 0) + .5f * Hash(x + u, y + v, 31) + 2.2f * Fractal((x + u) * .16f, (y + v) * .16f, 2, 33));
                    if (price >= cost[next]) continue;
                    cost[next] = price;
                    before[next] = node;
                    open.Enqueue(next, price + (new Vector2(x + u, y + v) - new Vector2(to % columns, to / columns)).Length());
                }
        }
        if (from != to && before[to] == -1) return [];
        var path = new List<Vector2> { goal };
        for (var node = before[to]; node >= 0 && node != from; node = before[node]) path.Add(new(node % columns * grid + 2, node / columns * grid + 2));
        path.Add(start);
        path.Reverse();
        for (var pass = 0; pass < 4; pass++)
        {
            var round = new List<Vector2> { path[0] };
            for (var at = 0; at + 1 < path.Count; at++)
            {
                round.Add(path[at].Lerp(path[at + 1], .25f));
                round.Add(path[at].Lerp(path[at + 1], .75f));
            }
            round.Add(path[^1]);
            List<Vector2> smoothed = pass < 2 ? round : [.. round.Where((_, at) => at % 2 == 0 || at == round.Count - 1)];
            if (!lots.Clear(smoothed)) break;
            path = smoothed;
        }
        return [.. path];
    }
}
