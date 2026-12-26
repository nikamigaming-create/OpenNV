using System.Buffers.Binary;
using System.Text.Json;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.World.Cells;

/// <summary>What anybody does with their things: hand over a spare, drop one, move it about, pick it up, and take one that stood in the world.</summary>
internal static partial class InventoryCommandContracts
{
    private static void RunHandledItems()
    {
        var directory = Directory.CreateTempSubdirectory("opennv-handled-items-");
        try
        {
            var header = new byte[20];
            BinaryPrimitives.WriteUInt32LittleEndian(header.AsSpan(4), 1);
            BinaryPrimitives.WriteUInt32LittleEndian(header.AsSpan(12), 1);
            var local = new byte[24];
            BinaryPrimitives.WriteUInt32LittleEndian(local, 1);
            local[16] = 1;
            var slots = new byte[8];
            slots[0] = 1;
            const string toy = "short Trace\nbegin OnAdd player\nset Trace to Trace * 10 + 1\nend\nbegin OnDrop player\nset Trace to Trace * 10 + 2\nend\n" +
                "begin OnGrab\nset Trace to Trace * 10 + 3\nend\nbegin OnRelease\nset Trace to Trace * 10 + 4\nend\n" +
                "begin GameMode\nif Trace == 1234\nset Trace to 5\nendif\nend";
            File.WriteAllBytes(Path.Combine(directory.FullName, "Items.esm"), Join(Record("TES4", 0, Field("HEDR", new byte[12])), Record("NPC_", 7, Field("ACBS", new byte[24])),
                Record("ARMO", 6, Field("EDID", Text("Hat")), Field("DATA", new byte[12]), Field("BMDT", slots)),
                Record("MISC", 8, Field("EDID", Text("Toy")), Field("DATA", new byte[8]), Field("SCRI", BitConverter.GetBytes(0x210u))),
                Record("SCPT", 0x210, Field("SCHR", header), Field("SCDA", []), Field("SCTX", Text(toy)), Field("SLSD", local), Field("SCVR", Text("Trace")), Field("SCRO", BitConverter.GetBytes(0x14u))),
                Record("CELL", 0x800, Field("DATA", [1])), Group(0x800, Reference("REFR", 0x900, 8, "PlacedToy"))));
            using var records = FalloutPluginStack.Load(directory.FullName, ["Items.esm"]);
            using var world = new FalloutReferenceWorld(records);
            world.LoadCell(FalloutCellSceneReader.Read(records, Key(0x800)));
            var player = new FalloutPlayerInventory(7);
            var other = new FalloutPlayerInventory(8);
            world.BindPlayerInventory(player);

            // Three hats, the worst of them on the head.
            foreach (var condition in new[] { .2f, .9f, .6f }) player.Add(records, Key(6), 1, 1, true, extra: new(1, condition));
            player.Equip(records, Key(6));
            player.TransferTo(other, Key(6), 1);
            Require(other.Item(Key(6))!.Variants!.Single().Condition == .9f && player.Equipped.Count == 1 && player.Instances(Key(6))[0].Extra.Condition == .2f,
                "Handing over a spare took the hat off its wearer's head or was refused.");
            player.Exchange(other, [new(Key(6), 1, true)]);
            Require(player.Equipped.Count == 1 && player.Item(Key(6)) is { Count: 1 } left && left.Variants!.Single().Condition == .2f, "Selling a spare sold the hat that was worn.");
            player.Exchange(other, [new(Key(6), 1, true)]);
            Require(player.Equipped.Count == 0 && player.Item(Key(6)) is null && other.Item(Key(6))!.Count == 3, "The last hat could not be sold off the head.");

            // What a script fixed on somebody cannot be given away by them, but it can be taken off their body.
            other.Equip(records, Key(6), noUnequip: true);
            Reject(() => other.TransferTo(player, Key(6), 3));
            Require(!other.Unequip(records, Key(6)), "A fixed hat came off.");
            other.BindScriptContainer(Key(0x900));
            other.TransferItemsTo(player, [new(Key(6), 3)]);
            Require(other.Item(Key(6)) is null && player.Item(Key(6)) is { Count: 3, UnequipLocked: false }, "A fixed hat could not be taken off a body.");

            // A toy that stood in the world remembers what it did there, and goes on remembering whoever's hands it is in.
            world.Get(Key(0x900)).Write(1, 7);
            var quests = new FalloutQuestState(records);
            var stages = new FalloutQuestStages(records, quests, (_, _, _) => [], _ => 0);
            world.InventoryAcquisition = new(records, world, player, quests, new(records, quests, new HashSet<FalloutFormKey>(), player, defaultProcessingDelay: 0, references: world), () => stages, () => 1);
            world.Take(Key(0x900), player, 1, null);
            var scripts = new FalloutReferenceScripts(records, world, new(records), new((_, _) => false, _ => throw new InvalidDataException("Unexpected effect."), PlayerLevel: () => 1));
            double Carried() => player.Item(Key(8))!.Variants!.Single().ScriptState!.Resolve(records.GetEffective(Key(0x210))).Read("Trace").Number;
            void Turn(bool gameMode = false)
            {
                foreach (var result in scripts.AdvanceInventory(records.RuntimeFormKey(0x14), 0, gameMode).Concat(scripts.AdvanceDropped(0, gameMode)))
                    Require(result.Error is null, "Handling a thing stopped its script: " + result.Error);
            }
            Turn();
            Require(Carried() == 71, "What a thing had worked out in the world was lost when it was picked up, or nobody told it.");

            var dropped = world.PrepareDroppedItem(player, Key(8), 0, 1, new(Key(0x800), [1, 2, 3], [0, 0, 0]));
            using (var publication = world.PrepareDroppedPublication(dropped)) player.DropInstance(records, Key(8), 0, 1, player.Revision, publication);
            double Lying(FalloutReferenceWorld where) => where.DroppedItems.Single().Item.ScriptState!.Resolve(records.GetEffective(Key(0x210))).Read("Trace").Number;
            Turn();
            Turn();
            Require(Lying(world) == 712, "A dropped thing was not told so exactly once.");
            world.TellDropped(dropped.Identity, FalloutInventoryScriptState.Grabbed);
            Turn();
            world.TellDropped(dropped.Identity, FalloutInventoryScriptState.Released);
            Turn();
            Require(Lying(world) == 71234, "Moving a dropped thing about went unnoticed.");
            using var cold = new FalloutReferenceWorld(records);
            cold.RestoreDroppedItems(JsonSerializer.Deserialize<FalloutDroppedReferenceSnapshot[]>(JsonSerializer.Serialize(world.CaptureDroppedItems()))!);
            Require(Lying(cold) == 71234, "A dropped thing forgot everything in the save.");
            using (var shown = new FalloutInventoryChangeLease(() => { }, () => { })) world.TakeDroppedItem(dropped.Identity, player, 1, null, shown);
            Turn();
            Require(Carried() == 712341 && world.DroppedItems.Count == 0, "A thing picked up again was not told, or forgot itself.");
        }
        finally { directory.Delete(true); }
    }
}
