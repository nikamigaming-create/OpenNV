using System.Buffers.Binary;
using System.Text;
using System.Text.Json;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.World.Cells;

/// <summary>What people do with nobody there to see it really happens: they walk, arrive, are done with it, and go on to the next.</summary>
internal static class UnseenRoutineContracts
{
    // At 100 units a second, with time going by thirty times as fast, this is how much ground an hour of the game covers.
    private const float UnitsAnHour = 12000;
    private const uint Errand = 0x60, Home = 0x80, Shop = 0x81, Elsewhere = 0x82;

    // One world to try things in, with somebody else's place as the one the player is in.
    private sealed class Trial : IDisposable
    {
        private readonly FalloutPluginStack _records;
        private readonly FalloutCellScene _elsewhere;
        private long _ticks;
        internal FalloutReferenceWorld World { get; }
        internal FalloutQuestState Quests { get; }
        internal FalloutUnloadedActorPackages Packages { get; }
        internal double Hours { get; private set; }
        internal FalloutGameTime Clock { get; }

        internal Trial(FalloutPluginStack records, double hours = 24, FalloutReferenceSnapshot[]? saved = null, short stage = 0)
        {
            _records = records;
            Hours = hours;
            World = new(records) { HoursPassed = () => Hours };
            Quests = new(records);
            if (stage != 0) Quests.EnterStage(Key(Errand), stage);
            var globals = FalloutGlobalState.Read(records);
            var clock = new FalloutGameTime(globals, FalloutGameTimeBindings.Read(records), new([31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31], "synthetic"));
            clock.InitializeNewGame();
            Clock = clock;
            var scripts = new FalloutReferenceScripts(records, World, Quests, new((_, _) => false, effect =>
            {
                if (effect.Kind != FalloutReferenceEffectKind.SetStage) throw new InvalidOperationException("Unexpected effect of a routine.");
                Quests.EnterStage(effect.Target!.Value, effect.Stage);
            }));
            World.UnloadedPackages = Packages = new(records, World, Quests, clock, globals, (stop, actor) => scripts.ExecuteUnloadedPackageEvent(stop, actor), () => 1)
            { Heard = scripts.HearUnseen, Use = scripts.UseUnseen, Thinks = scripts.ThinkUnseen };
            if (saved is not null) World.Restore(saved);
            _elsewhere = FalloutCellSceneReader.Read(records, Key(Elsewhere));
            SpinWait.SpinUntil(() => World.PortalsRead, 10000);
        }

        internal void Start(uint actor) => World.EvaluateUnseen(Key(actor), reset: false);
        internal void Pass(double hours)
        {
            Hours += hours;
            for (var turn = 0; turn < 10; turn++) World.AdvanceRoutines(_elsewhere, null, [0, 0, 0], _ticks += 20000);
        }
        internal void Strike(float hour)
        {
            Clock.SetHour(hour);
            World.ReadRoutinesAhead();
            Require(SpinWait.SpinUntil(() => World.RoutinesRead, 10000), "The routines were never read.");
            for (var turn = 0; turn < 3; turn++) World.AdvanceRoutines(_elsewhere, null, [0, 0, 0], _ticks += 20);
        }
        internal FalloutReferencePlacement At(uint actor) => World.Placement(Key(actor));
        internal int Stage => Quests.Stage(Key(Errand));
        public void Dispose() => World.Dispose();
    }

    internal static void Run()
    {
        var directory = Directory.CreateTempSubdirectory("opennv-unseen-");
        try
        {
            File.WriteAllBytes(Path.Combine(directory.FullName, "Errand.esm"), Fixture());
            using var records = FalloutPluginStack.Load(directory.FullName, ["Errand.esm"]);
            Endings();
            Ways();
            Chain(records);
            Halfway(records);
            Escort(records);
            Stays(records);
            Follows(records);
            Takes(records);
            Seat(records);
            Doors(records);
            Weapons(records);
            Fights(records);
            Aims(records);
            Thinks(records);
            Console.WriteLine("OPENNV_UNSEEN_ROUTINE_CONTRACT_PASS endScript=stage chain=3 escort=true halfway=true saved=true sandbox=never follow=never takes=true seat=true doors=true volleys=true fights=end aims=saved thinks=hourly");
        }
        finally { directory.Delete(true); }
    }

    private static void Endings()
    {
        bool Ends(int procedure, bool furniture = false, bool repeats = false, bool withPlayer = false) => FalloutPackageEnding.OnArrival(procedure, furniture, repeats, withPlayer);
        Require(new[] { 0, 2, 6, 8, 10, 13, 15 }.All(procedure => Ends(procedure)), "A routine that is over on arrival went on.");
        Require(new[] { 1, 3, 4, 5, 7, 9, 12, 14, 16 }.All(procedure => !Ends(procedure)), "A routine that fills its hours was over on arrival.");
        Require(!Ends(13, repeats: true) && !Ends(0, furniture: true) && !Ends(2, withPlayer: true) && !Ends(15, withPlayer: true),
            "A beat walked again and again, a seat, or something with the player ended with nobody there.");
    }

    private static void Ways()
    {
        var way = new FalloutUnseenWay([new(Key(Home), [[0, 0, 0], [100, 0, 0]], 0, null), new(Key(Shop), [[0, 0, 0], [0, 300, 0]], 1, null)]);
        Require(way.Length == 400 && way.Walk(50) is null && way.Here.Cell == Key(Home) && way.Here.Position[0] == 50, "Half of the first stretch led somewhere else.");
        Require(way.Walk(150) is null && way.Here.Cell == Key(Shop) && way.Here.Position[1] == 100 && way.Here.RotationRadians[2] == 0, "The way did not go on behind the door.");
        Require(way.Walk(250) == 50 && way.Here.Position[1] == 300 && way.Here.RotationRadians[2] == 1, "What was left at the end of the way got lost.");
        Require(FalloutUnseenWay.UnitsPerHour(77, 30) == 9240 && FalloutUnseenWay.UnitsPerHour(77, 0) == 0, "People out of sight move at another speed than in sight.");
    }

    private static void Chain(FalloutPluginStack records)
    {
        using var trial = new Trial(records);
        trial.Start(0xa0);
        trial.Pass(0);
        Require(trial.Stage == 10, $"The end script of an unseen traveller did not set its quest stage ({trial.Stage}).");
        trial.Pass(20000 / UnitsAnHour + .1);
        Require(trial.Stage == 20 && trial.At(0xa0).Cell == Key(Shop), $"The second of three routines was not finished at its place ({trial.Stage}, {trial.At(0xa0).Cell}).");
        trial.Pass(3);
        Require(trial.Stage == 30 && trial.At(0xa0).Cell == Key(Home) && trial.Packages.Assigned(Key(0xa0)) == (Key(0x42), true), $"The third of three routines was not finished ({trial.Stage}).");
        Require(trial.World.Get(Key(0xa0)).Read(1) == 3, "The script of somebody unseen did not hear that three routines were done.");
        trial.Pass(24);
        Require(trial.Stage == 30 && trial.World.Get(Key(0xa0)).Read(1) == 3, "A routine that was over ended again.");
    }

    private static void Halfway(FalloutPluginStack records)
    {
        using var trial = new Trial(records);
        trial.Start(0xa1);
        trial.Pass(0);
        var whole = 20000 / UnitsAnHour;
        trial.Pass(whole / 2);
        var half = trial.At(0xa1);
        Require(half.Cell == Key(Home) && MathF.Abs(half.Position[0] - 10000) < 200 && trial.Stage == 0, $"After half the time a traveller was not half-way ({half.Cell} {half.Position[0]}).");
        var saved = JsonSerializer.Deserialize<FalloutReferenceSnapshot[]>(JsonSerializer.Serialize(trial.World.Capture()))!;
        using var later = new Trial(records, trial.Hours, saved);
        Require(later.At(0xa1).Position.SequenceEqual(half.Position), "A traveller was somewhere else after loading.");
        later.Pass(whole / 4);
        Require(later.At(0xa1).Cell == Key(Home) && MathF.Abs(later.At(0xa1).Position[0] - 15000) < 200 && later.Stage == 0, "A traveller did not walk on after loading.");
        later.Pass(whole / 4 + .1);
        Require(later.At(0xa1).Cell == Key(Shop) && later.Stage == 50, "A traveller never arrived after loading.");
    }

    private static void Thinks(FalloutPluginStack records)
    {
        // Every full hour, once, wherever they are; whoever has no lasting place, or is switched off, does not.
        using var trial = new Trial(records);
        double Thought(uint actor) => trial.World.Get(Key(actor)).Read(1);
        trial.Strike(12.1f);
        trial.Strike(12.9f);
        Require(Thought(0xb0) == 0, "Somebody far away thought before the hour was full.");
        trial.Strike(13.01f);
        trial.Strike(13.5f);
        Require(Thought(0xb0) == 1 && Thought(0xb1) == 0 && Thought(0xb2) == 0, "On the full hour everybody far away thinks once, if they last and are there.");
        trial.Strike(18.4f);
        trial.Strike(0.2f);
        Require(Thought(0xb0) == 3, "A clock put forward, or past midnight, is a new hour, too.");
    }

    private static void Escort(FalloutPluginStack records)
    {
        using var trial = new Trial(records);
        trial.Start(0xa2);
        trial.Pass(0);
        trial.Pass(.9);
        var (guide, led) = (trial.At(0xa2), trial.At(0xa3));
        Require(guide.Cell == Key(Home) && led.Cell == Key(Home) && guide.Position[0] > 8000 && MathF.Abs(guide.Position[0] - led.Position[0]) < 200 && trial.Stage == 0,
            $"Whoever is led along was left behind ({guide.Position[0]}, {led.Position[0]}).");
        trial.Pass(1);
        Require(trial.At(0xa2).Cell == Key(Shop) && trial.At(0xa3).Cell == Key(Shop) && trial.Stage == 60, $"An escort out of sight did not bring its charge home ({trial.Stage}).");
    }

    private static void Stays(FalloutPluginStack records)
    {
        using var trial = new Trial(records);
        trial.Start(0xa4);
        trial.Pass(0);
        trial.Pass(48);
        trial.Pass(48);
        Require(trial.At(0xa4).Cell == Key(Shop) && trial.Stage == 0 && trial.Packages.Assigned(Key(0xa4)) == (Key(0x46), false), "Living somewhere came to an end.");
    }

    private static void Follows(FalloutPluginStack records)
    {
        using var trial = new Trial(records);
        trial.Start(0xa5);
        trial.Pass(0);
        trial.Pass(24);
        Require(trial.At(0xa5).Cell == Key(Shop) && trial.Packages.Assigned(Key(0xa5)) == (Key(0x47), false), "A follower did not go to the one they follow, or was done with it.");
        trial.Start(0xa6);
        trial.Pass(24);
        Require(trial.At(0xa6).Cell == Key(Home) && !trial.Packages.Assigned(Key(0xa6)).Done, "Somebody who has nobody to follow did not stay where they are.");
    }

    private static void Takes(FalloutPluginStack records)
    {
        using var trial = new Trial(records);
        trial.Start(0xa7);
        trial.Pass(0);
        trial.Pass(24);
        Require(trial.World.Get(Key(0x97)).Taken && trial.World.Inventory(Key(0xa7), 1, trial.Packages.Globals).Contents.Item(Key(0x24))?.Count == 1 && trial.Stage == 80,
            "Somebody looking for a thing did not pick it up.");
    }

    private static void Seat(FalloutPluginStack records)
    {
        using var world = new FalloutReferenceWorld(records);
        var actor = Key(0xa4);
        var state = world.Get(actor);
        var shift = new FalloutActorPackageAssignment(Key(0x46), Convert.ToHexString(System.Security.Cryptography.SHA256.HashData(records.GetEffective(Key(0x46)).ReadData())), false);
        state.PackageAssignment = shift;
        state.FurnitureContinuation = new(shift, 1, null, null, null, 3, 0, new float[12], null, null, 1, 0, null, null, Key(0x96), Seat: new FalloutFurnitureSeat(Key(0x96), 0, 1, default!, [0, 0, 0], 0));
        Require(world.ReserveFurnitureSeat(Key(0x96), 0, actor), "The seat was taken.");
        var left = 0;
        state.LeaveSeat = () => left++;
        world.SetPlacement(actor, new(Key(Shop), [700, 0, 0], [0, 0, 0]));
        Require(state.FurnitureContinuation is null && left == 1 && world.CanReserveFurnitureSeat(Key(0x96), 0, Key(0xa5)), "Somebody moved by a script stayed in their seat.");
    }

    private static void Doors(FalloutPluginStack records)
    {
        using var world = new FalloutReferenceWorld(records);
        var package = FalloutScriptPackage.Read(records.GetEffective(Key(0x49)));
        Require(world.RequirePackageDoorActions(Key(0xa9), package, "POEA") == 0 && world.GetLocked(Key(0xc2)) == 1, "Somebody opened a door that is not theirs.");
        Require(world.RequirePackageDoorActions(Key(0xa8), package, "POEA") == 1 && world.GetLocked(Key(0xc2)) == 0, "The owner did not open their door.");
        Require(world.RequirePackageDoorActions(Key(0xa8), package, "PLDT") == 0 && world.RequirePackageDoorActions(Key(0xa8), package, "POBA") == 1 &&
            world.GetLocked(Key(0xc2)) == 1 && world.GetLockLevel(Key(0xc2)) == 50 && world.GetLocked(Key(0xc3)) == 0, "The owner did not lock their door again, or put a lock on one without.");
    }

    private static void Weapons(FalloutPluginStack records)
    {
        var use = FalloutUseWeaponPackage.Read(records.GetEffective(Key(0x4a)));
        Require(use is { AlwaysHits: true, NoDamage: true, CrouchToReload: true, HoldFireWhenBlocked: true, Volley: true, Repeats: false, Volleys: 2, FewestShots: 3, MostShots: 5, ShortestPause: 1, LongestPause: 2, HasMark: true } &&
            use.Weapon == Key(0x25), "The way a routine uses its weapon was misread.");
        var volleys = new FalloutVolleys(use, () => .5);
        Require(volleys.Advance(1, ready: false, .1) == 0 && !volleys.Over, "Shots went off before the shooter was ready.");
        Require(volleys.Advance(.1, true, .1) == 4 && volleys.Advance(1, true, .1) == 0 && volleys.Fired == 1, "A volley had the wrong number of shots, or no pause after it.");
        Require(volleys.Advance(1, true, .1) == 4 && !volleys.Over && volleys.Advance(.5, true, .1) == 0 && volleys.Over, "The routine did not end with its last volley.");
        var endless = new FalloutVolleys(FalloutUseWeaponPackage.Read(records.GetEffective(Key(0x4b))), () => 0);
        var shots = 0;
        for (var turn = 0; turn < 1000; turn++) shots += endless.Advance(1, true, .1);
        Require(shots > 300 && !endless.Over, "Whoever is to go on shooting stopped.");
        Require(FalloutUseWeaponPackage.Read(records.GetEffective(Key(0x4b))) is { Weapon: null, WeaponKind: 23, HasMark: false } &&
            FalloutUseWeaponPackage.Serves(21, 0, true) && !FalloutUseWeaponPackage.Serves(21, 1, true) && FalloutUseWeaponPackage.Serves(22, 1, true) &&
            !FalloutUseWeaponPackage.Serves(22, 5, false) && FalloutUseWeaponPackage.Serves(23, 5, false) && FalloutUseWeaponPackage.Serves(12, 5, false), "A kind of weapon was misread.");
    }

    private static void Fights(FalloutPluginStack records)
    {
        // Half a minute without a foe is a quarter of an hour of the game's.
        const double second = 30 / 3600d;
        using var trial = new Trial(records);
        var state = trial.World.Get(Key(0xa1));
        trial.Start(0xa1);
        trial.World.StartCombat(Key(0xa1), Key(0xa3), ordered: false);
        state.Engagement = state.Engagement! with { Position = [3000, 0, 0], Rotation = [0, 0, 0, 1] };
        trial.Pass(0);
        trial.Pass(20 * second);
        Require(state is { Engagement.Search.UnseenSeconds: > 19 and < 21, Journey: null }, "Somebody left a fight too early, or time stood still for them.");
        trial.Start(0xa1);
        var saved = JsonSerializer.Deserialize<FalloutReferenceSnapshot[]>(JsonSerializer.Serialize(trial.World.Capture()))!;
        using (var later = new Trial(records, trial.Hours, saved))
        {
            later.Pass(0);
            later.Pass(10 * second);
            Require(later.World.Get(Key(0xa1)) is { Engagement: null, Journey: not null }, "A fight that was saved never ended.");
        }
        trial.Pass(10 * second);
        Require(state is { Engagement: null, Journey: not null } && trial.At(0xa1).Position[0] is >= 3000 and < 4000, $"A fight out of sight did not end, or whoever left it was somewhere else ({trial.At(0xa1).Position[0]}).");
        trial.Pass(20000 / UnitsAnHour);
        Require(trial.At(0xa1).Cell == Key(Shop) && trial.Stage == 50, "Whoever left a fight did not go on with their day.");

        using var ordered = new Trial(records);
        var told = ordered.World.Get(Key(0xa1));
        told.Engagement = new(Key(0xa3), Search: new(Ordered: true));
        ordered.Pass(0);
        ordered.Pass(50 * second);
        Require(told.Engagement is not null, "Whoever was told to fight gave up as soon as others.");
        ordered.Pass(11 * second);
        Require(told is { Engagement: null }, "Whoever was told to fight fights for ever.");

        using var curious = new Trial(records);
        var one = curious.World.Get(Key(0xa1));
        one.Investigation = new(Key(0xa3), [100, 0, 0]);
        curious.Pass(0);
        curious.Pass(50 * second);
        Require(one is { Investigation: not null, Journey: null }, "Somebody forgot at once about a noise.");
        curious.Pass(11 * second);
        Require(one is { Investigation: null, Journey: not null }, "Somebody looks for a noise for ever.");
        var busy = one.Journey;
        curious.World.StartCombat(Key(0xa1), Key(0xa3), ordered: false);
        curious.World.StopCombat(Key(0xa1));
        curious.Pass(second);
        Require(one is { Engagement: null, Journey: not null } && busy!.Package == one.Journey!.Package, "A fight that a script called off stopped somebody's day.");
    }

    private static void Aims(FalloutPluginStack records)
    {
        using var trial = new Trial(records);
        Require(trial.World.VatsTargets.Count == 0, "Something is closed to aiming from the start.");
        trial.Start(0xab);
        trial.Pass(0);
        trial.Pass(1);
        Require(trial.World.VatsTargets is { Count: 1 } targets && !targets[Key(0xab)], "A script could not close somebody to aiming.");
        using var later = new FalloutReferenceWorld(records);
        later.RestoreScriptFacts(JsonSerializer.Deserialize<FalloutScriptFact[]>(JsonSerializer.Serialize(trial.World.CaptureScriptFacts())));
        Require(!later.VatsTargets[Key(0xab)], "What a script closed to aiming was open again after loading.");
        later.SetScriptFact(FalloutScriptFactKind.VatsTarget, Key(0xab), 1);
        Require(later.VatsTargets[Key(0xab)], "A script could not open somebody to aiming again.");
        try { later.SetScriptFact(FalloutScriptFactKind.VatsTarget, Key(0x24), 1); }
        catch (InvalidDataException) { return; }
        throw new InvalidDataException("A kind of thing was opened to aiming instead of one of them.");
    }

    private static byte[] Fixture()
    {
        byte[] Stage(int stage) => Script("POEA", $"SetStage Errand {stage}");
        byte[] AtLeast(float stage)
        {
            var data = new byte[28];
            data[0] = 0x60;
            BitConverter.GetBytes(stage).CopyTo(data, 4);
            data[8] = 58;
            UInt(data, 12, Errand);
            return Field("CTDA", data);
        }
        return Join(Record("TES4", 0, Field("HEDR", new byte[12])),
            Global(0x38, "GameHour", 12), Global(0x39, "GameDaysPassed", 1), Global(0x3a, "TimeScale", 30), Global(0x35, "GameYear", 2281), Global(0x36, "GameMonth", 9), Global(0x37, "GameDay", 19),
            Setting(0x10, "fMoveBaseSpeed", 100), Setting(0x11, "fMoveRunMult", 4),
            Setting(0x12, "fCombatDetectionLostTime", 20), Setting(0x13, "fCombatSearchTargetHiddenRemoveTime", 10), Setting(0x14f, "fCombatTargetLostRemoveTime", 60),
            Record("QUST", Errand, Field("EDID", Text("Errand"))),
            Record("SCPT", 0x50, Local(1, "heard"), Field("SCTX", Text("short heard\n" + string.Concat(new[] { 0x40, 0x41, 0x42 }.Select(routine => $"begin OnPackageDone Routine{routine}\nset heard to heard + 1\nend\n")))),
                Field("SCRO", BitConverter.GetBytes(0x40)), Field("SCRO", BitConverter.GetBytes(0x41)), Field("SCRO", BitConverter.GetBytes(0x42))),
            Record("SCPT", 0x51, Local(1, "thought"), Field("SCTX", Text("short thought\nbegin GameMode\nset thought to thought + 1\nend\n"))), Person(0x79, 0x51),
            Record("STAT", 0x20), Record("FURN", 0x21), Record("DOOR", 0x22), Record("MISC", 0x24, Field("EDID", Text("Thing")), Field("DATA", new byte[8])), Record("WEAP", 0x25),
            Package(0x40, 6, Location(0, 0x90), Stage(10)), Package(0x41, 6, Location(0, 0x92), AtLeast(10), Stage(20)), Package(0x42, 6, Location(0, 0x90), AtLeast(20), Stage(30)),
            Package(0x43, 6, Location(0, 0x92), Stage(50)), Package(0x44, 2, Location(0, 0x92), Target("PTDT", 0, 0xa3, 64), Stage(60)),
            Package(0x46, 12, Location(0, 0x92, 512), Stage(70)), Package(0x47, 1, [], Target("PTDT", 0, 0xaa, 128), Stage(71)), Package(0x48, 1, [], Target("PTDT", 3, 0, 128)),
            Package(0x4c, 0, Location(0, 0x92, 2048), Target("PTDT", 1, 0x24, 1), Stage(80)), Package(0x4d, 6, Location(0, 0x90), Script("POEA", "SetVATSTarget 0")),
            FlaggedPackage(0x49, 6, 0x08 | 0x80, Location(1, 0x83)),
            Package(0x4a, 16, Target("PTDT", 1, 0x25, 1), Field("PKW3", Firing(0x01010101, 1, 0, 2, 5, 3, 1, 2)), Target("PTD2", 0, 0x92, 0)),
            Package(0x4b, 16, Target("PTDT", 2, 23, 0), Field("PKW3", Firing(0, 1, 1, 1, 1, 1, 1, 2))),
            Person(0x70, 0x50, 0x42, 0x41, 0x40), Person(0x71, 0, 0x43), Person(0x72, 0, 0x44), Person(0x73, 0), Person(0x74, 0, 0x46), Person(0x75, 0, 0x47), Person(0x76, 0, 0x48), Person(0x77, 0, 0x4c), Person(0x78, 0, 0x4d),
            Record("CELL", Home, Field("DATA", [1])), Group(Home, Placed("REFR", 0x90, 0x20, 0), Placed("REFR", 0xc0, 0x22, 15000, Teleport(0xc1)),
                Placed("ACHR", 0xa0, 0x70, 0), Placed("ACHR", 0xa1, 0x71, 0), Placed("ACHR", 0xa2, 0x72, 0), Placed("ACHR", 0xa3, 0x73, 0), Placed("ACHR", 0xa4, 0x74, 0),
                Placed("ACHR", 0xa5, 0x75, 0), Placed("ACHR", 0xa6, 0x76, 0), Placed("ACHR", 0xa7, 0x77, 0), Placed("ACHR", 0xab, 0x78, 0)),
            Record("CELL", Shop, Field("DATA", [1])), Group(Shop, Placed("REFR", 0x92, 0x20, 5000), Placed("REFR", 0x96, 0x21, 5100), Placed("REFR", 0x97, 0x24, 5200),
                Placed("REFR", 0xc1, 0x22, 0, Teleport(0xc0)), Placed("ACHR", 0xaa, 0x73, 5000),
                Flagged(Placed("ACHR", 0xb0, 0x79, 0), 0x400), Placed("ACHR", 0xb1, 0x79, 0), Flagged(Placed("ACHR", 0xb2, 0x79, 0), 0xc00)),
            Record("CELL", Elsewhere, Field("DATA", [1])),
            Record("CELL", 0x83, Field("DATA", [1]), Field("XOWN", BitConverter.GetBytes(0x71u))), Group(0x83, Placed("ACHR", 0xa8, 0x71, 0), Placed("ACHR", 0xa9, 0x72, 0),
                Placed("REFR", 0xc2, 0x22, 100, Teleport(0xc4), Field("XLOC", [50, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0])), Placed("REFR", 0xc3, 0x22, 200, Teleport(0xc5))),
            Record("CELL", 0x84, Field("DATA", [1])), Group(0x84, Placed("REFR", 0xc4, 0x22, 0, Teleport(0xc2)), Placed("REFR", 0xc5, 0x22, 0, Teleport(0xc3))));
    }

    private static FalloutFormKey Key(uint id) => new("Errand.esm", id);
    private static byte[] Firing(uint flags, byte volley, byte repeats, ushort volleys, ushort one, ushort other, float shortest, float longest) =>
        [.. BitConverter.GetBytes(flags), volley, repeats, .. BitConverter.GetBytes(volleys), .. BitConverter.GetBytes(one), .. BitConverter.GetBytes(other),
            .. BitConverter.GetBytes(shortest), .. BitConverter.GetBytes(longest), 0, 0, 0, 0];
    private static byte[] Script(string kind, string source)
    {
        var header = new byte[20];
        UInt(header, 4, 1);
        UInt(header, 8, 1);
        return Join(Field(kind, []), Field("SCHR", header), Field("SCDA", [0]), Field("SCTX", Text(source)), Field("SCRO", BitConverter.GetBytes(Errand)), Field("TNAM", new byte[4]));
    }
    private static byte[] Local(uint id, string name)
    {
        var data = new byte[24];
        UInt(data, 0, id);
        return Join(Field("SLSD", data), Field("SCVR", Text(name)));
    }
    private static byte[] Location(int type, uint at, int radius = 0) => Field("PLDT", Join(BitConverter.GetBytes(type), BitConverter.GetBytes(at), BitConverter.GetBytes(radius)));
    private static byte[] Target(string field, int type, uint form, int count) =>
        Field(field, Join(BitConverter.GetBytes(type), BitConverter.GetBytes(form), BitConverter.GetBytes(count), new byte[4]));
    private static byte[] Package(uint id, byte procedure, params byte[][] fields) => FlaggedPackage(id, procedure, 0, fields);
    private static byte[] FlaggedPackage(uint id, byte procedure, uint flags, params byte[][] fields) => Record("PACK", id,
        [Field("EDID", Text("Routine" + id)), Field("PKDT", [.. BitConverter.GetBytes(flags), procedure, 0, 0, 0, 0, 0, 0, 0]), Field("PSDT", [255, 255, 0, 255, 0, 0, 0, 0]), .. fields]);
    private static byte[] Teleport(uint door)
    {
        var data = new byte[32];
        UInt(data, 0, door);
        return Field("XTEL", data);
    }
    private static byte[] Global(uint id, string name, float value) =>
        Record("GLOB", id, Field("EDID", Text(name)), Field("FNAM", [(byte)'f']), Field("FLTV", BitConverter.GetBytes(value)));
    private static byte[] Setting(uint id, string name, float value) => Record("GMST", id, Field("EDID", Text(name)), Field("DATA", BitConverter.GetBytes(value)));
    private static byte[] Person(uint id, uint script, params uint[] packages) => Record("NPC_", id, [Field("ACBS", [.. new byte[14], 100, .. new byte[9]]), Field("AIDT", new byte[20]),
        script == 0 ? [] : Field("SCRI", BitConverter.GetBytes(script)), .. packages.Select(package => Field("PKID", BitConverter.GetBytes(package)))]);
    private static byte[] Placed(string signature, uint id, uint form, float x, params byte[][] fields) =>
        Record(signature, id, [Field("NAME", BitConverter.GetBytes(form)), .. fields, Field("DATA", [.. BitConverter.GetBytes(x), .. new byte[20]])]);
    private static byte[] Flagged(byte[] record, uint flags)
    {
        UInt(record, 8, flags);
        return record;
    }
    private static byte[] Group(uint cell, params byte[][] records)
    {
        var data = Join(records);
        var bytes = new byte[24 + data.Length];
        Encoding.ASCII.GetBytes("GRUP").CopyTo(bytes, 0);
        UInt(bytes, 4, (uint)bytes.Length);
        UInt(bytes, 8, cell);
        UInt(bytes, 12, 6);
        data.CopyTo(bytes, 24);
        return bytes;
    }
    private static byte[] Record(string signature, uint id, params byte[][] fields)
    {
        var data = Join(fields);
        var bytes = new byte[24 + data.Length];
        Encoding.ASCII.GetBytes(signature).CopyTo(bytes, 0);
        UInt(bytes, 4, (uint)data.Length);
        UInt(bytes, 12, id);
        data.CopyTo(bytes, 24);
        return bytes;
    }
    private static byte[] Field(string signature, byte[] data)
    {
        var bytes = new byte[6 + data.Length];
        Encoding.ASCII.GetBytes(signature).CopyTo(bytes, 0);
        BinaryPrimitives.WriteUInt16LittleEndian(bytes.AsSpan(4), checked((ushort)data.Length));
        data.CopyTo(bytes, 6);
        return bytes;
    }
    private static byte[] Text(string value) => Encoding.ASCII.GetBytes(value + '\0');
    private static byte[] Join(params byte[][] parts) => parts.SelectMany(part => part).ToArray();
    private static void UInt(byte[] data, int offset, uint value) => BinaryPrimitives.WriteUInt32LittleEndian(data.AsSpan(offset), value);
    private static void Require(bool value, string message)
    {
        if (!value) throw new InvalidDataException(message);
    }
}
