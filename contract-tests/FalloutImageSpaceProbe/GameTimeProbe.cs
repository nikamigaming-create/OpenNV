using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;

internal static class GameTimeProbe
{
    internal static void Run()
    {
        var days = new ushort[] { 31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31 };
        var bytes = days.SelectMany(BitConverter.GetBytes).ToArray();
        var decoded = FalloutCalendar.Decode(bytes) ?? throw new Exception("Calendar declaration was lost.");
        Require(decoded.SequenceEqual(days), "Owned calendar values were replaced.");
        Reject<InvalidDataException>(() => FalloutCalendar.Decode(bytes.Concat(bytes).ToArray()));
        bytes[4] = 1;
        Require(FalloutCalendar.Decode(bytes) is null, "Malformed month declaration was accepted.");
        var calendar = new FalloutCalendar(days, "synthetic-calendar");
        var forms = Enumerable.Range(1, 7).Select(index => new FalloutFormKey("Test.esm", (uint)(index + 0x900))).ToArray();
        var bindings = new FalloutGameTimeBindings(forms[0], forms[1], forms[2], forms[3], forms[4], forms[5]);
        float[] values = [2280, 1, 28, 23.5f, 3, 60, 0.125f];
        var sources = forms.Select((form, index) => new FalloutGlobal(form, $"Arbitrary{index}", (byte)'s', values[index], $"source-{index}")).ToArray();
        var globals = new FalloutGlobalState(sources);
        var clock = new FalloutGameTime(globals, bindings, calendar);
        clock.InitializeNewGame();
        Require(clock.DaysPassed == (float)(3 + 23.5 / 24), "New-game day counter did not include source time of day.");
        clock.AdvanceSimulation(30);
        Require(clock.Hour == 24 && globals.Get(forms[2]) == 28, "Exact-hour boundary changed the engine clock's comparison.");
        clock.AdvanceSimulation(30);
        Require(clock.Hour == 0.5f && globals.Get(forms[1]) == 2 && globals.Get(forms[2]) == 1,
            "Source calendar rollover acquired a leap day or wrong month base.");
        globals.Set(forms[5], 30);
        var savedGlobals = globals.Capture();
        var savedClock = clock.Capture();
        var restoredGlobals = new FalloutGlobalState(sources);
        restoredGlobals.Restore(savedGlobals);
        var restoredClock = new FalloutGameTime(restoredGlobals, bindings, calendar);
        restoredClock.Restore(savedClock);
        for (var step = 0; step < 17; step++)
        {
            clock.AdvanceSimulation(1f / 60);
            restoredClock.AdvanceSimulation(1f / 60);
        }
        Require(globals.Capture().Values.SequenceEqual(restoredGlobals.Capture().Values) && clock.Capture() == restoredClock.Capture(),
            "Cold restoration drifted from the same shared simulation ticks.");
        Require(globals.Get(forms[6]) == 0.125f, "Integer-declared global lost its original Float32 bits.");
        var unchanged = restoredGlobals.Capture();
        Reject<InvalidDataException>(() => restoredGlobals.Restore(new(savedGlobals.Values.Select((value, index) =>
            index == 0 ? value with { SourceSha256 = "another-source" } : value).ToArray())));
        Require(unchanged.Values.SequenceEqual(restoredGlobals.Capture().Values), "Rejected global restore partially mutated gameplay state.");
        Reject<InvalidDataException>(() => globals.Set(forms[0], float.NaN));
        Reject<ArgumentOutOfRangeException>(() => clock.AdvanceSimulation(-1));
        var night = new FalloutPackageSchedule(-1, 5, 0, 22, 8);
        void SetTime(int month, int date, int weekday, float hour)
        {
            globals.Set(bindings.Month, month);
            globals.Set(bindings.Day, date);
            globals.Set(bindings.Hour, hour);
            globals.Set(bindings.DaysPassed, weekday + hour / 24);
        }
        SetTime(8, 25, 5, 21.999f);
        Require(!night.IsActive(clock), "Night package began before its authored hour.");
        SetTime(8, 25, 5, 22);
        Require(night.IsActive(clock), "Night package did not begin at its source hour.");
        SetTime(8, 26, 6, 5.999f);
        Require(night.IsActive(clock) && !(night with { Weekday = 8 }).IsActive(clock),
            "Overnight window lost its starting weekday or acquired a weekend start.");
        SetTime(8, 26, 6, 6);
        Require(!night.IsActive(clock), "Night package remained valid after its end.");
        SetTime(0, 1, 6, 2);
        Require((night with { Month = 11, Date = 31 }).IsActive(clock), "Overnight year boundary lost the previous date.");
        SetTime(2, 1, 6, 2);
        Require((night with { Month = 1, Date = 28 }).IsActive(clock), "Package calendar invented a leap day.");
        SetTime(8, 25, 5, 12);
        Require(new FalloutPackageSchedule(-1, 9, 0, -1, 0).IsActive(clock) &&
            !new FalloutPackageSchedule(-1, 10, 0, -1, 0).IsActive(clock), "Alternating weekday groups differ.");
        Require(new FalloutPackageSchedule(-1, -1, 0, 12, 0).IsActive(clock), "Zero duration did not select its start-hour block.");
        SetTime(8, 25, 5, 13);
        Require(!new FalloutPackageSchedule(-1, -1, 0, 12, 0).IsActive(clock), "Zero duration escaped its one-hour block.");
        Require(new FalloutPackageSchedule(-1, -1, 0, -1, 9999).IsActive(null), "An unrestricted schedule required a clock.");
        Reject<NotSupportedException>(() => night.IsActive(null));
        SetTime(8, 26, 6, 22);
        Require(new FalloutPackageSchedule(-1, 4, 0, 22, 49).IsActive(clock), "A multi-day window lost its original starting day.");
        SetTime(8, 26, 6, 23);
        Require(!new FalloutPackageSchedule(-1, 4, 0, 22, 49).IsActive(clock), "A multi-day window missed its exclusive end.");
        for (var month = 0; month < days.Length; month++)
        {
            SetTime(month, 1, 3, 23.5f);
            for (var before = 0; before < 40; before++)
            {
                var ordinal = (days.Take(month).Sum(value => value) - before + 365) % 365;
                var expectedMonth = 0;
                while (ordinal >= days[expectedMonth]) ordinal -= days[expectedMonth++];
                var actual = clock.ScheduleTime(before);
                Require(actual.Month == expectedMonth && actual.Date == ordinal + 1 && actual.Hour == 23.5f,
                    "Package scheduling changed across a month or year boundary.");
            }
        }
        days[0] = 30;
        Require(clock.CalendarDays == 364, "The schedule cached a mutable calendar declaration.");
        days[0] = 0;
        Reject<NotSupportedException>(() => clock.ScheduleTime());
        days[0] = 31;
        for (var index = 0; index < 100; index++) _ = clock.ScheduleTime();
        var allocated = GC.GetAllocatedBytesForCurrentThread();
        for (var index = 0; index < 1000; index++) _ = clock.ScheduleTime();
        Require(GC.GetAllocatedBytesForCurrentThread() == allocated, "Warmed actor scheduling allocated per query.");
        CalendarTravel(calendar, sources, bindings);
        Console.WriteLine("OPENNV_PACKAGE_SCHEDULE_CONTRACT_PASS hourBoundaries=true overnight=true weekdays=true sourceCalendar=true multiDay=true missingClockRejected=true");
        Console.WriteLine("OPENNV_GAME_TIME_CONTRACT_PASS sourceGlobals=true float32=true sourceCalendar=true coldRestore=true simulationClockOnly=true");
    }

    private static void CalendarTravel(FalloutCalendar calendar, FalloutGlobal[] sources, FalloutGameTimeBindings bindings)
    {
        var globals = new FalloutGlobalState(sources);
        globals.Set(bindings.Year, 2277);
        globals.Set(bindings.Month, 8);
        globals.Set(bindings.Day, 1);
        globals.Set(bindings.Hour, 12);
        globals.Set(bindings.DaysPassed, 777.25f);
        var clock = new FalloutGameTime(globals, bindings, calendar);
        clock.InitializeNewGame();
        Require(clock.GetDaysPassed(2277, 8, 18) == 13.5f, "Source date-query month boundary offset changed.");
        var requested = (1521.5f - clock.GetDaysPassed(2277, 8, 18)) * 24 + clock.Hour;
        clock.SetHour(requested);
        Require(clock.Hour == requested && globals.Get(bindings.Year) == 2277 && globals.Get(bindings.Month) == 8,
            "SetGameHour normalized time before the simulation clock.");
        var saved = globals.Capture();
        var savedClock = clock.Capture();
        var coldGlobals = new FalloutGlobalState(sources);
        coldGlobals.Restore(saved);
        var cold = new FalloutGameTime(coldGlobals, bindings, calendar);
        cold.Restore(savedClock);
        clock.AdvanceSimulation(0);
        cold.AdvanceSimulation(0);
        Require(clock.Hour == 12 && globals.Get(bindings.Year) == 2281 && globals.Get(bindings.Month) == 9 &&
            globals.Get(bindings.Day) == 19 && clock.GetDaysPassed(2277, 8, 18) == 1521.5f,
            "Authored multi-year hour arithmetic did not roll every source month and year.");
        Require(globals.Capture().Values.SequenceEqual(coldGlobals.Capture().Values) && clock.Capture() == cold.Capture(),
            "A raw pending travel hour lost exact cold continuation.");
        for (var step = 0; step < 19; ++step)
        {
            clock.AdvanceSimulation(1f / 60);
            cold.AdvanceSimulation(1f / 60);
        }
        Require(globals.Capture().Values.SequenceEqual(coldGlobals.Capture().Values),
            "Cold multi-year travel clock drifted on following simulation ticks.");
        clock.SetHour(8);
        Require(clock.Hour == 32, "An earlier requested hour did not retain the source next-day wrap.");
        clock.AdvanceSimulation(0);
        Require(clock.Hour == 8 && globals.Get(bindings.Day) == 20, "A wrapped requested hour advanced the wrong date.");
        var before = globals.Capture();
        var beforeClock = clock.Capture();
        foreach (var invalid in new[] { double.NaN, double.PositiveInfinity, double.MaxValue, -1 })
            Reject<InvalidDataException>(() => clock.SetHour(FalloutGameTime.SourceHour(invalid)));
        Require(before.Values.SequenceEqual(globals.Capture().Values) && beforeClock == clock.Capture(),
            "Invalid source hours partially changed the global or clock owners.");
        globals.Set(bindings.Year, 2281);
        globals.Set(bindings.Month, 9);
        globals.Set(bindings.Day, 13);
        globals.Set(bindings.Hour, 6);
        Require(clock.GetDaysPassed() == .25f, "Default date-query epoch differs.");
        globals.Set(bindings.Month, 1);
        globals.Set(bindings.Day, 1);
        globals.Set(bindings.Hour, 12);
        Require(clock.GetDaysPassed(2281, 1, 31) == .5f && clock.GetDaysPassed(2282, 3, 1) == .5f,
            "Source month/future-date quirks were replaced with Gregorian arithmetic.");
        Reject<InvalidDataException>(() => clock.GetDaysPassed(2281, 0, 1));
        Reject<InvalidDataException>(() => clock.GetDaysPassed(2281, 13, 1));
        Console.WriteLine("OPENNV_GAME_TIME_TRAVEL_PASS sourceHour=true multiYear=true typedDateQuirks=true pendingClockCold=true invalidAtomic=true");
    }

    internal static void Owned(string dataRoot)
    {
        RuntimeLiveContentSource.Configure(dataRoot, RuntimeLiveContentSource.FalloutNewVegasGame);
        using var source = RuntimeLiveContentSource.Current!;
        using var records = FalloutPluginStack.Load(source.PluginSources);
        var globals = FalloutGlobalState.Read(records);
        var calendar = FalloutCalendar.Read(Path.Combine(Path.GetDirectoryName(source.ContentRoot)!, "FalloutNV.exe"));
        var bindings = FalloutGameTimeBindings.Read(records);
        var clock = new FalloutGameTime(globals, bindings, calendar);
        foreach (var form in new[] { bindings.Year, bindings.Month, bindings.Day, bindings.Hour, bindings.DaysPassed, bindings.TimeScale })
        {
            var declaration = globals.Sources.Single(value => value.Form == form);
            Console.WriteLine($"OPENNV_OWNED_CLOCK_GLOBAL source={form} editor={declaration.EditorId} type={(char)declaration.Type} value={declaration.InitialValue:R} sha256={declaration.SourceSha256}");
        }
        clock.InitializeNewGame();
        clock.AdvanceSimulation(1f / 60);
        var saved = globals.Capture();
        var savedTime = clock.Capture();
        var restoredGlobals = FalloutGlobalState.Read(records);
        restoredGlobals.Restore(saved);
        var restoredClock = new FalloutGameTime(restoredGlobals, bindings, calendar);
        restoredClock.Restore(savedTime);
        clock.AdvanceSimulation(1f / 60);
        restoredClock.AdvanceSimulation(1f / 60);
        Require(globals.Capture().Values.SequenceEqual(restoredGlobals.Capture().Values), "Owned cold global restoration changed the next simulation tick.");
        var schedules = records.EffectiveRecords("PACK").Select(FalloutPackageSchedule.Read).ToArray();
        var active = schedules.Count(schedule => schedule.IsActive(clock));
        Require(active == schedules.Count(schedule => schedule.IsActive(restoredClock)), "Cold clocks selected different package schedules.");
        foreach (var weekday in Enumerable.Range(0, 7))
            foreach (var hour in new[] { 0, 6, 12, 22 })
            {
                globals.Set(bindings.Hour, hour);
                globals.Set(bindings.DaysPassed, weekday + hour / 24f);
                foreach (var schedule in schedules) _ = schedule.IsActive(clock);
            }
        Console.WriteLine($"OPENNV_OWNED_PACKAGE_SCHEDULE_PASS declarations={schedules.Length} coldSelection=true sevenDaySampling=true proceduresAndRetailTiming=separate");
        Console.WriteLine($"OPENNV_OWNED_GAME_TIME_PASS globals={globals.Sources.Count} calendarSha256={calendar.SourceSha256} initialHour={saved.Values.Single(value => value.Form == bindings.Hour).Value:R} matchedClock=unverified");
    }

    private static void Require(bool condition, string message)
    {
        if (!condition) throw new InvalidDataException(message);
    }
    private static void Reject<T>(Action action) where T : Exception
    {
        try { action(); } catch (T) { return; }
        throw new InvalidDataException($"Expected {typeof(T).Name}.");
    }
}
