namespace OpenNV.Runtime.Campaigns.Classic;

/// <summary>Campaign date from the shared script clock. Classic years always have 365 days.</summary>
internal static class ClassicIntCalendar
{
    private static readonly int[] MonthDays = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31];

    internal static (int Year, int Month, int Day) Date(string campaign, ClassicIntTimerContract contract, long tick)
    {
        if (contract.TicksPerSecond <= 0 || tick < 0)
            throw new InvalidOperationException("Classic INT calendar input is invalid.");
        // Fallout opens on 5 December 2161 and Fallout 2 on 25 July 2241.
        var (year, month, day) = campaign switch
        {
            "fallout-1" => (2161, 12, 5),
            "fallout-2" => (2241, 7, 25),
            _ => throw new InvalidOperationException("Classic INT calendar has no campaign start date."),
        };
        var days = MonthDays.Take(month - 1).Sum() + day - 1 + (int)(tick / (contract.TicksPerSecond * 86400L));
        year += days / 365;
        days %= 365;
        for (month = 0; days >= MonthDays[month]; month++) days -= MonthDays[month];
        return (year, month + 1, days + 1);
    }
}
