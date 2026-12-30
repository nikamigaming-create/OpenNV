using OpenNV.Runtime.Formats.Gamebryo;

namespace OpenNV.Runtime.World.Actors;

// Locomotion phase is local to each KF. Map each foot-to-foot interval
// independently, including the interval that crosses the loop boundary.
internal readonly record struct PackageFootPhase(double Left, double Right, double Period)
{
    internal static PackageFootPhase? Read(IReadOnlyList<FalloutNifTextKey> keys, float start, float frequency, double period)
    {
        double? left = null, right = null;
        foreach (var key in keys)
        {
            foreach (var segment in key.Value.Split(['\r', '\n'], StringSplitOptions.TrimEntries | StringSplitOptions.RemoveEmptyEntries))
            {
                if (!segment.StartsWith("m:", StringComparison.OrdinalIgnoreCase)) continue;
                var time = (key.Time - (double)start) / frequency;
                if (!double.IsFinite(time) || !double.IsFinite(period) || period <= 0 || time < 0 || time > period)
                    throw new InvalidDataException("Movement phase lies outside its clip.");
                if (segment.Equals("m:L", StringComparison.OrdinalIgnoreCase) && left is null) left = time % period;
                else if (segment.Equals("m:R", StringComparison.OrdinalIgnoreCase) && right is null) right = time % period;
                else throw new NotSupportedException("Unknown or duplicate movement synchronization marker.");
            }
        }
        if (left is null && right is null) return null;
        if (!left.HasValue || !right.HasValue || left == right)
            throw new NotSupportedException("Locomotion requires two distinct foot phases.");
        return new(left.Value, right.Value, period);
    }

    internal double Map(double elapsed, PackageFootPhase target)
    {
        static double Wrap(double time, double period) => (time % period + period) % period;
        var phase = Wrap(elapsed - Left, Period);
        var step = Wrap(Right - Left, Period);
        var otherStep = Wrap(target.Right - target.Left, target.Period);
        var mapped = phase < step ? phase * otherStep / step :
            otherStep + (phase - step) * (target.Period - otherStep) / (Period - step);
        return Wrap(target.Left + mapped, target.Period);
    }
}
