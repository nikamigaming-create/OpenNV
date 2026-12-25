using Godot;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>A town, vault or other place standing in the land. Its own map, laid square to the hexes, fills the level ground around it.</summary>
internal sealed record ClassicCountryPlace(int Area, string Name, Vector2 At, ClassicTravelStop[] Ways)
{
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
    internal static Vector2 Ground(Vector2 at) => (East * at.X + South * at.Y) * Metres;
    internal static Vector2 Map(Vector2 ground) => new Vector2(ground.Dot(East), ground.Dot(South)) / Metres;

    internal ClassicCountryMap(Image picture, ClassicOverland land, ClassicCountryPlace[] places, ClassicSiteRecipe[]? sites = null)
    {
        Width = picture.GetWidth(); Height = picture.GetHeight(); Places = places; Colours = picture.GetData();
        if (picture.GetFormat() != Image.Format.Rgba8 || Colours.Length < Width * Height * 4) throw new InvalidDataException("The world map cannot be raised into land.");
        CleanDiscs(); CleanLines(); Water = Shore(); Strike(); foreach (var place in places) place.AtSea = Away(place.At); Rugged = Roughness(land); Heights = Raise(); Road = new float[Width * Height]; Array.Fill(Road, 16);
        Level(); Lay(); Level(); foreach (var site in sites ?? []) Settle(site); foreach (var place in places.Where(place => place.Under)) Open(place);
        Washes = ClassicCountryWashes.Of(Heights, Water, Width, Height); var around = Soft(Soft(Heights, 9), 9); Hollow = [.. around.Zip(Heights, (whole, here) => whole - here)];
    }

    /// <summary>A stretch of ground somebody was met on, level for as long as the party is there.</summary>
    internal ClassicCountryPlace? Clearing { get; private set; }
    internal void Clear(Vector2? at) => Clearing = at is { } spot ? new(-1, "", spot, []) { Level = HeightAt(spot) } : null;

    /// <summary>The spots made by hand, and those that found no place.</summary>
    internal List<ClassicCountrySite> Sites { get; } = [];
    internal List<string> Lost { get; } = [];
    private void Settle(ClassicSiteRecipe recipe)
    {
        bool Within(Vector2 spot) => spot.X >= 8 && spot.Y >= 8 && spot.X <= Width - 9 && spot.Y <= Height - 9;
        bool Taken(Vector2 spot, bool moved) => !Within(spot) || Places.Any(place => Outside(place, spot) < recipe.Clear + 2) ||
            moved && Sites.Any(site => site.Far(spot) < site.Recipe.Clear + recipe.Clear);
        Vector2 at; var yaw = Mathf.DegToRad(recipe.Turn); float level;
        if (recipe.Between is { Length: 2 } ends)
        {
            ClassicCountryPlace? Named(string name) => Places.FirstOrDefault(place => place.Name.StartsWith(name, StringComparison.OrdinalIgnoreCase));
            if (Named(ends[0]) is not { } from || Named(ends[1]) is not { } to) { Lost.Add($"{recipe.Name}: no place {ends[0]} or {ends[1]}"); return; }
            var road = Roads.Select(way => way[0].DistanceTo(from.At) < 6 && way[^1].DistanceTo(to.At) < 6 ? way : way[^1].DistanceTo(from.At) < 6 && way[0].DistanceTo(to.At) < 6 ? [.. way.Reverse()] : null).FirstOrDefault(way => way is not null);
            if (road is null) { Lost.Add($"{recipe.Name}: no road from {ends[0]} to {ends[1]}"); return; }
            var length = road.Zip(road.Skip(1)).Sum(pair => pair.First.DistanceTo(pair.Second)); var turn = yaw;
            (at, yaw, level) = Beside(recipe.Share, 0);
            // Where a town has taken the spot, the nearest free one along the same road does, or one farther from its edge.
            if (Taken(at, false))
                foreach (var (share, aside) in new[] { 0f, 30, 60, 90 }.SelectMany(aside => Enumerable.Range(1, 49).Select(step => step / 50f).OrderBy(share => Math.Abs(share - recipe.Share)).Select(share => (share, aside))))
                {
                    var free = Beside(share, aside); if (Taken(free.At, true)) continue;
                    (at, yaw, level) = free; break;
                }
            (Vector2 At, float Yaw, float Level) Beside(float share, float farther)
            {
                var far = share * length; var step = 0; var aside = recipe.Aside + (recipe.Aside < 0 ? -farther : farther);
                while (step + 2 < road.Length && far > road[step].DistanceTo(road[step + 1])) { far -= road[step].DistanceTo(road[step + 1]); step++; }
                var on = road[step].MoveToward(road[step + 1], far); var way = (Ground(road[Math.Min(road.Length - 1, step + 3)]) - Ground(road[Math.Max(0, step - 2)])).Normalized(); var right = new Vector2(-way.Y, way.X);
                var beside = Map(Ground(on) + right * aside); var facing = aside > 0 ? -right : right;
                return (beside, turn + Mathf.Atan2(facing.X, facing.Y), Math.Abs(aside) < 50 || !Within(beside) ? HeightAt(on) : HeightAt(beside));
            }
        }
        else if (recipe.At is { Length: 2 } spot) { at = new(spot[0], spot[1]); level = HeightAt(at); }
        else { Lost.Add(recipe.Name + ": no spot is given"); return; }
        if (Taken(at, false)) { Lost.Add($"{recipe.Name}: {at} lies in a town or over the edge"); return; }
        level = Math.Max(level, Sea + 1); var reach = (int)MathF.Ceiling(recipe.Clear * 2.4f / Metres);
        for (var y = Math.Max(0, (int)at.Y - reach); y <= Math.Min(Height - 1, at.Y + reach); y++)
            for (var x = Math.Max(0, (int)at.X - reach); x <= Math.Min(Width - 1, at.X + reach); x++)
            {
                var share = 1 - Mathf.SmoothStep(recipe.Clear, recipe.Clear * 2.3f, at.DistanceTo(new(x, y)) * Metres); var index = y * Width + x; if (share <= 0) continue;
                Heights[index] = Mathf.Lerp(Heights[index], level, share); if (share > .5f) Water[index] = false;
            }
        Sites.Add(new(recipe, at, yaw, level));
    }

    // The ground climbs behind a way in, and the road comes up to its front.
    private void Open(ClassicCountryPlace place)
    {
        var road = Roads.SelectMany(way => way).Where(spot => spot.DistanceTo(place.At) is > 5 and < 30).ToArray(); var ground = Ground(place.At);
        place.Opens = road.Length == 0 ? Vector2.Down : road.Aggregate(Vector2.Zero, (sum, spot) => sum + (Ground(spot) - ground).Normalized()).Normalized();
        if (!place.Opens.IsNormalized()) place.Opens = Vector2.Down;
        for (var y = Math.Max(0, (int)place.At.Y - 40); y < Math.Min(Height, place.At.Y + 40); y++)
            for (var x = Math.Max(0, (int)place.At.X - 40); x < Math.Min(Width, place.At.X + 40); x++)
            {
                var off = Ground(new(x, y)) - ground; var back = -off.Dot(place.Opens); var aside = Math.Abs(off.Dot(place.Opens.Orthogonal()));
                var rise = Mathf.SmoothStep(5, 15, back) * (1 - Mathf.SmoothStep(16, 62, aside)) * (1 - Mathf.SmoothStep(38, 105, back)); var index = y * Width + x;
                if (rise > 0) Heights[index] = Math.Max(Heights[index], place.Level + rise * (17 + 6 * Fractal(x * .1f, y * .1f, 3, 19)));
            }
    }

    private int Index(int x, int y) => Math.Clamp(y, 0, Height - 1) * Width + Math.Clamp(x, 0, Width - 1);

    /// <summary>The height of the ground at a spot of the map, over the same two triangles that are drawn there.</summary>
    internal float HeightAt(Vector2 at)
    {
        int x = Mathf.FloorToInt(at.X), y = Mathf.FloorToInt(at.Y); float u = at.X - x, v = at.Y - y;
        float a = Cell(x, y), b = Cell(x + 1, y), c = Cell(x, y + 1), d = Cell(x + 1, y + 1);
        return u + v <= 1 ? a + (b - a) * u + (c - a) * v : d + (c - d) * (1 - u) + (b - d) * (1 - v);
    }

    /// <summary>Beyond its edges the land goes on as its own mirror image and climbs into mountains nobody crosses, which sink into the sea behind.</summary>
    internal float Cell(int x, int y)
    {
        var beyond = Math.Max(Math.Max(-x, x - Width + 1), Math.Max(-y, y - Height + 1));
        if (beyond <= 0)
        {
            var height = Heights[y * Width + x];
            return Clearing is { } here && Outside(here, new(x, y)) is < 70 and var off ? Mathf.Lerp(here.Level, height, Mathf.SmoothStep(4, 70, off)) : height;
        }
        var mirrored = Mirrored(y, Height) * Width + Mirrored(x, Width); if (Water[mirrored]) return Heights[mirrored];
        const int outskirts = ClassicCountryLand.Outskirts; var ridge = 1 - Math.Abs(2 * Fractal(x * .009f, y * .009f, 5, 77) - 1);
        var raised = Heights[mirrored] + Mathf.SmoothStep(0, outskirts * .45f, beyond) * (45 + 130 * ridge * ridge);
        return Mathf.Lerp(raised, Sea - 8, Mathf.SmoothStep(outskirts * .55f, outskirts * .97f, beyond));
    }

    private static int Mirrored(int at, int length) => length - 1 - Math.Abs(length - 1 - Math.Abs(at));

    internal float Slope(Vector2 at) => new Vector2(HeightAt(at + Vector2.Right * .5f) - HeightAt(at - Vector2.Right * .5f), HeightAt(at + Vector2.Down * .5f) - HeightAt(at - Vector2.Down * .5f)).Length() / Metres;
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
            var value = (uint)(x * 374761393 + y * 668265263 + seed * 974634777); value = (value ^ value >> 13) * 1274126177u; value ^= value >> 16;
            return (value & 0xffffff) / 16777216f;
        }
    }

    internal static float Noise(float x, float y, int seed)
    {
        int column = Mathf.FloorToInt(x), row = Mathf.FloorToInt(y); float u = x - column, v = y - row; u = u * u * u * (u * (u * 6 - 15) + 10); v = v * v * v * (v * (v * 6 - 15) + 10);
        return Mathf.Lerp(Mathf.Lerp(Hash(column, row, seed), Hash(column + 1, row, seed), u), Mathf.Lerp(Hash(column, row + 1, seed), Hash(column + 1, row + 1, seed), u), v);
    }

    internal static float Fractal(float x, float y, int octaves, int seed)
    {
        float sum = 0, whole = 0, share = 1;
        for (var octave = 0; octave < octaves; octave++) { sum += Noise(x, y, seed + octave) * share; whole += share; share *= .5f; (x, y) = (x * 1.62f - y * 1.18f + 13.7f, x * 1.18f + y * 1.62f - 7.1f); }
        return sum / whole;
    }

    /// <summary>How many printed discs were taken off the map.</summary>
    internal int Discs { get; private set; }
    // The first game prints a green disc with a bright rim over every place. It is ink: left there, every town would stand on
    // a green lawn. The wash is lifted out by the colour of the land around it and the rim is filled from just outside.
    private void CleanDiscs()
    {
        const int square = ClassicOverland.Square; const float wash = 20.5f, rim = 26;
        for (var middleY = square / 2; middleY < Height; middleY += square)
            for (var middleX = square / 2; middleX < Width; middleX += square)
            {
                Vector3 Mean(float from, float to)
                {
                    var sum = Vector3.Zero; var count = 0;
                    for (var y = Math.Max(0, middleY - (int)to); y <= Math.Min(Height - 1, middleY + (int)to); y++)
                        for (var x = Math.Max(0, middleX - (int)to); x <= Math.Min(Width - 1, middleX + (int)to); x++)
                        {
                            if (x % square is 0 or 1 or square - 1 || y % square is 0 or 1 or square - 1) continue;
                            var far = new Vector2(x - middleX, y - middleY).Length(); if (far < from || far >= to) continue;
                            var at = (y * Width + x) * 4; sum += new Vector3(Colours[at], Colours[at + 1], Colours[at + 2]); count++;
                        }
                    return sum / Math.Max(1, count);
                }
                static float Green(Vector3 colour) => colour.Y / Math.Max(1, (colour.X + colour.Z) / 2);
                Vector3 inside = Mean(0, 19), edge = Mean(22, 24), around = Mean(28, 35);
                if (Green(inside) < 1.15f * Green(around) || Green(edge) < 1.5f * Green(around)) continue;
                Discs++; var lift = new Vector3(around.X / Math.Max(1, inside.X), around.Y / Math.Max(1, inside.Y), around.Z / Math.Max(1, inside.Z));
                for (var y = Math.Max(0, middleY - (int)rim); y <= Math.Min(Height - 1, middleY + (int)rim); y++)
                    for (var x = Math.Max(0, middleX - (int)rim); x <= Math.Min(Width - 1, middleX + (int)rim); x++)
                    {
                        var away = new Vector2(x - middleX, y - middleY); var far = away.Length(); if (far >= rim) continue; var at = (y * Width + x) * 4;
                        if (far < wash)
                        {
                            for (var part = 0; part < 3; part++) Colours[at + part] = (byte)Math.Clamp(Colours[at + part] * lift[part], 0, 255);
                            continue;
                        }
                        var from = new Vector2(middleX, middleY) + away * ((2 * rim - far) / far);
                        var source = Index((int)MathF.Round(from.X), (int)MathF.Round(from.Y)) * 4; Buffer.BlockCopy(Colours, source, Colours, at, 3);
                    }
            }
    }

    // The original rules its map into squares with thin lines. They would lie across the land like roads.
    private void CleanLines()
    {
        var clean = (byte[])Colours.Clone(); const int square = ClassicOverland.Square;
        Parallel.For(0, Height, y =>
        {
            for (var x = 0; x < Width; x++)
            {
                int across = x % square, down = y % square; bool Near(int at) => at <= 1 || at >= square - 1; var at = (y * Width + x) * 4;
                var yellow = Colours[at] > 90 && Colours[at + 1] > 70 && Colours[at + 2] < Colours[at] * .42f && Colours[at + 1] > Colours[at] * .62f;
                if (!Near(across) && !Near(down) && !yellow) continue;
                int red = 0, green = 0, blue = 0, count = 0;
                for (var v = -4; v <= 4; v++)
                    for (var u = -4; u <= 4; u++)
                    {
                        int column = x + u, row = y + v;
                        if (column < 0 || row < 0 || column >= Width || row >= Height || Near(column % square) || Near(row % square)) continue;
                        var from = (row * Width + column) * 4; red += Colours[from]; green += Colours[from + 1]; blue += Colours[from + 2]; count++;
                    }
                if (count > 0) { clean[at] = (byte)(red / count); clean[at + 1] = (byte)(green / count); clean[at + 2] = (byte)(blue / count); }
            }
        });
        Buffer.BlockCopy(clean, 0, Colours, 0, clean.Length);
    }

    private float[] Soft(float[] from, int reach)
    {
        foreach (var across in new[] { true, false })
        {
            var next = new float[from.Length]; var source = from; int lines = across ? Height : Width, length = across ? Width : Height, step = across ? 1 : Width;
            Parallel.For(0, lines, line =>
            {
                var start = across ? line * Width : line; float sum = 0; var count = 0;
                for (var at = 0; at < Math.Min(reach, length); at++) { sum += source[start + at * step]; count++; }
                for (var at = 0; at < length; at++)
                {
                    if (at + reach < length) { sum += source[start + (at + reach) * step]; count++; }
                    if (at - reach - 1 >= 0) { sum -= source[start + (at - reach - 1) * step]; count--; }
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
        const int block = 4; int columns = Width / block, rows = Height / block; var colour = new Vector3[columns * rows]; var rough = new float[columns * rows];
        Parallel.For(0, rows, row =>
        {
            for (var column = 0; column < columns; column++)
            {
                var sum = Vector3.Zero; float light = 0, square = 0; var count = 0;
                for (var v = -2; v < block + 2; v++)
                    for (var u = -2; u < block + 2; u++)
                    {
                        var at = Index(column * block + u, row * block + v) * 4; var one = new Vector3(Colours[at], Colours[at + 1], Colours[at + 2]);
                        sum += one; var value = one.X * .3f + one.Y * .59f + one.Z * .11f; light += value; square += value * value; count++;
                    }
                colour[row * columns + column] = sum / count; rough[row * columns + column] = MathF.Sqrt(Math.Max(0, square / count - light / count * (light / count)));
            }
        });
        // The south-western corner is open sea on both maps.
        var seeds = Enumerable.Range(rows * 3 / 4, rows / 4 - 2).Select(row => row * columns + 1).ToArray();
        var mean = seeds.Aggregate(Vector3.Zero, (sum, at) => sum + colour[at]) / seeds.Length; var still = seeds.Average(at => rough[at]);
        bool Open(int at) => (colour[at] - mean).Length() < 26 && rough[at] < still + 7;
        var sea = new bool[columns * rows]; var pending = new Queue<int>(); foreach (var at in seeds.Where(Open)) if (!sea[at]) { sea[at] = true; pending.Enqueue(at); }
        while (pending.TryDequeue(out var cell))
            foreach (var next in new[] { cell % columns > 0 ? cell - 1 : -1, cell % columns < columns - 1 ? cell + 1 : -1, cell - columns, cell + columns })
                if (next >= 0 && next < sea.Length && !sea[next] && Open(next)) { sea[next] = true; pending.Enqueue(next); }
        var fine = new float[Width * Height];
        Parallel.For(0, Height, y => { for (var x = 0; x < Width; x++) fine[y * Width + x] = sea[Math.Min(rows - 1, y / block) * columns + Math.Min(columns - 1, x / block)] ? 1 : 0; });
        fine = Soft(Soft(fine, 4), 4);
        return [.. fine.Select((share, index) => share + (Fractal(index % Width * .06f, index / Width * .06f, 3, 5) - .5f) * .5f > .55f)];
    }

    // Whatever is drawn upon the sea and is no small rock is ink: a scale, a compass, a platform's mark.
    private void Strike()
    {
        var seen = new bool[Water.Length]; var parts = new List<List<int>>();
        for (var start = 0; start < Water.Length; start++)
        {
            if (Water[start] || seen[start]) continue;
            var part = new List<int> { start }; seen[start] = true;
            for (var at = 0; at < part.Count; at++)
            {
                var cell = part[at]; int x = cell % Width;
                foreach (var next in new[] { x > 0 ? cell - 1 : -1, x < Width - 1 ? cell + 1 : -1, cell - Width, cell + Width })
                    if (next >= 0 && next < Water.Length && !Water[next] && !seen[next]) { seen[next] = true; part.Add(next); }
            }
            parts.Add(part);
        }
        var most = parts.Max(part => part.Count);
        foreach (var part in parts.Where(part => part.Count != most && part.Count > 700)) foreach (var cell in part) Water[cell] = true;
        Parallel.For(0, Water.Length, index => { if (Water[index]) { Colours[index * 4] = 40; Colours[index * 4 + 1] = 52; Colours[index * 4 + 2] = 50; } });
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

    // The painted hills are lit from one side. What stands out from the land around it is taken as high.
    private float[] Raise()
    {
        var light = new float[Width * Height];
        Parallel.For(0, light.Length, index => light[index] = (.3f * Colours[index * 4] + .59f * Colours[index * 4 + 1] + .11f * Colours[index * 4 + 2]) / 255);
        var near = Soft(Soft(light, 6), 6); var far = Soft(Soft(light, 45), 45); var shore = Soft(Soft([.. Water.Select(wet => wet ? 1f : 0)], 7), 7);
        var land = new float[light.Length]; var soft = new float[light.Length];
        Parallel.For(0, light.Length, index =>
        {
            int x = index % Width, y = index / Width; var wild = Rugged[index];
            // Long swells everywhere, broken ridges where the map shows mountains.
            var ridge = 1 - Math.Abs(2 * Fractal(x * .018f, y * .018f, 5, 21) - 1); ridge *= ridge;
            land[index] = Water[index] ? Sea - .6f : 7 + Math.Clamp((near[index] - far[index]) * 3.2f, -.3f, 1) * (16 + 60 * wild) + (Fractal(x * .012f, y * .012f, 4, 3) - .5f) * 16
                + ridge * 95 * Mathf.SmoothStep(.34f, .95f, wild) + (Fractal(x * .09f, y * .09f, 3, 9) - .5f) * (1.6f + 9 * wild);
            soft[index] = Mathf.Lerp(.012f, .06f, Mathf.SmoothStep(.2f, .8f, wild));
        });
        const int ages = 3;
        for (var age = 0; age < ages; age++) ClassicCountryRain.Fall(land, Water, Width, Height).Wear(land, soft, Width);

        var bold = new float[light.Length];
        Parallel.For(0, light.Length, index =>
        {
            int x = index % Width, y = index / Width; var height = land[index];
            // Hard layers in the hills stand out as steps, with steep faces between them.
            const float thick = 12.5f; var layers = Mathf.SmoothStep(.35f, .7f, Rugged[index]) * Mathf.SmoothStep(.25f, .55f, Fractal(x * .02f, y * .02f, 2, 61));
            var layer = (height + (Fractal(x * .03f, y * .03f, 3, 44) - .5f) * 9) / thick; var whole = MathF.Floor(layer);
            height = Mathf.Lerp(height, (whole + Mathf.SmoothStep(.38f, .62f, layer - whole)) * thick + (layer - whole) * 1.2f, layers * .85f);
            var wet = shore[index];
            bold[index] = Water[index] ? Mathf.Lerp(Sea - .6f, Sea - 9, Mathf.SmoothStep(.5f, 1, wet)) : Mathf.Lerp(Math.Max(Sea + 2.4f, height), Sea + .5f, Mathf.SmoothStep(.02f, .5f, wet));
        });
        return Soft(bold, 1);
    }

    private void Level()
    {
        foreach (var place in Places)
        {
            if (place.AtSea) { place.Level = Sea + 4; continue; }
            // A place is as high as the land around it lies on the whole, and never in the sea.
            if (place.Level == 0)
            {
                float sum = 0; var count = 0;
                for (var v = -30; v <= 30; v += 3) for (var u = -30; u <= 30; u += 3) { sum += Heights[Index((int)place.At.X + u, (int)place.At.Y + v)]; count++; }
                place.Level = Math.Max(Sea + 3, sum / count);
            }
        }
        // Between two that stand close by the ground is a slope one can walk.
        for (var turn = 0; turn < 8; turn++)
            foreach (var one in Places)
                foreach (var other in Places)
                {
                    if (one == other || one.AtSea || other.AtSea) continue;
                    var gap = ((Ground(one.At) - Ground(other.At)).Abs() - one.Half - other.Half).Max(Vector2.Zero).Length(); var most = Math.Max(.6f, gap * .16f); var apart = one.Level - other.Level;
                    if (gap < 150 && Math.Abs(apart) > most) { var give = (Math.Abs(apart) - most) / 2 * Math.Sign(apart); one.Level -= give; other.Level += give; }
                }
        Flatten(4, 75, true);
    }

    // The ground of a place is level to its edge, whatever stands near it; beyond, all that are near have their share in the slope.
    private void Flatten(float from, float to, bool dry)
    {
        const int reach = 75; var shares = new Dictionary<int, (float Sum, float Weight, float Least)>();
        foreach (var place in Places.Where(place => !place.AtSea))
            for (var y = Math.Max(0, (int)place.At.Y - reach); y < Math.Min(Height, place.At.Y + reach); y++)
                for (var x = Math.Max(0, (int)place.At.X - reach); x < Math.Min(Width, place.At.X + reach); x++)
                {
                    var share = Mathf.SmoothStep(from, to, Outside(place, new(x, y))); if (share >= 1) continue;
                    var weight = (1 - share) / Math.Max(share, 1e-5f); var had = shares.GetValueOrDefault(y * Width + x, (0, 0, 1)); shares[y * Width + x] = (had.Item1 + weight * place.Level, had.Item2 + weight, Math.Min(had.Item3, share));
                }
        foreach (var (index, (sum, weight, least)) in shares) { Heights[index] = (sum + Heights[index]) / (weight + 1); if (dry && least < .6f) Water[index] = false; }
    }

    // Every place is joined to the rest by the shortest set of roads, and to near neighbours besides.
    private void Lay()
    {
        var ashore = Enumerable.Range(0, Places.Length).Where(at => !Places[at].AtSea).ToArray(); var joined = new HashSet<int> { ashore[0] }; var ways = new HashSet<(int, int)>();
        while (joined.Count < ashore.Length)
        {
            var (from, to) = (from one in joined from other in ashore where !joined.Contains(other) select (one, other)).MinBy(pair => Places[pair.one].At.DistanceTo(Places[pair.other].At));
            joined.Add(to); ways.Add((Math.Min(from, to), Math.Max(from, to)));
        }
        foreach (var one in ashore)
            foreach (var other in ashore.Where(other => other > one))
            {
                var direct = Places[one].At.DistanceTo(Places[other].At);
                if (direct < 330 && !Enumerable.Range(0, Places.Length).Any(by => by != one && by != other && Places[one].At.DistanceTo(Places[by].At) + Places[by].At.DistanceTo(Places[other].At) < direct * 1.25f)) ways.Add((one, other));
            }
        var laid = new Vector2[ways.Count][]; var list = ways.ToArray();
        Parallel.For(0, list.Length, index => laid[index] = Joined(Way(Places[list[index].Item1].At, Places[list[index].Item2].At), Places[list[index].Item1], Places[list[index].Item2]));
        var heights = (float[])Heights.Clone();
        foreach (var way in laid.Where(way => way.Length > 1))
        {
            Roads.Add(way); int first = Places.Any(place => place.Streets is not null && place.At == way[0]) ? 1 : 0, last = way.Length - 1 - (Places.Any(place => place.Streets is not null && place.At == way[^1]) ? 1 : 0);
            var profile = way.Select(at => heights[Index((int)at.X, (int)at.Y)]).ToArray();
            var gentle = profile.Select((_, at) => Enumerable.Range(at - 14, 29).Average(near => profile[Math.Clamp(near, 0, profile.Length - 1)])).ToArray();
            for (var at = first; at < last; at++)
            {
                Vector2 from = way[at], to = way[at + 1]; var low = from.Min(to) - Vector2.One * 16; var high = from.Max(to) + Vector2.One * 16; var along = to - from; var length = along.LengthSquared(); if (length == 0) continue;
                for (var y = Math.Max(0, (int)low.Y); y <= Math.Min(Height - 1, high.Y); y++)
                    for (var x = Math.Max(0, (int)low.X); x <= Math.Min(Width - 1, high.X); x++)
                    {
                        var spot = new Vector2(x, y); var share = Math.Clamp((spot - from).Dot(along) / length, 0, 1); var off = spot.DistanceTo(from + along * share); var index = y * Width + x;
                        if (off >= Road[index]) continue;
                        Road[index] = off; Heights[index] = Math.Max(Sea + 1.2f, Mathf.Lerp(Mathf.Lerp(gentle[at], gentle[at + 1], share), heights[index], Mathf.SmoothStep(1.6f, 14, off)));
                        if (off < 3) Water[index] = false;
                    }
            }
        }
    }

    // A road does not run at the middle of a town but in where there is room, and on to a street. Its first and last leg, from
    // there to the middle, are streets already and not laid.
    private static Vector2[] Joined(Vector2[] way, ClassicCountryPlace from, ClassicCountryPlace to)
    {
        const float before = 26; int first = Array.FindIndex(way, spot => Outside(from, spot) > before), last = Array.FindLastIndex(way, spot => Outside(to, spot) > before); if (first < 0 || last < 0) return way;
        if (first > last)
        {
            // Two that lie side by side are joined where their ways in come nearest to each other.
            Vector2[] near = from.Streets?.From(to.At).Reverse().ToArray() ?? [from.At], far = to.Streets?.From(from.At) ?? [to.At];
            var (one, other) = (from a in Enumerable.Range(0, near.Length) from b in Enumerable.Range(0, far.Length) select (a, b)).MinBy(pair => near[pair.a].DistanceTo(far[pair.b]) * 1.5f + (pair.a + far.Length - pair.b) * .4f);
            return [from.At, .. near[..(one + 1)], .. far[other..], to.At];
        }
        Vector2[] head = from.Streets is { } away ? [from.At, .. away.From(way[first]).Reverse()] : way[..first], tail = to.Streets is { } in_ ? [.. in_.From(way[last]), to.At] : way[(last + 1)..];
        return [.. head, .. way[first..(last + 1)], .. tail];
    }

    private Vector2[] Way(Vector2 start, Vector2 goal)
    {
        const int grid = 5; int columns = Width / grid, rows = Height / grid; int Node(Vector2 at) => Math.Clamp((int)at.Y / grid, 0, rows - 1) * columns + Math.Clamp((int)at.X / grid, 0, columns - 1);
        int from = Node(start), to = Node(goal); var cost = new float[columns * rows]; Array.Fill(cost, float.MaxValue); var before = new int[cost.Length]; Array.Fill(before, -1);
        var open = new PriorityQueue<int, float>(); cost[from] = 0; open.Enqueue(from, 0); float High(int node) => Heights[Index(node % columns * grid + 2, node / columns * grid + 2)];
        while (open.TryDequeue(out var node, out _))
        {
            if (node == to) break;
            int x = node % columns, y = node / columns;
            for (var v = -1; v <= 1; v++)
                for (var u = -1; u <= 1; u++)
                {
                    if ((u, v) == (0, 0) || x + u < 0 || y + v < 0 || x + u >= columns || y + v >= rows) continue;
                    var next = (y + v) * columns + x + u; var length = MathF.Sqrt(u * u + v * v); var climb = Math.Abs(High(next) - High(node)) / (length * grid * Metres);
                    var price = cost[node] + length * (1 + 14 * climb + 40 * climb * climb + (Water[Index((x + u) * grid + 2, (y + v) * grid + 2)] ? 30 : 0) + .5f * Hash(x + u, y + v, 31));
                    if (price >= cost[next]) continue;
                    cost[next] = price; before[next] = node; open.Enqueue(next, price + (new Vector2(x + u, y + v) - new Vector2(to % columns, to / columns)).Length());
                }
        }
        var path = new List<Vector2> { goal };
        for (var node = before[to]; node >= 0 && node != from; node = before[node]) path.Add(new(node % columns * grid + 2, node / columns * grid + 2));
        path.Add(start); path.Reverse();
        for (var pass = 0; pass < 4; pass++)
        {
            var round = new List<Vector2> { path[0] };
            for (var at = 0; at + 1 < path.Count; at++) { round.Add(path[at].Lerp(path[at + 1], .25f)); round.Add(path[at].Lerp(path[at + 1], .75f)); }
            round.Add(path[^1]); path = pass < 2 ? round : [.. round.Where((_, at) => at % 2 == 0 || at == round.Count - 1)];
        }
        return [.. path];
    }
}
