using System.Buffers.Binary;
using System.Text;
using System.Text.Json;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.World.Cells;

internal static class StageAndInventoryContracts
{
    internal static void Run()
    {
        var number = 0d;
        var commandSeen = false;
        FalloutGameModeProgram.Read("begin GameMode\nset value to 1e-3 + .5\nPlayMusic 1Track\nend")
            .Execute(_ => throw new InvalidDataException("Unexpected variable."), (_, value) => number = value,
                (command, arguments) => commandSeen = command == "PlayMusic" && arguments.Single() == "1Track");
        Require(Math.Abs(number - .501) < 1e-12 && commandSeen, "Numeric-leading identifiers broke scientific or fractional numbers.");
        Require(FalloutMenuXml.Parse(Text("<menu><string>&-sExample </string></menu>")[..^1]).Descendants("string").Single().Value.Trim() == "entity_-sExample",
            "Owned menu entity terminator grammar was rejected.");
        var crossed = FalloutMenuXml.Parse(Text("<rect name='Outer'><rect name='Inner'><x>1</x></hotrect><hotrect name='Button'></rect></hotrect></rect>")[..^1]);
        Require(crossed.Element("rect")!.Elements().Select(tile => (string?)tile.Attribute("name")).SequenceEqual(["Inner", "Button"]),
            "A tile closed under another kind's name lost its place in the owned menu.");
        var unfinished = false;
        try { FalloutMenuXml.Parse(Text("<rect><hotrect></rect>")[..^1]); }
        catch (System.Xml.XmlException) { unfinished = true; }
        Require(unfinished, "An owned menu that leaves a tile open was accepted.");
        var directory = Path.Combine(Path.GetTempPath(), "opennv-stage-inventory-" + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(directory);
        var path = Path.Combine(directory, "Base.esm");
        try
        {
            var header = new byte[12];
            BinaryPrimitives.WriteSingleLittleEndian(header, 1.34f);
            File.WriteAllBytes(path, Record("TES4", 0, Field("HEDR", header))
                .Concat(Record("MISC", 1, Field("EDID", Text("Ingredient")), Field("DATA", new byte[8])))
                .Concat(Record("MISC", 2, Field("EDID", Text("Output")), Field("DATA", new byte[8])))
                .Concat(Record("NOTE", 3, Field("EDID", Text("RecipeNote"))))
                .Concat(List(10, 0, 0, Entry(1, 1, 2), Entry(5, 2, 3)))
                .Concat(List(11, 5, 0, Entry(1, 1, 2), Entry(5, 2, 3)))
                .Concat(List(12, 2, 50, Entry(1, 1, 1)))
                .Concat(List(13, 0, 100, Entry(1, 1, 1)))
                .Concat(List(14, 0, 0, Entry(1, 10, 3)))
                .Concat(List(15, 0, 0, Entry(1, 15, 1)))
                .Concat(Quest(0x20, 30, "First", 0, "set First.value to 1\nHold\nset First.value to 2\nSetStage Second 0", 0x21))
                .Concat(Quest(0x21, 31, "Second", 1, "set Second.value to 9\nUnknownReachedCommand", 0x20))
                .Concat(Script(30)).Concat(Script(31)).ToArray());
            using var records = FalloutPluginStack.Load(directory, ["Base.esm"]);
            var conditionOwner = records.GetEffective(Key(0x20));
            var inventory = new OpenNV.Runtime.Gameplay.State.FalloutPlayerInventory();
            var recipe = new FalloutRecipe(conditionOwner, "SyntheticRecipe", "Recipe", -1, 0, null, null, [],
                [new(Key(1), 2), new(Key(1), 3)], [new(Key(2), 2)]);
            var emptyInventory = JsonSerializer.Serialize(inventory.Capture());
            var blockedCraft = new OpenNV.Runtime.Gameplay.State.FalloutPlayerInventory(123);
            blockedCraft.Add(records, Key(1), 5, 1, silent: true);
            blockedCraft.Notifications.Restore(new(long.MaxValue, null, 0, []));
            var blockedBefore = JsonSerializer.Serialize(blockedCraft.Capture());
            try
            {
                blockedCraft.Craft(records, recipe, 1, null);
                throw new InvalidDataException("Crafting admitted an overflowing notification batch.");
            }
            catch (OverflowException) { }
            Require(blockedBefore == JsonSerializer.Serialize(blockedCraft.Capture()),
                "Refused crafting notifications consumed inputs or advanced random state.");
            Require(!inventory.CanCraft(recipe), "Missing ingredients offered crafting.");
            Reject(() => inventory.Craft(records, recipe, 1, null));
            Require(JsonSerializer.Serialize(inventory.Capture()) == emptyInventory, "Missing ingredients created free outputs or mutated inventory.");
            inventory.Add(records, Key(1), 4, 1, silent: true);
            Require(!inventory.CanCraft(recipe), "Repeated ingredient entries were not combined.");
            Reject(() => inventory.Craft(records, recipe, 1, null));
            Require(inventory.Item(Key(1))?.Count == 4 && inventory.Item(Key(2)) is null, "Insufficient crafting consumed items.");
            inventory.Add(records, Key(1), 1, 1, silent: true);
            var beforeFailedOutput = JsonSerializer.Serialize(inventory.Capture());
            var preparationCount = 0;
            var externalCommitted = false;
            inventory.PrepareChange = (before, after) =>
            {
                preparationCount++;
                Require(before.Inventory.Items.Single(item => item.FormKey == Key(1)).Count == 5 &&
                    !after.Inventory.Items.Any(item => item.FormKey == Key(1)) &&
                    after.Inventory.Items.Single(item => item.FormKey == Key(2)).Count == 2,
                    "Crafting prepared an intermediate inventory rather than its complete result.");
                return new(() =>
                {
                    externalCommitted = true;
                    throw new InvalidOperationException("fixture craft publication failure");
                },
                    () => externalCommitted = false);
            };
            Reject(() => inventory.Craft(records, recipe with { Outputs = [new(Key(2), 2), new(Key(15), 1)] }, 1, null));
            Require(JsonSerializer.Serialize(inventory.Capture()) == beforeFailedOutput, "Failed recipe output did not restore inventory and random state.");
            Require(preparationCount == 0, "Failed recipe outputs reached an external inventory owner.");
            var beforeCraftRevision = inventory.Revision;
            Reject(() => inventory.Craft(records, recipe, 1, null));
            Require(!externalCommitted && inventory.Revision == beforeCraftRevision &&
                JsonSerializer.Serialize(inventory.Capture()) == beforeFailedOutput,
                "Failed crafting publication retained items, RNG, revision or external effects.");
            inventory.PrepareChange = (_, _) =>
            {
                preparationCount++;
                return new(() => externalCommitted = true, () => externalCommitted = false);
            };
            inventory.Craft(records, recipe, 1, null);
            Require(preparationCount == 2 && externalCommitted && inventory.Revision == beforeCraftRevision + 1,
                "Crafting did not publish one complete authoritative inventory transaction.");
            inventory.PrepareChange = null;
            var craftedSave = inventory.Capture();
            var restoredCraft = new OpenNV.Runtime.Gameplay.State.FalloutPlayerInventory();
            restoredCraft.Restore(craftedSave.Inventory, craftedSave.EquippedRuntimeFormIds.ToArray(), craftedSave.InventoryRandomState);
            Require(JsonSerializer.Serialize(restoredCraft.Capture()) == JsonSerializer.Serialize(craftedSave),
                "Crafted inventory and RNG did not survive cold restore.");
            Require(inventory.Item(Key(1)) is null && inventory.Item(Key(2))?.Count == 2, "Crafting did not conserve exact aggregated ingredients/output.");
            Reject(() => inventory.Craft(records, recipe, 1, null));
            Require(inventory.Item(Key(2))?.Count == 2, "Stale crafting repeated a consumed transaction.");
            var batch = new OpenNV.Runtime.Gameplay.State.FalloutPlayerInventory(456);
            batch.Add(records, Key(1), 600, 1, true);
            Require(batch.MaximumCraftCount(recipe) == 100, "Crafting lost the native batch ceiling.");
            batch.Remove(Key(1), 395, true);
            Require(batch.MaximumCraftCount(recipe) == 41, "Craft maximum did not aggregate duplicate ingredient quantities.");
            var batchBefore = JsonSerializer.Serialize(batch.Capture());
            var batchRevision = batch.Revision;
            Reject(() => batch.Craft(records, recipe, 1, null, 42, batchRevision));
            Reject(() => batch.Craft(records, recipe, 1, null, 0, batchRevision));
            Reject(() => batch.Craft(records, recipe, 1, null, 40, batchRevision - 1));
            batch.PrepareChange = (_, _) => new(() => throw new InvalidOperationException("batch refusal"), () => { });
            Reject(() => batch.Craft(records, recipe, 1, null, 40, batchRevision));
            Require(batch.Revision == batchRevision && JsonSerializer.Serialize(batch.Capture()) == batchBefore,
                "Refused batch retained any item/output/quantity/revision/RNG publication.");
            batch.PrepareChange = null;
            batch.Craft(records, recipe, 1, null, 40, batchRevision);
            Require(batch.Revision == batchRevision + 1 && batch.Item(Key(1))?.Count == 5 && batch.Item(Key(2))?.Count == 80,
                "Batch crafting did not publish one multiplied, conserved transaction.");
            var batchGrant = batch.Capture();
            var batchCold = new OpenNV.Runtime.Gameplay.State.FalloutPlayerInventory();
            batchCold.Restore(batchGrant.Inventory, batchGrant.EquippedRuntimeFormIds.ToArray(), batchGrant.InventoryRandomState);
            Require(JsonSerializer.Serialize(batchCold.Capture()) == JsonSerializer.Serialize(batchGrant),
                "Batch quantity/outputs did not survive cold restore.");
            try
            {
                batch.Craft(records, recipe with { Outputs = [new(Key(2), int.MaxValue)] }, 1, null, 2);
                throw new InvalidOperationException("Output quantity overflow was admitted.");
            }
            catch (OverflowException) { }
            Require(JsonSerializer.Serialize(batch.Capture()) == JsonSerializer.Serialize(batchGrant),
                "Output quantity overflow mutated a batch inventory.");
            var notes = new OpenNV.Runtime.Gameplay.State.FalloutPlayerNotes(records);
            float? InventoryCondition(ushort function, uint argument, uint runOn = 0, uint reference = 0) =>
                OpenNV.Runtime.Gameplay.State.FalloutInventoryConditions.Evaluate(records, inventory, form => form == Key(4),
                    new(conditionOwner, 0, 1, function, argument, 0, runOn, reference), notes);
            Require(InventoryCondition(449, 4) == 1 && InventoryCondition(449, 5) == 0 &&
                InventoryCondition(449, 4, 2, 0x14) == 1 && InventoryCondition(449, 4, 2, 0x99) is null,
                "Recipe perk queries ignored live ownership or selected another actor.");
            Require(InventoryCondition(382, 3) == 0, "An absent recipe note was owned.");
            inventory.Add(records, Key(3), 1, 1, silent: true);
            Require(InventoryCondition(382, 3) == 0, "Inventory presence invented collected-note membership.");
            notes.AddMembership(Key(3));
            Require(InventoryCondition(382, 3, 2, 0x14) == 1 && InventoryCondition(47, 2, 2, 0x14) == 2,
                "Explicit-player recipe queries lost note or item ownership.");
            Reject(() => InventoryCondition(382, 1));
            foreach (var (function, expected) in new (ushort, float)[] { (309, 0), (523, 0), (524, 1) })
                Require(FalloutPlatformConditions.Evaluate(new(conditionOwner, 0, expected, function, 0, 0, 0, 0)) == expected,
                    "PC platform predicates used process width or selected a console platform.");
            Require(FalloutPlatformConditions.Evaluate(new(conditionOwner, 0, 0, 58, 0, 0, 0, 0)) is null,
                "Platform evaluation consumed a quest condition.");
            var low = FalloutLeveledItems.Resolve(records, Key(10), 2, 4, _ => 0).Single();
            Require(low.Form == Key(1) && low.Variant.Count == 4, "Leveled list ignored level or multiplied quantity.");
            var high = FalloutLeveledItems.Resolve(records, Key(10), 1, 5, _ => 0).Single();
            Require(high.Form == Key(2) && high.Variant.Count == 3, "Highest eligible level was not selected.");
            Require(FalloutLeveledItems.Resolve(records, Key(11), 1, 5, _ => 0).Sum(value => value.Variant.Count) == 5, "Use-all lost an eligible entry.");
            var rolls = 0;
            var selected = FalloutLeveledItems.Resolve(records, Key(12), 4, 1, bound => bound == 1 ? 0 : ++rolls % 2 == 0 ? 80u : 20u);
            Require(rolls == 4 && selected.Sum(value => value.Variant.Count) == 2, "Per-item chance was rolled once for the whole stack.");
            Require(FalloutLeveledItems.Resolve(records, Key(13), 1, 1, _ => 99).Count == 0, "Certain none chance produced an item.");
            Require(FalloutLeveledItems.Resolve(records, Key(14), 2, 1, _ => 0).Single().Variant.Count == 12, "Nested quantities were lost.");
            Reject(() => FalloutLeveledItems.Resolve(records, Key(15), 1, 1, _ => 0));
            using var world = new FalloutReferenceWorld(records);
            var quests = new FalloutQuestState(records);
            var paused = false;
            FalloutQuestStages? stages = null;
            var scripts = new FalloutReferenceScripts(records, world, quests, new((_, _) => false, effect =>
            {
                if (effect.Kind != FalloutReferenceEffectKind.SetStage) throw new InvalidDataException("Unexpected effect.");
                stages!.Enter(effect.Target!.Value, effect.Stage);
            }, Command: (_, _, command, _) =>
            {
                if (command != "Hold") throw new NotSupportedException(command);
                paused = true;
            }));
            stages = new(records, quests, scripts.StageSteps, _ => throw new InvalidDataException("Unexpected condition."), () => !paused);
            stages.Enter(Key(0x20), 0);
            Require(quests.IsRunning(Key(0x20)) && quests.Variable(Key(0x20), 1) == 1 && !quests.StageDone(Key(0x21), 0), "Blocking command did not retain its exact continuation.");
            stages.Continue();
            Require(quests.Variable(Key(0x20), 1) == 1, "Paused script advanced.");
            paused = false;
            Reject(stages.Continue);
            Require(quests.Variable(Key(0x20), 1) == 2 && quests.Variable(Key(0x21), 1) == 9 && quests.IsCompleted(Key(0x21)), "Nested stage failure rolled back its reached prefix.");
            Reject(() => stages.Enter(Key(0x21), 0));
            var cold = new FalloutQuestState(records);
            cold.Restore(JsonSerializer.Deserialize<FalloutQuestSnapshot[]>(JsonSerializer.Serialize(quests.Capture()))!);
            Require(JsonSerializer.Serialize(cold.Capture()) == JsonSerializer.Serialize(quests.Capture()), "Cold stage flags or variables diverged.");
        }
        finally
        {
            File.Delete(path);
            Directory.Delete(directory);
        }
        Console.WriteLine("OPENNV_STAGE_INVENTORY_CONTRACT_PASS levelSelection=true nestedCounts=true perItemChance=true cyclesRejected=true suspension=true sourceOrder=true nestedFailure=true coldQuestState=true craftingAtomic=true recipeNotesAndPerks=true explicitPlayer=true");
    }

    private static FalloutFormKey Key(uint id) => new("Base.esm", id);
    private static void Require(bool value, string error)
    {
        if (!value) throw new InvalidDataException(error);
    }
    private static void Reject(Action action)
    {
        try { action(); }
        catch (Exception error) when (error is NotSupportedException or InvalidDataException or InvalidOperationException or ArgumentOutOfRangeException)
        {
            return;
        }
        throw new InvalidDataException("Invalid input or reached failure was accepted.");
    }
    private static byte[] Quest(uint id, uint script, string name, byte flags, string body, uint other) => Record("QUST", id,
        Field("EDID", Text(name)), Field("SCRI", BitConverter.GetBytes(script)), Field("DATA", new byte[8]),
        Field("INDX", BitConverter.GetBytes((short)0)), Field("QSDT", [flags]), Field("SCTX", Text(body)),
        Field("SCRO", BitConverter.GetBytes(id)), Field("SCRO", BitConverter.GetBytes(other)));
    private static byte[] Script(uint id)
    {
        var local = new byte[24];
        BinaryPrimitives.WriteUInt32LittleEndian(local, 1);
        return Record("SCPT", id, Field("SLSD", local), Field("SCVR", Text("value")));
    }
    private static byte[] List(uint id, byte flags, byte chance, params byte[][] entries) =>
        Record("LVLI", id, [Field("LVLF", [flags]), Field("LVLD", [chance]), .. entries]);
    private static byte[] Entry(ushort level, uint form, ushort count)
    {
        var bytes = new byte[12];
        BinaryPrimitives.WriteUInt16LittleEndian(bytes, level);
        BinaryPrimitives.WriteUInt32LittleEndian(bytes.AsSpan(4), form);
        BinaryPrimitives.WriteUInt16LittleEndian(bytes.AsSpan(8), count);
        return Field("LVLO", bytes);
    }
    private static byte[] Text(string text) => Encoding.ASCII.GetBytes(text + '\0');
    private static byte[] Field(string signature, byte[] data)
    {
        var bytes = new byte[6 + data.Length];
        Encoding.ASCII.GetBytes(signature).CopyTo(bytes, 0);
        BinaryPrimitives.WriteUInt16LittleEndian(bytes.AsSpan(4), checked((ushort)data.Length));
        data.CopyTo(bytes, 6);
        return bytes;
    }
    private static byte[] Record(string signature, uint id, params byte[][] fields)
    {
        var data = fields.SelectMany(bytes => bytes).ToArray();
        var bytes = new byte[24 + data.Length];
        Encoding.ASCII.GetBytes(signature).CopyTo(bytes, 0);
        BinaryPrimitives.WriteUInt32LittleEndian(bytes.AsSpan(4), (uint)data.Length);
        BinaryPrimitives.WriteUInt32LittleEndian(bytes.AsSpan(12), id);
        data.CopyTo(bytes, 24);
        return bytes;
    }
}
