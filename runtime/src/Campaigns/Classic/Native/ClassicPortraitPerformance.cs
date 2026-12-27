using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

internal readonly record struct ClassicPortraitStep(ClassicPortraitFlow Head, ClassicPortraitFlow Chest,
    ClassicPortraitExpression? Expression = null);

/// <summary>
/// The clock and movement of a conversation, driven by the frames present for its selected head.
/// Only an in-memory table of joint cues is retained after each measurement.
/// </summary>
internal sealed class ClassicPortraitPerformance
{
    private readonly Func<string, byte[]> _read;
    private readonly string _prefix;
    private readonly IReadOnlySet<string> _paths;
    private readonly Dictionary<string, (int Count, int Rate)> _cadence = [];
    private readonly Dictionary<(string, int), ClassicPortraitStep> _steps = [];
    private readonly ClassicPortraitPlate _rest;
    private string _motion = "nf1";
    private char _mood = 'n';
    private double _elapsed;
    private int _idle;
    internal (string Path, int Index) Current { get; private set; }

    internal ClassicPortraitPerformance(Func<string, byte[]> read, IReadOnlySet<string> paths, string head)
    {
        _read = read;
        _paths = paths;
        _prefix = $"art/heads/{head.ToLowerInvariant()}";
        Current = (PathOf(_motion), 0);
        _rest = Plate(_motion, 0);
        _steps[(_motion, 0)] = new(default, default,
            ClassicPortraitExpression.Frame(_motion, 0, _cadence[_motion].Count));
    }

    private string PathOf(string cycle) => _prefix + cycle + ".frm";
    private bool Has(string cycle) => _paths.Contains(PathOf(cycle));

    internal static (int Left, int Top) Origin(Fallout1NativeFrmFrame frame) =>
        ((ClassicPortraitPlate.Width - frame.Width) / 2 + frame.DirectionX + frame.FrameX,
            ClassicPortraitPlate.Height - frame.Height + frame.DirectionY + frame.FrameY);

    private ClassicPortraitPlate Plate(string cycle, int picture)
    {
        var frame = Fallout1NativeFrmReader.ReadFrame(_read(PathOf(cycle)), 0, picture);
        var (left, top) = Origin(frame);
        _cadence[cycle] = (frame.FramesPerDirection, frame.StoredFps == 0 ? 10 : frame.StoredFps);
        return new(frame.PaletteIndexes, frame.Width, frame.Height, left, top, _read("color.pal"));
    }

    internal ClassicPortraitStep Measure(string cycle, int picture)
    {
        Current = (PathOf(cycle), picture);
        if (_steps.TryGetValue((cycle, picture), out var found)) return found;
        var sample = Plate(cycle, picture);
        var step = new ClassicPortraitStep(_rest.Follow(sample), _rest.Follow(sample, shoulders: true),
            ClassicPortraitExpression.Frame(cycle, picture, _cadence[cycle].Count));
        _steps.Add((cycle, picture), step);
        return step;
    }

    internal void Feel(ClassicMood mood)
    {
        var next = mood switch { ClassicMood.Good => 'g', ClassicMood.Bad => 'b', _ => 'n' };
        if (next == _mood) return;
        var change = string.Concat(_mood, next);
        _motion = Has(change) ? change : string.Concat(_mood, 'n');
        _mood = next;
        _idle = 0;
        _elapsed = 0;
    }

    internal ClassicPortraitStep Advance(double delta, int? mouthPicture)
    {
        if (!double.IsFinite(delta) || delta < 0) throw new InvalidDataException("Invalid dialogue clock.");
        if (mouthPicture is { } mouth)
        {
            _elapsed = 0;
            _motion = $"{_mood}f1";
            _idle = 0;
            return Measure($"{_mood}p", mouth);
        }
        if (!_cadence.ContainsKey(_motion)) Measure(_motion, 0);
        var (count, rate) = _cadence[_motion];
        if (_elapsed * rate >= count)
        {
            _elapsed -= (double)count / rate;
            // Reaction from bad to good (and vice versa) passes through neutral.
            if (_motion.Length == 2 && _motion[1] == 'n' && _mood != 'n') _motion = $"n{_mood}";
            else
            {
                if (_motion.Length == 3) _idle++;
                var next = $"{_mood}f{_idle + 1}";
                if (!Has(next)) _idle = 0;
                _motion = $"{_mood}f{_idle + 1}";
            }
            if (!_cadence.ContainsKey(_motion)) Measure(_motion, 0);
            (count, rate) = _cadence[_motion];
            _elapsed %= (double)count / rate;
        }
        var step = Measure(_motion, Math.Min(count - 1, (int)(_elapsed * rate)));
        _elapsed += delta;
        return step;
    }
}
