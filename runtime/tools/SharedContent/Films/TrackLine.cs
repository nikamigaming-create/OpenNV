using OpenNV.Runtime.SharedContent;

namespace OpenNV.Runtime.Tools.SharedContent;

/// <summary>
/// A value while it is being watched. Only its changes are kept. When it is written, every point goes that the points left
/// beside it tell well enough.
/// </summary>
internal sealed class TrackLine(int width, bool steps = false)
{
    private readonly List<int> _samples = [];
    private readonly List<float> _values = [];
    private int _last;

    internal bool IsEmpty => _samples.Count == 0;
    internal bool Changes => _samples.Count > 1;

    internal void Add(int sample, ReadOnlySpan<float> value)
    {
        if (_samples.Count == 0) Keep(sample, value);
        else if (!value.SequenceEqual(Row(_samples.Count - 1)))
        {
            // It has rested until the sample before this one.
            if (!steps && _samples[^1] < _last) Keep(_last, [.. Row(_samples.Count - 1)]);
            Keep(sample, value);
        }
        _last = sample;
    }

    private void Keep(int sample, ReadOnlySpan<float> value)
    {
        if (value.Length != width) throw new InvalidDataException($"A value of {width} numbers now has {value.Length}.");
        _samples.Add(sample);
        _values.AddRange(value);
    }

    private ReadOnlySpan<float> Row(int number) => System.Runtime.InteropServices.CollectionsMarshal.AsSpan(_values).Slice(number * width, width);

    /// <summary>Whether it is this value from beginning to end.</summary>
    internal bool Is(params ReadOnlySpan<float> value) => !Changes && Row(0).SequenceEqual(value);

    internal FilmTrack Write(SharedArrays file, float bound)
    {
        int[] kept = steps ? [.. Enumerable.Range(0, _samples.Count)] : Needed(bound);
        // What moves less than the bound does not move.
        if (kept.Length == 2 && Farthest(0, _samples.Count - 1, bound, flat: true) is null) kept = [0];
        return new(file.Add<ushort>([.. kept.Select(number => checked((ushort)_samples[number]))]), file.Add<float>([.. kept.SelectMany(number => Row(number).ToArray())], width), steps);
    }

    // Keep both ends of a stretch; where the straight line between them strays too far, keep the worst point too and look at both halves.
    private int[] Needed(float bound)
    {
        var kept = new SortedSet<int> { 0, _samples.Count - 1 };
        var open = new Stack<(int From, int To)>([(0, _samples.Count - 1)]);
        while (open.TryPop(out var stretch))
        {
            if (Farthest(stretch.From, stretch.To, bound) is not { } worst) continue;
            kept.Add(worst);
            open.Push((stretch.From, worst));
            open.Push((worst, stretch.To));
        }
        return [.. kept];
    }

    /// <summary>The point that lies farthest beside the line between two others, if that is farther than the bound.</summary>
    /// <param name="flat">Hold the points against the first one instead of the line.</param>
    private int? Farthest(int from, int to, float bound, bool flat = false)
    {
        int? worst = null;
        ReadOnlySpan<float> first = Row(from), last = Row(to);
        for (var number = from + 1; number < (flat ? to + 1 : to); number++)
        {
            var share = flat ? 0 : (_samples[number] - _samples[from]) / (float)(_samples[to] - _samples[from]);
            var row = Row(number);
            var off = 0f;
            for (var axis = 0; axis < width; axis++) off = Math.Max(off, Math.Abs(first[axis] + (last[axis] - first[axis]) * share - row[axis]));
            if (off > bound) (worst, bound) = (number, off);
        }
        return worst;
    }
}
