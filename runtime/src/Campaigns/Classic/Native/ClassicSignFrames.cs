using Godot;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>Read alternating lights from a pair of sign frames. Stable paint and
/// transparent pixels provide no evidence of active bulbs. The script still
/// owns the frame number, timing and saved state.</summary>
internal sealed class ClassicSignFrames
{
    internal readonly record struct Pulse(Vector2 At, int Phase, float Energy);
    internal IReadOnlyList<Pulse> Pulses { get; }
    internal int FramesPerSecond { get; }
    internal ClassicSignFrames(Fallout1NativeFrmFrame a, Fallout1NativeFrmFrame b, byte[] palette)
    {
        if (a.StoredFps == 0 || a.StoredFps != b.StoredFps)
            throw new NotSupportedException("An alternating light has no common frame interval.");
        FramesPerSecond = a.StoredFps;
        if (palette.Length < 768 || a.FramesPerDirection != 2 || b.FramesPerDirection != 2 ||
            a.Width != b.Width || a.Height != b.Height ||
            a.FrameX + a.DirectionX != b.FrameX + b.DirectionX || a.FrameY + a.DirectionY != b.FrameY + b.DirectionY ||
            a.PaletteIndexes.Length != a.Width * a.Height || a.PaletteIndexes.Length != b.PaletteIndexes.Length)
            throw new NotSupportedException("An alternating light surface needs two frames in the same image rectangle.");
        int Light(byte step)
        {
            int i = step * 3;
            return palette[i] + 2 * palette[i + 1] + palette[i + 2];
        }
        var contrast = new int[a.PaletteIndexes.Length];
        for (var i = 0; i < contrast.Length; ++i)
        {
            var first = a.PaletteIndexes[i];
            var second = b.PaletteIndexes[i];
            if (first == second || first == 0 || second == 0) continue;
            int dark = Light(second), bright = Light(first);
            if (Math.Max(bright, dark) > 150 && Math.Abs(bright - dark) > 28)
                contrast[i] = bright - dark;
        }

        var lamps = new List<Pulse>();
        var open = new Stack<int>();
        for (var i = 0; i < contrast.Length; ++i)
        {
            int phase = Math.Sign(contrast[i]);
            if (phase == 0) continue;
            var sum = Vector2.Zero;
            int weight = 0;
            open.Push(i);
            while (open.TryPop(out var at))
            {
                if (Math.Sign(contrast[at]) != phase) continue;
                int x = at % a.Width, y = at / a.Width;
                var value = Math.Abs(contrast[at]);
                sum += new Vector2(x, y) * value;
                weight += value;
                contrast[at] = 0;
                for (var row = Math.Max(0, y - 1); row <= Math.Min(a.Height - 1, y + 1); row++)
                    for (var col = Math.Max(0, x - 1); col <= Math.Min(a.Width - 1, x + 1); col++)
                        if (Math.Sign(contrast[row * a.Width + col]) == phase) open.Push(row * a.Width + col);
            }
            if (weight >= 100) lamps.Add(new(sum / weight, phase, weight));
        }
        if (!lamps.Any(p => p.Phase == 1) || !lamps.Any(p => p.Phase == -1))
            throw new NotSupportedException("No alternating light sources in this animation.");
        Pulses = lamps;
    }

    // A lamp must move as a unit even across a UV seam. Work on triangles
    // connected by position and keep the frame, rail and lettering unchanged.
    internal int[] TrianglePhases(Vector3[] points, int[] order, Transform3D place, float pixelsPerMetre)
    {
        if (order.Length % 3 != 0 || order.Length < 6 || points.Length < 3)
            throw new NotSupportedException("No complete bulb triangles.");
        var parents = Enumerable.Range(0, points.Length).ToArray();
        int Root(int i)
        {
            while (parents[i] != i)
            {
                parents[i] = parents[parents[i]];
                i = parents[i];
            }
            return i;
        }
        var joined = new Dictionary<Vector3, int>();
        foreach (var index in order)
        {
            var key = (points[index] * 100000f).Round();
            if (joined.TryGetValue(key, out var first)) parents[Root(index)] = Root(first);
            else joined[key] = index;
        }
        for (int i = 0; i < order.Length; i += 3)
        {
            parents[Root(order[i + 1])] = Root(order[i]);
            parents[Root(order[i + 2])] = Root(order[i]);
        }
        var boxes = new Dictionary<int, Aabb>();
        foreach (var index in order)
        {
            var group = Root(index);
            var point = place * points[index];
            boxes[group] = boxes.TryGetValue(group, out var prev) ? prev.Expand(point) : new(point, Vector3.Zero);
        }
        var sizes = boxes.Values.Select(box => box.Size.Length()).Order().ToArray();
        var typical = sizes[sizes.Length / 2];
        var compact = boxes.Where(p => p.Value.Size.Length() <= 2.2f * typical).ToArray();
        var right = ClassicSceneryPlacement.ScreenX;
        var down = ClassicSceneryPlacement.ScreenY(pixelsPerMetre);
        var groups = Match([.. compact.Select(p =>
        {
            var center = p.Value.GetCenter();
            return new Vector2(center.Dot(right), center.Dot(down));
        })]);
        var mapping = compact.Select((item, i) => (item.Key, Phase: groups[i])).ToDictionary(r => r.Key, r => r.Phase);
        return [.. Enumerable.Range(0, order.Length / 3).Select(i => mapping.GetValueOrDefault(Root(order[3 * i])))];
    }

    // Use the projected extent of the light bank, not the surrounding
    // architecture. Match the closest changed bulb in that rectangle.
    internal int[] Match(Vector2[] lamps)
    {
        if (lamps.Length < 2 || lamps.Any(point => !point.IsFinite()))
            throw new NotSupportedException("No measurable light bank on the model.");
        static (Vector2 Low, Vector2 Span) Range(IEnumerable<Vector2> coordinates)
        {
            var low = Vector2.Inf;
            var high = -low;
            foreach (var point in coordinates)
            {
                low = low.Min(point);
                high = high.Max(point);
            }
            return (low, high - low);
        }
        var (origin, size) = Range(lamps);
        var (start, rect) = Range(Pulses.Select(p => p.At));
        if (size.LengthSquared() == 0) throw new NotSupportedException("Collapsed light bank.");
        var scale = new Vector2(size.X == 0 ? 0 : rect.X / size.X, size.Y == 0 ? 0 : rect.Y / size.Y);
        var spacing = Math.Max(1, Math.Sqrt((rect.X + 1) * (rect.Y + 1) / Pulses.Count));
        var answer = new int[lamps.Length];
        for (var i = 0; i < lamps.Length; ++i)
        {
            var centre = start + (lamps[i] - origin) * scale;
            var nearest = Pulses.MinBy(p => centre.DistanceSquaredTo(p.At));
            // Leave lamps outside the observed changes at their original level.
            if (nearest.At.DistanceTo(centre) <= spacing) answer[i] = nearest.Phase;
        }
        if (!answer.Contains(-1) || !answer.Contains(1))
            throw new NotSupportedException("The light bank does not cover both source phases.");
        return answer;
    }
}
