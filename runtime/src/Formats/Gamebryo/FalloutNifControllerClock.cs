namespace OpenNV.Runtime.Formats.Gamebryo;

internal static class FalloutNifControllerClock
{
    private const int Backwards = 0x10;

    internal static void Validate(FalloutNifTimeController source)
    {
        if (!float.IsFinite(source.StartTime) || !float.IsFinite(source.StopTime) || source.StopTime <= source.StartTime ||
            !float.IsFinite(source.Frequency) || source.Frequency <= 0 || !float.IsFinite(source.Phase))
            throw new NotSupportedException("Direct NIF clock has no span to run through.");
    }

    internal static double Resolve(FalloutNifTimeController source, double elapsed)
    {
        if (!double.IsFinite(elapsed) || elapsed < 0) throw new InvalidDataException("Direct NIF elapsed time is invalid.");
        var scaled = elapsed * source.Frequency + source.Phase;
        var cycle = (source.Flags >> 1) & 3;
        var span = (double)source.StopTime - source.StartTime;
        double at;
        if (cycle >= 2) at = Math.Clamp(scaled, source.StartTime, source.StopTime);
        else
        {
            var period = cycle == 1 ? span * 2 : span;
            var phase = (scaled - source.StartTime) % period;
            if (phase < 0) phase += period;
            at = source.StartTime + (phase > span ? period - phase : phase);
        }
        return (source.Flags & Backwards) != 0 ? (double)source.StopTime + source.StartTime - at : at;
    }

    internal static double ElapsedAt(FalloutNifTimeController source, double sourceSeconds)
    {
        Validate(source);
        if (!double.IsFinite(sourceSeconds)) throw new ArgumentOutOfRangeException(nameof(sourceSeconds));
        var target = Math.Clamp(sourceSeconds, source.StartTime, source.StopTime);
        if (((source.Flags >> 1) & 3) < 2)
        {
            var span = (double)source.StopTime - source.StartTime;
            if (target < source.Phase) target += Math.Ceiling((source.Phase - target) / span) * span;
        }
        else if (target < Resolve(source, 0))
            throw new NotSupportedException("The requested clamped source time precedes this controller's initial phase.");
        return Math.Max(0, (target - source.Phase) / source.Frequency);
    }
}
