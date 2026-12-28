using System.Buffers.Binary;
using System.Text;
using System.Text.Json;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.World.Cells;

if (args is ["--owned-opening-conversation", var openingConversationRoot, var openingConversationSave])
{
    OwnedDialogueVoiceProbe.OpeningConversation(openingConversationRoot, openingConversationSave);
    return;
}

if (args is ["--owned-unrecorded-speech", var unrecordedSpeechRoot, var unrecordedSpeechSave])
{
    OwnedDialogueVoiceProbe.Unrecorded(unrecordedSpeechRoot, unrecordedSpeechSave);
    return;
}

if (args is ["--owned-actor-food-acquisition", var actorFoodAcquisitionRoot])
{
    RuntimeLiveContentSource.Configure(actorFoodAcquisitionRoot, RuntimeLiveContentSource.FalloutNewVegasGame);
    using var content = RuntimeLiveContentSource.Current!;
    using var records = FalloutPluginStack.Load(content.PluginSources);
    using var world = new FalloutReferenceWorld(records);
    var actor = new FalloutFormKey("FalloutNV.esm", 0x16518b);
    if (!world.IsEnabled(actor)) throw new InvalidDataException("Owned Find actor is not source-enabled in this fixture.");
    var globals = FalloutGlobalState.Read(records);
    var inventory = world.Inventory(actor, 1, globals).Contents;
    FalloutActorFoodAcquisition? acquisition = null;
    var inspected = 0;
    foreach (var reference in records.EffectiveRecords("REFR").Where(value => !value.IsDeleted))
    {
        var names = reference.ReadSubrecords().Where(field => field.Signature == "NAME").ToArray();
        if (names.Length != 1 || names[0].Data.Length != 4) continue;
        var item = reference.Plugin.AdjustFormId(BinaryPrimitives.ReadUInt32LittleEndian(names[0].Data.Span));
        FalloutPluginRecord definition;
        try { definition = records.GetEffective(item); }
        catch (KeyNotFoundException) { continue; }
        if (definition.Signature is not ("ALCH" or "INGR")) continue;
        inspected++;
        try
        {
            if (!world.IsActorFood(item) || !world.ActorMayEatWorldFood(actor, reference.FormKey)) continue;
            acquisition = world.PrepareActorFoodAcquisition(actor, reference.FormKey, int.MaxValue, 1, globals);
            break;
        }
        catch (Exception error) when (error is InvalidDataException or NotSupportedException or InvalidOperationException or KeyNotFoundException) { }
    }
    if (acquisition is null) throw new NotSupportedException($"No eligible owned placed food found among {inspected} ingestible references.");
    var before = inventory.Item(acquisition.Item)?.Count ?? 0;
    acquisition.Commit();
    if (!world.Get(acquisition.Reference).Taken || inventory.Item(acquisition.Item)?.Count != before + acquisition.Count)
        throw new InvalidDataException("Owned actor food pickup did not publish its exact inventory and source stack.");
    using var cold = new FalloutReferenceWorld(records);
    cold.Restore(world.Capture());
    if (!cold.Get(acquisition.Reference).Taken || cold.Inventory(actor, 1, globals).Contents.Item(acquisition.Item)?.Count != before + acquisition.Count)
        throw new InvalidDataException("Owned actor food pickup did not survive cold restoration.");
    Console.WriteLine($"OPENNV_OWNED_ACTOR_FOOD_ACQUISITION_PASS inspected={inspected} count={acquisition.Count} cold=true interactionRange=unverified targetSelection=unverified retail=unverified");
    FalloutActorFoodAcquisition? transfer = null;
    var inspectedHolders = 0;
    foreach (var reference in records.EffectiveRecords("REFR").Where(value => !value.IsDeleted))
    {
        var names = reference.ReadSubrecords().Where(field => field.Signature == "NAME").ToArray();
        if (names.Length != 1 || names[0].Data.Length != 4) continue;
        var baseForm = reference.Plugin.AdjustFormId(BinaryPrimitives.ReadUInt32LittleEndian(names[0].Data.Span));
        FalloutPluginRecord container;
        try { container = records.GetEffective(baseForm); }
        catch (KeyNotFoundException) { continue; }
        if (container.Signature != "CONT") continue;
        try
        {
            var directFood = container.ReadSubrecords().Where(field => field.Signature == "CNTO" && field.Data.Length == 8)
                .Select(field => container.Plugin.AdjustFormId(BinaryPrimitives.ReadUInt32LittleEndian(field.Data.Span)))
                .Any(item => world.IsActorFood(item));
            if (!directFood || !world.CanActivate(reference.FormKey)) continue;
            inspectedHolders++;
            var contents = world.Inventory(reference.FormKey, 1, globals).Contents;
            foreach (var item in contents.Items.Where(value => value.Count > 0 && world.IsActorFood(value.FormKey)))
            {
                var variants = item.Variants ?? [new FalloutItemVariant(item.Count)];
                for (var index = 0; index < variants.Count; index++)
                {
                    try { transfer = world.PrepareActorFoodTransfer(actor, reference.FormKey, item.FormKey, index, 1, 1, globals); }
                    catch (Exception error) when (error is InvalidDataException or NotSupportedException or InvalidOperationException) { continue; }
                    break;
                }
                if (transfer is not null) break;
            }
            if (transfer is not null) break;
        }
        catch (Exception error) when (error is InvalidDataException or NotSupportedException or InvalidOperationException or KeyNotFoundException) { }
    }
    if (transfer is null) throw new NotSupportedException($"No accessible owned container food found among {inspectedHolders} inspected holders.");
    var sourceInventory = world.Inventory(transfer.Reference, 1, globals).Contents;
    var sourceBefore = sourceInventory.Item(transfer.Item)!.Count;
    var destinationBefore = inventory.Item(transfer.Item)?.Count ?? 0;
    transfer.Commit();
    if ((sourceInventory.Item(transfer.Item)?.Count ?? 0) != sourceBefore - transfer.Count ||
        inventory.Item(transfer.Item)?.Count != destinationBefore + transfer.Count)
        throw new InvalidDataException("Owned actor food transfer lost source or destination inventory.");
    using var transferCold = new FalloutReferenceWorld(records);
    transferCold.Restore(world.Capture());
    if ((transferCold.Inventory(transfer.Reference, 1, globals).Contents.Item(transfer.Item)?.Count ?? 0) != sourceBefore - transfer.Count ||
        transferCold.Inventory(actor, 1, globals).Contents.Item(transfer.Item)?.Count != destinationBefore + transfer.Count)
        throw new InvalidDataException("Owned actor food transfer did not survive cold restoration.");
    Console.WriteLine($"OPENNV_OWNED_ACTOR_FOOD_TRANSFER_PASS inspected={inspectedHolders} count={transfer.Count} cold=true interactionRange=unverified targetSelection=unverified retail=unverified");
    return;
}

if (args is ["--owned-ingredient-use", var ingredientUseRoot])
{
    RuntimeLiveContentSource.Configure(ingredientUseRoot, RuntimeLiveContentSource.FalloutNewVegasGame);
    using var content = RuntimeLiveContentSource.Current!;
    using var records = FalloutPluginStack.Load(content.PluginSources);
    var body = FalloutBodyPartData.Read(records.GetEffective(records.RuntimeFormKey(0x1d)));
    var rows = new List<object>();
    foreach (var ingredient in records.EffectiveRecords("INGR").Where(record => !record.IsDeleted))
    {
        try
        {
            var source = FalloutIngestible.Read(records, ingredient.FormKey);
            var inventory = new FalloutPlayerInventory(12);
            inventory.Add(records, ingredient.FormKey, 1, 1, true);
            var vitals = new FalloutPlayerVitals(records, records.RuntimeFormKey(7), new(5, 5, 5, 5, 5, 5, 5));
            vitals.Damage(50);
            var owner = new FalloutPlayerIngestibles(records, inventory, vitals, body, _ => 50, _ => false, () => false);
            var use = owner.Prepare(ingredient.FormKey);
            use.Commit();
            rows.Add(new
            {
                source = ingredient.FormKey.ToString(),
                outcome = "committed",
                effects = source.Effects.Count,
                sourceSound = source.Sound?.ToString(),
                remaining = inventory.Item(ingredient.FormKey)?.Count ?? 0
            });
        }
        catch (Exception error) when (error is InvalidDataException or NotSupportedException or InvalidOperationException or IOException)
        { rows.Add(new { source = ingredient.FormKey.ToString(), outcome = "refused", error = error.Message }); }
    }
    Console.WriteLine(JsonSerializer.Serialize(new
    {
        rows,
        boundary = "Owned ingredient offline preparation and commit only; sound delivery, menu, ordinary gameplay and retail behavior are unverified."
    }));
    return;
}

if (args is ["--owned-ingredient-inventory", var ingredientRoot])
{
    RuntimeLiveContentSource.Configure(ingredientRoot, RuntimeLiveContentSource.FalloutNewVegasGame);
    using var content = RuntimeLiveContentSource.Current!;
    using var records = FalloutPluginStack.Load(content.PluginSources);
    var admitted = 0;
    var failures = new List<object>();
    var ingredients = records.EffectiveRecords("INGR").Where(record => !record.IsDeleted).ToArray();
    foreach (var ingredient in ingredients)
    {
        try
        {
            var fields = ingredient.ReadSubrecords().ToArray();
            var weight = BinaryPrimitives.ReadSingleLittleEndian(fields.Single(field => field.Signature == "DATA").Data.Span);
            var value = BinaryPrimitives.ReadInt32LittleEndian(fields.Single(field => field.Signature == "ENIT").Data.Span);
            var source = new FalloutPlayerInventory(123);
            var destination = new FalloutPlayerInventory(456);
            source.Add(records, ingredient.FormKey, 2, 1, true);
            source.TransferTo(destination, ingredient.FormKey, 1);
            var cold = new FalloutReferenceInventory();
            var saved = new FalloutReferenceInventory(destination).Capture();
            cold.Restore(JsonSerializer.Deserialize<FalloutReferenceInventorySnapshot>(JsonSerializer.Serialize(saved))!, records);
            if (cold.Contents.Item(ingredient.FormKey) is not { Count: 1 } item || item.RecordType != "INGR" ||
                item.Value != value || item.Weight != weight || source.Item(ingredient.FormKey)?.Count != 1)
                throw new InvalidDataException("Ingredient transfer or cold inventory changed its source economics or count.");
            admitted++;
        }
        catch (Exception error) when (error is InvalidDataException or NotSupportedException or InvalidOperationException or IOException)
        { failures.Add(new { source = ingredient.FormKey.ToString(), error = error.Message }); }
    }
    Console.WriteLine(JsonSerializer.Serialize(new
    {
        discovered = ingredients.Length,
        admitted,
        failures,
        boundary = "Inventory transfer and cold source economics only; ingredient consumption and retail behavior remain unverified."
    }));
    if (failures.Count != 0) Environment.ExitCode = 1;
    return;
}

if (args is ["--owned-find-food-population", var foodRoot])
{
    RuntimeLiveContentSource.Configure(foodRoot, RuntimeLiveContentSource.FalloutNewVegasGame);
    using var content = RuntimeLiveContentSource.Current!;
    using var records = FalloutPluginStack.Load(content.PluginSources);
    var actor = new FalloutFormKey("FalloutNV.esm", 0x16518b);
    var cell = FalloutCellSceneReader.Read(records, FalloutCellSceneReader.ParentCell(records.GetEffective(actor))!.Value);
    var actorReference = cell.References.Single(reference => reference.FormKey == actor);
    var sourceWorld = FalloutCellSceneReader.ParentWorldspace(records.GetEffective(actorReference.Cell)) ??
        throw new InvalidDataException("Find source actor has no exterior worldspace.");
    var grid = new FalloutExteriorGrid(records);
    var neighborhood = grid.Resolve(sourceWorld, grid.PersistentCell(sourceWorld),
        actorReference.Position[0], actorReference.Position[1], 3);
    cell = neighborhood.Scene;
    var kinds = cell.References.GroupBy(reference => cell.BaseObjects.TryGetValue(reference.Base, out var basis) ? basis.Signature : "unresolved")
        .OrderBy(group => group.Key).Select(group => new { kind = group.Key, count = group.Count() }).ToArray();
    var inventoryBases = cell.References.Where(reference => cell.BaseObjects.TryGetValue(reference.Base, out var basis) && basis.Signature is "CREA" or "NPC_" or "CONT")
        .Select(reference => reference.Base).Distinct().ToArray();
    var foodSources = new List<object>();
    var unresolvedSources = new List<object>();
    var directFoodBases = new HashSet<FalloutFormKey>();
    var unresolvedFoodBases = new HashSet<FalloutFormKey>();
    foreach (var baseKey in inventoryBases)
    {
        try
        {
            var basis = records.GetEffective(baseKey);
            var owner = basis.Signature is "NPC_" or "CREA" ? FalloutActorTemplateOwner.Resolve(records, basis, 256) : basis;
            foreach (var field in owner.ReadSubrecords().Where(field => field.Signature == "CNTO"))
            {
                if (field.Data.Length != 8) throw new InvalidDataException("Source inventory has an invalid CNTO.");
                var form = owner.Plugin.AdjustFormId(BinaryPrimitives.ReadUInt32LittleEndian(field.Data.Span));
                var source = records.GetEffective(form);
                var count = BinaryPrimitives.ReadInt32LittleEndian(field.Data.Span[4..]);
                if (count <= 0) throw new InvalidDataException("Source inventory has a nonpositive source count.");
                if (source.Signature == "LVLI")
                {
                    unresolvedFoodBases.Add(baseKey);
                    unresolvedSources.Add(new { actor = baseKey.ToString(), item = form.ToString(), reason = "leveled inventory requires a persistent roll" });
                }
                else if (FalloutActorFood.IsFood(records, form))
                {
                    directFoodBases.Add(baseKey);
                    foodSources.Add(new { actor = baseKey.ToString(), owner = owner.FormKey.ToString(), item = form.ToString(), count });
                }
            }
        }
        catch (Exception error) when (error is InvalidDataException or NotSupportedException or KeyNotFoundException or IOException)
        {
            unresolvedFoodBases.Add(baseKey);
            unresolvedSources.Add(new { actor = baseKey.ToString(), item = (string?)null, reason = error.Message });
        }
    }
    var declaration = FalloutScriptPackage.Read(records.GetEffective(new FalloutFormKey("FalloutNV.esm", 0x1651b1)));
    if (declaration.LocationType != 2 || declaration.LocationRadius < 0 || actorReference.Position.Length != 3 ||
        actorReference.Position.Any(value => !float.IsFinite(value)))
        throw new InvalidDataException("Find source fixture has no finite current-location center and radius.");
    var spatialCandidates = cell.References.Where(reference => reference.Position.Length == 3 &&
        reference.Position.All(float.IsFinite) && Enumerable.Range(0, 3).Sum(index =>
            Math.Pow((double)reference.Position[index] - actorReference.Position[index], 2)) <=
        (double)declaration.LocationRadius * declaration.LocationRadius).ToArray();
    var nearby = spatialCandidates.Where(reference => reference.Cell == actorReference.Cell).ToArray();
    var otherCells = spatialCandidates.Where(reference => reference.Cell != actorReference.Cell).ToArray();
    var nearbyInventories = nearby.Where(reference => cell.BaseObjects.TryGetValue(reference.Base, out var basis) && basis.Signature is "CREA" or "NPC_" or "CONT").ToArray();
    var worldFood = new List<object>();
    var worldFoodFailures = new List<object>();
    foreach (var reference in spatialCandidates.Where(reference => cell.BaseObjects.TryGetValue(reference.Base, out var basis) && basis.Signature is "INGR" or "ALCH"))
    {
        try
        {
            if (FalloutActorFood.IsFood(records, reference.Base))
                worldFood.Add(new { reference = reference.FormKey.ToString(), basis = reference.Base.ToString(), cell = reference.Cell.ToString() });
        }
        catch (Exception error) when (error is InvalidDataException or NotSupportedException or KeyNotFoundException or IOException)
        { worldFoodFailures.Add(new { reference = reference.FormKey.ToString(), basis = reference.Base.ToString(), error = error.Message }); }
    }
    var spatialSource = new
    {
        center = actorReference.Position,
        radius = declaration.LocationRadius,
        cell = actorReference.Cell.ToString(),
        loadedGridCells = neighborhood.Cells.Count,
        discoveredReferences = cell.References.Count,
        finiteSameCellWithinRadius = nearby.Length,
        finiteOtherCellsWithinRadius = otherCells.Length,
        invalidPositions = cell.References.Count(reference => reference.Position.Length != 3 || reference.Position.Any(value => !float.IsFinite(value))),
        worldFood,
        worldFoodFailures,
        nearbyInventoryReferences = nearbyInventories.Length,
        directFoodHolders = nearbyInventories.Where(reference => directFoodBases.Contains(reference.Base))
            .Select(reference => new { reference = reference.FormKey.ToString(), basis = reference.Base.ToString() }).ToArray(),
        unresolvedInventoryHolders = nearbyInventories.Where(reference => unresolvedFoodBases.Contains(reference.Base))
            .Select(reference => new { reference = reference.FormKey.ToString(), basis = reference.Base.ToString() }).ToArray(),
        otherCellInventoryReferences = otherCells.Count(reference => cell.BaseObjects.TryGetValue(reference.Base, out var basis) && basis.Signature is "CREA" or "NPC_" or "CONT"),
        otherCellDirectFoodHolders = otherCells.Where(reference => directFoodBases.Contains(reference.Base))
            .Select(reference => new { reference = reference.FormKey.ToString(), basis = reference.Base.ToString(), cell = reference.Cell.ToString() }).ToArray(),
        otherCellUnresolvedInventoryHolders = otherCells.Where(reference => unresolvedFoodBases.Contains(reference.Base))
            .Select(reference => new { reference = reference.FormKey.ToString(), basis = reference.Base.ToString(), cell = reference.Cell.ToString() }).ToArray(),
    };
    var ingredients = records.EffectiveRecords("INGR").Select(record => new { source = record.FormKey.ToString(), deleted = record.IsDeleted }).ToArray();
    Console.WriteLine(JsonSerializer.Serialize(new
    {
        actor = actor.ToString(),
        cell = cell.Cell.FormKey.ToString(),
        sourceReferences = cell.References.Count,
        winningIngredientRecords = ingredients,
        kinds,
        inventoryBases = inventoryBases.Length,
        foodSources,
        unresolvedSources,
        spatialSource,
        boundary = "Authored exterior 3x3 grid and direct actor/container inventory declarations only; persistent-reference spatial residency, live movement, availability, leveled rolls, Find eligibility and retail selection unverified."
    }));
    return;
}

if (args is ["--owned-current-sandbox", var currentSandboxRoot])
{
    RuntimeLiveContentSource.Configure(currentSandboxRoot, RuntimeLiveContentSource.FalloutNewVegasGame);
    using var content = RuntimeLiveContentSource.Current!;
    using var records = FalloutPluginStack.Load(content.PluginSources);
    using var world = new FalloutReferenceWorld(records);
    var actor = new FalloutFormKey("FalloutNV.esm", 0x16aefd);
    var package = FalloutSandboxPackage.Read(records.GetEffective(new FalloutFormKey("FalloutNV.esm", 0x0410af)));
    if (package.LocationType != 2 || package.Radius != 512) throw new InvalidDataException("Owned Sandbox source changed.");
    var placement = world.Placement(actor);
    world.SetActorPackageStartLocation(actor, new(placement.Cell, placement.Position));
    var location = package.Location(records, world, actor);
    if (location.Cell != placement.Cell || !location.Location.SequenceEqual(placement.Position))
        throw new InvalidDataException("Owned current-location Sandbox did not retain its actor source point.");
    using var restored = new FalloutReferenceWorld(records);
    restored.Restore(world.Capture());
    if (!package.Location(records, restored, actor).Location.SequenceEqual(placement.Position))
        throw new InvalidDataException("Owned current-location Sandbox did not restore its actor source point.");
    Console.WriteLine("OPENNV_OWNED_CURRENT_SANDBOX_PASS source=true actor=true start=true cold=true gameplay=unverified");
    return;
}

if (args is ["--owned-find-target", var findTargetRoot])
{
    RuntimeLiveContentSource.Configure(findTargetRoot, RuntimeLiveContentSource.FalloutNewVegasGame);
    using var content = RuntimeLiveContentSource.Current!;
    using var records = FalloutPluginStack.Load(content.PluginSources);
    var source = records.GetEffective(new FalloutFormKey("FalloutNV.esm", 0x1651b1));
    var find = FalloutFindPackage.Read(source);
    var package = find.Source;
    var target = find.Target;
    if (package.Procedure != 0 || package.LocationType != 2 || package.LocationRadius != 2048 ||
        target is not { Type: 2, RawTarget: 18, Form: null, CountOrDistance: 2 } || !find.AllowKilling || !find.AllowFalls)
        throw new InvalidDataException("Owned creature Find target or search location differs from its source declaration.");
    using var findWorld = new FalloutReferenceWorld(records);
    var findActor = new FalloutFormKey("FalloutNV.esm", 0x16518b);
    var sourcePlacement = findWorld.Placement(findActor);
    var findWorldspace = FalloutCellSceneReader.ParentWorldspace(records.GetEffective(sourcePlacement.Cell)) ??
        throw new InvalidDataException("Owned Find actor has no exterior worldspace.");
    var findGrid = new FalloutExteriorGrid(records);
    var findScene = findGrid.Resolve(findWorldspace, findGrid.PersistentCell(findWorldspace),
        sourcePlacement.Position[0], sourcePlacement.Position[1], 3);
    findWorld.LoadCell(findScene.Scene);
    findWorld.SetActorPackageStartLocation(findActor, new(sourcePlacement.Cell, sourcePlacement.Position));
    var findLocation = find.Location(records, findWorld, findActor);
    if (findLocation.Cell != sourcePlacement.Cell || !findLocation.Position.SequenceEqual(sourcePlacement.Position))
        throw new InvalidDataException("Owned creature Find lost its retained actor start point.");
    var sources = findWorld.FindFoodSources(findActor, find, 1);
    if (sources.UninitializedInventories.Any(reference => findWorld.Get(reference).Inventory is not null))
        throw new InvalidDataException("Owned Find source collection initialized another actor's inventory.");
    using var restoredFindWorld = new FalloutReferenceWorld(records);
    restoredFindWorld.Restore(findWorld.Capture());
    if (!find.Location(records, restoredFindWorld, findActor).Position.SequenceEqual(sourcePlacement.Position))
        throw new InvalidDataException("Owned creature Find lost its retained start point during cold restoration.");
    Console.WriteLine($"OPENNV_OWNED_FIND_TARGET_PASS procedure=find location=current radius=2048 objectType=18 count=2 allowKilling=true allowFalls=true coldLocation=true residentSources={sources.Sources.Count} uninitializedInventories={sources.UninitializedInventories.Count} execution=unverified");
    return;
}

if (args is ["--owned-creature-sound-inheritance", var creatureSoundRoot])
{
    RuntimeLiveContentSource.Configure(creatureSoundRoot, RuntimeLiveContentSource.FalloutNewVegasGame);
    using var content = RuntimeLiveContentSource.Current!;
    using var records = FalloutPluginStack.Load(content.PluginSources);
    var creature = new FalloutFormKey("FalloutNV.esm", 0x103dfd);
    var declaration = FalloutCreatureAnimationSounds.ReadSingleSound(records, creature, "Auxiliary1");
    if (declaration.Creature != creature || declaration.Sound != new FalloutFormKey("FalloutNV.esm", 0x14d3f9) || declaration.Chance != 5)
        throw new InvalidDataException("Owned creature sound did not resolve the source CSCR candidate and chance.");
    var draws = 0;
    var selection = declaration.Select(bound =>
    {
        draws++;
        return bound - 1;
    });
    if (draws != 1 || selection.Kind != FalloutCreatureAnimationSounds.SelectionKind.ChanceMiss)
        throw new InvalidDataException("Owned inherited sound did not retain its shared chance gate.");
    Console.WriteLine("OPENNV_OWNED_CREATURE_SOUND_INHERITANCE_PASS source=true templateCandidate=true chance=true actualAudioAndRetail=unverified");
    return;
}

if (args is ["--owned-npc-topic-cache", var topicCacheRoot])
{
    RuntimeLiveContentSource.Configure(topicCacheRoot, RuntimeLiveContentSource.FalloutNewVegasGame);
    using var content = RuntimeLiveContentSource.Current!;
    using var records = FalloutPluginStack.Load(content.PluginSources);
    var cache = new FalloutDialogueTopicCache(records);
    var count = 0;
    foreach (var raw in new uint[] { 0xd2, 0xd4 })
    {
        var form = records.RuntimeFormKey(raw);
        var direct = FalloutDialogueTopic.Read(records, form);
        var retained = cache.Read(form);
        if (!ReferenceEquals(retained, cache.Read(form)) || direct.Infos.Count != retained.Infos.Count)
            throw new InvalidDataException("Owned NPC topic cache lost reuse or source INFO count.");
        for (var index = 0; index < direct.Infos.Count; index++)
        {
            var first = direct.Infos[index];
            var second = retained.Infos[index];
            if (first.Record.FormKey != second.Record.FormKey || first.Quest != second.Quest ||
                first.Flags != second.Flags || first.Flags2 != second.Flags2 || first.Type != second.Type ||
                first.BeginScript != second.BeginScript || first.EndScript != second.EndScript ||
                !first.Choices.SequenceEqual(second.Choices) || first.Conditions.Count != second.Conditions.Count ||
                !first.Conditions.Zip(second.Conditions).All(pair => pair.First.AsSpan().SequenceEqual(pair.Second)) ||
                !first.Responses.Select(response => response.Number).SequenceEqual(second.Responses.Select(response => response.Number)))
                throw new InvalidDataException("Owned NPC topic cache differs from the direct source declaration.");
            count++;
        }
    }
    Console.WriteLine($"OPENNV_OWNED_NPC_TOPIC_CACHE_PASS topics=2 infos={count} ordered=true selectedSourceFields=true repeatedIdentity=true selectionAndGameplay=unverified");
    return;
}

if (args is ["--caravan-source-contracts"])
{
    CaravanSourceContracts.Run();
    return;
}
if (args is ["--owned-caravan-command", var caravanExecutable])
{
    var parameters = FalloutExecutableStringTable.ReadCaravanCommandParameters(caravanExecutable);
    var notice = FalloutExecutableStringTable.ReadCaravanMinimumNotice(caravanExecutable);
    Console.WriteLine($"OPENNV_CARAVAN_COMMAND_DECLARATION_PASS count={parameters.Count} deck=true aiType=true betPercentage=true noticeSetting={notice.Setting} noticeSeconds={notice.Seconds:R} sourceIcon=true sound={notice.SoundEditorId} execution=unverified");
    return;
}
if (args is ["--owned-caravan-legacy-save", var caravanGame, var caravanSave])
{
    OwnedCaravanSaveProbe.Run(caravanGame, caravanSave);
    return;
}
if (args is ["--owned-caravan-item-event", var caravanItemGame])
{
    OwnedCaravanItemEventProbe.Run(caravanItemGame);
    return;
}
if (args is ["--owned-caravan-notice", var caravanNoticeGame])
{
    OwnedCaravanNoticeProbe.Run(caravanNoticeGame);
    return;
}
if (args is ["--owned-caravan-match-restore", var caravanMatchGame])
{
    OwnedCaravanMatchRestoreProbe.Run(caravanMatchGame);
    return;
}
if (args is ["--owned-caravan-placed-pickup", var caravanPlacedGame])
{
    OwnedCaravanPlacedPickupProbe.Run(caravanPlacedGame);
    return;
}
if (args is ["--stage-inventory-contracts"])
{
    StageAndInventoryContracts.Run();
    return;
}

if (args is ["--owned-info-script", var infoRoot, var infoId])
{
    RuntimeLiveContentSource.Configure(infoRoot, RuntimeLiveContentSource.FalloutNewVegasGame);
    using var content = RuntimeLiveContentSource.Current!;
    using var records = FalloutPluginStack.Load(content.PluginSources);
    var form = new FalloutFormKey("FalloutNV.esm", Convert.ToUInt32(infoId, 16));
    var info = FalloutDialogueTopic.Decode(records.GetEffective(form));
    Console.WriteLine($"INFO={form} QUEST={info.Quest} FLAGS={info.Flags} FLAGS2={info.Flags2}");
    Console.WriteLine("BEGIN:\n" + info.BeginScript + "\nEND:\n" + info.EndScript);
    return;
}

if (args is ["--owned-idle-static-object", var idleObjectRoot])
{
    AnimationResourceContracts.RunOwnedIdleStaticObject(idleObjectRoot);
    return;
}

if (args is ["--audit-food-order", var foodOrderRoot])
{
    OwnedIngestibleProbe.RunActorInventory(foodOrderRoot, 0x157c8f, validateTraversal: true);
    return;
}
if (args is ["--owned-actor-food-source", var actorFoodRoot])
{
    OwnedIngestibleProbe.RunActorInventory(actorFoodRoot);
    return;
}

if (args is ["--owned-missing-sandbox-base", var missingBaseRoot])
{
    OwnedScriptCombatProbe.FindMissingBases(missingBaseRoot);
    return;
}

if (args is ["--owned-script-combat", var combatRoot])
{
    OwnedScriptCombatProbe.Run(combatRoot);
    return;
}

if (args is ["--destruction-contracts"])
{
    DestructionContracts.Run();
    Console.WriteLine("OPENNV_DESTRUCTION_CONTRACT_PASS sourceDamage=true queryOrdinal=true equality=true cold=true");
    return;
}

if (args is ["--reference-instance-cache"])
{
    ReferenceInstanceCacheContracts.Run();
    return;
}

if (args is ["--tutorial-actor-query-contracts"])
{
    TutorialActorQueryContracts.Run();
    return;
}

if (args is ["--owned-tutorial-queries", var tutorialRoot])
{
    OwnedTutorialProbe.Run(tutorialRoot);
    return;
}

if (args is ["--quest-menu-contracts"])
{
    QuestMenuContracts.Run();
    return;
}

if (args is ["--remove-note-receiver-contracts", .. var removalReceiverExecutor])
{
    QuestStateQueryContracts.RunRemoveNoteReceivers(removalReceiverExecutor.SingleOrDefault());
    return;
}

if (args is ["--note-query-receiver-contracts", .. var queryReceiverExecutor])
{
    QuestStateQueryContracts.RunNoteQueryReceivers(queryReceiverExecutor.SingleOrDefault());
    return;
}

if (args is ["--owned-prefixed-remove-note", var prefixedRemovalGame])
{
    OwnedPrefixedRemoveNoteActivationProbe.Run(prefixedRemovalGame);
    return;
}

if (args is ["--note-receiver-contracts", .. var receiverExecutor])
{
    QuestStateQueryContracts.RunNoteReceivers(receiverExecutor.SingleOrDefault());
    return;
}

if (args is ["--owned-prefixed-note", var prefixedNoteGame])
{
    OwnedPrefixedNoteActivationProbe.Run(prefixedNoteGame);
    return;
}

if (args is ["--remove-note-contracts", .. var removalExecutor])
{
    QuestStateQueryContracts.RunNoteRemoval(removalExecutor.SingleOrDefault());
    return;
}

if (args is ["--owned-player-note-queries", var ownedNoteGame])
{
    QuestStateQueryContracts.RunOwnedNotes(ownedNoteGame);
    return;
}

if (args is ["--player-note-query-contracts"])
{
    QuestStateQueryContracts.RunNotes();
    return;
}

if (args is ["--player-note-query-contracts", var noteExecutor] && noteExecutor is "fallback" or "shared")
{
    QuestStateQueryContracts.RunNotes(noteExecutor);
    return;
}

if (args is ["--player-note-membership-contracts"])
{
    PlayerNoteMembershipContracts.Run();
    return;
}

if (args is ["--objective-query-contracts"])
{
    QuestStateQueryContracts.RunObjective();
    return;
}

if (args is ["--objective-query-contracts", var objectiveExecutor] && objectiveExecutor is "fallback" or "shared")
{
    QuestStateQueryContracts.RunObjective(objectiveExecutor);
    return;
}

if (args is ["--quest-state-query-contracts"])
{
    QuestStateQueryContracts.Run();
    return;
}

if (args is ["--quest-state-query-contracts", var selectedQuestQuery] && selectedQuestQuery is "GetQuestRunning" or "GetQuestCompleted")
{
    QuestStateQueryContracts.Run(selectedQuestQuery);
    return;
}

if (args is ["--owned-quest-state-queries", var questQueryGame])
{
    QuestStateQueryContracts.RunOwned(questQueryGame);
    return;
}

if (args is ["--owned-quest-state-query-prefix", var questQueryPrefixGame])
{
    QuestStateQueryContracts.RunOwned(questQueryPrefixGame, expectPrefixFailure: true);
    return;
}

if (args is ["--owned-generator-activation", var generatorGame])
{
    OwnedGeneratorActivationProbe.Run(generatorGame);
    return;
}

if (args is ["--empty-info-result-contracts"])
{
    EmptyDialogueResultContracts.Run();
    return;
}

if (args is ["--owned-empty-info-result", var emptyInfoGame])
{
    EmptyDialogueResultContracts.RunOwned(emptyInfoGame);
    return;
}

if (args is ["--terminal-zero-extent-contracts"])
{
    TerminalContracts.RunZeroExtent();
    return;
}

if (args is ["--owned-terminal-zero-extent", var zeroTerminalGame])
{
    TerminalContracts.RunOwnedZeroExtent(zeroTerminalGame);
    return;
}

if (args is ["--reputation-case-contracts", var reputationCase] && reputationCase is "restore" or "duplicates")
{
    ReputationContracts.RunCaseIdentity(reputationCase == "duplicates");
    return;
}

if (args is ["--owned-reputation-threshold", var thresholdGame, var thresholdSave])
{
    OwnedReputationProbe.Run(thresholdGame, thresholdSave, conditionFunction: 575);
    return;
}

if (args is ["--owned-reputation-percentage", var percentageGame, var percentageSave])
{
    OwnedReputationProbe.Run(percentageGame, percentageSave, conditionFunction: 574);
    return;
}

if (args is ["--owned-reputation-state", var reputationGame, var reputationSave])
{
    OwnedReputationProbe.Run(reputationGame, reputationSave);
    return;
}

if (args is ["--reputation-threshold-contracts"])
{
    ReputationConditionContracts.RunThreshold();
    return;
}

if (args is ["--reputation-percentage-contracts"])
{
    ReputationConditionContracts.RunPercentage();
    ReputationConditionContracts.RunThreshold();
    return;
}

if (args is ["--reputation-condition-contracts"])
{
    ReputationConditionContracts.Run();
    ReputationConditionContracts.RunPercentage();
    ReputationConditionContracts.RunThreshold();
    return;
}

if (args is ["--reputation-contracts"])
{
    ReputationContracts.Run();
    ReputationConditionContracts.Run();
    ReputationConditionContracts.RunPercentage();
    ReputationConditionContracts.RunThreshold();
    return;
}

if (args is ["--owned-terminal-hack-state", var terminalStateGame, var terminalStateSave])
{
    OwnedTerminalHackStateProbe.Run(terminalStateGame, terminalStateSave);
    return;
}

if (args is ["--owned-reference-owner", var ownerGame, var ownerSave])
{
    OwnedReferenceOwnerProbe.Run(ownerGame, ownerSave);
    return;
}

if (args is ["--owned-hacking-process", var hackingProcessData])
{
    OwnedHackingProbe.RunProcess(hackingProcessData);
    return;
}

if (args is ["--owned-hacking-allowance", var hackingAllowanceData])
{
    OwnedHackingProbe.RunAllowance(hackingAllowanceData);
    return;
}

if (args is ["--faction-relation-contracts"])
{
    FactionRelationContracts.Run();
    return;
}

if (args is ["--owned-faction-arbitration", var factionData, var factionSave, var factionCandidate, var factionVictim])
{
    OwnedFactionArbitrationProbe.Run(factionData, factionSave, factionCandidate, factionVictim);
    return;
}

if (args is ["--owned-campfire-events", var campfireEventData, var campfireEventSave])
{
    OwnedCampfireBranchProbe.RunEvents(campfireEventData, campfireEventSave);
    return;
}

if (args is ["--owned-campfire-branches", var campfireData])
{
    OwnedCampfireBranchProbe.Run(campfireData);
    return;
}

if (args is ["--else-payload-contracts"])
{
    ElsePayloadContracts.Run();
    return;
}

if (args is ["--owned-strip-gate-activation", var stripGateData, var stripGate, var stripGateActor])
{
    OwnedStripGateActivationProbe.Run(stripGateData, stripGate, stripGateActor);
    return;
}

if (args is ["--audit-owned-sandbox-equipment", var sandboxEquipmentData])
{
    OwnedSandboxEquipmentProbe.Run(sandboxEquipmentData);
    return;
}
if (args is ["--audit-owned-location-inventory", var locationData, var locationOutput])
{
    OwnedLocationInventoryProbe.Run(locationData, locationOutput);
    return;
}
if (args is ["--audit-owned-location-inventory-vanilla", var vanillaLocationData, var vanillaLocationOutput])
{
    RuntimeLiveContentSource.Configure(vanillaLocationData, RuntimeLiveContentSource.FalloutNewVegasGame,
        activePlugins: RuntimeLiveContentSource.ResolveVanillaPlugins(vanillaLocationData), includeImplicitPlugins: false);
    using var locationContent = RuntimeLiveContentSource.Current!;
    OwnedLocationInventoryProbe.Run(vanillaLocationData, vanillaLocationOutput);
    return;
}

if (args is ["--audit-linked-door-source-lock", var lockData, var firstDoor, var secondDoor])
{
    OwnedLinkedDoorLockProbe.Run(lockData, Convert.ToUInt32(firstDoor, 16), Convert.ToUInt32(secondDoor, 16));
    return;
}

if (args is ["--grab-event-contracts"])
{
    ObjectPhysicsContracts.Run();
    GrabEventContracts.Run();
    return;
}

if (args is ["--follow-package-contracts"])
{
    FollowPackageContracts.Run();
    return;
}
if (args is ["--audit-accompany-package", var accompanyData])
{
    OwnedCompanionPackageProbe.RunAccompany(accompanyData);
    return;
}

if (args is ["--audit-objective-continuation", var objectiveData])
{
    OwnedObjectiveContinuationProbe.Run(objectiveData);
    return;
}

if (args is ["--movement-speed-contracts"])
{
    MovementSpeedContracts.Run();
    PlayerActorValueContracts.Run();
    return;
}
if (args is ["--audit-movement-speed", var movementData])
{
    MovementSpeedContracts.RunOwned(movementData);
    return;
}

if (args is ["--fast-travel-contracts"])
{
    FastTravelContracts.Run();
    return;
}
if (args is ["--audit-fast-travel", var travelData])
{
    FastTravelContracts.RunOwned(travelData);
    return;
}

if (args is ["--transient-explosion-contracts"])
{
    TransientExplosionContracts.Run();
    PlacedAtRuntimeContracts.Run();
    return;
}
if (args is ["--audit-transient-explosion", var explosionData])
{
    TransientExplosionContracts.RunOwned(explosionData);
    return;
}

if (args is ["--music-type-contracts"])
{
    MusicTypeContracts.Run();
    return;
}

if (args is ["--weather-command-contracts"])
{
    WeatherCommandContracts.Run();
    return;
}
if (args is ["--audit-weather-command", var weatherData])
{
    WeatherCommandContracts.RunOwned(weatherData);
    return;
}

if (args is ["--player-ability-supplement-contracts"])
{
    PlayerAbilitySupplementContracts.Run();
    return;
}

if (args is ["--audit-owned-player-ability", var abilityData, var abilitySpell])
{
    OwnedPlayerAbilityScriptProbe.Run(abilityData, abilitySpell);
    return;
}

if (args is ["--player-ability-script-contracts"])
{
    PlayerAbilityScriptContracts.Run();
    return;
}

if (args is ["--reference-access-contracts"])
{
    ReferenceAccessContracts.Run();
    ReferenceAccessContracts.LockpickContracts();
    return;
}

if (args is ["--game-time-command-contracts"])
{
    GameTimeCommandContracts.Run();
    return;
}
if (args.Length >= 7 && args[0] == "--audit-owned-game-time")
{
    OwnedGameTimeCommandProbe.Run(args[1], args[2], args[3], args[4], args[5], args[6], args[7..]);
    return;
}
if (args is ["--corpse-equipped-loot-contracts"])
{
    CorpseEquipmentContracts.Run(lootOnly: true);
    WeaponHandlingContracts.Run();
    InventoryCommandContracts.Run(projectLocal: true);
    return;
}
if (args is ["--manual-save-preparation-contracts"])
{
    ManualSaveQueueContracts.Run();
    StoppedPoseContracts.Run(savePreparationOnly: true);
    return;
}
if (args is ["--corpse-equipment-contracts"])
{
    CorpseEquipmentContracts.Run();
    WeaponHandlingContracts.Run();
    StoppedPoseContracts.Run(corpseRetirementOnly: true);
    return;
}
if (args is ["--finite-sound-completion-wait-contracts"])
{
    StoppedPoseContracts.Run(finiteCompletionOnly: true);
    return;
}
if (args is ["--activation-parent-contracts"])
{
    ActivationParentContracts.Run();
    return;
}
var directory = Path.Combine(Path.GetTempPath(), "opennv-reference-contract-" + Guid.NewGuid().ToString("N"));
if (args is ["--reward-xp-contracts"])
{
    RewardXpContracts.Run();
    return;
}
if (args.Length >= 6 && args[0] == "--audit-owned-reward-xp")
{
    var invariant = System.Globalization.CultureInfo.InvariantCulture;
    OwnedRewardXpProbe.Run(args[1], args[2], new(args[3], uint.Parse(args[4],
        System.Globalization.NumberStyles.HexNumber, invariant)), short.Parse(args[5], invariant), args[6..]);
    return;
}
if (args is ["--quest-stage-persistence-contracts"])
{
    QuestStagePersistenceContracts.Run();
    return;
}
if (args.Length >= 7 && args[0] == "--audit-owned-quest-stage-persistence")
{
    var invariant = System.Globalization.CultureInfo.InvariantCulture;
    OwnedQuestStagePersistenceProbe.Run(args[1], args[2], args[3], new(args[4],
        uint.Parse(args[5], System.Globalization.NumberStyles.HexNumber, invariant)), short.Parse(args[6], invariant), args[7..]);
    return;
}
if (args is ["--detection-speech-contracts"])
{
    SpeechCompletionContracts.Run();
    return;
}
if (args.Length >= 11 && args[0] == "--audit-owned-detection-speech")
{
    var invariant = System.Globalization.CultureInfo.InvariantCulture;
    uint Form(string value) => uint.Parse(value, System.Globalization.NumberStyles.HexNumber, invariant);
    OwnedDetectionSpeechProbe.Run(args[1], args[2], args[3], new(args[4], Form(args[5])),
        new(args[6], Form(args[7])), new(args[8], Form(args[9])), args[10], args[11..]);
    return;
}
if (args is ["--default-activation-contracts"])
{
    DefaultActivationContracts.Run();
    return;
}
if (args is ["--ingestible-contracts"])
{
    IngestibleContracts.Run();
    return;
}
if (args is ["--audit-ingestibles", var ingestibleRoot])
{
    OwnedIngestibleProbe.Run(ingestibleRoot);
    return;
}
if (args is ["--script-save-contracts"])
{
    ScriptManualSaveContracts.Run();
    HardcoreQueryContracts.Run();
    ActorAlertContracts.Run();
    return;
}
if (args.Length >= 7 && args[0] == "--audit-owned-script-save-source")
{
    var invariant = System.Globalization.CultureInfo.InvariantCulture;
    OwnedScriptSaveSourceProbe.Run(args[1], args[2], args[3],
        new(args[4], uint.Parse(args[5], System.Globalization.NumberStyles.HexNumber, invariant)),
        args[6], args[7..]);
    return;
}
if (args is ["--terminal-contracts"])
{
    TerminalContracts.Run();
    return;
}
if (args.Length >= 8 && args[0] == "--audit-owned-terminal")
{
    var invariant = System.Globalization.CultureInfo.InvariantCulture;
    var reference = new FalloutFormKey(args[4], uint.Parse(args[5],
        System.Globalization.NumberStyles.HexNumber, invariant));
    OwnedTerminalProbe.Run(args[1], args[2], args[3], reference,
        int.Parse(args[6], invariant), args[7], args[8..]);
    return;
}
if (args is ["--attack-variant-contracts"])
{
    AnimationResourceContracts.Run();
    AttackVariantContracts.Run();
    return;
}
if (args is ["--stopped-pose-contracts"])
{
    StoppedPoseContracts.Run();
    return;
}
if (args is ["--sandbox-admission-contracts"])
{
    SandboxAdmissionFailureContracts.Run();
    return;
}
if (args is ["--reference-event-host-contracts"])
{
    ReferenceEventHostContracts.Run();
    return;
}
if (args is ["--hacking-contracts"])
{
    HackingContracts.Run();
    return;
}
if (args is ["--package-data-contracts"])
{
    IdleCollectionSourceContracts.Run();
    IdleMarkerReservationContracts.Run();
    SandboxIdleSelectionContracts.Run();
    PackageDataContracts.Run();
    EditorTravelContracts.Run();
    TravelContracts.Run();
    return;
}
if (args is ["--idle-transition-contracts"])
{
    IdleTransitionContracts.Run();
    return;
}
if (args.Length >= 9 && args[0] == "--audit-owned-package-data")
{
    var invariant = System.Globalization.CultureInfo.InvariantCulture;
    uint Form(string value) => uint.Parse(value, System.Globalization.NumberStyles.HexNumber, invariant);
    OwnedPackageDataProbe.Run(args[1], args[2], args[3], new(args[4], Form(args[5])),
        new(args[6], Form(args[7])), args[8], args[9..]);
    return;
}
if (args is ["--speech-completion-contracts"])
{
    SpeechCompletionContracts.Run();
    SayToContracts.Run();
    return;
}
if (args.Length >= 15 && args[0] == "--audit-owned-speech-completion")
{
    var invariant = System.Globalization.CultureInfo.InvariantCulture;
    uint Form(string value) => uint.Parse(value, System.Globalization.NumberStyles.HexNumber, invariant);
    OwnedSpeechCompletionProbe.Run(args[1], args[2], args[3], new(args[4], Form(args[5])), args[6],
        new(args[7], Form(args[8])), args[9], double.Parse(args[10], invariant), double.Parse(args[11], invariant),
        new(args[12], Form(args[13])), args[14], args[15..]);
    return;
}
if (args is ["--escape-runtime-contracts"])
{
    FactionRelationContracts.Run();
    TravelContracts.Run();
    RadioConversationContracts.Run();
    PlayerScriptPackageContracts.Run();
    return;
}
if (args is ["--package-topic-contracts"])
{
    PackageEventContracts.Run();
    return;
}
if (args is ["--death-count-contracts"])
{
    ScriptDeathContracts.Run();
    StageConditionScopeContracts.Run();
    return;
}
if (args.Length >= 3 && args[0] == "--audit-ttw-escape-stage")
{
    OwnedEscapeStageProbe.Run(args[1], args[2], args[3..]);
    return;
}
if (args is ["--reference-package-event-contracts"])
{
    ReferencePackageEventContracts.Run();
    return;
}
if (args.Length >= 6 && args[0] == "--inspect-owned-stage")
{
    var setup = new FalloutModStackSelection([new(args[1], args[2], args[6..])]).Resolve(args[3]);
    RuntimeLiveContentSource.Configure(args[3], RuntimeLiveContentSource.FalloutNewVegasGame,
        setup.ContentRoots.Skip(1).ToArray(), setup.ActivePlugins, setup.Settings);
    try
    {
        using var records = FalloutPluginStack.Load(RuntimeLiveContentSource.Current!.PluginSources);
        var quest = FalloutDialogueTopic.Find(records, "QUST", args[4]);
        var stage = short.Parse(args[5], System.Globalization.CultureInfo.InvariantCulture);
        var fields = quest.ReadSubrecords().ToArray();
        var begin = Array.FindIndex(fields, field => field.Signature == "INDX" && field.Data.Length == 2 &&
            BinaryPrimitives.ReadInt16LittleEndian(field.Data.Span) == stage);
        if (begin < 0) throw new InvalidDataException("Requested source stage is absent.");
        var end = begin + 1;
        while (end < fields.Length && fields[end].Signature is not ("INDX" or "QOBJ")) ++end;
        Console.WriteLine(JsonSerializer.Serialize(new
        {
            quest = quest.FormKey,
            winner = quest.Plugin.Name,
            stage,
            sources = fields[(begin + 1)..end].Where(field => field.Signature == "SCTX")
                .Select(field => FalloutDialogueTopic.ScriptText(field.Data.Span)).ToArray()
        }));
    }
    finally { RuntimeLiveContentSource.Clear(); }
    return;
}
if (args is ["--script-sound-contracts"])
{
    ScriptSoundContracts.Run();
    ScriptContinuationContracts.Run();
    return;
}
if (args is ["--heading-query-contracts"])
{
    HeadingQueryContracts.Run();
    return;
}
if (args is ["--input-control-contracts"])
{
    InputControlContracts.Run();
    return;
}
if (args is ["--owned-mo2-startup", var startupGame, var startupProfile, .. var expectations])
{
    OwnedWorldspaceProbe.CheckProfile(startupGame, startupProfile, (records, source) =>
    {
        var installation = FalloutInstallationSettings.Read(source);
        var result = FalloutStartupScripts.Start(records);
        Console.WriteLine($"OPENNV_STARTUP files={result.Files} writes={result.Writes} missing={result.MissingSettings} stats={result.ExtraMiscStats.Count}");
        if (result.Files == 0 || result.MissingSettings != 0 || expectations.Length == 0)
            throw new InvalidDataException("Startup audit requires scripts, resolved settings and independent expectations.");
        foreach (var expected in expectations)
        {
            var pair = expected.Split('=', 2);
            var number = float.Parse(pair[1], System.Globalization.CultureInfo.InvariantCulture);
            var parts = pair[0].Split(':', 2);
            if (records.IniSettings.Written(pair[0]) is not { } write || write.Number != number ||
                records.IniSettings.Read(pair[0]) != number ||
                (write.Declaration.Kind == 'b' ? installation.Boolean(parts[1], parts[0]) != (number != 0)
                                              : installation.Number(pair[0]) != number))
                throw new InvalidDataException($"Startup setting diverged: {pair[0]}.");
        }
        using var reopened = FalloutPluginStack.Load(source.PluginSources);
        var setting = expectations[0].Split('=', 2)[0];
        if (!records.IniSettings.Set(setting, 0) || !ReferenceEquals(result, FalloutStartupScripts.Start(reopened)) ||
            reopened.IniSettings.Read(setting) != 0)
            throw new InvalidDataException("Reopening a stack lost runtime changes or replayed startup.");
        Console.WriteLine($"OPENNV_STARTUP_PASS verified={expectations.Length} reopened=true campaign=false");
    });
    return;
}
if (args is ["--owned-mo2-input", var inputGameRoot, var inputProfile])
{
    OwnedWorldspaceProbe.CheckProfile(inputGameRoot, inputProfile, OwnedInputProbe.Check);
    return;
}
if (args is ["--owned-mo2-worldspace", var gameRoot, var profileDirectory])
{
    OwnedWorldspaceProbe.RunProfile(gameRoot, profileDirectory);
    return;
}
if (args is ["--owned-worldspace", var dataRoot, .. var stackNames])
{
    OwnedWorldspaceProbe.Run(dataRoot, stackNames);
    return;
}
if (args is ["--cell-query-contracts"])
{
    CellQueryContracts.Run();
    return;
}
if (args.Length >= 3 && args[0] == "--audit-ttw-cell-query")
{
    OwnedCellQueryProbe.Run(args[1], args[2], args[3..]);
    return;
}
if (args is ["--encounter-zone-contracts"])
{
    EncounterZoneContracts.Run();
    return;
}
if (args.Length >= 3 && args[0] == "--audit-ttw-photo-heading")
{
    OwnedHeadingProbe.Run(args[1], args[2], args[3..]);
    return;
}
if (args is ["--weapon-sight-contracts"])
{
    WeaponFiringContracts.Run();
    return;
}
if (args.Length >= 3 && args[0] == "--audit-ttw-weapon-sight")
{
    OwnedWeaponSightProbe.Run(args[1], args[2], args[3..]);
    return;
}
if (args.Length >= 3 && args[0] == "--audit-ttw-weapon-hit")
{
    OwnedWeaponHitProbe.Run(args[1], args[2], args[3..]);
    return;
}
if (args is ["--reference-hit-contracts"])
{
    ReferenceHitContracts.Run();
    return;
}
if (args.Length >= 3 && args[0] == "--audit-ttw-dialogue-distance")
{
    OwnedDialogueDistanceProbe.Run(args[1], args[2], args[3..]);
    return;
}
if (args.Length >= 3 && args[0] == "--audit-ttw-talked-to-player")
{
    OwnedTalkedToPlayerProbe.Run(args[1], args[2], args[3..]);
    return;
}
if (args is ["--dialogue-spatial-contracts"])
{
    DialogueSpatialContracts.Run();
    return;
}
if (args is ["--dialogue-death-contracts"])
{
    DialogueSpatialContracts.Run();
    ActorDamageContracts.Run();
    return;
}
if (args is ["--audit-dialogue-death", var deathData])
{
    OwnedDialogueDeathProbe.Run(deathData);
    return;
}
if (args.Length >= 3 && args[0] == "--audit-ttw-dialogue-form-list")
{
    OwnedDialogueFormListProbe.Run(args[1], args[2], args[3..]);
    return;
}
if (args.Length >= 8 && args[0] == "--audit-reference-door")
{
    OwnedReferenceDoorProbe.Run(args[1], args[2], args[3], args[4], args[5],
        short.Parse(args[6], System.Globalization.CultureInfo.InvariantCulture),
        short.Parse(args[7], System.Globalization.CultureInfo.InvariantCulture), args[8..]);
    return;
}
if (args is ["--travel-contracts"])
{
    TravelContracts.Run();
    return;
}
if (args is ["--audit-current-location-travel", var currentLocationData])
{
    TravelContracts.RunOwnedCurrentLocation(currentLocationData);
    return;
}
if (args is ["--audit-editor-travel-portal", var editorPortalData])
{
    TravelContracts.RunOwnedEditorPortal(editorPortalData);
    return;
}
if (args is ["--audit-dialogue-editor-region", var dialogueEditorData])
{
    TravelContracts.RunOwnedDialogueEditorRegion(dialogueEditorData);
    return;
}
if (args is ["--furniture-contracts"])
{
    FurnitureContracts.Run();
    return;
}
if (args is ["--audit-eat", var eatData])
{
    OwnedEatProbe.Run(eatData);
    return;
}
if (args is ["--audit-sleep", var sleepData])
{
    OwnedSleepProbe.Run(sleepData);
    return;
}
if (args is ["--shared-condition-contracts"])
{
    SharedConditionContracts.Run();
    return;
}
if (args is ["--audit-mutable-script-state", var mutableScriptRoot])
{
    OwnedMutableScriptStateProbe.Run(mutableScriptRoot);
    return;
}
if (args is ["--audit-last-idle", var lastIdleData])
{
    OwnedLastIdleProbe.Run(lastIdleData);
    return;
}
if (args is ["--player-tag-skill-contracts"])
{
    PlayerTagSkillContracts.Run();
    return;
}
if (args.Length >= 3 && args[0] == "--audit-ttw-player-tag-skills")
{
    OwnedPlayerTagSkillsProbe.Ttw(args[1], args[2], args[3..]);
    return;
}
if (args.Length >= 3 && args[0] == "--audit-ttw-furniture")
{
    OwnedFurnitureProbe.Ttw(args[1], args[2], args[3..]);
    return;
}
if (args is ["--inventory-query-contracts"])
{
    InventoryQueryContracts.Run();
    return;
}
if (args is ["--audit-fnv-bottle-weapons", var bottleData])
{
    OwnedBottleWeaponProbe.Run(bottleData);
    return;
}
if (args.Length >= 6 && args[0] == "--audit-dialogue-inventory")
{
    OwnedDialogueInventoryProbe.Run(args[1], args[2], args[3], args[4], args[5], args[6..]);
    return;
}
if (args is ["--vampire-contracts"])
{
    VampireQueryContracts.Run();
    return;
}
if (args.Length >= 6 && args[0] == "--audit-vampire-query")
{
    OwnedVampireQueryProbe.Run(args[1], args[2], args[3], args[4], args[5], args[6..]);
    return;
}
if (args is ["--conversation-contracts"])
{
    ConversationContracts.Run();
    ConversationSpeakerAdmissionContracts.Run();
    return;
}
if (args.Length >= 3 && args[0] == "--audit-ttw-immediate-dialogue")
{
    OwnedScriptedTopicSelectionProbe.ImmediateTtw(args[1], args[2], args[3..]);
    return;
}
if (args.Length >= 10 && args[0] == "--audit-scripted-topic")
{
    OwnedScriptedTopicSelectionProbe.Run(args[1], args[2], args[3], args[4], args[5], args[6],
        short.Parse(args[7], System.Globalization.CultureInfo.InvariantCulture), args[8], args[9], args[10..]);
    return;
}
if (args.Length >= 8 && args[0] == "--audit-talking-activator")
{
    OwnedTalkingActivatorProbe.Run(args[1], args[2], args[3], args[4],
        short.Parse(args[5], System.Globalization.CultureInfo.InvariantCulture), args[6], args[7], args[8..]);
    return;
}
if (args.Length >= 5 && args[0] == "--audit-dialogue-response-layout")
{
    OwnedDialogueResponseLayoutProbe.Run(args[1], args[2], args[3], args[4], args[5..]);
    return;
}
if (args is ["--radio-contracts"])
{
    RadioContracts.Run();
    return;
}
if (args.Length >= 2 && args[0] == "--audit-radio-hud")
{
    RadioHudDeclarationContracts.Run();
    OwnedRadioHudProbe.Run(args[1], args[2..]);
    return;
}
if (args.Length >= 5 && args[0] == "--audit-radio-refresh")
{
    OwnedRadioProbe.Run(args[1], args[2], args[3], args[4], args[5..]);
    return;
}
if (args.Length >= 6 && args[0] == "--audit-radio-off")
{
    OwnedRadioOffProbe.Run(args[1], args[2], args[3], args[4], short.Parse(args[5], System.Globalization.CultureInfo.InvariantCulture), args[6..]);
    return;
}
if (args.Length >= 6 && args[0] == "--audit-radio-broadcast")
{
    OwnedRadioBroadcastProbe.Run(args[1], args[2], args[3], args[4], short.Parse(args[5], System.Globalization.CultureInfo.InvariantCulture), args[6..]);
    return;
}
if (args.Length >= 6 && args[0] == "--audit-player-reset")
{
    OwnedPlayerResetProbe.Run(args[1], args[2], args[3], args[4], short.Parse(args[5], System.Globalization.CultureInfo.InvariantCulture), args[6..]);
    return;
}
if (args is ["--reference-identity-contracts"])
{
    ActorSourceContracts.Run();
    return;
}
if (args.Length >= 6 && args[0] == "--audit-dialogue-identity")
{
    OwnedDialogueIdentityProbe.Run(args[1], args[2], args[3], args[4], args[5], args[6..]);
    return;
}
if (args.Length >= 6 && args[0] == "--audit-dialogue-packages")
{
    OwnedDialoguePackageQueryProbe.Run(args[1], args[2], args[3], args[4], args[5], args[6..]);
    return;
}
if (args.Length >= 3 && args[0] == "--audit-ttw-package-activation")
{
    OwnedDialoguePackageQueryProbe.TtwActivation(args[1], args[2], args[3..]);
    return;
}
if (args is ["--challenge-contracts"])
{
    ChallengeContracts.Run();
    return;
}
if (args.Length >= 5 && args[0] == "--audit-challenges")
{
    OwnedChallengeProbe.Run(args[1], args[2], args[3], args[4], args[5..]);
    return;
}
if (args is ["--casino-contracts"])
{
    CasinoContracts.Run();
    return;
}
if (args.Length >= 3 && args[0] == "--audit-casinos")
{
    RuntimeLiveContentSource.Configure(args[1], RuntimeLiveContentSource.FalloutNewVegasGame, [], args[2..]);
    using var records = FalloutPluginStack.Load(RuntimeLiveContentSource.Current!.PluginSources);
    CasinoContracts.Owned(records, RuntimeLiveContentSource.Current!);
    return;
}
if (args is ["--age-race-contracts"])
{
    AgeRaceContracts.Run();
    ActorAppearanceContracts.Run();
    return;
}
if (args.Length >= 5 && args[0] == "--audit-age-race")
{
    OwnedAgeRaceProbe.Run(args[1], args[2], args[3], args[4], args[5..]);
    return;
}
if (args is ["--escort-contracts"])
{
    EscortContracts.Run();
    return;
}
if (args is ["--editor-travel-contracts"])
{
    EditorTravelContracts.Run();
    return;
}
if (args.Length == 1 && args[0] == "--quest-update-contracts")
{
    QuestUpdateContracts.Run();
    return;
}
if (args is ["--quest-object-contracts"])
{
    QuestObjectContracts.Run();
    return;
}
if (args.Length >= 7 && args[0] == "--audit-quest-object")
{
    OwnedQuestObjectProbe.Run(args[1], args[2], args[3], args[4], short.Parse(args[5], System.Globalization.CultureInfo.InvariantCulture), args[6..]);
    return;
}
if (args is ["--inventory-command-contracts"])
{
    InventoryCommandContracts.Run();
    return;
}
if (args is ["--inventory-command-contracts", var inventorySourceRoot])
{
    InventoryCommandContracts.Run();
    InventoryCommandContracts.RunOwnedWeaponHitScripts(inventorySourceRoot);
    return;
}
if (args is ["--animation-resource-contracts"])
{
    AnimationResourceContracts.Run();
    AttackVariantContracts.Run();
    return;
}
if (args is ["--audit-creature-weapon-bindings", var creatureWeaponData])
{
    AnimationResourceContracts.RunOwnedCreatureWeapon(creatureWeaponData);
    return;
}
if (args is ["--audit-player-start-inventory", var inventoryRoot])
{
    OwnedInventoryProbe.Run(inventoryRoot);
    return;
}
if (args is ["--audit-weapon-magazine-transfer", var transferRoot, var transferGame])
{
    OwnedInventoryProbe.RunWeaponTransfer(transferRoot, transferGame);
    return;
}
if (args.Length >= 6 && args[0] == "--audit-inventory-commands")
{
    OwnedInventoryCommandProbe.Run(args[1], args[2], args[3], args[4], short.Parse(args[5], System.Globalization.CultureInfo.InvariantCulture), args[6..]);
    return;
}
if (args.Length >= 5 && args[0] == "--audit-quest-updates")
{
    OwnedQuestUpdateProbe.Run(args[1], args[2], args[3], args[4], args[5..]);
    return;
}
if (args.Length >= 5 && args[0] == "--audit-reference-access")
{
    OwnedReferenceAccessProbe.Run(args[1], args[2], args[3], args[4], args[5..]);
    return;
}
if (args.Length >= 4 && args[0] == "--audit-terminal-access")
{
    OwnedTerminalAccessProbe.Run(args[1], args[2], args[3], args[4..]);
    return;
}
if (args.Length >= 8 && args[0] == "--audit-linked-door-access")
{
    OwnedLinkedDoorAccessProbe.Run(args[1], args[2], args[3], args[4],
        uint.Parse(args[5], System.Globalization.NumberStyles.HexNumber, System.Globalization.CultureInfo.InvariantCulture),
        args[6], uint.Parse(args[7], System.Globalization.NumberStyles.HexNumber, System.Globalization.CultureInfo.InvariantCulture), args[8..]);
    return;
}
if (args is ["--reference-access-contracts"])
{
    ReferenceAccessContracts.Run();
    return;
}
if (args.Length == 1 && args[0] == "--player-actor-value-contracts")
{
    PlayerActorValueContracts.Run();
    return;
}
if (args.Length >= 5 && args[0] == "--audit-player-actor-values")
{
    OwnedPlayerActorValueProbe.Run(args[1], args[2], args[3], args[4], args[5..]);
    return;
}
if (args.Length >= 5 && args[0] == "--audit-player-moves")
{
    OwnedPlayerMoveProbe.Run(args[1], args[2], args[3], args[4], args[5..]);
    return;
}
if (args.Length >= 5 && args[0] == "--audit-loading-screens")
{
    OwnedLoadingScreenProbe.Run(args[1], args[2], args[3], args[4], args[5..]);
    return;
}
if (args.Length >= 5 && args[0] == "--audit-character-generation")
{
    OwnedCharacterGenerationProbe.Run(args[1], args[2], args[3], args[4], args[5..]);
    return;
}
if (args.Length >= 5 && args[0] == "--audit-numeric-settings")
{
    OwnedNumericGameSettingProbe.Run(args[1], args[2], args[3], args[4], args[5..]);
    return;
}
MusicTypeContracts.Run();
TransientExplosionContracts.Run();
MovementSpeedContracts.Run();
FastTravelContracts.Run();
Directory.CreateDirectory(directory);
try
{
    File.WriteAllBytes(Path.Combine(directory, "Base.esm"), Header()
        .Concat(Script(1)).Concat(Record("SCPT", 0x501, Local(1, "shared")))
        .Concat(Record("SCPT", 0x502, Local(1, "count"), Local(1, "conflictingName")))
        .Concat(Record("SCPT", 0x504, Local(7, "counter", 1, 0xA5), Local(7, "counter", 1, 0x5A)))
        .Concat(Record("SCPT", 0x505, Local(7, "counter", 1), Local(7, "counter", 0)))
        .Concat(Record("SCPT", 0x506, Local(7, "counter"), Local(8, "counter")))
        .Concat(Record("SCPT", 0x507, Local(1, "owner"), Field("SCTX", Text(
            "ref owner\nreference Owner\nbegin GameMode\nset owner to unsupported[index]\nend"))))
        .Concat(Record("SCPT", 0x508, Local(1, "owner"), Field("SCTX", Text("ref owner\nshort owner"))))
        .Concat(Record("SCPT", 0x509, Local(1, "1stFloor"), Local(2, "enabled"), Field("SCTX", Text(
            "int 1stFloor\nshort enabled // trailing author note [unparsed]"))))
        .Concat(Record("SCPT", 0x50a, Local(1, "counter"), Local(2, "owner"), Local(3, "text"), Local(4, "values"),
            Field("SCTX", Text("short counter]\nref owner]\nstring_var text]\narray_var values]"))))
        .Concat(Record("SCPT", 0x50b, Local(1, "counter"), Field("SCTX", Text("short counterSuffix]"))))
        .Concat(Record("SCPT", 0x50c, Local(1, "owner"), Field("SCTX", Text("ref owner]\nshort owner]"))))
        .Concat(Record("SCPT", 0x50d, Local(1, "counter"), Field("SCTX", Text("short ]"))))
        .Concat(Record("SCPT", 0x503, Field("SCTX", Text("begin OnActivate\nend"))))
        .Concat(Record("SCPT", 0x520, Local(1, "count"), Local(2, "timer"), Field("SCTX", Text(
            "begin GameMode\nif GetDisabled == 0\nset count to GetCurrentTime\nset timer to timer + 1\nendif\nend"))))
        .Concat(Record("SCPT", 0x521, Local(1, "count"), Local(2, "timer"), Field("SCTX", Text(
            "begin GameMode\nset timer to timer + 1\nset count to GetCurrentTime\nend"))))
        .Concat(Record("SCPT", 0x522, Local(1, "count"), Local(2, "timer"), Field("SCTX", Text(
            "begin OnLoad\nset count to GetRandomPercent\nset timer to timer + 1\nend"))))
        .Concat(Record("SCPT", 0x523, Local(1, "count"), Local(2, "timer"), Local(3, "failure"), Field("SCTX", Text(
            "begin OnActivate\nset count to count + 1\nend\nbegin GameMode\nset timer to 10\nend\n" +
            "begin OnActivate\nif failure == 1\nMissingOperation\nendif\nset count to count + 1\nend\n" +
            "begin OnLoad\nset timer to 20\nend\n" +
            "begin OnGrab\nset count to count + 10\nend\n" +
            "begin OnRelease\nset timer to timer + 100\nend"))))
        .Concat(Explosion(0xA00, flags: 0x12, damage: 28, radius: 256))
        .Concat(Explosion(0xA01, flags: 0x80, damage: 4, radius: 32))
        .Concat(Explosion(0xA02, flags: 0, damage: 4, radius: 32, force: 5))
        .Concat(Record("EXPL", 0xA03, Field("DATA", new byte[48])))
        .Concat(Explosion(0xA04, flags: 0x04, damage: 4, radius: 32))
        .Concat(Explosion(0xA05, flags: 0x08, damage: 4, radius: 32))
        .Concat(Explosion(0xA06, flags: 0x20, damage: 4, radius: 32))
        .Concat(Explosion(0xA07, flags: 0x40, damage: 4, radius: 32))
        .Concat(Explosion(0xA08, flags: 0x02, damage: 4, radius: 32))
        .Concat(Record("QUST", 0x600, Field("EDID", Text("TestQuest")), Field("SCRI", BitConverter.GetBytes(0x501u))))
        .Concat(Record("ACTI", 0x700, Field("EDID", Text("ModelLessActivator")), Field("SCRI", BitConverter.GetBytes(0x500u))))
        .Concat(Record("ACTI", 0x701, Field("SCRI", BitConverter.GetBytes(0x503u))))
        .Concat(Record("DOOR", 0x702))
        .Concat(Record("ACTI", 0x720, Field("SCRI", BitConverter.GetBytes(0x520u))))
        .Concat(Record("ACTI", 0x721, Field("SCRI", BitConverter.GetBytes(0x521u))))
        .Concat(Record("ACTI", 0x722, Field("SCRI", BitConverter.GetBytes(0x522u))))
        .Concat(Record("ACTI", 0x723, Field("SCRI", BitConverter.GetBytes(0x523u))))
        .Concat(Cell(0x803, Reference(0x920, "ReadBeforeMutation", 0x720), Reference(0x921, "EffectBeforeRead", 0x721),
            Reference(0x922, "RandomRead", 0x722)))
        .Concat(Cell(0x805, Reference(0x923, "ActivationObservation", 0x723)))
        .Concat(Cell(0x800, Reference(0x900, "FirstREF"), Reference(0x901, "SecondREF")))
        .Concat(Cell(0x801, Reference(0x902, "PeerREF")))
        .Concat(Record("CELL", 0x804, Field("DATA", [0]), Field("XCLC", new byte[8])))
        .Concat(Cell(0x802, Reference(0x903, "EmptyActivationREF", 0x701), Reference(0x904, "PlainDoorREF", 0x702),
            EnableChild(0x905, 0x904, 1), EnableChild(0x906, 0x905, 2), EnableChild(0x907, 0x908, 0), EnableChild(0x908, 0x907, 0))).ToArray());
    File.WriteAllBytes(Path.Combine(directory, "Patch.esp"), Header("Base.esm").Concat(Script(2)).ToArray());
    using var records = FalloutPluginStack.Load(directory, ["Base.esm", "Patch.esp"]);
    GrabEventContracts.VerifyDispatch(records, FalloutCellSceneReader.Read(records, Key(0x805)));
    using (var activationWorld = new FalloutReferenceWorld(records))
    {
        activationWorld.LoadCell(FalloutCellSceneReader.Read(records, Key(0x805)));
        var executor = new FalloutReferenceScripts(records, activationWorld, new(records),
            new((_, _) => false, _ => throw new InvalidDataException("Unexpected observation fixture effect.")));
        var instance = activationWorld.Get(Key(0x923));
        var observations = new List<string>();
        IReadOnlyList<FalloutReferenceScriptEventResult> ObserveActivation() => executor.DispatchFrame(Key(0x923),
            [new("OnLoad"), new("GameMode"), new("OnActivate", Key(0x14))], 0,
            () => observations.Add($"begin:{instance.Read(1)}:{instance.Read(2)}"),
            () => observations.Add($"end:{instance.Read(1)}:{instance.Read(2)}"));
        var result = ObserveActivation();
        Require(result.All(value => value.Error is null) && observations.SequenceEqual(new[] { "begin:0:0", "end:1:0", "begin:1:10", "end:2:10" }) &&
            instance.Read(2) == 20, "Activation observation included another source event or changed source block order.");
        observations.Clear();
        instance.Write(3, 1);
        result = ObserveActivation();
        Require(result.Any(value => value.Error is not null) && observations.SequenceEqual(new[] { "begin:2:20", "end:3:20", "begin:3:10" }),
            "Failed activation block produced a successful end observation or lost its retained prefix.");
    }
    CellReviewContracts.Run(records);
    ExplosionContracts.Run(records);
    Require(FalloutScriptLocals.Read(records.GetEffective(Key(0x502))) is { Count: 2 } shared && shared["count"] == shared["conflictingName"], "Two names for one slot were refused or parted.");
    var paddedLocals = FalloutScriptLocals.Read(records.GetEffective(Key(0x504)));
    Require(paddedLocals.Count == 1 && paddedLocals["COUNTER"] == 7, "Unused compiler padding changed local slot identity.");
    Reject(() => FalloutScriptLocals.Read(records.GetEffective(Key(0x505))));
    Reject(() => FalloutScriptLocals.Read(records.GetEffective(Key(0x506))));
    Reject(() => FalloutScriptLocals.Read(records.GetEffective(Key(0x508))));
    Require(FalloutScriptLocals.ReadDeclarations(records.GetEffective(Key(0x509))).Count == 2,
        "Compiled numeric local admission rejected source name spelling or trailing author notes.");
    var punctuatedLocals = FalloutScriptLocals.ReadDeclarations(records.GetEffective(Key(0x50a)));
    Require(punctuatedLocals.Count == 4 &&
        punctuatedLocals["counter"] == new FalloutScriptLocalDeclaration(1, FalloutScriptLocalKind.Number) &&
        punctuatedLocals["owner"] == new FalloutScriptLocalDeclaration(2, FalloutScriptLocalKind.Form) &&
        punctuatedLocals["text"] == new FalloutScriptLocalDeclaration(3, FalloutScriptLocalKind.String) &&
        punctuatedLocals["values"] == new FalloutScriptLocalDeclaration(4, FalloutScriptLocalKind.Array),
        "Trailing source punctuation changed compiled local identity or value kind.");
    Reject(() => FalloutScriptLocals.ReadDeclarations(records.GetEffective(Key(0x50b))));
    Reject(() => FalloutScriptLocals.ReadDeclarations(records.GetEffective(Key(0x50c))));
    Reject(() => FalloutScriptLocals.ReadDeclarations(records.GetEffective(Key(0x50d))));
    Require(FalloutScriptLocals.ReadDeclarations(records.GetEffective(Key(0x507)))["owner"].Kind == FalloutScriptLocalKind.Form,
        "Unsupported executable syntax prevented compiled reference-local admission.");
    var unownedArray = FalloutGameModeProgram.Read("ref owner\nbegin GameMode\nset owner to unsupported[index]\nend");
    Reject(() => unownedArray.Execute(_ => 0, (_, _) => throw new InvalidOperationException("Unowned array wrote state."),
        (_, _) => throw new InvalidOperationException("Unexpected array command."), values: new(_ => 0, (_, _) => { })));
    var firstCell = FalloutCellSceneReader.Read(records, Key(0x800));
    var secondCell = FalloutCellSceneReader.Read(records, Key(0x801));
    using (var queryWorld = new FalloutReferenceWorld(records))
    {
        queryWorld.LoadCell(firstCell);
        queryWorld.LoadCell(secondCell);
        Require(queryWorld.InSameCell(Key(0x900), Key(0x901), null, .5f) &&
            !queryWorld.InSameCell(Key(0x900), Key(0x902), null, .5f), "Actor cell queries incorrectly required a player placement.");
        var clockGlobals = new OpenNV.Runtime.Gameplay.State.FalloutGlobalState(
            [new(Key(0x38), "GameHour", (byte)'s', 12.5f, "synthetic")]);
        var playerPlacement = new FalloutReferencePlacement(Key(0x800), [3, 4, 12], [0, 0, 0]);
        var queryScripts = new FalloutReferenceScripts(records, queryWorld, new(records),
            new((_, _) => false, _ => { }, Globals: clockGlobals,
                Distance: (a, b) => queryWorld.Distance(a, b, playerPlacement, .5f)));
        var queries = FalloutGameModeProgram.Read("begin GameMode\nset count to GetDistance player\nset timer to GetCurrentTime\nend");
        void Query() => queryScripts.ExecuteProgram(records.GetEffective(Key(0x900)), records.GetEffective(Key(0x500)), queries, 0);
        Query();
        Require(queryWorld.Get(Key(0x900)).Read(1) == 13 && queryWorld.Get(Key(0x900)).Read(2) == 12.5,
            "Source distance or time query ignored three-dimensional game units or fractional clock time.");
        queryWorld.SetPlacement(Key(0x900), new(Key(0x800), [3, 4, 0], [0, 0, 0]));
        clockGlobals.Set(Key(0x38), 6.75f);
        Query();
        Require(queryWorld.Get(Key(0x900)).Read(1) == 12 && queryWorld.Get(Key(0x900)).Read(2) == 6.75,
            "Script spatial/clock query retained stale state.");
        queryWorld.Get(Key(0x900)).CaptureEngagement = () => new(Key(0x14), Position: [1.5f, 6, -2]);
        Query();
        Require(queryWorld.Get(Key(0x900)).Read(1) == 0, "Distance ignored live actor motion or converted the source axes twice.");
        Require(queryWorld.Distance(Key(0x900), Key(0x902), null, .5f) == float.MaxValue,
            "Unrelated interior distance lost its finite no-distance result.");
        InteriorQueryContracts.Verify(records, queryWorld);
    }
    using var world = new FalloutReferenceWorld(records);
    ScriptRecoveryContracts.Verify(records);
    world.LoadCell(firstCell);
    var first = firstCell.References.Select(reference => world.Get(reference.FormKey)).ToArray();
    var peer = world.LoadCell(secondCell).Single();
    Require(world.InstanceCount == 3 && firstCell.BaseObjects.Values.All(value => value.ModelPath is null), "Model-less reference lifetime failed.");
    Require(ReferenceEquals(first[0].Script, first[1].Script) && ReferenceEquals(first[0].Script, peer.Script), "Script definitions are not reused.");
    var quests = new FalloutQuestState(records);
    var effects = new List<FalloutReferenceScriptEffect>();
    var scripts = new FalloutReferenceScripts(records, world, quests, new((_, _) => false, effect =>
    {
        effects.Add(effect);
        if (effect.Kind == FalloutReferenceEffectKind.SetStage) quests.EnterStage(effect.Target!.Value, effect.Stage);
    }));
    Require(scripts.Dispatch(Key(0x900), "OnTriggerEnter", Key(0x14)).Blocks == 2, "Filtered and unfiltered source event order failed.");
    Require(first[0].Read(1) == 2 && first[1].Read(1) == 0 && peer.Read(1) == 1 && quests.Variable(Key(0x600), 1) == 2,
        "Winning override, per-instance isolation, cross-cell reference write or ordered quest write failed.");
    Require(scripts.Dispatch(Key(0x901), "OnTriggerEnter", Key(0x902)).Blocks == 2 && first[1].Read(1) == 0 && first[1].Read(2) == 5,
        "Mismatched event filter ran or matching blocks lost source order.");
    first[0].Write(2, 1.0000000000000002);
    for (var iteration = 0; iteration < 30; ++iteration)
    {
        scripts.UnloadCell(Key(0x800));
        world.UnloadCell(Key(0x800));
        Reject(() => scripts.Dispatch(Key(0x900), "GameMode"));
        world.LoadCell(firstCell);
    }
    Require(world.InstanceCount == 3 && world.ScriptDefinitionCount == 1 && first[0].Read(2) == 1.0000000000000002,
        "Cell teardown grew or reset mutable/reference state.");
    using (var spatial = new FalloutReferenceWorld(records))
    {
        spatial.LoadCell(firstCell);
        spatial.Get(Key(0x900)).DeletePending = true;
        // A neighboring spatial grid can overlap the same persistent source references.
        spatial.LoadCell(secondCell with { References = secondCell.References.Concat(firstCell.References).ToArray() });
        Require(spatial.Get(Key(0x900)).DeletePending && !spatial.Get(Key(0x900)).Deleted,
            "Overlapping residency committed deletion while the source reference was still loaded.");
        spatial.UnloadCell(firstCell.Cell.FormKey);
        Require(spatial.IsResident(Key(0x900)) && spatial.ResidentInstances.Count() == 3 &&
            spatial.Get(Key(0x900)).Cell == firstCell.Cell.FormKey && !spatial.Get(Key(0x900)).Deleted,
            "Spatial residency changed source ancestry, duplicated events or deleted a still-resident reference.");
        spatial.UnloadCell(secondCell.Cell.FormKey);
        Require(!spatial.IsResident(Key(0x900)) && spatial.Get(Key(0x900)).Deleted,
            "Last spatial unload did not commit the retained tombstone.");
    }
    first[0].Write(1, 6);
    var failure = scripts.Dispatch(Key(0x900), "GameMode");
    Require(failure.Error?.Contains("MissingOperation", StringComparison.Ordinal) == true && first[0].Read(1) == 7,
        "Reached unsupported command lost the executed prefix or explicit failure.");
    Require(scripts.Dispatch(Key(0x901), "GameMode").Error is null, "One instance's failure poisoned another instance of the same script.");
    var soundRandom = world.Get(Key(0x900)).SoundRandom;
    soundRandom.Restore(47);
    _ = soundRandom.NextBounded(10);
    Require(world.Get(Key(0x901)).Capture().SoundRandomState is null,
        "Using one reference's sound random state initialized another reference.");
    var saved = JsonSerializer.Serialize(world.Capture());
    var snapshots = JsonSerializer.Deserialize<FalloutReferenceSnapshot[]>(saved)!;
    using var restored = new FalloutReferenceWorld(records);
    restored.Restore(snapshots);
    restored.LoadCell(firstCell);
    restored.LoadCell(secondCell);
    Require(JsonSerializer.Serialize(restored.Capture()) == saved, "Cold state changed local Float64 bits or fault identity.");
    Require(restored.Get(Key(0x900)).SoundRandom.NextBounded(1000) == soundRandom.NextBounded(1000),
        "Cold restoration changed the next sound variation choice.");
    var coldScripts = new FalloutReferenceScripts(records, restored, quests, new((_, _) => false, _ => { }));
    Require(coldScripts.Dispatch(Key(0x900), "GameMode").Error == failure.Error && restored.Get(Key(0x900)).Read(1) == 7,
        "Cold restoration reran a failed block or discarded its error.");
    using var reparsed = new FalloutReferenceWorld(records);
    var priorParseFailure = snapshots.Single(snapshot => snapshot.Reference == Key(0x901)) with
    { ScriptError = "Parse: Script contains an unbound token." };
    reparsed.Restore([priorParseFailure]);
    reparsed.LoadCell(firstCell);
    var reparsedScripts = new FalloutReferenceScripts(records, reparsed, quests, new((_, _) => false, _ => { }));
    Require(reparsedScripts.Dispatch(Key(0x901), "GameMode").Error is null &&
        reparsed.Get(Key(0x901)).Read(2) == priorParseFailure.Variables[2],
        "Cold restoration retained a stale parse rejection or reset script locals.");
    using var rejected = new FalloutReferenceWorld(records);
    Reject(() => rejected.Restore([snapshots[0], snapshots[0]]));
    Require(rejected.InstanceCount == 0, "Failed restore partially published reference state.");
    Reject(() => rejected.Restore([snapshots[0] with { Variables = new Dictionary<uint, double> { [1] = double.NaN, [2] = 0 } }]));
    using var originalRecords = FalloutPluginStack.Load(directory, ["Base.esm"]);
    using var wrongSource = new FalloutReferenceWorld(originalRecords);
    Reject(() => wrongSource.Restore(snapshots));
    Require(wrongSource.InstanceCount == 0, "Changed winning script source was admitted during restore.");
    world.LoadCell(FalloutCellSceneReader.Read(records, Key(0x802)));
    Require(scripts.Activate(Key(0x903), Key(0x14)) is { Blocks: 1, Error: null } && effects.Count == 0,
        "An empty authored OnActivate failed to suppress default activation.");
    Require(scripts.Activate(Key(0x904), Key(0x14)) is { Blocks: 0, Error: null } &&
        effects.Single().Kind == FalloutReferenceEffectKind.DefaultActivate, "An unscripted object lost its default action.");
    effects.Clear();
    var failingDefault = new FalloutReferenceScripts(records, world, quests,
        new((_, _) => false, _ => throw new NotSupportedException("Transient native action failure")));
    Require(failingDefault.Activate(Key(0x904), Key(0x14)).Error is not null && world.Get(Key(0x904)).ScriptError is null,
        "Failed native activation poisoned an absent source program.");
    Require(scripts.Activate(Key(0x904), Key(0x14)).Error is null, "Native activation could not be retried.");
    effects.Clear();
    var capabilityAvailable = false;
    using var faultWorld = new FalloutReferenceWorld(records);
    faultWorld.LoadCell(FalloutCellSceneReader.Read(records, Key(0x801)));
    var faultCalls = 0;
    var retrying = new FalloutReferenceScripts(records, faultWorld, new(records), new((_, _) => false, _ =>
    {
        ++faultCalls;
        if (!capabilityAvailable) throw new NotSupportedException("Missing runtime capability");
    }));
    var sourceFailure = retrying.Activate(Key(0x902), Key(0x14)).Error;
    Require(sourceFailure is not null, "Unsupported scripted activation did not fail closed.");
    var consumedFaultState = JsonSerializer.Serialize(faultWorld.Get(Key(0x902)).Capture());
    capabilityAvailable = true;
    Require(retrying.Dispatch(Key(0x902), "GameMode").Error is not null, "A failed interaction retried automatically on the frame clock.");
    Require(retrying.Activate(Key(0x902), Key(0x14)).Error == sourceFailure && faultCalls == 1 &&
        JsonSerializer.Serialize(faultWorld.Get(Key(0x902)).Capture()) == consumedFaultState,
        "Fresh input acknowledged a failed source invocation or replayed its consumed prefix.");
    Require(scripts.Activate(Key(0x902), Key(0x14)) is { Blocks: 1, Error: null },
        "Activation filtered its ignored header argument or rejected instance-local writes.");
    Require(effects.Select(effect => effect.Kind).SequenceEqual(new[] { FalloutReferenceEffectKind.SetStage,
        FalloutReferenceEffectKind.SpecialMenu, FalloutReferenceEffectKind.DefaultActivate }) && effects[1].Value == 42 &&
        peer.Read(2) == 42 && quests.StageDone(Key(0x600), 19),
        "Synchronous effect/query order, source menu argument or default activation bypass failed.");
    var contacts = new FalloutTriggerContacts();
    var contactFrame = contacts.Advance([Key(0x14), Key(0x902)]);
    Require(contactFrame[0] is { Name: "OnTriggerEnter", ActionReference: { ObjectId: 0x14 } } &&
        contactFrame.Single(value => value.Name == "OnTrigger").TriggerReferences!.SetEquals([Key(0x14)]),
        "Simultaneous contacts were admitted in one frame.");
    contactFrame = contacts.Advance([Key(0x902)]);
    Require(contactFrame[0] is { Name: "OnTriggerEnter", ActionReference: { ObjectId: 0x902 } } &&
        !contactFrame.Any(value => value.Name == "OnTriggerLeave"), "Leave did not defer behind an enter.");
    contactFrame = contacts.Advance([Key(0x902)]);
    Require(contactFrame[0] is { Name: "OnTriggerLeave", ActionReference: { ObjectId: 0x14 } }, "Deferred departure was lost.");
    Require(contacts.Advance([]).Single() is { Name: "OnTriggerLeave", ActionReference: { ObjectId: 0x902 } } &&
        contacts.Advance([]).Count == 0, "Trigger exit repeated or retained a stale occupant.");
    Reject(() => contacts.Advance([Key(0x14), Key(0x14)]));
    Require(scripts.DispatchFrame(Key(0x902), [new("OnTrigger", TriggerReferences: new HashSet<FalloutFormKey> { Key(0x14) })], 0)
        .Single() is { Blocks: 1, Error: null } && peer.Read(2) == 43, "OnTrigger lost membership or manufactured an action reference.");
    PrimitiveContracts(records);
    Require(world.IsEnabled(Key(0x904)) && !world.IsEnabled(Key(0x905)) && !world.IsEnabled(Key(0x906)),
        "Initial opposite/recursive enable state or XESP padding was decoded incorrectly.");
    Require(world.SetEnabled(Key(0x904), false) && world.IsEnabled(Key(0x904)), "Script disable applied before the world update.");
    world.AdvanceEnableChanges(0, new(1.2f, 2), _ => false);
    Require(world.IsEnabled(Key(0x905)) && world.IsEnabled(Key(0x906)),
        "Parent change did not propagate through source enable relationships.");
    Require(!world.SetEnabled(Key(0x905), false) && world.IsEnabled(Key(0x905)), "A child independently overrode its enable parent.");
    using (var family = new FalloutReferenceWorld(records))
    {
        var reference = Key(0x904);
        _ = family.Get(reference);
        Require(family.WithDependants(reference).SequenceEqual([reference]), "Somebody nobody has met yet hangs on another.");
        _ = family.IsEnabled(Key(0x906));
        Require(family.WithDependants(reference).ToHashSet().SetEquals([reference, Key(0x905), Key(0x906)]) && family.WithDependants(Key(0x906)).SequenceEqual([Key(0x906)]),
            "What comes and goes with a reference was not found through the ones between.");
    }
    using (var fades = new FalloutReferenceWorld(records))
    {
        var reference = Key(0x904);
        var times = new FalloutReferenceFadeSettings(2, 4);
        var instance = fades.Get(reference);
        var changes = new List<FalloutFormKey>();
        fades.PresentationChanged += changes.Add;
        for (var frame = 0; frame < 100; ++frame)
            fades.AdvanceEnableChanges(.01, times, _ => throw new InvalidOperationException("Idle reference requested fade geometry."));
        Require(changes.Count == 0 && fades.PendingEnableWorkCount == 0,
            "Idle updates changed presentation state or retained enable work.");
        fades.SetEnabled(reference, false);
        Require(changes.Count == 0 && fades.PendingEnableWorkCount == 1,
            "Queued enable work changed applied presentation or was not retained.");
        fades.AdvanceEnableChanges(0, times, _ => true);
        Require(changes.Contains(reference) && fades.PendingEnableWorkCount == 0,
            "Completed enable work was not retired or failed to invalidate presentation.");
        fades.SetEnabled(reference, true, true);
        Require(!fades.IsEnabled(reference), "Enable bypassed the request queue.");
        fades.AdvanceEnableChanges(.1, times, _ => true);
        Require(fades.IsEnabled(reference) && fades.Get(reference).Opacity == .05f, "Fade-in lost its source rate or initial opacity.");
        fades.AdvanceEnableChanges(20, times, _ => true);
        Require(fades.Get(reference).Opacity == .15f, "A long frame bypassed the opacity step ceiling.");
        fades.SetEnabled(reference, false, true);
        fades.AdvanceEnableChanges(.1, times, _ => true);
        Require(fades.IsEnabled(reference) && fades.Get(reference).Opacity == .125f, "Fading disable lost collision/enabled state before opacity completion.");
        using var restoredFade = new FalloutReferenceWorld(records);
        restoredFade.Restore(JsonSerializer.Deserialize<FalloutReferenceSnapshot[]>(JsonSerializer.Serialize(fades.Capture()))!);
        for (var i = 0; i < 8; i++)
        {
            fades.AdvanceEnableChanges(.1, times, _ => true);
            restoredFade.AdvanceEnableChanges(.1, times, _ => true);
        }
        Require(!fades.IsEnabled(reference) && JsonSerializer.Serialize(fades.Capture()) == JsonSerializer.Serialize(restoredFade.Capture()),
            "Pending fade did not complete identically after cold restoration.");
        fades.SetEnabled(reference, true, true);
        fades.AdvanceEnableChanges(.1, times, _ => true);
        fades.SetEnabled(reference, false, true);
        fades.SetEnabled(reference, true, true);
        fades.AdvanceEnableChanges(.1, times, _ => true);
        Require(fades.IsEnabled(reference) && fades.Get(reference).Opacity == .1f, "Enable did not reverse the pending fade from current opacity.");
        fades.SetEnabled(reference, false, true);
        fades.AdvanceEnableChanges(0, times, _ => false);
        Require(!fades.IsEnabled(reference) && fades.PendingEnableWorkCount == 0,
            "An unloaded fade node held an enable request forever.");
        changes.Clear();
        instance.Enabled = true;
        instance.Taken = true;
        instance.Deleted = true;
        Require(changes.SequenceEqual([reference, reference, reference]),
            "Direct destruction/pickup/deletion changes bypassed presentation invalidation.");
        changes.Clear();
        instance.Enabled = true;
        instance.Taken = true;
        instance.Deleted = true;
        Require(changes.Count == 0, "Unchanged assignments invalidated presentation.");
        Console.WriteLine("OPENNV_REFERENCE_FADE_CONTRACT_PASS queued=true rates=true stepCeiling=true collisionLifetime=true reversal=true coldPending=true absentNode=true");
    }
    var results = new FalloutMessageResults();
    var request = results.Begin(Key(0x800), Key(0x900));
    Require(results.IsPending(request) && results.Take(Key(0x900)) == -1 && results.Select(request, 3) &&
        !results.IsPending(request) && !results.Select(request, 1) && results.Take(Key(0x902)) == -1,
        "A message result was available before input or consumed by another reference.");
    var coldResults = new FalloutMessageResults();
    coldResults.Restore(JsonSerializer.Deserialize<FalloutMessageResultsSnapshot>(JsonSerializer.Serialize(results.Capture()))!);
    Require(coldResults.Take(Key(0x900)) == 3 && coldResults.Take(Key(0x900)) == -1, "Cold message result was lost or not consumed once.");
    var replacement = results.Begin(Key(0x800), Key(0x902));
    Require(!results.IsPending(request) && results.IsPending(replacement) && !results.Select(request, 0) &&
        results.Take(Key(0x900)) == -1 && results.Select(replacement, 2) && results.Take(Key(0x902)) == 2 && !results.IsPending(replacement),
        "A replaced message callback corrupted the current result slot.");
    results.PublishButton(1);
    var orphan = results.Capture();
    Require(orphan.Caller is null && orphan.Button == 1 && results.Take(Key(0x902)) == -1,
        "A native-style queued callback invented a new caller after prior consumption.");
    var orphanCold = new FalloutMessageResults();
    orphanCold.Restore(orphan);
    Require(orphanCold.Capture() == orphan, "Cold shared button state rejected a source callback without an unconsumed caller.");
    var legacyCold = new FalloutMessageResults();
    legacyCold.Restore(new(7, Key(0x900), -1));
    Require(legacyCold.IsPending(new(Key(0x800), Key(0x900), 7)), "Legacy result state lost its inferred slot generation.");
    Console.WriteLine("OPENNV_MESSAGE_RESULT_CONTRACT_PASS callerIsolation=true consumedOnce=true globalCallback=true orphanCold=true legacyOwner=true");
    Reject(() => world.IsEnabled(Key(0x907)));
    using var enabledCold = new FalloutReferenceWorld(records);
    enabledCold.Restore(JsonSerializer.Deserialize<FalloutReferenceSnapshot[]>(JsonSerializer.Serialize(world.Capture()))!);
    Require(!enabledCold.IsEnabled(Key(0x904)) && enabledCold.IsEnabled(Key(0x906)), "Cold state lost parent enable changes.");
    Console.WriteLine("OPENNV_REFERENCE_SCRIPT_CONTRACT_PASS modelLess=true winningOverride=true instanceIsolation=true eventFilters=true sourceOrder=true crossCell=true teardown=true coldState=true explicitFailure=true sourceDriftRejected=true");
    Console.WriteLine("OPENNV_REFERENCE_INTERACTION_CONTRACT_PASS activationDefault=true synchronousEffects=true localWrites=true stageDone=true menuArgument=true deferredContacts=true triggerActionRef=true noInventedPrimitive=true");
    Console.WriteLine("OPENNV_REFERENCE_ENABLE_CONTRACT_PASS sourceParent=true opposite=true nested=true padding=true childNoOp=true cycleRejected=true coldState=true");
}
finally
{
    File.Delete(Path.Combine(directory, "Base.esm"));
    File.Delete(Path.Combine(directory, "Patch.esp"));
    Directory.Delete(directory);
}

ConversationContracts.Run();
ConversationSpeakerAdmissionContracts.Run();
SharedConditionContracts.Run();
ActorSourceContracts.Run();
FactionRelationContracts.Run();
RoutineContracts.Run();
UnseenRoutineContracts.Run();
ActorLevelContracts.Run();
WholeNumberContracts.Run();
ReputationContracts.Run();
ReputationConditionContracts.Run();
ReputationConditionContracts.RunPercentage();
ReputationConditionContracts.RunThreshold();
EncounterZoneContracts.Run();
// Every group runs, so that one change of a rule shows all that it touches.
var failedGroups = new List<string>();
void Each(Action group, [System.Runtime.CompilerServices.CallerArgumentExpression(nameof(group))] string name = "")
{
    try { group(); }
    catch (Exception error)
    {
        var place = new System.Diagnostics.StackTrace(error, true).GetFrames().Select(frame => (File: Path.GetFileName(frame.GetFileName()), Line: frame.GetFileLineNumber())).Where(frame => frame.File is not null).Take(3);
        failedGroups.Add($"{name[(name.LastIndexOf('>') + 1)..].Trim()}: {error.GetType().Name} {error.Message} at {string.Join(" < ", place.Select(frame => $"{frame.File}:{frame.Line}"))}");
    }
}
FalloutPackageParts.Raise = true;
Each(() => FollowPackageContracts.Run());
Each(() => DialoguePackageContracts.Run());
Each(() => DialogueSpatialContracts.Run());
Each(() => HeadingQueryContracts.Run());
Each(() => WeatherCommandContracts.Run());
Each(() => MovementSpeedContracts.Run());
Each(() => FastTravelContracts.Run());
Each(() => MusicTypeContracts.Run());
Each(() => TransientExplosionContracts.Run());
Each(() => CellQueryContracts.Run());
Each(() => NpcDialogueLinkContracts.Run());
Each(() => RadioContracts.Run());
Each(() => PatrolContracts.Run());
Each(() => EscortContracts.Run());
Each(() => IdleCollectionSourceContracts.Run());
Each(() => IdleMarkerReservationContracts.Run());
Each(() => SandboxIdleSelectionContracts.Run());
Each(() => PackageDataContracts.Run());
Each(() => EditorTravelContracts.Run());
Each(() => TravelContracts.Run());
Each(() => ObjectPhysicsContracts.Run());
Each(() => GrabEventContracts.Run());
Each(() => FurnitureContracts.Run());
Each(() => AuthoredRagdollContracts.Run());
Each(() => PlayerFatigueKnockoutContracts.Run());
Each(() => ActorDamageContracts.Run());
Each(() => StoppedPoseContracts.Run());
Each(() => SandboxAdmissionFailureContracts.Run());
Each(() => ReferenceEventHostContracts.Run());
Each(() => HackingContracts.Run());
Each(() => ElsePayloadContracts.Run());
Each(() => EmptyDialogueResultContracts.Run());
Each(() => TerminalContracts.Run());
Each(() => ScriptDeathContracts.Run());
Each(() => ActivationParentContracts.Run());
Each(() => DefaultActivationContracts.Run());
Each(() => ScriptManualSaveContracts.Run());
Each(() => ReferenceInstanceCacheContracts.Run());
Each(() => HardcoreQueryContracts.Run());
Each(() => TutorialActorQueryContracts.Run());
Each(() => GameTimeCommandContracts.Run());
Each(() => ActorAlertContracts.Run());
Each(() => StageConditionScopeContracts.Run());
Each(() => PlayerSkillContracts.Run());
Each(() => PlayerTagSkillContracts.Run());
Each(() => PlayerActorValueContracts.Run());
Each(() => PerkParameterContracts.Run());
Each(() => InputControlContracts.Run());
Each(() => PlayerMoveContracts.Run());
Each(() => LoadingScreenContracts.Run());
Each(() => CharacterGenerationContracts.Run());
Each(() => IdleTransitionContracts.Run());
Each(() => RewardXpContracts.Run());
Each(() => PlayerScriptPackageContracts.Run());
Each(() => PackageEventContracts.Run());
Each(() => ReferencePackageEventContracts.Run());
Each(() => ReferenceHitContracts.Run());
Each(() => HappeningContracts.Run());
Each(() => HelperCommandContracts.Run());
Each(() => DoorMotionContracts.Run());
Each(() => ReferenceAccessContracts.Run());
Each(() => ReferenceAccessContracts.LockpickContracts());
Each(() => NumericGameSettingContracts.Run());
Each(() => ActorAppearanceContracts.Run());
Each(() => ChallengeContracts.Run());
Each(() => CasinoContracts.Run());
Each(() => WorldRulesContracts.Run());
Each(() => MeleeContracts.Run());
Each(() => BlowContracts.Run());
Each(() => BotWardrobeContracts.Run());
Each(() => NoticingContracts.Run());
Each(() => CompanionContracts.Run());
Each(() => VatsCameraContracts.Run());
Each(() => CaravanTableContracts.Run());
Each(() => EncounterZoneContracts.RunResets());
Each(() => AgeRaceContracts.Run());
Each(() => FaceGeometryContracts.Run());
Each(() => ScriptSoundContracts.Run());
Each(() => ScriptContinuationContracts.Run());
Each(() => NoActivationSoundContracts.Run());
Each(() => VampireQueryContracts.Run());
Each(() => InventoryQueryContracts.Run());
Each(() => SayToContracts.Run());
Each(() => SpeechCompletionContracts.Run());
Each(() => RadioConversationContracts.Run());
Each(() => ScreenBloodContracts.Run());
Each(() => QuestMenuContracts.Run());
Each(() => QuestUpdateContracts.Run());
Each(() => QuestStateQueryContracts.Run());
Each(() => PlayerNoteMembershipContracts.Run());
Each(() => IngestibleContracts.Run());
if (args is [var voiceRoot, "--voices"]) OwnedDialogueVoiceProbe.Run(voiceRoot);
if (args is [var aidRoot, "--ingestibles"]) OwnedIngestibleProbe.Run(aidRoot);
else if (args is [var companionRoot, "--companion-packages"]) OwnedCompanionPackageProbe.Run(companionRoot);
else if (args is [var companionGameplayRoot, "--companion-gameplay"]) OwnedCompanionGameplayProbe.Run(companionGameplayRoot);
else if (args is [var zoneRoot, "--encounter-zones", var zoneCell, var zoneSave, var zoneOutput])
    OwnedEncounterZoneProbe.Run(zoneRoot, zoneCell, zoneSave, zoneOutput);
else if (args is [var patrolRoot, "--patrols", var patrolOutput]) OwnedPatrolProbe.Run(patrolRoot, patrolOutput);
else if (args is [var recoveryRoot, "--script-recovery", var recoverySave, var recoveryOutput])
    OwnedScriptRecoveryProbe.Run(recoveryRoot, recoverySave, recoveryOutput);
Each(() => StageAndInventoryContracts.Run());
Each(() => PlayerAbilityScriptContracts.Run());
Each(() => PlayerAbilitySupplementContracts.Run());
Each(() => QuestStagePersistenceContracts.Run());
Each(() => QuestObjectContracts.Run());
Each(() => InventoryCommandContracts.Run());
Each(() => AnimationResourceContracts.Run());
Each(() => AttackVariantContracts.Run());
Each(() => WeaponHandlingContracts.Run());
Each(() => GunWorkContracts.Run());
Each(() => WeaponFiringContracts.Run());
Each(() => DestructionContracts.Run());
Each(() => PlayerDisplayContracts.Run());
if (failedGroups.Count != 0) throw new InvalidOperationException($"{failedGroups.Count} contract groups failed:\n" + string.Join("\n", failedGroups));
var disabledControls = new FalloutPlayerControlState(false, false, false, false, false, false, false);
Require(new FalloutPlayerControlCommand(true, []).Apply(disabledControls) == FalloutPlayerControlState.AllEnabled,
    "EnablePlayerControls without arguments did not enable all controls.");
Require(new FalloutPlayerControlCommand(true, [true, true, true, true, true, true]).Apply(disabledControls).Sneaking,
    "Omitted EnablePlayerControls flag lost its source default.");
Require(new FalloutPlayerControlCommand(false, []).Apply(FalloutPlayerControlState.AllEnabled) ==
    new FalloutPlayerControlState(false, false, false, false, true, true, true), "DisablePlayerControls source defaults changed.");

if (args is [var ownedRoot])
{
    OwnedOpeningProgramProbe.Run(ownedRoot);
    OwnedReferenceInteractionProbe.Run(ownedRoot);
    var questionnaireHistory = OwnedConversationProbe.Run(ownedRoot);
    OwnedInventoryProbe.Run(ownedRoot);
    OwnedFarewellProbe.Run(ownedRoot, questionnaireHistory);
}

static FalloutFormKey Key(uint id) => new("Base.esm", id);
static void Require(bool condition, string message)
{
    if (!condition) throw new InvalidDataException(message);
}
static void Reject(Action action)
{
    try { action(); }
    catch (Exception error) when (error is InvalidDataException or InvalidOperationException or NotSupportedException) { return; }
    throw new InvalidDataException("Invalid state/event was admitted.");
}
static byte[] Script(int increment)
{
    var source = $"scn ObjectScript\nshort count\nfloat timer\nbegin OnTriggerEnter player\n" +
        $"set count to count + {increment}\nset PeerREF.count to PeerREF.count + 1\nset TestQuest.shared to TestQuest.shared + count\nend\n" +
        "begin OnTriggerEnter\nset timer to timer + 1\nend\nbegin OnTriggerEnter PeerREF\nset timer to timer + 4\nend\n" +
        "begin GameMode\nif count >= 6\nset count to count + 1\nMissingOperation\nendif\nend\n" +
        $"begin OnActivate PeerREF\nset timer to {40 + increment}\nSetStage TestQuest 19\n" +
        "if GetStageDone TestQuest 19 == 1\nShowLoveTesterMenuParams timer\nendif\nActivate\nend\n" +
        "begin OnTrigger player\nif IsActionRef player == 0\nset timer to timer + 1\nendif\nend";
    return Record("SCPT", 0x500, Field("EDID", Text("ObjectScript")), Local(1, "count"), Local(1, "count"), Local(2, "timer"),
        Field("SCRO", BitConverter.GetBytes(0x14u)), Field("SCRO", BitConverter.GetBytes(0x902u)),
        Field("SCRO", BitConverter.GetBytes(0x600u)), Field("SCTX", Text(source)));
}
static byte[] Local(uint index, string name, byte flags = 0, byte padding = 0)
{
    var data = Enumerable.Repeat(padding, 24).ToArray();
    BinaryPrimitives.WriteUInt32LittleEndian(data, index);
    data[16] = flags;
    return Field("SLSD", data).Concat(Field("SCVR", Text(name))).ToArray();
}
static byte[] Reference(uint id, string name, uint baseId = 0x700) => Record("REFR", id, Field("EDID", Text(name)),
    Field("NAME", BitConverter.GetBytes(baseId)), Field("DATA", new byte[24]));
static byte[] EnableChild(uint id, uint parent, byte flags)
{
    var data = new byte[8];
    BinaryPrimitives.WriteUInt32LittleEndian(data, parent);
    data[4] = flags;
    data[5] = 0xdb;
    data[6] = 0x18; // Observed nonzero unused bytes must not become flags.
    return Record("REFR", id, Field("NAME", BitConverter.GetBytes(0x702u)), Field("DATA", new byte[24]), Field("XESP", data));
}
static void PrimitiveContracts(FalloutPluginStack records)
{
    Require(FalloutReferencePrimitive.Read(records.GetEffective(Key(0x900))) is null, "A reference without XPRM acquired a primitive.");
    // Byte layout and invalid extents are exercised by the native physics audit;
    // this scalar probe also checks that no primitive is invented for model-less refs.
}
static byte[] Cell(uint id, params byte[][] references)
{
    var body = references.SelectMany(bytes => bytes).ToArray();
    var group = new byte[24 + body.Length];
    Encoding.ASCII.GetBytes("GRUP").CopyTo(group, 0);
    BinaryPrimitives.WriteUInt32LittleEndian(group.AsSpan(4), (uint)group.Length);
    BinaryPrimitives.WriteUInt32LittleEndian(group.AsSpan(8), id);
    BinaryPrimitives.WriteInt32LittleEndian(group.AsSpan(12), 6);
    body.CopyTo(group, 24);
    return Record("CELL", id, Field("DATA", [1])).Concat(group).ToArray();
}
static byte[] Header(string? master = null)
{
    var data = new byte[12];
    BinaryPrimitives.WriteSingleLittleEndian(data, 1.34f);
    return master is null ? Record("TES4", 0, Field("HEDR", data)) :
        Record("TES4", 0, Field("HEDR", data), Field("MAST", Text(master)), Field("DATA", new byte[8]));
}
static byte[] Text(string text) => Encoding.ASCII.GetBytes(text + '\0');
static byte[] Field(string signature, byte[] data)
{
    var bytes = new byte[6 + data.Length];
    Encoding.ASCII.GetBytes(signature).CopyTo(bytes, 0);
    BinaryPrimitives.WriteUInt16LittleEndian(bytes.AsSpan(4), checked((ushort)data.Length));
    data.CopyTo(bytes, 6);
    return bytes;
}
static byte[] Record(string signature, uint id, params byte[][] fields)
{
    var data = fields.SelectMany(bytes => bytes).ToArray();
    var bytes = new byte[24 + data.Length];
    Encoding.ASCII.GetBytes(signature).CopyTo(bytes, 0);
    BinaryPrimitives.WriteUInt32LittleEndian(bytes.AsSpan(4), (uint)data.Length);
    BinaryPrimitives.WriteUInt32LittleEndian(bytes.AsSpan(12), id);
    data.CopyTo(bytes, 24);
    return bytes;
}
static byte[] Explosion(uint id, uint flags, float damage, float radius, float force = 0)
{
    var data = new byte[52];
    BinaryPrimitives.WriteSingleLittleEndian(data, force);
    BinaryPrimitives.WriteSingleLittleEndian(data.AsSpan(4), damage);
    BinaryPrimitives.WriteSingleLittleEndian(data.AsSpan(8), radius);
    BinaryPrimitives.WriteUInt32LittleEndian(data.AsSpan(20), flags);
    return Record("EXPL", id, Field("EDID", Text("SyntheticExplosion")), Field("MODL", Text("effects/synthetic.nif")), Field("DATA", data));
}
