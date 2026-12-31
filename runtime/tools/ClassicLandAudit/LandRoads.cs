using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using Stop = OpenNV.Runtime.Campaigns.Classic.Native.ClassicCountry.Obstruction;

namespace OpenNV.Runtime.Tools;

/// <summary>
/// Probe both directions of the actual road centreline in short steps. A solid on the line need not block the road.
/// Report separately when no parallel crossing of that section was found in the 6.4 m corridor. Even where a
/// crossing is found we also need a connected walk, so test each interrupted stretch from one
/// clear point to the next. Report failed and wider detours separately from the original hazards.
/// </summary>
internal static class LandRoads
{
    internal sealed record Gate(string Map, int Elevation, int Tile, int Serial, string Kind);
    internal sealed record Diversion(int Road, string Cause, float[] Start, float[] End, bool Connected, float Distance, float Offset, int Visited, Gate? Occupant);
    internal sealed record Survey(int Steps, float Metres, int Obstructed, int NoCrossing, int SkippedConnectors, float MaxGrade, List<Diversion> Detours);
    private const float Pace = .4f, Girth = .35f;
    private const int Lanes = 8;
    private const float Approach = 24, Widest = 19.2f;
    internal const float Reach = Approach + Widest + Pace + Girth;

    internal static Survey Inspect(ClassicCountry country, LandTowns towns, LandSquare square, List<LandFinding> findings)
    {
        var map = country.Map;
        var extended = square.Cells.Grow(Approach / ClassicCountryMap.Metres);
        var detours = new List<Diversion>();
        var occupied = towns.Whole.Where(pair => square.NearRoads(pair.Key))
            .Select(pair => (Town: pair.Value, Local: pair.Value.GlobalTransform.AffineInverse(), pair.Key.Streets)).ToArray();
        HashSet<(ClassicWorldPreview Town, int Tile)>? contacts = null;
        (ClassicWorldPreview Town, int Tile)? omitted = null;
        int steps = 0, obstructed = 0, across = 0, connectors = 0;
        float length = 0, steepest = 0;
        for (var route = 0; route < map.Roads.Count; route++)
        {
            var way = map.Roads[route];
            // As in ClassicCountryMap.Lay, exclude the unpaved tails joining towns' street networks to their map pins.
            var first = map.Places.Any(place => place.Streets is not null && place.At == way[0]) ? 1 : 0;
            var last = way.Length - 1 - (map.Places.Any(place => place.Streets is not null && place.At == way[^1]) ? 1 : 0);
            if (first != 0 && square.Cells.HasPoint(way[0])) connectors++;
            if (last != way.Length - 1 && square.Cells.HasPoint(way[^1])) connectors++;
            Stop previous = Stop.None;
            float run = 0;
            bool lastOpen = false;
            var start = Vector2.Zero;
            var end = start;
            var samples = new List<(Vector2 At, Stop Cause, bool Counted)>();
            for (var segment = first; segment < last; segment++)
            {
                Vector2 from = way[segment], to = way[segment + 1];
                if (from == to || !new Rect2(from.Min(to), (to - from).Abs()).Intersects(extended, true)) continue;
                var metres = from.DistanceTo(to) * ClassicCountryMap.Metres;
                var count = Mathf.CeilToInt(metres / Pace);
                var stride = metres / count;
                var side = (to - from).Normalized().Orthogonal() * (Pace / ClassicCountryMap.Metres);
                var a = from;
                for (var step = 1; step <= count; step++)
                {
                    var b = from.Lerp(to, step / (float)count);
                    var middle = (a + b) / 2;
                    if (!extended.HasPoint(middle))
                    {
                        a = b;
                        continue;
                    }
                    var counted = square.Cells.HasPoint(middle);
                    var why = Along(a, b);
                    if (samples.Count != 0 && samples[^1].At.DistanceTo(a) > .0001f) Trace();
                    if (samples.Count == 0) samples.Add((a, Stop.None, false));
                    samples.Add((b, why, counted));
                    // Use the same midpoints for every counter, including lateral
                    // crossings. The extra strides only locate clear endpoints.
                    if (counted)
                    {
                        length += stride;
                        steps++;
                        steepest = Math.Max(steepest, Math.Abs(map.HeightAt(a) - map.HeightAt(b)) / stride);
                        var open = false;
                        if (why != Stop.None)
                        {
                            obstructed++;
                            for (var lane = 1; !open && lane <= Lanes; lane++)
                                open = Along(a + side * lane, b + side * lane) == Stop.None ||
                                    Along(a - side * lane, b - side * lane) == Stop.None;
                            if (!open) across++;
                        }
                        if (why != previous || open != lastOpen || a.DistanceTo(end) * ClassicCountryMap.Metres > Pace) Flush();
                        if (run == 0) start = a;
                        previous = why;
                        lastOpen = open;
                        if (why != Stop.None) run += stride;
                        end = b;
                    }
                    a = b;
                }
            }
            Flush();
            Trace();

            void Trace()
            {
                foreach (var (firstBad, before, after) in LandBypass.Interruptions(samples.Count,
                             i => samples[i].Cause != Stop.None, i => samples[i].Counted))
                {
                    var origin = samples[before].At;
                    var target = samples[after].At;
                    var path = samples.GetRange(before, after - before + 1).Select(row => (row.At - origin) * ClassicCountryMap.Metres).ToArray();
                    bool Allowed(Vector2 a, Vector2 b) => Along(origin + a / ClassicCountryMap.Metres, origin + b / ClassicCountryMap.Metres) == Stop.None;
                    LandBypass.Result Search(out int examined)
                    {
                        LandBypass.Result result = default;
                        examined = 0;
                        if (Allowed(path[0], path[0]) && Allowed(path[^1], path[^1]))
                            foreach (var width in new[] { Pace * Lanes, 9.6f, Widest })
                            {
                                result = LandBypass.Find(path, width, Allowed);
                                examined += result.Visited;
                                if (result.Connected) break;
                            }
                        return result;
                    }
                    contacts = [];
                    var check = Search(out var visits);
                    var obstacles = contacts;
                    contacts = null;
                    // Diagnose a closed route without opening it or counting a
                    // hypothetical crossing in the measured travel statistics.
                    Gate? gate = null;
                    if (!check.Connected)
                    {
                        foreach (var candidate in obstacles.OrderBy(c => c.Town.MapName, StringComparer.Ordinal).ThenBy(c => c.Tile))
                        {
                            var source = towns.Occupant(candidate.Town, candidate.Tile);
                            if (source == null) continue;
                            omitted = candidate;
                            var possible = Search(out _);
                            omitted = null;
                            if (!possible.Connected) continue;
                            gate = source;
                            break;
                        }
                    }
                    var reason = Why(samples[firstBad].Cause, samples[firstBad - 1].At, samples[firstBad].At);
                    detours.Add(new(route + 1, reason, [origin.X, origin.Y], [target.X, target.Y],
                        check.Connected, check.Distance, check.Offset, visits, gate));
                }
                samples.Clear();
            }

            void Flush()
            {
                if (run == 0) return;
                var local = ((start + end) / 2 - square.Cells.Position) * ClassicCountryMap.Metres;
                var extent = (end - start).Abs() * ClassicCountryMap.Metres;
                findings.Add(new(lastOpen ? "centreline" : "road", LandThing.OpenLand, $"Road {route + 1}", Why(previous, start, end),
                    new(local.X, map.HeightAt((start + end) / 2), local.Y), new(extent.X, 0, extent.Y), run));
                run = 0;
            }
        }
        return new(steps, length, obstructed, across, connectors, steepest, detours);

        string Why(Stop code, Vector2 from, Vector2 to)
        {
            if (code is not (Stop.Town or Stop.Solid)) return code.ToString();
            foreach (var at in new[] { (from + to) / 2, from, to })
            {
                if (code == Stop.Solid)
                {
                    if (country.Growth.Blocks(at, Girth)) return "Growth";
                    if (country.Sites.Blocks(at, Girth)) return "Site";
                    if (country.Lines.Blocks(at)) return "Power line";
                }
                foreach (var (town, local, streets) in occupied)
                    if (ClassicPlayerController.Standing(local * country.Scene(at), out var tile) && ClassicCountryStreets.Blocks(streets, town, tile))
                        return streets?.Kind(tile) == 'x' ? "Town structure" : "Actor or door";
            }
            return code.ToString();
        }

        Stop Along(Vector2 a, Vector2 b)
        {
            // Check both endpoints and the interior of a stride. A small corner of a
            // footprint between the two ends must not become an apparent passage.
            var metres = a.DistanceTo(b) * ClassicCountryMap.Metres;
            var parts = Math.Max(1, Mathf.CeilToInt(metres / .14f));
            var from = a;
            for (var part = 1; part <= parts; part++)
            {
                var to = a.Lerp(b, part / (float)parts);
                var reason = Test(from, to, metres / parts);
                if (reason != Stop.None) return reason;
                from = to;
            }
            return Stop.None;
        }

        Stop Test(Vector2 a, Vector2 b, float distance)
        {
            var stop = country.Passage(a, b, distance, Girth);
            if (stop == Stop.None) stop = country.Passage(b, a, distance, Girth);
            if (stop != Stop.None || occupied.Length == 0) return stop;
            var at = InTown(a);
            return at == Stop.None ? InTown(b) : at;
        }

        Stop InTown(Vector2 at)
        {
            var point = country.Scene(at);
            foreach (var (town, local, streets) in occupied)
            {
                var spot = local * point;
                if (town.Gorge?.Open(spot) == true) return Stop.Chasm;
                if (!ClassicPlayerController.Standing(spot, out var tile) || !ClassicCountryStreets.Blocks(streets, town, tile)) continue;
                if (omitted is { } test && ReferenceEquals(town, test.Town) && tile == test.Tile) continue;
                if (streets != null && streets.Kind(tile) != 'x') contacts?.Add((town, tile));
                return Stop.Town;
            }
            return Stop.None;
        }
    }
}
