using System.Buffers.Binary;
using System.Text;
using System.Text.Json;
using System.Security.Cryptography;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.World.Cells;

internal static class EncounterZoneContracts
{
    internal static void Run()
    {
        var directory = Path.Combine(Path.GetTempPath(), "opennv-encounters-" + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(directory);
        try
        {
            var acbs = new byte[24];
            BinaryPrimitives.WriteUInt16LittleEndian(acbs.AsSpan(22), 2);
            File.WriteAllBytes(Path.Combine(directory, "Zones.esm"), Join(
                Record("TES4", 0, Field("HEDR", Join(BitConverter.GetBytes(1.34f), new byte[8]))),
                Record("GMST", 0x800, Field("EDID", Text("fLevelScalingMult")), Field("DATA", BitConverter.GetBytes(.75f))),
                Record("GMST", 0x801, Field("EDID", Text("fLeveledActorMultBoss")), Field("DATA", BitConverter.GetBytes(2f))),
                Zone(0x810, 10, 0), Zone(0x811, 10, 2), Zone(0x812, 0, 1),
                Record("ECZN", 0x813, Field("DATA", new byte[7])), Zone(0x814, 1, 4),
                Record("CREA", 0x820, Field("ACBS", acbs), Field("TPLT", BitConverter.GetBytes(0x830u))),
                Record("CREA", 0x821, Field("ACBS", new byte[24])), Record("CREA", 0x822, Field("ACBS", new byte[24])),
                Record("PACK", 0x831),
                Record("LVLC", 0x830, Field("LVLD", [0]), Field("LVLF", [0]), Entry(1, 0x821), Entry(15, 0x822)),
                Cell(0x840, 0x810, Reference(0x850), Reference(0x851, Field("XLCM", BitConverter.GetBytes(3)))),
                Cell(0x841, 0x810, Reference(0x852)),
                Cell(0x842, 0x811, Reference(0x853), Reference(0x854, Field("XEZN", BitConverter.GetBytes(0x810u)))),
                Record("CELL", 0x865, Field("DATA", [1])),
                Record("WRLD", 0x860, Field("XEZN", BitConverter.GetBytes(0x811u))),
                Group(0x860, 1, Join(
                    WithFlags(Record("CELL", 0x861, Field("DATA", [0])), 0x400),
                    Group(0x861, 6, Join(Reference(0x855), Reference(0x856))),
                    Record("CELL", 0x862, Field("DATA", [0]), Field("XCLC", new byte[8]), Field("XEZN", BitConverter.GetBytes(0x810u))),
                    Record("CELL", 0x863, Field("DATA", [0]), Field("XCLC", Join(BitConverter.GetBytes(1), new byte[4])))))));
            using var records = FalloutPluginStack.Load(directory, ["Zones.esm"]);
            FalloutFormKey Key(uint id) => new("Zones.esm", id);
            using var world = new FalloutReferenceWorld(records);
            Check(world.EnterEncounterCell(Key(0x840), 1) == 10, "Zone minimum was not applied.");
            Check(world.EnterEncounterCell(Key(0x841), 50) == 10, "Connected cells recalculated an entered zone.");
            Check(world.InitializeActorTemplates(Key(0x850), 50).Capture().Choices.Single().Actor == Key(0x821), "Template ignored the retained zone level.");
            Check(world.InitializeActorTemplates(Key(0x851), 1).Capture().Choices.Single().Actor == Key(0x822), "Boss modifier did not use the source multiplier.");
            Check(world.InitializeActorTemplates(Key(0x853), 1).Level == 1, "Match-below-minimum was ignored.");
            Check(world.InitializeActorTemplates(Key(0x854), 1).Level == 10, "Reference zone did not override CELL zone.");
            Check(world.InitializeActorTemplates(Key(0x855), 1).Level == 10, "Persistent exterior actor ignored its spatial CELL zone.");
            world.SetPlacement(Key(0x856), new(Key(0x861), [5000, 0, 0], [0, 0, 0]));
            Check(world.InitializeActorTemplates(Key(0x856), 1).Level == 1, "Moved exterior actor ignored spatial residency or WRLD inheritance.");
            var querySnapshot = JsonSerializer.Serialize(world.CaptureEncounterZones());
            Check(world.IsInZone(Key(0x850), Key(0x810), null, 1) && !world.IsInZone(Key(0x850), Key(0x811), null, 1) &&
                world.IsInZone(Key(0x854), Key(0x811), null, 1) && !world.IsInZone(Key(0x854), Key(0x810), null, 1) &&
                world.IsInZone(Key(0x855), Key(0x810), null, 1) && world.IsInZone(Key(0x856), Key(0x811), null, 1),
                "Current-cell zone query confused encounter-spawn overrides, spatial residency or inherited world assignment.");
            var player = new FalloutReferencePlacement(Key(0x840), [0, 0, 0], [0, 0, 0]);
            Check(world.IsInZone(records.RuntimeFormKey(0x14), Key(0x810), player, 1) &&
                !world.IsInZone(records.RuntimeFormKey(0x14), Key(0x810), player with { Cell = Key(0x865) }, 1) &&
                querySnapshot == JsonSerializer.Serialize(world.CaptureEncounterZones()),
                "Zone query lost the current player cell, invented a missing zone or initialized encounter levels.");
            Reject(() => world.IsInZone(records.RuntimeFormKey(0x14), Key(0x810), null, 1));
            Reject(() => world.IsInZone(Key(0x850), Key(0x840), null, 1));
            Check(FalloutEncounterZone.Read(records.GetEffective(Key(0x812))).InitialLevel(20, .75f) == 20, "Automatic zone level changed the player level.");
            Check(FalloutEncounterZone.Read(records.GetEffective(Key(0x810))).InitialLevel(20, .75f) == 15, "Zone scaling setting was ignored.");
            Reject(() => FalloutEncounterZone.Read(records.GetEffective(Key(0x813))));
            Reject(() => FalloutEncounterZone.Read(records.GetEffective(Key(0x814))));
            var saved = JsonSerializer.Serialize(world.CaptureEncounterZones());
            using var cold = new FalloutReferenceWorld(records);
            cold.RestoreEncounterZones(JsonSerializer.Deserialize<FalloutEncounterZoneSnapshot[]>(saved));
            cold.Restore(JsonSerializer.Deserialize<FalloutReferenceSnapshot[]>(JsonSerializer.Serialize(world.Capture()))!);
            Check(cold.IsInZone(Key(0x854), Key(0x811), null, 1) && cold.IsInZone(Key(0x856), Key(0x811), null, 1),
                "Cold zone query lost the retained current spatial cell.");
            Check(cold.EnterEncounterCell(Key(0x841), 50) == 10 && JsonSerializer.Serialize(cold.CaptureEncounterZones()) == saved,
                "Cold continuation recalculated encounter levels.");
            Check(JsonSerializer.Serialize(cold.Get(Key(0x851)).Templates!.Capture()) == JsonSerializer.Serialize(world.Get(Key(0x851)).Templates!.Capture()),
                "Cold continuation changed list difficulty or actor identity.");
            var origin = FalloutCellSceneReader.Read(records, Key(0x862));
            var destination = FalloutCellSceneReader.Read(records, Key(0x863));
            var actor = world.Get(Key(0x855));
            actor.PackageMotion = new(Key(0x831), Convert.ToHexString(SHA256.HashData(records.GetEffective(Key(0x831)).ReadData())),
                "idle.kf", new string('0', 64), 1, false, [50, 2, -3], [0, 0, 0, 1]);
            void CheckMotion(FalloutReferenceWorld owner)
            {
                Check(!owner.ComposeResidency(origin, .01f).References.Any(value => value.FormKey == actor.Reference) &&
                    owner.ComposeResidency(destination, .01f).References.Single(value => value.FormKey == actor.Reference)
                        .Position.SequenceEqual(new float[] { 5000, 300, 200 }),
                    "Package motion lost residency, source unit conversion or current pose.");
            }
            CheckMotion(world);
            using (var motionCold = new FalloutReferenceWorld(records))
            {
                motionCold.Restore(JsonSerializer.Deserialize<FalloutReferenceSnapshot[]>(JsonSerializer.Serialize(world.Capture()))!);
                CheckMotion(motionCold);
            }
            var beforeMove = world.PlacementRevision;
            var oldMotion = actor.PackageMotion;
            actor.QuerySpatialPlacement = () => new(Key(0x861), [5000, 300, 200], [0, 0, 0]);
            world.SetPlacement(actor.Reference, new(Key(0x861), [10, 20, 30], [0, 0, 0]));
            Check(world.ComposeResidency(origin, .01f).References.Single(value => value.FormKey == actor.Reference)
                .Position.SequenceEqual(new float[] { 10, 20, 30 }),
                "A stale live node overrode a pending authoritative MoveTo.");
            actor.PackageMotion = oldMotion;
            Check(world.ComposeResidency(origin, .01f, appliedRevision: beforeMove).References
                .Single(value => value.FormKey == actor.Reference).Position.SequenceEqual(new float[] { 10, 20, 30 }),
                "A package resumed against the old body before MoveTo reached presentation.");
            Check(!world.ComposeResidency(origin, .01f, appliedRevision: world.PlacementRevision).References
                .Any(value => value.FormKey == actor.Reference), "Consumed MoveTo kept overriding a moving actor.");
            actor.PackageMotion = null;
            using var invalid = new FalloutReferenceWorld(records);
            var first = world.CaptureEncounterZones()[0];
            Reject(() => invalid.RestoreEncounterZones([first, first]));
            Check(invalid.CaptureEncounterZones().Count == 0, "Failed restore published a partial zone state.");
            Reject(() => invalid.RestoreEncounterZones([first with { SourceSha256 = new string('0', 64) }]));
            Reject(() => invalid.RestoreEncounterZones([first with { Level = 99 }]));
            Console.WriteLine("OPENNV_ENCOUNTER_ZONE_PASS minimum=true matchBelow=true scaling=true referenceOverride=true sharedCells=true persistentExterior=true movedExterior=true worldInheritance=true boss=true cold=true malformedRejected=true atomicRestore=true");
        }
        finally { Directory.Delete(directory, true); }
    }

    // Three days away: the marked return, the marked box is full again, and everything else stays as it was left.
    internal static void RunResets()
    {
        var directory = Path.Combine(Path.GetTempPath(), "opennv-resets-" + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(directory);
        try
        {
            byte[] Placed(uint id, uint what, string kind = "REFR") => Record(kind, id, Field("NAME", BitConverter.GetBytes(what)), Field("DATA", new byte[24]));
            byte[] Setting(uint id, string name, int value) => Record("GMST", id, Field("EDID", Text(name)), Field("DATA", BitConverter.GetBytes(value)));
            byte[] Somebody(uint id, uint flags, ushort lent = 0, uint from = 0)
            {
                var acbs = new byte[24];
                BinaryPrimitives.WriteUInt32LittleEndian(acbs, flags);
                BinaryPrimitives.WriteUInt16LittleEndian(acbs.AsSpan(22), lent);
                return Record("CREA", id, Field("ACBS", acbs), from == 0 ? [] : Field("TPLT", BitConverter.GetBytes(from)));
            }
            File.WriteAllBytes(Path.Combine(directory, "Resets.esm"), Join(Record("TES4", 0, Field("HEDR", Join(BitConverter.GetBytes(1.34f), new byte[8]))),
                Setting(0x800, "iHoursToRespawnCell", 72), Setting(0x801, "iMerchantRespawnDay1", 0), Setting(0x802, "iMerchantRespawnDay2", 3),
                Zone(0x810, 1, 0), Zone(0x811, 1, 1), Somebody(0x820, 8), Somebody(0x821, 0), Record("MISC", 0x825),
                Somebody(0x826, 0, 128, 0x820), Somebody(0x827, 8, 128, 0x821), Somebody(0x828, 8, 1, 0x821), WithFlags(Somebody(0x829, 0), 0x400),
                Record("CONT", 0x822, Field("DATA", [2, 0, 0, 0, 0])), Record("CONT", 0x823, Field("DATA", new byte[5])),
                Cell(0x840, 0x810, Placed(0x850, 0x820, "ACRE"), Placed(0x851, 0x821, "ACRE"), Placed(0x852, 0x822), Placed(0x853, 0x823), Placed(0x854, 0x825)),
                Cell(0x841, 0x811, Placed(0x860, 0x820, "ACRE")), Cell(0x842, 0x810),
                Cell(0x843, 0x811, Own(0x870, 0x820, 0x810), Own(0x871, 0x820, 0x811), Placed(0x872, 0x822)), Cell(0x844, 0x810, Own(0x873, 0x820, 0x811), Placed(0x874, 0x826, "ACRE"), Placed(0x875, 0x827, "ACRE"),
                    Placed(0x876, 0x828, "ACRE"), Placed(0x877, 0x829, "ACRE")), Cell(0x845, 0x811, Placed(0x878, 0x820, "ACRE"), Placed(0x879, 0x821, "ACRE"), Placed(0x87a, 0x822))));
            byte[] Own(uint id, uint what, uint zone) => Record("ACRE", id, Field("NAME", BitConverter.GetBytes(what)), Field("DATA", new byte[24]), Field("XEZN", BitConverter.GetBytes(zone)));
            using var records = FalloutPluginStack.Load(directory, ["Resets.esm"]);
            FalloutFormKey Key(uint id) => new("Resets.esm", id);
            using var world = new FalloutReferenceWorld(records);
            double hour = 10;
            world.HoursPassed = () => hour;
            void Kill(uint id) => world.Get(Key(id)).Injury = new(true, null, new Dictionary<byte, float>());
            foreach (var id in new uint[] { 0x850, 0x851, 0x860 }) Kill(id);
            foreach (var id in new uint[] { 0x852, 0x853 })
            {
                world.Get(Key(id)).Inventory = new();
                world.Get(Key(id)).Unlocked = true;
            }
            world.Get(Key(0x854)).Taken = true;
            world.Get(Key(0x850)).DeathCount = 1;
            bool Dead(uint id) => world.Get(Key(id)).Injury?.Dead == true;
            world.StandIn([Key(0x840), Key(0x841)]);
            hour = 500;
            Check(world.ResetDue([Key(0x840)]) == default, "A place was reset around the player.");
            world.StandIn([Key(0x842)]);
            hour += 71.9;
            Check(world.ResetDue([Key(0x840), Key(0x841)]) == default && Dead(0x850), "A place was reset too soon.");
            using (var cold = new FalloutReferenceWorld(records) { HoursPassed = () => hour + 1 })
            {
                cold.RestorePlacesLeft(JsonSerializer.Deserialize<FalloutPlaceLeft[]>(JsonSerializer.Serialize(world.CapturePlacesLeft())));
                Check(cold.ResetDue([Key(0x840)]).Places == 1, "A saved game forgot when a place was left.");
                Reject(() => cold.RestorePlacesLeft([new(Key(0x840), double.NaN)]));
                Reject(() => cold.RestorePlacesLeft([new(Key(0x840), 1), new(Key(0x840), 1)]));
            }
            hour += .1;
            var done = world.ResetDue([Key(0x840), Key(0x841)]);
            Check(done == (1, 1, 1, 1), $"The reset did {done}.");
            Check(!Dead(0x850) && Dead(0x851) && world.Get(Key(0x851)).Deleted && Dead(0x860) && !world.Get(Key(0x860)).Deleted && world.Get(Key(0x850)).DeathCount == 1, "The wrong ones came back, or the dead are no longer counted.");
            Check(world.Get(Key(0x852)) is { Inventory: null, Unlocked: false } && world.Get(Key(0x853)) is { Inventory: not null, Unlocked: true } && world.Get(Key(0x854)).Taken,
                "A box or a thing was treated against its mark.");
            Check(world.ResetDue([Key(0x840)]) == default, "A place was reset twice.");
            // The first day of the week and the fourth bring new goods, once each, to a box that refills.
            hour = 24 * 8;
            Check(!world.Restock(Key(0x852)), "A merchant never visited had old goods.");
            hour = 24 * 9.9;
            Check(!world.Restock(Key(0x852)), "Goods came on the wrong day.");
            hour = 24 * 10;
            Check(world.Restock(Key(0x852)) && !world.Restock(Key(0x852)), "Goods came not once on their day.");
            hour = 24 * 30;
            Check(world.Restock(Key(0x852)) && !world.Restock(Key(0x853)), "Goods are missing after weeks, or came to a box without the mark.");
            Check(world.LosesWhatIsKept(Key(0x852)) && !world.LosesWhatIsKept(Key(0x853)) && !world.LosesWhatIsKept(Key(0x872)), "A box does not say whether it keeps what is put in it.");
            // Somebody with a zone of their own goes by it, whoever lends the common part says who returns, and what the game marks is kept.
            foreach (var id in new uint[] { 0x870, 0x871, 0x873, 0x874, 0x875, 0x876, 0x877 }) Kill(id);
            world.Get(Key(0x872)).Inventory = new();
            bool Gone(uint id) => world.Get(Key(id)).Deleted;
            world.StandIn([Key(0x843), Key(0x844)]);
            world.StandIn([Key(0x842)]);
            hour += 70;
            Check(world.ResetDue([Key(0x844)]) == default, "A place was reset early.");
            world.HoursOnTheWay = 2;
            done = world.ResetDue([Key(0x843), Key(0x844)]);
            world.HoursOnTheWay = 0;
            Check(done == (1, 3, 0, 1), $"The hours of a journey do not count, or the reset did {done}.");
            Check(!Dead(0x870) && Dead(0x871) && !Gone(0x871) && Dead(0x873) && !Gone(0x873) && world.Get(Key(0x872)).Inventory is not null, "Somebody does not go by their own zone.");
            Check(!Dead(0x874) && Gone(0x875) && !Dead(0x876) && Dead(0x877) && !Gone(0x877), "The wrong record says who returns, or a body that is to be kept is gone.");
            // A script asks for it: at the next visit, whatever the zone says, but nobody wakes.
            foreach (var id in new uint[] { 0x878, 0x879 }) Kill(id);
            world.Get(Key(0x87a)).Inventory = new();
            world.StandIn([Key(0x845)]);
            world.ResetWhenVisited(Key(0x845));
            Reject(() => world.ResetWhenVisited(Key(0x820)));
            Check(world.ResetDue([Key(0x845)]) == default, "A place was reset around the player on asking.");
            world.StandIn([Key(0x842)]);
            using (var cold = new FalloutReferenceWorld(records) { HoursPassed = () => hour })
            {
                cold.RestorePlacesLeft(JsonSerializer.Deserialize<FalloutPlaceLeft[]>(JsonSerializer.Serialize(world.CapturePlacesLeft())));
                Check(cold.ResetDue([Key(0x845)]).Places == 1, "A saved game forgot that a place was to be reset.");
            }
            done = world.ResetDue([Key(0x845)]);
            Check(done == (1, 0, 1, 1) && Dead(0x878) && !Gone(0x878) && Gone(0x879) && world.Get(Key(0x87a)).Inventory is null && world.ResetDue([Key(0x845)]) == default, $"The reset asked for did {done}.");
            Console.WriteLine("OPENNV_RESET_CONTRACT_PASS three-days never-resets marked-returns marked-refills loose-items-stay death-count saved merchants-days");
        }
        finally { Directory.Delete(directory, true); }
    }

    private static byte[] Zone(uint id, byte minimum, byte flags) => Record("ECZN", id, Field("DATA", [0, 0, 0, 0, 0, minimum, flags, 0]));
    private static byte[] Reference(uint id, params byte[][] extra) => Record("ACRE", id,
        Field("NAME", BitConverter.GetBytes(0x820u)), Field("DATA", new byte[24]), Join(extra));
    private static byte[] Cell(uint id, uint zone, params byte[][] children)
    {
        return Join(Record("CELL", id, Field("DATA", [1]), Field("XEZN", BitConverter.GetBytes(zone))), Group(id, 6, Join(children)));
    }
    private static byte[] Group(uint id, int type, byte[] data)
    {
        var group = new byte[24 + data.Length];
        Encoding.ASCII.GetBytes("GRUP").CopyTo(group, 0);
        BitConverter.GetBytes(group.Length).CopyTo(group, 4);
        BitConverter.GetBytes(id).CopyTo(group, 8);
        BitConverter.GetBytes(type).CopyTo(group, 12);
        data.CopyTo(group, 24);
        return group;
    }
    private static byte[] WithFlags(byte[] record, uint flags)
    {
        BitConverter.GetBytes(flags).CopyTo(record, 8);
        return record;
    }
    private static byte[] Entry(ushort level, uint actor) => Field("LVLO", Join(BitConverter.GetBytes(level), new byte[2], BitConverter.GetBytes(actor), BitConverter.GetBytes(1)));
    private static byte[] Text(string text) => Encoding.ASCII.GetBytes(text + '\0');
    private static byte[] Join(params byte[][] items) => items.SelectMany(value => value).ToArray();
    private static byte[] Field(string signature, byte[] data) => Join(Encoding.ASCII.GetBytes(signature), BitConverter.GetBytes(checked((ushort)data.Length)), data);
    private static byte[] Record(string signature, uint id, params byte[][] fields)
    {
        var data = Join(fields);
        var header = new byte[24];
        Encoding.ASCII.GetBytes(signature).CopyTo(header, 0);
        BitConverter.GetBytes(data.Length).CopyTo(header, 4);
        BitConverter.GetBytes(id).CopyTo(header, 12);
        return Join(header, data);
    }
    private static void Check(bool condition, string message)
    {
        if (!condition) throw new InvalidDataException(message);
    }
    private static void Reject(Action action)
    {
        try { action(); } catch (Exception error) when (error is InvalidDataException or NotSupportedException) { return; }
        throw new InvalidDataException("Invalid encounter data was accepted.");
    }
}
