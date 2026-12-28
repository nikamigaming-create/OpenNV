namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>Covers a wall round its openings.</summary>
internal static class ClassicWallSkin
{
    /// <summary>One face between two upright lines, the one with this index and the next.</summary>
    internal readonly record struct Patch(int Line, float LowA, float LowB, float HighA, float HighB);

    /// <summary>All faces of a wall from bottom to top. No face is much taller than <paramref name="rise"/>.</summary>
    internal static IEnumerable<Patch> Patches(IReadOnlyList<float> lines, IEnumerable<ClassicWallHole> holes, float bottom, float top, float rise)
    {
        const float nothing = .002f;
        var openings = holes.ToArray();
        for (var line = 0; line + 1 < lines.Count; line++)
        {
            float a = lines[line], b = lines[line + 1], middle = (a + b) / 2;
            var free = new List<(float LowA, float LowB, float HighA, float HighB)>();
            float lowA = bottom, lowB = bottom;
            foreach (var hole in openings.Where(hole => hole.From < middle && hole.To > middle).OrderBy(hole => hole.Low(middle)))
            {
                free.Add((lowA, lowB, Math.Max(bottom, hole.Low(a)), Math.Max(bottom, hole.Low(b))));
                (lowA, lowB) = (Math.Max(bottom, hole.High(a)), Math.Max(bottom, hole.High(b)));
            }
            free.Add((lowA, lowB, top, top));
            foreach (var (fromA, fromB, toA, toB) in free)
            {
                if (toA - fromA < nothing && toB - fromB < nothing) continue;
                var rows = Math.Max(1, (int)MathF.Ceiling(Math.Max(toA - fromA, toB - fromB) / rise));
                for (var row = 0; row < rows; row++)
                {
                    float under = row / (float)rows, over = (row + 1f) / rows;
                    yield return new(line, fromA + (toA - fromA) * under, fromB + (toB - fromB) * under, fromA + (toA - fromA) * over, fromB + (toB - fromB) * over);
                }
            }
        }
    }

    /// <summary>Where the upright lines stand: at even steps, and wherever an opening bends.</summary>
    internal static List<float> Lines(float from, float to, float step, IEnumerable<ClassicWallHole> holes)
    {
        const float same = .0008f;
        var parts = Math.Max(1, (int)MathF.Ceiling((to - from) / step));
        var kept = new List<float>();
        foreach (var place in Enumerable.Range(0, parts + 1).Select(part => from + (to - from) * part / parts).Concat(holes.SelectMany(hole => hole.Stops)).Where(place => place >= from - same / 8 && place <= to + same / 8).Order())
            if (kept.Count == 0 || place - kept[^1] > same) kept.Add(place);
        return kept;
    }
}
