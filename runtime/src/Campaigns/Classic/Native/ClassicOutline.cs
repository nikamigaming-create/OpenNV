using Godot;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>Turns what is filled in a picture into straight, clean edges, and those into surfaces without a jagged rim.</summary>
internal static class ClassicOutline
{
    /// <summary>Without the cuts and spikes no wider than a pixel: their two flanks would stand in one place and fight.</summary>
    internal static Vector2[] Slitless(Vector2[] loop)
    {
        const float Hair = .8f;
        var points = loop.ToList();
        for (var again = true; again && points.Count > 2;)
        {
            again = false;
            for (var at = 0; at < points.Count && points.Count > 2; at++)
            {
                Vector2 before = points[(at + points.Count - 1) % points.Count], here = points[at], next = points[(at + 1) % points.Count];
                Vector2 to = here - before, on = next - here;
                var back = to.Dot(on) < 0;
                var shorter = to.LengthSquared() < on.LengthSquared() ? to : on;
                var longer = to.LengthSquared() < on.LengthSquared() ? on : to;
                if (to.Length() > .01f && (!back || Math.Abs(shorter.Cross(longer.Normalized())) > Hair)) continue;
                points.RemoveAt(at);
                again = true;
                at--;
            }
        }
        return [.. points];
    }

    /// <summary>Closes the pinholes and nicks of a hand-drawn shape and drops loose specks.</summary>
    internal static bool[,] Clean(bool[,] filled)
    {
        int width = filled.GetLength(0), height = filled.GetLength(1);
        var grown = new bool[width + 2, height + 2];
        var result = new bool[width, height];
        for (var x = 0; x < width; x++) for (var y = 0; y < height; y++) if (filled[x, y]) for (var a = 0; a < 3; a++) for (var b = 0; b < 3; b++) grown[x + a, y + b] = true;
        for (var x = 0; x < width; x++)
            for (var y = 0; y < height; y++)
            {
                var all = true;
                for (var a = 0; a < 3 && all; a++) for (var b = 0; b < 3; b++)
                {
                    int u = x + a, v = y + b;
                    if (u is 0 || v is 0 || u == width + 1 || v == height + 1) continue;
                    all &= grown[u, v];
                }
                result[x, y] = filled[x, y] || all;
            }
        return result;
    }

    /// <summary>What is left when everything narrower than twice the reach is gone: the junk and rods that are drawn standing up from an edge.</summary>
    internal static bool[,] Open(bool[,] filled, int reach)
    {
        int width = filled.GetLength(0), height = filled.GetLength(1);
        bool[,] Run(bool[,] from, bool kept, bool across)
        {
            var to = new bool[width, height];
            int lines = across ? height : width, length = across ? width : height;
            for (var line = 0; line < lines; line++)
            {
                var last = -reach - 1;
                var hit = new bool[length];
                for (var way = 0; way < 2; way++)
                {
                    last = -reach - 1;
                    for (var at = 0; at < length; at++)
                    {
                        var spot = way == 0 ? at : length - 1 - at;
                        if ((across ? from[spot, line] : from[line, spot]) == kept) last = at;
                        if (at - last <= reach) hit[spot] = true;
                    }
                }
                for (var at = 0; at < length; at++) if (across) to[at, line] = hit[at] == kept; else to[line, at] = hit[at] == kept;
            }
            return to;
        }
        return Run(Run(Run(Run(filled, false, true), false, false), true, true), true, false);
    }

    /// <summary>The edges round everything filled. What is right of the way along an edge is filled, seen with Y downwards.</summary>
    internal static List<Vector2[]> Trace(bool[,] filled, float tolerance, float least)
    {
        int width = filled.GetLength(0), height = filled.GetLength(1);
        bool At(int x, int y) => x >= 0 && y >= 0 && x < width && y < height && filled[x, y];
        var next = new Dictionary<Vector2I, List<Vector2I>>();
        void Edge(int a, int b, int c, int d)
        {
            if (!next.TryGetValue(new(a, b), out var ways)) next.Add(new(a, b), ways = []);
            ways.Add(new(c, d));
        }
        for (var x = 0; x < width; x++)
            for (var y = 0; y < height; y++)
            {
                if (!filled[x, y]) continue;
                if (!At(x, y - 1)) Edge(x, y, x + 1, y);
                if (!At(x + 1, y)) Edge(x + 1, y, x + 1, y + 1);
                if (!At(x, y + 1)) Edge(x + 1, y + 1, x, y + 1);
                if (!At(x - 1, y)) Edge(x, y + 1, x, y);
            }
        var loops = new List<Vector2[]>();
        while (next.Count != 0)
        {
            var start = next.Keys.First();
            var here = start;
            var came = Vector2I.Zero;
            var loop = new List<Vector2>();
            do
            {
                var ways = next[here];
                var pick = ways.Count == 1 ? 0 : ways.FindIndex(way => (way - here) is var turn && came.X * turn.Y - came.Y * turn.X > 0);
                if (pick < 0) pick = 0;
                var to = ways[pick];
                ways.RemoveAt(pick);
                if (ways.Count == 0) next.Remove(here);
                if (loop.Count == 0 || to - here != came) loop.Add(here);
                came = to - here;
                here = to;
            } while (here != start);
            if (Math.Abs(Area(loop)) < least) continue;
            var simple = Simplify([.. loop], tolerance);
            if (simple.Length >= 3 && Math.Abs(Area(simple)) >= least * .5f) loops.Add(simple);
        }
        return loops;
    }

    private static float Area(IReadOnlyList<Vector2> loop)
    {
        var sum = 0f;
        for (var at = 0; at < loop.Count; at++)
        {
            var to = loop[(at + 1) % loop.Count];
            sum += loop[at].X * to.Y - to.X * loop[at].Y;
        }
        return sum / 2;
    }

    private static Vector2[] Simplify(Vector2[] loop, float tolerance)
    {
        if (loop.Length < 5) return loop;
        // Steps of single pixels: the middle of each step is on the line that was meant.
        var from = 0;
        for (var at = 1; at < loop.Length; at++) if (loop[at].X + loop[at].Y < loop[from].X + loop[from].Y) from = at;
        var far = 0;
        for (var at = 1; at < loop.Length; at++) if (loop[at].DistanceTo(loop[from]) > loop[far].DistanceTo(loop[from])) far = at;
        Vector2[] Part(int first, int last)
        {
            var part = new List<Vector2>();
            for (var at = first; ; at = (at + 1) % loop.Length)
            {
                part.Add(loop[at]);
                if (at == last) return [.. part];
            }
        }
        var kept = new List<Vector2>();
        foreach (var part in new[] { Part(from, far), Part(far, from) })
        {
            var line = Reduce(part, tolerance);
            kept.AddRange(line[..^1]);
        }
        return [.. kept];
    }
    private static Vector2[] Reduce(Vector2[] line, float tolerance)
    {
        if (line.Length < 3) return line;
        Vector2 a = line[0], b = line[^1];
        var along = (b - a).Normalized();
        int worst = 0;
        var most = 0f;
        for (var at = 1; at < line.Length - 1; at++)
        {
            var off = a.DistanceTo(b) < .01f ? line[at].DistanceTo(a) : Math.Abs((line[at] - a).Cross(along));
            if (off > most)
            {
                most = off;
                worst = at;
            }
        }
        return most <= tolerance ? [a, b] : [.. Reduce(line[..(worst + 1)], tolerance)[..^1], .. Reduce(line[worst..], tolerance)];
    }

    /// <summary>A run of small stairs in one direction is a slanting edge that was drawn in squares.</summary>
    internal static void Slant(List<Vector2[]> loops, float longest)
    {
        for (var index = 0; index < loops.Count; index++)
        {
            var loop = loops[index];
            var count = loop.Length;
            if (count < 8) continue;
            var drop = new bool[count];
            for (var start = 0; start < count; start++)
            {
                int across = 0, down = 0, run = 0;
                var flat = 0;
                while (run < count - 3)
                {
                    var step = loop[(start + run + 1) % count] - loop[(start + run) % count];
                    if (step.Length() > longest) break;
                    int x = Math.Abs(step.X) < 1.5f ? 0 : Math.Sign(step.X), y = Math.Abs(step.Y) < 1.5f ? 0 : Math.Sign(step.Y);
                    if (x != 0 && across != 0 && x != across || y != 0 && down != 0 && y != down) break;
                    if (x != 0) across = x;
                    if (y != 0) down = y;
                    if (x == 0 || y == 0) flat++;
                    run++;
                }
                if (run < 4 || flat < 3 || across == 0 || down == 0) continue;
                for (var inner = 1; inner < run; inner++) drop[(start + inner) % count] = true;
                start += run - 1;
            }
            var kept = loop.Where((_, at) => !drop[at]).ToArray();
            if (kept.Length >= 4) loops[index] = kept;
        }
    }

    /// <summary>Upright and level edges that were a little off become exactly so.</summary>
    internal static void Square(List<Vector2[]> loops, float off)
    {
        foreach (var loop in loops)
            for (var round = 0; round < 2; round++)
                for (var at = 0; at < loop.Length; at++)
                {
                    var to = (at + 1) % loop.Length;
                    var step = (loop[to] - loop[at]).Abs();
                    if (step.X + step.Y < 3.5f) continue;
                    if (step.X <= Math.Min(off, step.Y * .3f)) loop[at].X = loop[to].X = MathF.Round((loop[at].X + loop[to].X) / 2);
                    else if (step.Y <= Math.Min(off, step.X * .3f)) loop[at].Y = loop[to].Y = MathF.Round((loop[at].Y + loop[to].Y) / 2);
                }
    }

    /// <summary>The filled inside, as pieces between two upright lines: left, right, and the upper and lower end of each side.</summary>
    internal static IEnumerable<(float Left, float Right, Vector2 Above, Vector2 Below)> Pieces(List<Vector2[]> loops, float widest = float.PositiveInfinity)
    {
        var edges = loops.SelectMany(loop => loop.Select((from, at) => (From: from, To: loop[(at + 1) % loop.Length]))).Where(edge => Math.Abs(edge.From.X - edge.To.X) > .001f)
            .Select(edge => edge.From.X < edge.To.X ? edge : (From: edge.To, To: edge.From)).ToArray();
        var stops = loops.SelectMany(loop => loop.Select(point => point.X)).Distinct().Order().ToArray();
        for (var stop = 0; stop + 1 < stops.Length; stop++)
        {
            if (stops[stop + 1] - stops[stop] < .002f) continue;
            var parts = Math.Max(1, (int)MathF.Ceiling((stops[stop + 1] - stops[stop]) / widest));
            for (var part = 0; part < parts; part++)
            {
                float left = Mathf.Lerp(stops[stop], stops[stop + 1], part / (float)parts), right = Mathf.Lerp(stops[stop], stops[stop + 1], (part + 1f) / parts);
                static float Height((Vector2 From, Vector2 To) edge, float x) => Mathf.Lerp(edge.From.Y, edge.To.Y, (x - edge.From.X) / (edge.To.X - edge.From.X));
                var cut = edges.Where(edge => edge.From.X <= left + .001f && edge.To.X >= right - .001f).OrderBy(edge => Height(edge, (left + right) / 2)).ToArray();
                for (var at = 0; at + 1 < cut.Length; at += 2) yield return (left, right, new(Height(cut[at], left), Height(cut[at], right)), new(Height(cut[at + 1], left), Height(cut[at + 1], right)));
            }
        }
    }

    /// <summary>Carries the colours at the rim of a picture outwards, so that no edge shows what is behind it.</summary>
    internal static void Spread(Color[,] picture)
    {
        int width = picture.GetLength(0), height = picture.GetLength(1);
        var open = new Queue<(int X, int Y)>();
        for (var x = 0; x < width; x++) for (var y = 0; y < height; y++) if (picture[x, y].A != 0) open.Enqueue((x, y));
        while (open.TryDequeue(out var at))
            foreach (var (x, y) in new[] { (at.X - 1, at.Y), (at.X + 1, at.Y), (at.X, at.Y - 1), (at.X, at.Y + 1) })
                if (x >= 0 && y >= 0 && x < width && y < height && picture[x, y].A == 0)
                {
                    picture[x, y] = picture[at.X, at.Y];
                    open.Enqueue((x, y));
                }
    }
}
