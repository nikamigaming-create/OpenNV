using System.Text.RegularExpressions;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.World.Cells;

/// <summary>
/// Has a player handle every item of the loaded game the way anybody would: pick it up, wear it, store a spare, sell it, drop it, pick it up
/// again, fit its modifications, mend it and make it at a bench, with its script running in between. What refuses is named with the reason.
/// </summary>
internal static class ItemRun
{
    private static readonly string[] Kinds = ["ALCH", "AMMO", "ARMO", "BOOK", "CCRD", "CHIP", "CMNY", "IMOD", "INGR", "KEYM", "LIGH", "MISC", "NOTE", "WEAP"];

    // Asked of a part of the game that only the script run stands in for.
    private static bool Elsewhere(string error) => Regex.IsMatch(error, "(has|with|have) no .*owner");

    internal static int Run(FalloutPluginStack records, string executable)
    {
        var refused = new Dictionary<string, List<string>>(StringComparer.Ordinal);
        int tried = 0, faults = 0, items = 0;
        static string Name(FalloutPluginRecord record) => record.ReadSubrecords().FirstOrDefault(field => field.Signature == "EDID").Data is { IsEmpty: false } text ? FalloutDialogueTopic.Text(text.Span) : record.FormKey.ToString();
        void Fault(string deed, FalloutPluginRecord record, string message)
        {
            faults++;
            var reason = deed + ": " + Regex.Replace(message, @"\S+\.es[mp]:[0-9a-fA-F]+", "*");
            if (!refused.TryGetValue(reason, out var list)) refused.Add(reason, list = []);
            list.Add(Name(record));
        }
        bool Try(string deed, FalloutPluginRecord record, Action action)
        {
            tried++;
            try
            {
                action();
                return true;
            }
            catch (Exception error)
            {
                Fault(deed, record, error.GetType().Name + " " + error.Message + (Environment.GetEnvironmentVariable("OPENNV_RUN_STACK") is null ? "" : " @ " + string.Join(" < ", (error.StackTrace ?? "").Split('\n').Take(6).Select(line => line.Trim()))));
                return false;
            }
        }
        // Any box that nobody owns stands for every box and every body.
        var boxes = records.EffectiveRecords("CONT").Select(record => record.FormKey).ToHashSet();
        var box = records.EffectiveRecords("REFR").First(record => (record.Flags & 0x820) == 0 && record.ReadSubrecords().ToArray() is var fields && fields.All(field => field.Signature is not ("XOWN" or "XESP" or "XLOC")) &&
            fields.FirstOrDefault(field => field.Signature == "NAME").Data is { Length: 4 } basis && boxes.Contains(record.Plugin.AdjustFormId(BitConverter.ToUInt32(basis.Span)))).FormKey;
        var globals = FalloutGlobalState.Read(records);
        var clock = new FalloutGameTime(globals, FalloutGameTimeBindings.Read(records), FalloutCalendar.Read(executable));
        clock.InitializeNewGame();
        var player = records.RuntimeFormKey(0x14);
        (FalloutReferenceWorld World, FalloutPlayerInventory Bag, FalloutReferenceScripts Scripts) Fresh()
        {
            var world = new FalloutReferenceWorld(records);
            var bag = new FalloutPlayerInventory(1);
            var quests = new FalloutQuestState(records);
            var questScripts = new FalloutQuestScripts(records, quests, new HashSet<FalloutFormKey>(), bag, globals, references: world);
            var stages = new FalloutQuestStages(records, quests, (_, _, _) => [], _ => 0);
            world.InventoryAcquisition = new(records, world, bag, quests, questScripts, () => stages, () => 5, globals);
            world.BindPlayerInventory(bag);
            world.Selecting = (() => 5, globals);
            // What a script asks of the wider game belongs to the script run; here the item only has to be let through.
            return (world, bag, new(records, world, quests, new((_, _) => false, _ => { }, Globals: globals, PlayerLevel: () => 5, Inventory: new(records, world, bag, () => 5, globals),
                PlayerPlacement: () => world.PlacementNow(box), UnitsToMetres: () => 1f / 70)));
        }
        foreach (var record in Kinds.SelectMany(records.EffectiveRecords))
        {
            if (record.ReadSubrecords().All(field => field.Signature != "EDID")) continue;
            items++;
            var (world, bag, scripts) = Fresh();
            using var closing = world;
            var form = record.FormKey;
            void Turn(string after)
            {
                foreach (var result in scripts.AdvanceInventory(player, .25))
                    if (result.Error is { } error && !Elsewhere(error)) Fault("script after " + after, record, error);
            }
            if (record.Signature == "NOTE")
            {
                Try("collect", record, () => world.AcquirePlayerNote(form, bag.Notifications));
                Try("collect from a box", record, () =>
                {
                    var chest = world.Inventory(box, 5, globals).Contents;
                    chest.Add(records, form, 1, 5, true, globals);
                    world.InventoryAcquisition!.Transfer(chest, bag, box, player, [new(form, 1)]);
                });
                continue;
            }
            if (!Try("pick up", record, () => world.InventoryAcquisition!.Add(form, 3, false))) continue;
            Turn("picking up");
            if (bag.Item(form) is null) continue;
            Try("worth", record, () =>
            {
                foreach (var one in bag.Instances(form)) _ = FalloutInventoryItemStatistics.Value(records, bag.Item(form)!, one.Extra);
            });
            var kept = !FalloutInventoryAccess.CanTransfer(records, record, true);
            var worn = record.Signature is "ARMO" or "WEAP" && Try("put on", record, () => bag.Equip(records, form));
            if (worn) Turn("putting on");
            if (kept || bag.Item(form) is not { UnequipLocked: false }) continue;
            for (var time = 0; time < 2; time++)
            {
                var deed = time == 0 ? "a spare" : "the last";
                if (time == 1) Try("store all but one", record, () =>
                {
                    var chest = world.Inventory(box, 5, globals).Contents;
                    if (bag.Item(form)!.Count > 1) world.InventoryAcquisition!.Transfer(bag, chest, player, box, [new(form, bag.Item(form)!.Count - 1)]);
                });
                if (bag.Item(form) is null) break;
                Try("store " + deed, record, () => world.InventoryAcquisition!.Transfer(bag, world.Inventory(box, 5, globals).Contents, player, box, [new(form, 1)]));
                Turn("storing");
                Try("take back " + deed, record, () => world.InventoryAcquisition!.Transfer(world.Inventory(box, 5, globals).Contents, bag, box, player, [new(form, 1)]));
                Turn("taking back");
                if (bag.Item(form) is null) break;
                if (record.Signature is "ARMO" or "WEAP")
                {
                    Try("put on again", record, () => bag.Equip(records, form));
                    Turn("putting on again");
                }
                var merchant = new FalloutPlayerInventory(2);
                if (Try("sell " + deed, record, () =>
                {
                    bag.AdmitInventorySale(records, [form], player);
                    scripts.AdvanceInventory(player, 0, false);
                    bag.Exchange(merchant, [new(form, 1, true)]);
                }))
                {
                    Turn("selling");
                    Try("buy back " + deed, record, () => bag.Exchange(merchant, [new(form, 1, false)]));
                    Turn("buying back");
                }
                if (bag.Item(form) is null) break;
                if (record.Signature is "ARMO" or "WEAP")
                {
                    Try("put on again", record, () => bag.Equip(records, form));
                    Turn("putting on again");
                }
                FalloutDroppedReferenceSnapshot? dropped = null;
                if (!Try("drop " + deed, record, () =>
                {
                    dropped = world.PrepareDroppedItem(bag, form, 0, 1, world.PlacementNow(box));
                    using var publication = world.PrepareDroppedPublication(dropped);
                    bag.DropInstance(records, form, 0, 1, bag.Revision, publication);
                })) continue;
                Turn("dropping");
                void Lie(uint told, bool gameMode)
                {
                    if (told != 0) world.TellDropped(dropped!.Identity, told);
                    foreach (var result in scripts.AdvanceDropped(.25, gameMode)) if (result.Error is { } error && !Elsewhere(error)) Fault("script while it lies there", record, error);
                }
                Lie(0, false);
                Lie(FalloutInventoryScriptState.Grabbed, false);
                Lie(FalloutInventoryScriptState.Released, true);
                if (!world.IsDropped(dropped!.Identity)) continue;
                Try("pick up again " + deed, record, () =>
                {
                    using var shown = new FalloutInventoryChangeLease(() => { }, () => { });
                    world.TakeDroppedItem(dropped!.Identity, bag, 5, globals, shown);
                });
                Turn("picking up again");
            }
            if (record.Signature == "WEAP" && bag.Item(form) is not null)
                Try("modifications", record, () =>
                {
                    foreach (var fitted in FalloutWeaponModifications.Read(records, form))
                    {
                        world.InventoryAcquisition!.Add(fitted.Item, 1, true);
                        bag.InstallWeaponMod(records, form, bag.Instances(form).First(one => (one.Extra.WeaponMods & (1 << fitted.Slot)) == 0).Variant, fitted.Slot, bag.Revision, world.FormLists);
                    }
                });
            if (record.Signature is "ARMO" or "WEAP" && bag.Item(form) is not null)
                Try("take off", record, () => bag.Unequip(records, form));
                Turn("taking off");
        }
        // One of each kind that lies about in the world, taken from where it lies.
        var bases = Kinds.SelectMany(records.EffectiveRecords).Select(record => record.FormKey).ToHashSet();
        var seen = new HashSet<FalloutFormKey>();
        foreach (var record in records.EffectiveRecords("REFR"))
        {
            if ((record.Flags & 0x820) != 0 || record.ReadSubrecords().FirstOrDefault(field => field.Signature == "NAME").Data is not { Length: 4 } basis) continue;
            var kind = record.Plugin.AdjustFormId(BitConverter.ToUInt32(basis.Span));
            if (!bases.Contains(kind) || !seen.Add(kind)) continue;
            var (world, bag, scripts) = Fresh();
            using var closing = world;
            if (!world.CanActivate(record.FormKey)) continue;
            if (Try("take from the world", records.GetEffective(kind), () =>
            {
                if (records.GetEffective(kind).Signature == "NOTE") world.AcquirePlayerNote(kind, bag.Notifications); else world.Take(record.FormKey, bag, 5, globals);
            }))
                foreach (var result in scripts.AdvanceInventory(player, .25)) if (result.Error is { } error && !Elsewhere(error)) Fault("script after taking it from the world", records.GetEffective(kind), error);
        }
        foreach (var record in records.EffectiveRecords("RCPE"))
            Try("make", record, () =>
            {
                var (world, bag, _) = Fresh();
                using var closing = world;
                var recipe = FalloutRecipe.Read(records, record);
                foreach (var part in recipe.Ingredients) world.InventoryAcquisition!.Add(part.Form, part.Count, true);
                bag.Craft(records, recipe, 5, globals);
            });
        foreach (var (reason, names) in refused.OrderByDescending(row => row.Value.Count)) Console.WriteLine($"{names.Count,5} {reason} | {string.Join(' ', names.Distinct().Take(8))}");
        Console.WriteLine($"OPENNV_ITEM_RUN items={items} deeds={tried} refused={faults} reasons={refused.Count}");
        return 0;
    }
}
