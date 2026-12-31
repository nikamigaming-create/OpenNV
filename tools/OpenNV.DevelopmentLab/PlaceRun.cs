using System.Text.RegularExpressions;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.World.Cells;

/// <summary>
/// Has a player try every door, box, lock, computer, bed, chair, note and book that is placed in the loaded game, and look into everybody's
/// pockets, the way anybody would. What refuses is named with the reason.
/// </summary>
internal static class PlaceRun
{
    internal static int Run(FalloutPluginStack records, Func<string, byte[]?> resource)
    {
        var refused = new Dictionary<string, List<string>>(StringComparer.Ordinal);
        int tried = 0, faults = 0, others = 0;
        var counts = new SortedDictionary<string, int>(StringComparer.Ordinal);
        void Try(string deed, object who, Action action)
        {
            tried++;
            try { action(); }
            catch (Exception error)
            {
                faults++;
                var reason = deed + ": " + error.GetType().Name + " " + Regex.Replace(error.Message, @"\S+\.es[mp]:[0-9a-fA-F]+", "*") +
                    (Environment.GetEnvironmentVariable("OPENNV_RUN_STACK") is null ? "" : " @ " + string.Join(" < ", (error.StackTrace ?? "").Split('\n').Take(4).Select(line => Regex.Replace(line.Trim(), @"\(.*(\\\w+\.cs):line", "$1:"))));
                if (!refused.TryGetValue(reason, out var list)) refused.Add(reason, list = []);
                list.Add(who.ToString()!);
            }
        }
        using var world = new FalloutReferenceWorld(records);
        var globals = FalloutGlobalState.Read(records);
        var bag = new FalloutPlayerInventory(1);
        world.BindPlayerInventory(bag);
        world.Selecting = (() => 5, globals);
        var pin = records.RuntimeFormKey(0xa);
        bag.Add(records, pin, 20, 1, true);
        Try("carry bobby pins", pin, () => FalloutLockpickSession.RequirePins(records, bag, pin));
        var scenes = new Dictionary<FalloutFormKey, FalloutCellScene>();
        var pages = new HashSet<FalloutFormKey>();
        var seats = new HashSet<FalloutFormKey>();
        FalloutFurnitureIdleTree? sitting = null;
        var words = FalloutHackingDictionary.ReadSpaceDelimited(resource("menus/falloutdict.txt") ?? []);
        void Page(FalloutFormKey form)
        {
            if (!pages.Add(form)) return;
            FalloutTerminal? page = null;
            Try("read a computer", form, () => page = FalloutTerminal.Read(records, form));
            foreach (var entry in page?.Entries ?? [])
            {
                Try("choose on a computer", form + " " + entry.Text, entry.RequireSelectionEffects);
                if (entry.Note is { } note) Try("open a note on a computer", form + " " + entry.Text, () =>
                {
                    var read = FalloutNote.Read(records, note);
                    if (read.Kind != FalloutNoteKind.Voice) _ = read.RequireContent();
                });
                if (entry.Submenu is { } next) Page(next);
            }
        }
        foreach (var placed in records.EffectiveRecords("REFR").Concat(records.EffectiveRecords("ACHR")).Concat(records.EffectiveRecords("ACRE")))
        {
            if ((placed.Flags & 0x20) != 0 || placed.ReadSubrecords().FirstOrDefault(field => field.Signature == "NAME").Data is not { Length: 4 } basis ||
                !records.TryGetEffective(placed.Plugin.AdjustFormId(BitConverter.ToUInt32(basis.Span)), out var source)) continue;
            var key = placed.FormKey;
            var type = source.Signature;
            if (type is not ("DOOR" or "CONT" or "TERM" or "FURN" or "NPC_" or "CREA") && !FalloutReferenceWorld.IsInventoryItem(type)) continue;
            counts[type] = counts.GetValueOrDefault(type) + 1;
            Try("whose is it, " + type, key, () => world.Ownership(key));
            Try("may the player use it, " + type, key, () => world.PlayerMayUse(key));
            if (type is "DOOR" or "CONT" or "TERM")
            {
                FalloutReferenceLock? held = null;
                Try("is it locked, " + type, key, () => held = world.Lock(key));
                Try("how hard is the lock, " + type, key, () => world.GetLockLevel(key));
                if (held is { } locked)
                {
                    if (type != "TERM" && locked.Level <= 100)
                    {
                        Try("pick the lock, " + type, key, () =>
                        {
                            if (!world.CanActivate(key)) return;
                            var state = world.RequirePickLock(key);
                            _ = FalloutLockpickSession.Admission(records, state.Level, 100);
                            world.CompletePickLock(key, state, () => { });
                            if (world.GetLocked(key) != 0) throw new InvalidDataException("It is locked still.");
                        });
                    }
                    if (type == "TERM") Try("break into a computer", key, () =>
                    {
                        var terminal = FalloutTerminal.Read(records, source.FormKey);
                        if (terminal.Difficulty > 4) return;
                        _ = world.TerminalHackResult(key);
                        var request = FalloutHackingRequest.Read(records, source.FormKey, terminal.Difficulty, 100);
                        _ = FalloutHackingLayout.CreateFromProcess(FalloutHackingCandidates.GenerateFromProcess(words, request, _ => 100));
                        world.SetTerminalHacked(key, true);
                    });
                }
                Try("lock and unlock, " + type, key, () =>
                {
                    world.LockReference(key, 50);
                    if (world.GetLocked(key) == 0) throw new InvalidDataException("It would not lock.");
                    world.UnlockReference(key);
                    if (world.GetLocked(key) != 0) throw new InvalidDataException("It would not unlock.");
                });
            }
            if (type == "TERM") Page(source.FormKey);
            if (type == "DOOR" && placed.ReadSubrecords().Any(field => field.Signature == "XTEL")) Try("go through a door", key, () =>
            {
                _ = world.TravelPortalArrival(key, out _);
                var cell = FalloutCellSceneReader.ParentCell(placed)!.Value;
                if (!scenes.TryGetValue(cell, out var scene)) scenes.Add(cell, scene = FalloutCellSceneReader.Read(records, cell));
                var door = FalloutCellSceneReader.ReadTeleport(placed)!;
                var there = records.GetEffective(door.Door);
                var beyond = FalloutCellSceneReader.ParentCell(there)!.Value;
                if (!scenes.TryGetValue(beyond, out var other)) scenes.Add(beyond, other = FalloutCellSceneReader.Read(records, beyond));
                _ = FalloutDoorDestinationResolver.Resolve(records, scene.References.Single(reference => reference.FormKey == key), other);
            });
            if (type is "CONT" or "NPC_" or "CREA") Try("look inside, " + type, key, () =>
            {
                foreach (var item in world.Inventory(key, 5, globals).Contents.Items) _ = records.GetEffective(item.FormKey);
            });
            if (type is "NPC_" or "CREA") Try("who is it, " + type, key, () =>
            {
                _ = world.ActorLevel(key);
                _ = world.Health(key);
                _ = world.ActorFactions(key);
                _ = world.EquippedArmor(key, 5, globals);
            });
            if (type == "FURN" && seats.Add(source.FormKey)) Try("sit or lie down", source.FormKey, () =>
            {
                if (source.ReadSubrecords().FirstOrDefault(field => field.Signature == "MODL").Data is not { IsEmpty: false } model) return;
                var path = "meshes/" + FalloutDialogueTopic.Text(model.Span).Replace('\\', '/');
                var places = FalloutFurnitureSource.ReadSeats(records, source, FalloutNifFile.Read(resource(path) ?? throw new FileNotFoundException("It has no model.")));
                // A spot without a name offers the player nothing to press.
                if (source.ReadSubrecords().All(field => field.Signature != "FULL"))
                {
                    others++;
                    return;
                }
                // Down, seated and up again, as either sex, for every place on it. Beds open the screen for sleeping instead.
                sitting ??= new(records, "meshes/characters/_male/skeleton.nif");
                foreach (var place in places.Where(place => !place.Sleeping)) foreach (var woman in new[] { 0u, 1u }) foreach (var state in new[] { 2, 1, 4 })
                {
                    var way = FalloutPlayerSeatSource.Read(records, sitting, source.FormKey, place.MarkerId, state, condition => condition.Function switch { 70 => condition.Argument1 == woman ? 1 : 0, 77 or 14 => 50, 69 or 71 or 72 or 73 or 365 or 58 or 59 or 79 or 420 or 421 or 546 or 63 or 91 or 101 or 289 or 182 => 0, _ => null },
                        file => FalloutNifFile.Read(resource(file) ?? throw new FileNotFoundException("A movement is missing: " + file)), words =>
                        {
                            if (words.StartsWith("condition", StringComparison.Ordinal)) throw new NotSupportedException(words);
                        });
                }
            });
            if (type == "NOTE") Try("read a note", key, () => FalloutNote.Read(records, source.FormKey));
        }
        foreach (var note in records.EffectiveRecords("NOTE")) Try("read a note", note.FormKey, () => FalloutNote.Read(records, note.FormKey));
        // Everybody with a shop of their own, whatever comes out of a tap or a pump, and every home a stranger can be sent out of.
        int shops = 0, offers = 0, elsewhere = 0, springs = 0, dirty = 0, homes = 0;
        var caps = FalloutDialogueTopic.Find(records, "MISC", "Caps001").FormKey;
        var bare = new List<string>();
        foreach (var placed in records.EffectiveRecords("ACHR").Concat(records.EffectiveRecords("ACRE")).Where(placed => (placed.Flags & 0x20) == 0))
        {
            if (placed.ReadSubrecords().FirstOrDefault(field => field.Signature == "XMRC").Data is not { Length: 4 } link || FalloutCellSceneReader.ParentCell(placed) is not { } cell) continue;
            Try("keep shop", placed.FormKey, () =>
            {
                using var trade = new FalloutReferenceWorld(records);
                trade.LoadCell(FalloutCellSceneReader.Read(records, cell));
                trade.InitializeActorTemplates(placed.FormKey, 5);
                var shop = new FalloutShop(records, trade, placed.FormKey, placed.Plugin.AdjustFormId(BitConverter.ToUInt32(link.Span)), caps, 5, globals);
                shops++;
                var goods = shop.Items;
                offers += goods.Count;
                if (goods.Count == 0)
                {
                    bare.Add($"{trade.ActorDisplayName(placed.FormKey) ?? placed.FormKey.ToString()}({shop.Counter.Items.Count(item => item.FormKey != caps)} kept back)");
                    return;
                }
                elsewhere += goods.Count(item => shop.Counter.Item(item.FormKey) is null);
                var all = goods.Select(item => new FalloutTradeTransfer(item.FormKey, item.Count, false)).ToArray();
                shop.Fetch(all);
                var buyer = new FalloutPlayerInventory(1);
                buyer.Exchange(shop.Counter, all);
                if (shop.Items.Count != 0) throw new InvalidDataException("Something bought is there still.");
            });
        }
        foreach (var spring in records.EffectiveRecords("ACTI")) Try("drink from a spring", spring.FormKey, () =>
        {
            if (FalloutWaterDrink.From(records, spring.FormKey) is { } drink)
            {
                springs++;
                if (FalloutWaterDrink.Of(records, drink.Water).Rads > 0) dirty++;
            }
        });
        foreach (var home in records.EffectiveRecords("CELL")) Try("come into a home", home.FormKey, () =>
        {
            if (world.ClosedToPlayer(home.FormKey, form => globals.Get(form)) is not null) homes++;
        });
        foreach (var (reason, list) in refused.OrderByDescending(row => row.Value.Count)) Console.WriteLine($"{list.Count,5} {reason} | {string.Join(" ; ", list.Distinct().Take(4))}");
        Console.WriteLine($"OPENNV_PLACE_RUN {string.Join(" ", counts.Select(row => row.Key + "=" + row.Value))} pages={pages.Count} seats={seats.Count} for-others={others} deeds={tried} refused={faults} reasons={refused.Count}");
        Console.WriteLine($"OPENNV_PLACE_RULES shops={shops} offers={offers} from-elsewhere={elsewhere} nothing-to-sell={string.Join(",", bare)} springs={springs} dirty={dirty} homes={homes}");
        return 0;
    }
}
