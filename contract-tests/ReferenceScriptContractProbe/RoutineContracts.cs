using System.Buffers.Binary;
using System.Text;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.World.Cells;

/// <summary>People out of sight keep the hours their routines give them.</summary>
internal static class RoutineContracts
{
    internal static void Run()
    {
        var directory = Directory.CreateTempSubdirectory("opennv-routines-");
        try
        {
            // One works in the shop from eight for ten hours, sleeps at home otherwise. Another follows the player, a third has no hours.
            File.WriteAllBytes(Path.Combine(directory.FullName, "Hours.esm"), Join(Record("TES4", 0, Field("HEDR", new byte[12])),
                Global(0x38, "GameHour", 12), Global(0x39, "GameDaysPassed", 1), Global(0x3a, "TimeScale", 30),
                Global(0x35, "GameYear", 2281), Global(0x36, "GameMonth", 9), Global(0x37, "GameDay", 19),
                Setting(0x10, "fAVDNPCHealthEnduranceOffset"), Setting(0x11, "fAVDNPCHealthEnduranceMult"),
                Record("BPTD", 0x1d, Field("BPNN", Encoding.ASCII.GetBytes("Root\0")), Field("BPNT", Encoding.ASCII.GetBytes("Root\0")), Field("BPND", new byte[84])),
                Record("STAT", 0x20), Record("FURN", 0x21),
                Package(0x40, 6, 0, 0x90, 8, 10), Package(0x41, 6, 0, 0x91, 255, 0), Package(0x42, 1, 0, 0x90, 255, 0),
                Person(0x70, 0x40, 0x41), Person(0x71, 0x42), Person(0x72),
                Record("CELL", 0x80, Field("DATA", [1])), Group(0x80, Placed("REFR", 0x90, 0x20, 1000), Placed("REFR", 0x95, 0x21, 1100)),
                Record("CELL", 0x81, Field("DATA", [1])), Group(0x81, Placed("REFR", 0x91, 0x20, 5000),
                    Placed("ACHR", 0x92, 0x70, 5000), Placed("ACHR", 0x93, 0x71, 5000), Placed("ACHR", 0x94, 0x72, 5000))));
            using var records = FalloutPluginStack.Load(directory.FullName, ["Hours.esm"]);
            FalloutFormKey Key(uint id) => new("Hours.esm", id);
            var index = FalloutRoutineIndex.Read(records, default);
            Require(index.Comers[new(Key(0x80), 0, 0)].SequenceEqual([Key(0x92), Key(0x93)]) && index.Comers[new(Key(0x81), 0, 0)].SequenceEqual([Key(0x92)]),
                "The list of who may come lost a routine or made one up.");
            using var world = new FalloutReferenceWorld(records);
            var globals = FalloutGlobalState.Read(records);
            var clock = new FalloutGameTime(globals, FalloutGameTimeBindings.Read(records), new([31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31], "synthetic"));
            clock.InitializeNewGame();
            globals.Set(Key(0x38), 12);
            var ran = 0;
            world.UnloadedPackages = new(records, world, new(records), clock, globals, (_, _) => ran++, () => 1);
            var shop = FalloutCellSceneReader.Read(records, Key(0x80));
            var home = FalloutCellSceneReader.Read(records, Key(0x81));
            world.ReadRoutinesAhead();
            SpinWait.SpinUntil(() => world.RoutinesRead, 10000);
            Require(world.SettleRoutines(shop, null) == (1, 0) && world.Placement(Key(0x92)).Cell == Key(0x80), "Nobody was at work at noon.");
            var spot = world.Placement(Key(0x92)).Position;
            Require(MathF.Abs(spot[0] - 1000) < 330 && world.SettleRoutines(shop, null) == (0, 0) && world.Placement(Key(0x92)).Position.SequenceEqual(spot),
                "Whoever is where they belong was moved again.");
            Require(world.Placement(Key(0x93)).Cell == Key(0x81) && world.Placement(Key(0x94)).Cell == Key(0x81) && ran == 0,
                "A follower or somebody without hours was sent off, or asking about a routine ran it.");
            // Seated at work: stays put for the shift, and frees the seat after it.
            var seat = new FalloutFurnitureSeat(Key(0x95), 0, 1, default!, [0, 0, 0], 0);
            var shift = new FalloutActorPackageAssignment(Key(0x40), Convert.ToHexString(System.Security.Cryptography.SHA256.HashData(records.GetEffective(Key(0x40)).ReadData())), false);
            world.Get(Key(0x92)).PackageAssignment = shift;
            world.Get(Key(0x92)).FurnitureContinuation = new(shift, 1, null, null, null, 3, 0, new float[12], null, null, 1, 0, null, null, Key(0x95), Seat: seat);
            Require(world.ReserveFurnitureSeat(Key(0x95), 0, Key(0x92)) && world.SettleRoutines(shop, null) == (0, 0) && world.Get(Key(0x92)).FurnitureContinuation is not null,
                "Somebody was sent from their seat in the middle of a shift.");
            globals.Set(Key(0x38), 22);
            Require(world.SettleRoutines(shop, null) == (0, 1) && world.Placement(Key(0x92)).Cell == Key(0x81) && world.SettleRoutines(home, null) == (0, 0),
                "Nobody went home for the night.");
            Require(world.Get(Key(0x92)).FurnitureContinuation is null && world.CanReserveFurnitureSeat(Key(0x95), 0, Key(0x94)), "The seat stayed taken.");
            var saved = System.Text.Json.JsonSerializer.Deserialize<FalloutReferenceSnapshot[]>(System.Text.Json.JsonSerializer.Serialize(world.Capture()))!;
            using (var cold = new FalloutReferenceWorld(records))
            {
                cold.Restore(saved);
                Require(world.PendingProcedureCaptureCount == 0 && cold.Placement(Key(0x92)).Cell == Key(0x81), "Somebody sent home could not be saved, or came back at work.");
            }
            globals.Set(Key(0x38), 12);
            world.Get(Key(0x92)).Restrained = true;
            Require(world.SettleRoutines(shop, null) == (0, 0) && world.Placement(Key(0x92)).Cell == Key(0x81), "Somebody tied up went to work.");
            BegunAnew(records, clock, globals, home, seat, shift);
            NotYetSetOut(records, home, shift);
            Console.WriteLine("OPENNV_ROUTINE_CONTRACT_PASS work=true home=true settled=true follower=true held=true seatFreed=true sideEffects=0");
        }
        finally { directory.Delete(true); }
    }

    // Whatever cannot be kept when a body goes is begun anew from where it stood. The choice made and what can be kept stay.
    private static void BegunAnew(FalloutPluginStack records, FalloutGameTime clock, FalloutGlobalState globals, FalloutCellScene home,
        FalloutFurnitureSeat seat, FalloutActorPackageAssignment shift)
    {
        using var world = new FalloutReferenceWorld(records);
        var packages = world.UnloadedPackages = new(records, world, new(records), clock, globals, (_, _) => throw new InvalidDataException("Beginning anew ran a script."), () => 1);
        var actor = new FalloutFormKey("Hours.esm", 0x92);
        world.LoadCell(home);
        var state = world.Get(actor);
        FalloutPackageEvents Chosen()
        {
            var events = new FalloutPackageEvents((_, _) => { });
            events.Restore(FalloutScriptPackage.Read(records.GetEffective(shift.Package)), false);
            return events;
        }
        packages.Retain(actor, Chosen());
        packages.Retain(actor, Chosen());
        Require(state.PackageAssignment == shift && !world.LeftOver(actor) && world.PutAway(actor, null) is null, "A body that went twice lost its routine, or had one to give up.");
        var walked = new FalloutActorPackageMotion(shift.Package, shift.Sha256, "meshes/actor/mtforward.kf", new string('a', 64), 1, false, [4000, 20, -30], [0, 0, 0, 1]);
        state.PackageMotion = walked;
        Require(world.LeftOver(actor) && world.PutAway(actor, null) is null && state.PackageMotion == walked, "A walk that can be kept was given up.");
        state.FurnitureContinuation = new(shift, 1, null, null, null, 3, 0, new float[12], null, null, 1, 0, null, null, seat.Furniture, Seat: seat);
        state.DialogueContinuation = null;
        state.ProcedureCaptureBlocker = "held up";
        Require(world.ReserveFurnitureSeat(seat.Furniture, 0, actor) && world.PutAway(actor, null) == "held up", "Something that cannot be kept was not told.");
        Require(!world.LeftOver(actor) && world.PendingProcedureCaptureCount == 0 && world.CanReserveFurnitureSeat(seat.Furniture, 0, new("Hours.esm", 0x94)) &&
            world.Placement(actor).Position.SequenceEqual([4000f, 30f, 20f]) && state.PackageAssignment == shift, "Whoever begins anew kept something back, or did not stand where they were.");
        var again = new FalloutPackageEvents((_, _) => throw new InvalidDataException("Beginning anew chose anew."));
        packages.BindNative(actor, again);
        Require(again.Active?.Form == shift.Package && !again.Done, "Whoever begins anew forgot what they were about.");
        state.ProcedureCaptureBlocker = "held up";
        state.Injury = new(true, null, new Dictionary<byte, float>());
        Require(world.PutAway(actor, null) is null && state.ProcedureCaptureBlocker is not null, "The dead began something anew.");
        Console.WriteLine("OPENNV_ROUTINE_ANEW_PASS place=true seatFreed=true choiceKept=true keepable=untouched twice=true dead=untouched");
    }

    // Whoever chose a post and was drawn into a fight, or died, before the first step towards it has only that choice to keep.
    // Where they are is told by the fight or by the body.
    private static void NotYetSetOut(FalloutPluginStack records, FalloutCellScene home, FalloutActorPackageAssignment post)
    {
        const string blocker = FalloutScriptPackage.NotSetOutBlocker;
        var actor = new FalloutFormKey("Hours.esm", 0x92);
        using var world = new FalloutReferenceWorld(records);
        world.LoadCell(home);
        var state = world.Get(actor);
        state.PackageAssignment = post;
        state.ProcedureCaptureBlocker = blocker;
        Require(world.PendingProcedureCaptureCount == 1, "Somebody at peace was saved before it was known where they stand.");
        state.Engagement = new(records.RuntimeFormKey(0x14)) { Position = [40, 1, -2], Rotation = [0, 0, 0, 1] };
        Require(world.PendingProcedureCaptureCount == 0, "A fight that began before the first step to a post held up the save.");
        using (var cold = Cold(world))
            Require(cold.Get(actor) is { Engagement.Position: [40, 1, -2], ProcedureCaptureBlocker: null } fighter && fighter.PackageAssignment == post,
                "The fight or the post was lost.");
        Require(world.PutAway(actor, null) is null && state.PackageAssignment == post, "A fighter who went out of sight lost the post.");
        state.Engagement = null;
        Require(world.PendingProcedureCaptureCount == 0, "A fight that ended out of sight held up every save after.");
        state.ProcedureCaptureBlocker = blocker;
        state.ActorValues["health"] = world.Health(actor) with { Damage = -world.Health(actor).Current };
        state.Injury = new(true, null, new Dictionary<byte, float>());
        Require(world.PendingProcedureCaptureCount == 0, "Somebody who died before the first step to a post held up every save after.");
        using (var cold = Cold(world))
            Require(cold.IsDead(actor) && cold.PendingProcedureCaptureCount == 0, "The dead came back alive or held up the next save.");
        state.ProcedureCaptureBlocker = "something else";
        Require(world.PendingProcedureCaptureCount == 1, "What else cannot be kept was passed over.");
        Console.WriteLine("OPENNV_ROUTINE_UNBEGUN_PASS peace=waits fight=saved unseen=released dead=saved others=refused");

        FalloutReferenceWorld Cold(FalloutReferenceWorld from)
        {
            var saved = System.Text.Json.JsonSerializer.Deserialize<FalloutReferenceSnapshot[]>(System.Text.Json.JsonSerializer.Serialize(from.Capture()))!;
            var cold = new FalloutReferenceWorld(records);
            cold.Restore(saved);
            cold.LoadCell(home);
            return cold;
        }
    }

    private static byte[] Global(uint id, string name, float value) =>
        Record("GLOB", id, Field("EDID", Encoding.ASCII.GetBytes(name + '\0')), Field("FNAM", [(byte)'f']), Field("FLTV", BitConverter.GetBytes(value)));
    private static byte[] Setting(uint id, string name) => Record("GMST", id, Field("EDID", Encoding.ASCII.GetBytes(name + '\0')), Field("DATA", new byte[4]));
    private static byte[] Person(uint id, params uint[] packages) => Record("NPC_", id,
        [Field("ACBS", new byte[24]), Field("AIDT", new byte[20]), Field("DATA", [50, .. new byte[10]]), Field("NAM4", new byte[4]), .. packages.Select(package => Field("PKID", BitConverter.GetBytes(package)))]);
    private static byte[] Package(uint id, byte procedure, int location, uint at, byte hour, int hours) => Record("PACK", id,
        Field("EDID", Encoding.ASCII.GetBytes($"Routine{id}\0")), Field("PKDT", [0, 0, 0, 0, procedure, 0, 0, 0, 0, 0, 0, 0]), Field("PLDT", Join(BitConverter.GetBytes(location), BitConverter.GetBytes(at), BitConverter.GetBytes(256))),
        Field("PSDT", [255, 255, 0, hour, .. BitConverter.GetBytes(hours)]));
    private static byte[] Placed(string signature, uint id, uint form, float x) =>
        Record(signature, id, Field("NAME", BitConverter.GetBytes(form)), Field("DATA", [.. BitConverter.GetBytes(x), .. new byte[20]]));
    private static byte[] Group(uint cell, params byte[][] records)
    {
        var data = Join(records);
        var bytes = new byte[24 + data.Length];
        Encoding.ASCII.GetBytes("GRUP").CopyTo(bytes, 0);
        BitConverter.GetBytes((uint)bytes.Length).CopyTo(bytes, 4);
        BitConverter.GetBytes(cell).CopyTo(bytes, 8);
        BitConverter.GetBytes(6u).CopyTo(bytes, 12);
        data.CopyTo(bytes, 24);
        return bytes;
    }
    private static byte[] Record(string signature, uint id, params byte[][] fields)
    {
        var data = Join(fields);
        var bytes = new byte[24 + data.Length];
        Encoding.ASCII.GetBytes(signature).CopyTo(bytes, 0);
        BitConverter.GetBytes((uint)data.Length).CopyTo(bytes, 4);
        BitConverter.GetBytes(id).CopyTo(bytes, 12);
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
    private static byte[] Join(params byte[][] parts) => parts.SelectMany(part => part).ToArray();
    private static void Require(bool value, string message)
    {
        if (!value) throw new InvalidDataException(message);
    }
}
