using System.Text.Json;

namespace OpenNV.Runtime.Campaigns.Classic;

internal sealed record ClassicIntTimerContract(int TicksPerSecond)
{
    private const string Schema = "opennv-classic-int-time/v1";

    internal static ClassicIntTimerContract Parse(JsonElement source)
    {
        if (source.GetProperty("schema").GetString() != Schema ||
            source.GetProperty("timeUnit").GetString() != "retail-decisecond-tick" ||
            source.GetProperty("delayBasis").GetString() !=
                "current-authoritative-tick" ||
            !source.GetProperty("dueOrdering").EnumerateArray()
                .Select(row => row.GetString()).SequenceEqual(
                    ["due-tick-ascending", "insertion-sequence-ascending"]))
            throw new InvalidOperationException(
                "Classic INT time contract identity drifted.");
        var ticksPerSecond = source.GetProperty("ticksPerSecond").GetInt32();
        if (ticksPerSecond <= 0)
            throw new InvalidOperationException(
                "Classic INT ticks-per-second contract is invalid.");
        return new ClassicIntTimerContract(ticksPerSecond);
    }
}

internal sealed record ClassicIntTimerEvent(
    long Sequence,
    int TargetHandle,
    long DueTick,
    int FixedParameter);

internal sealed record ClassicIntTimerState(
    long CurrentTick,
    long NextSequence,
    IReadOnlyList<ClassicIntTimerEvent> Pending)
{
    internal static ClassicIntTimerState Initial { get; } = new(0, 0, []);

    internal void Validate()
    {
        if (CurrentTick < 0 || NextSequence < 0 || Pending.Any(row =>
                row.Sequence < 0 || row.Sequence >= NextSequence ||
                row.TargetHandle == 0 || row.DueTick < 0) ||
            Pending.Select(row => row.Sequence).Distinct().Count() != Pending.Count ||
            !Pending.SequenceEqual(Pending.OrderBy(row => row.DueTick)
                .ThenBy(row => row.Sequence)))
            throw new InvalidOperationException(
                "Classic INT timer state is invalid.");
    }
}

internal sealed record ClassicIntTimerDelivery(
    ClassicIntTimerState State,
    ClassicIntTimerEvent Event);

internal static class ClassicIntTimerOwner
{
    internal static int GameTimeHour(ClassicIntTimerContract contract, long currentTick)
    {
        if (contract.TicksPerSecond <= 0 || currentTick < 0)
            throw new InvalidOperationException("Classic INT clock input is invalid.");
        var minutes = currentTick / ((long)contract.TicksPerSecond * 60);
        return (int)(minutes / 60 % 24 * 100 + minutes % 60);
    }

    /// <summary>
    /// The clock as scripts read it, whose numbers have 32 bits. It turns negative after 6.8 years, but the time between
    /// two readings stays right.
    /// </summary>
    internal static int ScriptTime(long tick) => unchecked((int)tick);

    internal static ClassicIntTimerState RemoveForObject(ClassicIntTimerState source, int targetHandle, int? fixedParameter = null)
    {
        source.Validate();
        if (targetHandle == 0) throw new InvalidOperationException("Classic INT timer target is null.");
        var result = source with
        {
            Pending = source.Pending.Where(row => row.TargetHandle != targetHandle ||
            fixedParameter is { } parameter && row.FixedParameter != parameter).ToArray()
        };
        result.Validate();
        return result;
    }

    internal static int GameTicks(
        ClassicIntTimerContract contract,
        int seconds)
    {
        return checked(Math.Max(seconds, 0) * contract.TicksPerSecond);
    }

    internal static ClassicIntTimerState Schedule(
        ClassicIntTimerState source,
        int targetHandle,
        int delayTicks,
        int fixedParameter)
    {
        source.Validate();
        if (targetHandle == 0 || delayTicks < 0)
            throw new InvalidOperationException(
                "Classic INT timer event is invalid.");
        var scheduled = new ClassicIntTimerEvent(
            source.NextSequence,
            targetHandle,
            checked(source.CurrentTick + delayTicks),
            fixedParameter);
        var result = source with
        {
            NextSequence = checked(source.NextSequence + 1),
            Pending = source.Pending.Append(scheduled)
                .OrderBy(row => row.DueTick).ThenBy(row => row.Sequence).ToArray(),
        };
        result.Validate();
        return result;
    }

    internal static ClassicIntTimerDelivery TakeNextDue(
        ClassicIntTimerState source,
        long throughTick)
    {
        source.Validate();
        if (throughTick < source.CurrentTick || source.Pending.Count == 0 ||
            source.Pending[0].DueTick > throughTick)
            throw new InvalidOperationException(
                "Classic INT timer has no event due at the requested tick.");
        var next = source.Pending[0];
        var result = source with
        {
            // Late callbacks observe dispatch time. Remaining due entries may
            // still have older deadlines until this dispatch batch drains.
            CurrentTick = throughTick,
            Pending = source.Pending.Skip(1).ToArray(),
        };
        result.Validate();
        return new ClassicIntTimerDelivery(result, next);
    }

    internal static ClassicIntTimerState AdvanceIdle(
        ClassicIntTimerState source,
        long throughTick)
    {
        source.Validate();
        if (throughTick < source.CurrentTick ||
            source.Pending.Any(row => row.DueTick <= throughTick))
            throw new InvalidOperationException(
                "Classic INT timer cannot skip a due event.");
        var result = source with { CurrentTick = throughTick };
        result.Validate();
        return result;
    }
}
