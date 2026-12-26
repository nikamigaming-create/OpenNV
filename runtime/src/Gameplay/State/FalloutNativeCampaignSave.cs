using System.Text.Json;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.World.Cells;
using OpenNV.Runtime.World.Actors;

namespace OpenNV.Runtime.Gameplay.State;

internal enum FalloutNativeCampaignReadPhase { NavigationPreparing, NavigationReady }

internal sealed record FalloutNativeSavedItem(
    uint RuntimeFormId,
    string EditorId,
    string RecordType,
    int Count,
    IReadOnlyList<FalloutItemVariant>? Variants = null, bool UnequipLocked = false);
internal sealed record FalloutFinishedSpeechStageScope(FalloutFormKey Quest, short Stage);
internal sealed record FalloutPlayerPackageAudioSnapshot(FalloutAnimationSoundEventsSnapshot Events, ulong RandomState);

internal sealed record FalloutNativeCampaignState(
    string Schema,
    string SaveCompatibilityId,
    FalloutFormKey ActiveCell,
    string QuestEditorId,
    short Stage,
    string PlayerName,
    FalloutNativeRaceSexSelection Character,
    FalloutNativeSpecialState Special,
    IReadOnlyList<FalloutNativeSkillIdentity> TagSkills,
    IReadOnlyList<FalloutNativeTraitIdentity> Traits,
    IReadOnlyList<FalloutNativeSavedItem> Inventory,
    IReadOnlyList<uint> EquippedRuntimeFormIds,
    IReadOnlyList<bool> PlayerControls,
    IReadOnlyList<float> PlayerPosition,
    IReadOnlyList<float> PlayerRotation,
    IReadOnlyList<FalloutQuestSnapshot>? Quests = null,
    FalloutQuestScriptsSnapshot? Scripts = null,
    FalloutGlobalStateSnapshot? Globals = null,
    FalloutGameTimeSnapshot? GameTime = null,
    FalloutSkyLightingSnapshot? SkyLighting = null,
    IReadOnlyList<FalloutReferenceSnapshot>? References = null,
    ulong? InventoryRandomState = null, bool CharacterCreationComplete = true, GameplayVitals? Vitals = null,
    FalloutWeaponHandlingSnapshot? WeaponHandling = null, float? PlayerViewPitchRadians = null,
    FalloutIngestiblesSnapshot? Ingestibles = null, IReadOnlyList<FalloutActorOverrides>? ActorOverrides = null,
    IReadOnlyList<FalloutEncounterZoneSnapshot>? EncounterZones = null,
    IReadOnlyList<FalloutExplosionExposure>? ExplosionExposure = null,
    FalloutPlayerActorValuesSnapshot? PlayerActorValues = null,
    FalloutPlayerTagSkillsSnapshot? TagSkillSlots = null,
    IReadOnlyList<FalloutFactionRelationSnapshot>? FactionRelations = null,
    FalloutDetectionEventsSnapshot? DetectionEvents = null,
    FalloutNativeFinishedSpeechSnapshot? FinishedSpeech = null,
    FalloutFinishedSpeechStageScope? FinishedSpeechStage = null,
    IReadOnlyList<FalloutQuestStageResultSnapshot>? QuestStageResults = null,
    FalloutQuestStageDriverFailure? StageResultFailure = null,
    IReadOnlyList<FalloutTerminalClosedSnapshot>? TerminalResults = null,
    FalloutPlayerPackageAudioSnapshot? PlayerPackageAudio = null,
    FalloutPlayerSkillValuesSnapshot? PlayerSkillValues = null,
    FalloutPlayerAbilityScriptsSnapshot? PlayerAbilityScripts = null,
    FalloutMusicPlaybackSnapshot? Music = null,
    FalloutTransientExplosionsSnapshot? TransientExplosions = null,
    FalloutFastTravelSnapshot? FastTravel = null,
    FalloutReputationsSnapshot? Reputations = null,
    FalloutPlayerNotesSnapshot? PlayerNotes = null,
    FalloutPlayerAdvancementSnapshot? PlayerAdvancement = null,
    bool PlayerSneaking = false, FalloutPlayerCaravanCardsSnapshot? PlayerCaravanCards = null,
    IReadOnlyList<FalloutDroppedReferenceSnapshot>? DroppedItems = null,
    FalloutActorProjectileLaunch? PlayerProjectileLaunch = null,
    FalloutFormListsSnapshot? FormLists = null, FalloutActorBaseFlagsSnapshot? ActorBaseFlags = null,
    FalloutHitKnockback? PlayerHitKnockback = null, FalloutLeveledItemsSnapshot? LeveledItems = null,
    FalloutPipBoyLightSnapshot? PipBoyLight = null, FalloutPlayerRegionMembership? PlayerRegions = null,
    IReadOnlyList<FalloutInventoryScriptOrderEntry>? PlayerInventoryChangeEntries = null,
    IReadOnlyList<FalloutInventoryScriptInitialization>? PlayerInventoryScriptInitializations = null,
    IReadOnlyList<FalloutPartedScript>? PlayerInventoryPartedScripts = null,
    FalloutPlayerFatigueKnockout? PlayerFatigueKnockout = null,
    FalloutRuntimeReferencesSnapshot? RuntimeReferences = null, IReadOnlyList<FalloutDynamicMineSnapshot>? DynamicMines = null,
    FalloutDeliveredEffectsSnapshot? DeliveredEffects = null, IReadOnlyList<FalloutPlacedAtRuntime>? PlacedAtRuntime = null,
    IReadOnlyList<FalloutScriptFact>? ScriptFacts = null, IReadOnlyList<FalloutPlaceLeft>? PlacesLeft = null,
    FalloutOwnMarker? OwnMarker = null);

internal sealed record FalloutNativeCampaignRestore(
    FalloutNativeCampaignState State,
    FalloutCampaignInventory Inventory,
    FalloutPlayerAbilitySaveAdmission? OriginalAbilityAdmission = null);

internal static class FalloutNativeCampaignSave
{
    internal const string ExpectedSchema = "opennv-native-fnv-campaign-save/v72";
    internal const string BeforeDynamicMineSchema = "opennv-native-fnv-campaign-save/v71";
    internal const string BeforeMineSchema = "opennv-native-fnv-campaign-save/v70";
    internal const string BeforeFatigueSchema = "opennv-native-fnv-campaign-save/v69";
    internal const string BeforeWeaponRechargeSchema = "opennv-native-fnv-campaign-save/v68";
    internal const string BeforeKarmaSchema = "opennv-native-fnv-campaign-save/v67";
    internal const string BeforeUnequipNoticeSchema = "opennv-native-fnv-campaign-save/v66";
    internal const string BeforeInventoryScriptsSchema = "opennv-native-fnv-campaign-save/v65";
    internal const string BeforeCreaturePendingSandboxSchema = "opennv-native-fnv-campaign-save/v64";
    internal const string BeforePackageStartLocationSchema = "opennv-native-fnv-campaign-save/v63";
    internal const string BeforeExecutableNoticeSchema = "opennv-native-fnv-campaign-save/v62";
    internal const string BeforeCaravanCardsSchema = "opennv-native-fnv-campaign-save/v61";
    internal const string BeforeProjectileLaunchSchema = "opennv-native-fnv-campaign-save/v60";
    internal const string BeforePendingSandboxStartSchema = "opennv-native-fnv-campaign-save/v59";
    internal const string BeforePlayerNotesSchema = "opennv-native-fnv-campaign-save/v58";
    internal const string BeforeReputationSchema = "opennv-native-fnv-campaign-save/v57";
    internal const string BeforeTerminalHackStateSchema = "opennv-native-fnv-campaign-save/v56";
    internal const string BeforeSandboxAdmissionSchema = "opennv-native-fnv-campaign-save/v55";
    internal const string BeforeObjectPhysicsSchema = "opennv-native-fnv-campaign-save/v54";
    internal const string BeforeIdleObjectsSchema = "opennv-native-fnv-campaign-save/v53";
    internal const string BeforeGrabEventsSchema = "opennv-native-fnv-campaign-save/v52";
    internal const string BeforeAggroWarningsSchema = "opennv-native-fnv-campaign-save/v51";
    internal const string BeforeTransientExplosionsSchema = "opennv-native-fnv-campaign-save/v50";
    internal const string BeforeAbilityScriptsSchema = "opennv-native-fnv-campaign-save/v49";
    internal const string FinishedRadioSchema = "opennv-native-fnv-campaign-save/v48";
    internal const string PlayerAudioSchema = "opennv-native-fnv-campaign-save/v47";
    internal const string ObjectPcmSchema = "opennv-native-fnv-campaign-save/v46";
    internal const string CorpseTransferSchema = "opennv-native-fnv-campaign-save/v45";
    internal const string ActivationRelaySchema = "opennv-native-fnv-campaign-save/v44";
    internal const string NativeSoundHistorySchema = "opennv-native-fnv-campaign-save/v43";
    internal const string TerminalResultsSchema = "opennv-native-fnv-campaign-save/v42";
    internal const string ClosedStageSchema = "opennv-native-fnv-campaign-save/v41";
    internal const string FinishedSpeechSchema = "opennv-native-fnv-campaign-save/v40";
    internal const string OccupiedIdleSchema = "opennv-native-fnv-campaign-save/v39";
    internal const string FactionRelationSchema = "opennv-native-fnv-campaign-save/v38";
    internal const string DeathHistorySchema = "opennv-native-fnv-campaign-save/v37";
    internal const string ProcedureSchema = "opennv-native-fnv-campaign-save/v36";
    internal const string BroadcastSchema = "opennv-native-fnv-campaign-save/v35";
    internal const string IndexedTagSchema = "opennv-native-fnv-campaign-save/v34";
    internal const string UnindexedTagSchema = "opennv-native-fnv-campaign-save/v33";
    internal const string StoppedPackageSchema = "opennv-native-fnv-campaign-save/v32";
    internal const string CreatureTravelSchema = "opennv-native-fnv-campaign-save/v31";
    internal const string RadioSchema = "opennv-native-fnv-campaign-save/v30";
    internal const string DialoguePackageSchema = "opennv-native-fnv-campaign-save/v29";
    internal const string EditorTravelSchema = "opennv-native-fnv-campaign-save/v28";
    internal const string SignedRaceSchema = "opennv-native-fnv-campaign-save/v27";
    internal const string ReferenceAccessSchema = "opennv-native-fnv-campaign-save/v26";
    internal const string ReferenceAccessLegacySchema = "opennv-native-fnv-campaign-save/v25";
    internal const string RaceOverridesSchema = "opennv-native-fnv-campaign-save/v24";
    internal const string ScriptValuesSchema = "opennv-native-fnv-campaign-save/v23";
    internal const string ObjectAnimationSchema = "opennv-native-fnv-campaign-save/v22";
    internal const string DestructionSchema = "opennv-native-fnv-campaign-save/v21";
    internal const string HitReactionSchema = "opennv-native-fnv-campaign-save/v20";
    internal const string DeathEventSchema = "opennv-native-fnv-campaign-save/v19";
    internal const string PatrolSchema = "opennv-native-fnv-campaign-save/v18";
    internal const string EncounterZoneSchema = "opennv-native-fnv-campaign-save/v17";
    internal const string ActorOverridesSchema = "opennv-native-fnv-campaign-save/v16";
    internal const string PackageMotionSchema = "opennv-native-fnv-campaign-save/v15";
    internal const string IngestiblesSchema = "opennv-native-fnv-campaign-save/v14";
    internal const string ViewPitchSchema = "opennv-native-fnv-campaign-save/v13";
    internal const string ReferenceStateSchema = "opennv-native-fnv-campaign-save/v12";
    internal const string QuestClockSchema = "opennv-native-fnv-campaign-save/v11";
    internal const string SkyLightingSchema = "opennv-native-fnv-campaign-save/v10";
    internal const string GlobalClockSchema = "opennv-native-fnv-campaign-save/v9";
    internal const string QuestScriptsSchema = "opennv-native-fnv-campaign-save/v8";
    internal const string FeetAnchoredSchema = "opennv-native-fnv-campaign-save/v7";
    internal const string CapsuleCenteredSchema = "opennv-native-fnv-campaign-save/v6";
    internal const string OpeningQuestEditorId = "VCG01";
    internal const short CompletedOpeningStage = 200;
    private const int PositionComponents = 3;
    private const int RotationComponents = 4;
    private const int PlayerControlCount = 7;
    private const int RolloverTextControlIndex = 5;
    private const int SneakingControlIndex = 6;
    private const float MinimumUnitQuaternionLengthSquared = 0.999f;
    private const float MaximumUnitQuaternionLengthSquared = 1.001f;

    internal static FalloutNativeCampaignState Capture(
        string saveCompatibilityId,
        FalloutFormKey activeCell,
        FalloutOpeningInventoryGrant grant,
        string playerName,
        FalloutNativeRaceSexSelection character,
        FalloutNativeVigorContract? vigorContract,
        FalloutNativeSpecialState special,
        FalloutNativeTagSkillContract? tagSkillContract,
        IReadOnlyList<FalloutNativeSkillIdentity> tagSkills,
        FalloutNativeTraitFarewellContract? traitFarewellContract,
        IReadOnlyList<FalloutNativeTraitIdentity> traits,
        FalloutPlayerControlState playerControls,
        IReadOnlyList<float> playerPosition,
        IReadOnlyList<float> playerRotation,
        IReadOnlyList<FalloutQuestSnapshot>? quests = null,
        FalloutQuestScriptsSnapshot? scripts = null,
        FalloutGlobalStateSnapshot? globals = null,
        FalloutGameTimeSnapshot? gameTime = null,
        FalloutSkyLightingSnapshot? skyLighting = null,
        IReadOnlyList<FalloutReferenceSnapshot>? references = null, string questEditorId = OpeningQuestEditorId,
        short stage = CompletedOpeningStage, bool characterCreationComplete = true, float playerViewPitchRadians = 0,
        FalloutPlayerActorValuesSnapshot? playerActorValues = null,
        FalloutPlayerTagSkillsSnapshot? tagSkillSlots = null,
        FalloutDetectionEventsSnapshot? detectionEvents = null,
        FalloutNativeFinishedSpeechSnapshot? finishedSpeech = null,
        FalloutFinishedSpeechStageScope? finishedSpeechStage = null,
        IReadOnlyList<FalloutQuestStageResultSnapshot>? questStageResults = null,
        FalloutQuestStageDriverFailure? stageResultFailure = null,
        IReadOnlyList<FalloutTerminalClosedSnapshot>? terminalResults = null,
        IReadOnlyList<FalloutNativeSkillIdentity>? skillCatalog = null,
        FalloutPlayerPackageAudioSnapshot? playerPackageAudio = null,
        FalloutPlayerSkillValuesSnapshot? playerSkillValues = null,
        FalloutPlayerAbilityScriptsSnapshot? playerAbilityScripts = null,
        FalloutTransientExplosionsSnapshot? transientExplosions = null,
        FalloutFastTravelSnapshot? fastTravel = null, bool validate = true, bool playerSneaking = false)
    {
        ArgumentNullException.ThrowIfNull(grant);
        if (playerActorValues is null) FalloutNativeVigorResolver.Validate(vigorContract ??
            throw new NotSupportedException("Legacy player values require their source creation contract."), special, allowUnspent: !characterCreationComplete);
        if (tagSkillSlots is null)
            FalloutNativeTagSkillResolver.Validate(tagSkillContract ??
                throw new NotSupportedException("Legacy player tags require their source creation contract."), tagSkills, allowUnspent: !characterCreationComplete);
        tagSkillSlots ??= FalloutPlayerTagSkills.FromLegacy(tagSkills);
        FalloutPlayerTagSkills.Validate(tagSkillSlots, tagSkills);
        skillCatalog ??= tagSkillContract?.Skills ?? throw new NotSupportedException("Player tags have no winning skill catalog.");
        if (tagSkillSlots.Slots.Any(skill => skill is not null && !skillCatalog.Contains(skill)))
            throw new InvalidDataException("Captured player tag slot differs from its winning AVIF identity.");
        ValidateTraits(traitFarewellContract, traits);
        var hasInventoryScripts = grant.Inventory.Items.Any(item => item.Variants?.Any(value => value.ScriptState is not null) == true) ||
            grant.Inventory.ScriptOrder is { Count: > 0 } || grant.Inventory.ScriptInitializations is { Count: > 0 } || grant.Inventory.PartedScripts is { Count: > 0 };
        if (hasInventoryScripts && (references is null || playerPackageAudio is null))
            throw new NotSupportedException("Retained player inventory scripts require the complete current campaign capture owner.");
        var state = new FalloutNativeCampaignState(
            references is not null ? playerPackageAudio is null ? ObjectPcmSchema : ExpectedSchema : skyLighting is not null ? QuestClockSchema : globals is null ? QuestScriptsSchema : GlobalClockSchema,
            saveCompatibilityId,
            activeCell,
            questEditorId,
            stage,
            playerName,
            character,
            special,
            tagSkills.OrderBy(value => value.RuntimeFormId).ToArray(),
            traits.OrderBy(value => value.RuntimeFormId).ToArray(),
            grant.Inventory.Items.OrderBy(value => value.RuntimeFormId)
                .Select(value => new FalloutNativeSavedItem(
                    value.RuntimeFormId,
                    value.EditorId,
                    value.RecordType,
                    value.Count, value.Variants, value.UnequipLocked))
                .ToArray(),
            grant.EquippedRuntimeFormIds.Order().ToArray(),
            [
                playerControls.Movement,
                playerControls.PipBoy,
                playerControls.Fighting,
                playerControls.PointOfView,
                playerControls.Looking,
                playerControls.RolloverText,
                playerControls.Sneaking,
            ],
            playerPosition.ToArray(),
            playerRotation.ToArray(), quests, scripts, globals, gameTime, skyLighting, references, grant.InventoryRandomState, characterCreationComplete,
            PlayerViewPitchRadians: playerViewPitchRadians, EncounterZones: references is null ? null : [], PlayerActorValues: playerActorValues,
            TagSkillSlots: tagSkillSlots, FactionRelations: [], DetectionEvents: detectionEvents, FinishedSpeech: finishedSpeech,
            FinishedSpeechStage: finishedSpeechStage, QuestStageResults: questStageResults, StageResultFailure: stageResultFailure,
            TerminalResults: references is null ? terminalResults : terminalResults ?? [], PlayerPackageAudio: playerPackageAudio,
            PlayerSkillValues: playerSkillValues, PlayerAbilityScripts: playerAbilityScripts,
            TransientExplosions: transientExplosions,
            FastTravel: references is not null && playerPackageAudio is not null ? fastTravel ?? FalloutFastTravelSnapshot.Initial : null,
            PlayerSneaking: playerSneaking,
            PlayerInventoryChangeEntries: references is not null && playerPackageAudio is not null ? grant.Inventory.ScriptOrder : null,
            PlayerInventoryScriptInitializations: references is not null && playerPackageAudio is not null ? grant.Inventory.ScriptInitializations : null,
            PlayerInventoryPartedScripts: grant.Inventory.PartedScripts);
        if (validate) Validate(state, saveCompatibilityId);
        return state;
    }

    internal static void Write(string path, FalloutNativeCampaignState state)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(path);
        ArgumentNullException.ThrowIfNull(state);
        Validate(state, state.SaveCompatibilityId);
        using var bytes = new MemoryStream();
        JsonSerializer.Serialize(bytes, state, SaveJson);
        bytes.Write(System.Text.Encoding.UTF8.GetBytes(System.Environment.NewLine));
        RuntimeAtomicSaveFile.Write(path, bytes.GetBuffer().AsSpan(0, checked((int)bytes.Length)));
    }

    // What a field holds when it is not in the file at all is left out: with everything in the world written down, that is most of a save.
    internal static readonly JsonSerializerOptions SaveJson = new()
    {
        TypeInfoResolver = new System.Text.Json.Serialization.Metadata.DefaultJsonTypeInfoResolver { Modifiers = { LeaveOutUnset } },
    };

    private static void LeaveOutUnset(System.Text.Json.Serialization.Metadata.JsonTypeInfo type)
    {
        foreach (var property in type.Properties)
        {
            if (property.AssociatedParameter is not { } parameter || property.IsRequired) continue;
            var plain = Nullable.GetUnderlyingType(property.PropertyType) is null && property.PropertyType.IsValueType;
            if (plain && !property.PropertyType.IsPrimitive && !property.PropertyType.IsEnum) continue;
            var unset = parameter.HasDefaultValue ? parameter.DefaultValue : plain ? Activator.CreateInstance(property.PropertyType) : null;
            // Nought and minus nought are equal but not the same, so fractions are always written.
            if (unset is null) property.ShouldSerialize = static (_, value) => value is not null;
            else if (unset is not (float or double)) property.ShouldSerialize = (_, value) => !unset.Equals(value);
        }
    }

    internal static FalloutNativeCampaignRestore Read(
        string path,
        string expectedSaveCompatibilityId,
        FalloutPluginStack stack,
        FalloutNativeVigorContract? vigorContract,
        FalloutNativeTagSkillContract? tagSkillContract,
        FalloutOpeningInventoryGrant? openingGrant,
        FalloutNativeTraitFarewellContract? traitFarewellContract,
        CancellationToken cancellation = default, Action<FalloutNativeCampaignReadPhase>? progress = null)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(path);
        ArgumentNullException.ThrowIfNull(stack);
        cancellation.ThrowIfCancellationRequested();
        var fullPath = Path.GetFullPath(path);
        FalloutNativeCampaignState? read;
        using (var file = File.OpenRead(fullPath)) read = JsonSerializer.Deserialize<FalloutNativeCampaignState>(file);
        var state = read ??
            throw new InvalidDataException($"Native campaign save is empty: {fullPath}");
        state = AdmitPreviousOwnerSchema(state);
        var originalAbilityAdmission = FalloutPlayerAbilitySaveAdmission.FromOriginalHeader(state);
        if (originalAbilityAdmission is not null)
        {
            if (state.PlayerSkillValues is not null || state.PlayerAbilityScripts is not null)
                throw new InvalidDataException("Earlier campaign schema cannot carry active-effect/skill state.");
            state = state with { Schema = ExpectedSchema };
        }
        ValidateCore(state, expectedSaveCompatibilityId, originalAbilityAdmission);
        if (state.PlayerPackageAudio is { } playerAudio)
            FalloutAnimationSoundEvents.ValidateSource(playerAudio.Events, stack, stack.RuntimeFormKey(0x14));
        var activeCell = stack.GetEffective(state.ActiveCell);
        if (activeCell.Signature != "CELL")
            throw new InvalidDataException(
                "Native campaign save active CELL differs from the live winning records.");
        if (state.FinishedSpeechStage is { } speechStage &&
            (stack.GetEffective(speechStage.Quest).Signature != "QUST" || stack.GetEffective(speechStage.Quest).IsDeleted))
            throw new InvalidDataException("Saved finished speech stage has no winning source quest.");
        var characterContract = FalloutNativeRaceSexResolver.Resolve(stack);
        FalloutNativeRaceSexResolver.Validate(characterContract, state.Character);
        if (state.Character.Face is { } face)
        {
            var player = stack.GetEffective(characterContract.Player);
            foreach (var (signature, bytes) in new[] { ("FGGS", face.SymmetricGeometry), ("FGGA", face.AsymmetricGeometry), ("FGTS", face.SymmetricTexture) })
                if (player.ReadSubrecords().Single(row => row.Signature == signature).Data.Length != bytes.Length)
                    throw new InvalidDataException("Saved face coefficient extent differs from the owned player model.");
            foreach (var id in face.HeadParts)
                if (stack.GetEffective(stack.RuntimeFormKey(id)).Signature != "HDPT") throw new InvalidDataException("Saved player head part is not an owned HDPT.");
        }
        if (state.PlayerActorValues is null)
        {
            FalloutNativeVigorResolver.Validate(vigorContract ??
                throw new NotSupportedException("Legacy player values require their source creation contract."), state.Special, allowUnspent: !state.CharacterCreationComplete);
            // Legacy saves held only seven BASE integers. Runtime modifiers
            // start at zero; current winning source abilities are re-evaluated.
            state = state with { PlayerActorValues = new FalloutPlayerActorValues(stack, legacy: state.Special).Capture() };
        }
        else _ = new FalloutPlayerActorValues(stack, state.PlayerActorValues);
        if (state.TagSkillSlots is null)
            FalloutNativeTagSkillResolver.Validate(tagSkillContract ??
                throw new NotSupportedException("Legacy player tags require their source creation contract."), state.TagSkills, allowUnspent: !state.CharacterCreationComplete);
        var tags = new FalloutPlayerTagSkills(stack, tagSkillContract?.Skills ?? FalloutNativeTagSkillResolver.ResolveSkills(stack),
            tagSkillContract?.RequiredCount, state.TagSkillSlots, state.TagSkills);
        state = state with { TagSkillSlots = tags.Capture() };
        ValidateTraits(traitFarewellContract, state.Traits);
        var expectedGrant = state.Scripts is not null ? null : FalloutNativeTraitFarewellResolver.ResolveGrant(
            traitFarewellContract ?? throw new NotSupportedException("Legacy inventory requires its source farewell contract."),
            openingGrant ?? throw new NotSupportedException("Legacy inventory requires its source opening grant."),
            state.TagSkills);
        var inventory = FalloutCampaignInventoryResolver.Resolve(
            stack,
            state.Inventory.Select(value => new FalloutCampaignInventoryRequest(
                value.RuntimeFormId,
                value.EditorId,
                value.RecordType,
                value.Count)).ToArray(),
            null);
        var savedItems = state.Inventory.ToDictionary(item => item.RuntimeFormId);
        inventory = inventory with
        {
            Items = inventory.Items.Select(item => item with
            { Variants = savedItems[item.RuntimeFormId].Variants, UnequipLocked = savedItems[item.RuntimeFormId].UnequipLocked }).ToArray(),
            ScriptOrder = state.PlayerInventoryChangeEntries,
            ScriptInitializations = state.PlayerInventoryScriptInitializations,
            PartedScripts = state.PlayerInventoryPartedScripts
        };
        var validatedInventory = new FalloutPlayerInventory();
        validatedInventory.Restore(inventory, state.EquippedRuntimeFormIds.ToArray(), state.InventoryRandomState);
        FalloutInventoryScriptState.ValidateInventory(stack, inventory.Items.Concat((state.References ?? [])
            .SelectMany(reference => reference.Inventory is { } contents ? contents.Contents.Inventory.Items : [])));
        FalloutWeaponRecharge.ValidateSource(stack, inventory.Items.Concat((state.References ?? [])
            .SelectMany(reference => reference.Inventory is { } contents ? contents.Contents.Inventory.Items : [])));
        if (!inventory.Items.OrderBy(value => value.RuntimeFormId)
                .Select(value => (value.RuntimeFormId, value.EditorId, value.RecordType, value.Count))
                .SequenceEqual(state.Inventory.OrderBy(value => value.RuntimeFormId)
                    .Select(value =>
                        (value.RuntimeFormId, value.EditorId, value.RecordType, value.Count))))
            throw new InvalidDataException(
                "Native campaign save inventory differs from the live winning records.");
        if (state.Scripts is null && (!state.Inventory.OrderBy(value => value.RuntimeFormId)
                .Select(value => (value.RuntimeFormId, value.EditorId, value.RecordType, value.Count))
                .SequenceEqual(expectedGrant!.Inventory.Items.OrderBy(value => value.RuntimeFormId)
                    .Select(value =>
                        (value.RuntimeFormId, value.EditorId, value.RecordType, value.Count))) ||
            !state.EquippedRuntimeFormIds.Order()
                .SequenceEqual(expectedGrant!.EquippedRuntimeFormIds.Order())))
            throw new InvalidDataException(
                "Native campaign save loadout differs from the live farewell/tag-skill contract.");
        var runtimeReferences = new FalloutRuntimeReferences(stack);
        runtimeReferences.Restore(state.RuntimeReferences, state.TransientExplosions);
        var transientExplosions = new FalloutTransientExplosions(stack, runtimeReferences);
        transientExplosions.Restore(state.TransientExplosions);
        foreach (var mine in state.DynamicMines ?? []) mine.Validate(stack, runtimeReferences);
        var mineIds = (state.DynamicMines ?? []).Select(mine => mine.RuntimeId).ToArray();
        if (mineIds.Distinct().Count() != mineIds.Length || !mineIds.ToHashSet().SetEquals(runtimeReferences.Capture().References
            .Where(reference => reference.Kind == FalloutRuntimeReferenceKind.Projectile).Select(reference => reference.Id)))
            throw new InvalidDataException("Runtime projectile identity lost or duplicated its persistent state.");
        FalloutQuestState? validatedQuests = null;
        FalloutScriptValueStore? validatedValues = null;
        if (state.Quests is not null)
        {
            validatedQuests = new FalloutQuestState(stack);
            validatedQuests.Restore(state.Quests);
        }
        if (state.QuestStageResults is { } stageResults)
        {
            var stages = new FalloutQuestStages(stack, validatedQuests ?? new FalloutQuestState(stack),
                (_, _, _) => throw new InvalidDataException("Stage-result validation cannot execute source programs."),
                _ => throw new InvalidDataException("Stage-result validation cannot execute source predicates."));
            stages.RestoreResults(stageResults);
        }
        if (state.TerminalResults is { } terminalResults)
            FalloutTerminalMenu.ValidateClosed(stack, terminalResults, state.QuestStageResults ?? []);
        if (state.Scripts is { } savedScripts)
        {
            new FalloutQuestObjectFlags(stack).Restore(savedScripts.Session?.QuestObjects);
            new FalloutChallenges(stack, new()).Restore(savedScripts.Challenges);
            savedScripts.MiscStatistics?.Validate();
            foreach (var placed in state.PlacedAtRuntime ?? []) stack.AddPlaced(placed);
            using var radioWorld = new FalloutReferenceWorld(stack);
            new FalloutRadioStations(stack, radioWorld, new()).Restore(savedScripts.Radio);
            validatedValues = new FalloutScriptValueStore();
            validatedValues.Restore(savedScripts.Values);
            if (state.Quests is not null)
                ValidateQuestValueHandles(stack, state.Quests, validatedValues, transientExplosions);
        }
        if (state.Globals is not null) FalloutGlobalState.Read(stack).Restore(state.Globals);
        if (state.SkyLighting is not null) FalloutSkyLightingState.ValidateSnapshot(stack, state.SkyLighting);
        if (state.PipBoyLight is { } pipBoyLight && pipBoyLight.SourceHash != FalloutPipBoyLight.Read(stack).SourceHash)
            throw new InvalidDataException("Saved Pip-Boy light source changed.");
        if (state.PlayerRegions is { } playerRegions)
        {
            if (state.References is null) throw new InvalidDataException("Saved player region cache has no reference world.");
            _ = FalloutPlayerRegionMembership.Restore(stack, playerRegions, state.ActiveCell);
        }
        if (state.Music is not null) _ = FalloutMusicType.ValidateSnapshot(stack, state.Music);
        if (state.References is not null)
        {
            progress?.Invoke(FalloutNativeCampaignReadPhase.NavigationPreparing);
            FalloutNavigationSources.PrepareSavedTravel(stack, state.References, cancellation);
            progress?.Invoke(FalloutNativeCampaignReadPhase.NavigationReady);
            using var references = new FalloutReferenceWorld(stack, validatedValues);
            references.RestorePlacedAtRuntime(state.PlacedAtRuntime);
            if (state.FormLists is { } formLists) references.FormLists.Restore(formLists);
            if (state.LeveledItems is { } leveledItems) references.LeveledItems.Restore(leveledItems);
            if (state.ActorBaseFlags is { } baseFlags) references.ActorBaseFlags.Restore(baseFlags);
            references.RuntimeReferences.Restore(state.RuntimeReferences, state.TransientExplosions);
            references.TransientExplosions.Restore(state.TransientExplosions);
            references.RestoreDynamicMines(state.DynamicMines);
            references.RestoreEncounterZones(state.EncounterZones);
            references.Restore(state.References);
            references.RestoreDetection(state.DetectionEvents);
            if (state.FinishedSpeech is { } finishedSpeech) RuntimeNativeSpeech.ValidateFinishedState(stack, references, finishedSpeech);
            references.ValidateValueHandles();
            references.RestoreActorOverrides(state.ActorOverrides);
            references.RestoreFactionRelations(state.FactionRelations);
            references.RestoreReputations(state.Reputations);
            references.RestoreScriptFacts(state.ScriptFacts);
            references.RestorePlacesLeft(state.PlacesLeft);
            references.SetOwnMarker(state.OwnMarker);
            references.PlayerNotes.Restore(state.PlayerNotes);
            references.PlayerCaravanCards.Restore(state.PlayerCaravanCards);
            references.RestoreDroppedItems(state.DroppedItems);
        }
        validatedValues?.Arrays.ValidateRestoredRoots();
        foreach (var form in validatedValues?.Arrays.Forms ?? [])
            transientExplosions.ValidateFormHandle(form);
        if (state.Schema is CorpseTransferSchema or ActivationRelaySchema or NativeSoundHistorySchema or TerminalResultsSchema or ClosedStageSchema or FinishedSpeechSchema or OccupiedIdleSchema or FactionRelationSchema) state = state with { Schema = ObjectPcmSchema };
        if (state.Schema is not (ExpectedSchema or ObjectPcmSchema) && state.References is not null)
            state = state with
            {
                Schema = state.Schema is DeathHistorySchema or ProcedureSchema ? ObjectPcmSchema : state.Schema,
                References = RestoreLegacyDeathCounts(state),
                FactionRelations = []
            };
        if (state.Schema is ExpectedSchema or ObjectPcmSchema && state.References is not null)
            state = state with { QuestStageResults = state.QuestStageResults ?? [], TerminalResults = state.TerminalResults ?? [] };
        if (originalAbilityAdmission is not null)
            state = originalAbilityAdmission.CompleteOriginalRead(state, stack) with { TransientExplosions = new(0, []), FastTravel = FalloutFastTravelSnapshot.Initial };
        Validate(state, expectedSaveCompatibilityId);
        cancellation.ThrowIfCancellationRequested();
        return new FalloutNativeCampaignRestore(state, inventory, originalAbilityAdmission);
    }

    internal static void ValidateTraits(FalloutNativeTraitFarewellContract? contract, IReadOnlyList<FalloutNativeTraitIdentity> traits)
    {
        if (contract is not null) FalloutNativeTraitFarewellResolver.ValidateTraits(contract, traits);
        else if (traits.Count != 0) throw new InvalidDataException("Saved traits have no source creation contract.");
    }

    private static IReadOnlyList<FalloutReferenceSnapshot>? RestoreLegacyDeathCounts(FalloutNativeCampaignState state) =>
        state.Schema is ExpectedSchema or PlayerAudioSchema or ObjectPcmSchema or CorpseTransferSchema or ActivationRelaySchema or NativeSoundHistorySchema or TerminalResultsSchema or ClosedStageSchema or FinishedSpeechSchema or OccupiedIdleSchema or FactionRelationSchema or DeathHistorySchema ? state.References : state.References?.Select(reference => reference with
        { DeathCount = reference.Injury?.DeathInventoryGranted == true ? 1 : null }).ToArray();

    private static void ValidateQuestValueHandles(FalloutPluginStack stack,
        IReadOnlyList<FalloutQuestSnapshot> snapshots, FalloutScriptValueStore values, FalloutTransientExplosions transientExplosions)
    {
        foreach (var snapshot in snapshots)
        {
            var quest = stack.GetEffective(snapshot.Quest);
            var script = FalloutScriptLocals.AttachedScript(stack, quest);
            if (script is null) continue;
            foreach (var declaration in FalloutScriptLocals.ReadDeclarations(script).Values)
            {
                if (declaration.Kind is not (FalloutScriptLocalKind.String or FalloutScriptLocalKind.Array or FalloutScriptLocalKind.Form)) continue;
                if (!snapshot.Variables.TryGetValue(declaration.Index, out var raw))
                    throw new InvalidDataException("Saved quest value local is absent from its winning declaration.");
                if (declaration.Kind == FalloutScriptLocalKind.Form) transientExplosions.ValidateFormHandle(raw);
                values.ValidateLocal(declaration.Kind, raw, $"{snapshot.Quest}:{declaration.Index}");
            }
        }
    }

    internal static FalloutNativeCampaignState WithWorldState(
        FalloutNativeCampaignState state,
        FalloutFormKey activeCell,
        IReadOnlyList<float> playerPosition,
        IReadOnlyList<float> playerRotation, float? playerViewPitchRadians = null)
    {
        ArgumentNullException.ThrowIfNull(state);
        Validate(state, state.SaveCompatibilityId);
        var updated = state with
        {
            Schema = state.References is not null ? state.PlayerPackageAudio is null ? ObjectPcmSchema : ExpectedSchema : state.SkyLighting is not null ? QuestClockSchema : state.Globals is null ? QuestScriptsSchema : GlobalClockSchema,
            ActiveCell = activeCell,
            PlayerPosition = playerPosition.ToArray(),
            PlayerRotation = playerRotation.ToArray(),
            PlayerViewPitchRadians = playerViewPitchRadians ?? RestorePlayerViewPitch(state),
            EncounterZones = state.References is null ? null : state.EncounterZones ?? [],
            TagSkillSlots = state.TagSkillSlots ?? FalloutPlayerTagSkills.FromLegacy(state.TagSkills),
            References = RestoreLegacyDeathCounts(state),
            QuestStageResults = state.References is null ? null : state.QuestStageResults ?? [],
            TerminalResults = state.References is null ? null : state.TerminalResults ?? [],
        };
        Validate(updated, state.SaveCompatibilityId);
        return updated;
    }

    internal static float RestorePlayerViewPitch(FalloutNativeCampaignState state)
    {
        Validate(state, state.SaveCompatibilityId);
        // Saves through v12 did not capture the independent desktop look angle.
        return state.PlayerViewPitchRadians ?? 0;
    }

    internal static float[] RestorePlayerPosition(FalloutNativeCampaignState state, float legacyCapsuleCenterHeight)
    {
        Validate(state, state.SaveCompatibilityId);
        if (!float.IsFinite(legacyCapsuleCenterHeight) || legacyCapsuleCenterHeight <= 0.0f)
            throw new ArgumentOutOfRangeException(nameof(legacyCapsuleCenterHeight));
        var position = state.PlayerPosition.ToArray();
        if (state.Schema == CapsuleCenteredSchema)
            position[1] -= legacyCapsuleCenterHeight;
        if (position.Any(value => !float.IsFinite(value)))
            throw new InvalidDataException("Native saved player anchor conversion is non-finite.");
        return position;
    }

    internal static FalloutPlayerControlState RestorePlayerControls(
        FalloutNativeCampaignState state)
    {
        Validate(state, state.SaveCompatibilityId);
        return new FalloutPlayerControlState(
            state.PlayerControls[0],
            state.PlayerControls[1],
            state.PlayerControls[2],
            state.PlayerControls[3],
            state.PlayerControls[4],
            state.PlayerControls[RolloverTextControlIndex],
            state.PlayerControls[SneakingControlIndex]);
    }

    private static void ValidateInventoryScriptShape(FalloutNativeCampaignState state)
    {
        if (state.Schema != ExpectedSchema && (state.PlayerInventoryChangeEntries is not null || state.PlayerInventoryScriptInitializations is not null))
            throw new InvalidDataException("Earlier campaign schemas cannot own inventory script traversal/calls.");
        var actual = state.Inventory.SelectMany(item => item.Variants ?? []).Where(value => value.ScriptState is not null)
            .Select(value => value.ScriptState!.Identity).ToHashSet();
        if (state.PlayerInventoryChangeEntries is { } order &&
            (order.Any(entry => entry is null || entry.Item.ObjectId == 0 || entry.Instances is null || entry.BaseContribution is < 0) ||
             order.Select(entry => entry.Item).Distinct().Count() != order.Count ||
             order.SelectMany(entry => entry.Instances).Any(identity => identity == Guid.Empty || !actual.Contains(identity)) ||
             order.SelectMany(entry => entry.Instances).Distinct().Count() != order.Sum(entry => entry.Instances.Count) ||
             !actual.SetEquals(order.SelectMany(entry => entry.Instances))))
            throw new InvalidDataException("Saved player inventory script traversal lost or invented an actual event list.");
        if (state.PlayerInventoryScriptInitializations?.Any(call => call is null || !actual.Contains(call.Identity)) == true)
            throw new InvalidDataException("Saved player initialization call lost its actual event-list identity.");
    }

    private static void ValidateObjectPhysicsSchema(FalloutNativeCampaignState state)
    {
        if (state.Schema != ExpectedSchema && state.References?.Any(reference => reference.ObjectPhysics is not null) == true)
            throw new InvalidDataException("Earlier campaign schemas cannot own dynamic object physics.");
    }

    private static void ValidateIdleObjectSchema(FalloutNativeCampaignState state)
    {
        if (state.Schema != ExpectedSchema && state.References?.Any(reference =>
                reference.FurnitureContinuation?.IdleState?.ActiveAnimation?.Objects is not null ||
                reference.DialogueContinuation?.IdleState?.ActiveAnimation?.Objects is not null ||
                reference.PackageBindingFailure?.IdleState?.ActiveAnimation?.Objects is not null ||
                reference.PackageBindingFailure?.IndependentIdle?.Animation.Objects is not null) == true)
            throw new InvalidDataException("Earlier campaign schemas cannot own idle animation object bindings.");
    }

    private static void ValidateTerminalHackStateSchema(FalloutNativeCampaignState state)
    {
        if (state.Schema != ExpectedSchema && state.References?.Any(reference => reference.TerminalHackState is not null) == true)
            throw new InvalidDataException("Earlier campaign schemas cannot own retained terminal hacking results.");
    }

    private static void ValidateReputationSchema(FalloutNativeCampaignState state)
    {
        if (state.Schema != ExpectedSchema && state.Reputations is not null)
            throw new InvalidDataException("Earlier campaign schemas cannot own retained reputation history.");
        if (state.Reputations is not null && state.References is null)
            throw new InvalidDataException("Saved reputation history has no reference world.");
        if (state.Reputations is { } reputations) FalloutReferenceWorld.ValidateReputations(reputations);
    }

    private static void ValidatePlayerNotesSchema(FalloutNativeCampaignState state)
    {
        if (state.Schema != ExpectedSchema && state.PlayerNotes is not null)
            throw new InvalidDataException("Earlier campaign schema cannot own collected-note membership.");
        if (state.PlayerNotes is { } notes)
        {
            if (state.References is null || notes.Notes is null || !notes.Known && notes.Notes.Count != 0 ||
                notes.Notes.Any(note => string.IsNullOrWhiteSpace(note.OwnerPlugin) || note.ObjectId is 0 or > FalloutFormKey.ObjectIdMask))
                throw new InvalidDataException("Saved collected-note membership has no valid reference world or identity.");
        }
    }

    private static void ValidatePlayerRegionCache(FalloutNativeCampaignState state)
    {
        if (state.PlayerRegions is { } cache && (state.References is null || cache.Cell != state.ActiveCell ||
            cache.CellRegions is null || cache.Current is null ||
            cache.EntryPosition is { } position && (position.Count != 3 || position.Any(value => !float.IsFinite(value)))))
            throw new InvalidDataException("Saved player region cache has invalid CELL or entry inputs.");
    }

    private static void ValidatePlayerCaravanSchema(FalloutNativeCampaignState state)
    {
        if (state.Schema != ExpectedSchema && state.PlayerCaravanCards is not null)
            throw new InvalidDataException("Earlier campaign schemas cannot own Caravan card membership.");
        if (state.PlayerCaravanCards is not { } cards) return;
        if (state.References is null || cards.First is null || cards.Second is null ||
            !cards.Known && (cards.First.Count != 0 || cards.Second.Count != 0) ||
            cards.First.Concat(cards.Second).Any(card => string.IsNullOrWhiteSpace(card.OwnerPlugin) ||
                card.ObjectId is 0 or > FalloutFormKey.ObjectIdMask))
            throw new InvalidDataException("Saved Caravan membership has no valid reference world or identity.");
        cards.Purse?.Validate();
    }

    private static bool HasGeneratedWeaponCharge(FalloutNativeCampaignState state)
    {
        static bool Generated(IReadOnlyList<FalloutItemVariant>? variants) => variants?.Any(extra =>
            extra.Magazine is { } magazine && (magazine.Generated || magazine.RechargeSeconds != 0)) == true;
        return state.Inventory?.Any(item => Generated(item.Variants)) == true ||
            state.DroppedItems?.Any(item => Generated([item.Item])) == true ||
            state.References?.Any(reference => reference.Inventory?.Contents.Inventory.Items.Any(item => Generated(item.Variants)) == true ||
                reference.Engagement?.WeaponHandling?.Magazines.Any(magazine => magazine.Generated) == true) == true ||
            state.WeaponHandling?.Magazines.Any(magazine => magazine.Generated) == true;
    }

    internal static FalloutNativeCampaignState AdmitPreviousOwnerSchema(FalloutNativeCampaignState state)
    {
        if (state.Schema != ExpectedSchema && (state.RuntimeReferences is not null || state.DynamicMines is not null))
            throw new InvalidDataException("Earlier campaign schemas cannot own persistent runtime projectile identities.");
        if (state.Schema != ExpectedSchema && state.References?.Any(reference => reference.PackageMotion?.FindFood is not null) == true)
            throw new InvalidDataException("Earlier campaign schemas cannot own Find Food procedure continuations.");
        if (state.Schema == BeforeDynamicMineSchema) state = state with { Schema = ExpectedSchema };
        if (state.Schema != ExpectedSchema && state.References?.Any(reference => reference.Mine is not null) == true)
            throw new InvalidDataException("Earlier campaign schemas cannot own mine continuations.");
        if (state.Schema != ExpectedSchema && state.References?.Any(reference => reference.PackageMotion?.EatPackage?.Creature is not null ||
            reference.CreatureScriptIdle?.Owner == "eat") == true)
            throw new InvalidDataException("Earlier campaign schemas cannot own Creature Eat producer continuations.");
        if (state.Schema == BeforeMineSchema) state = state with { Schema = ExpectedSchema };
        if (state.Schema != ExpectedSchema && (state.PlayerFatigueKnockout is not null ||
            state.References?.Any(reference => reference.FatigueKnockout is not null) == true))
            throw new InvalidDataException("Earlier campaign schemas cannot own fatigue physical knockout continuations.");
        if (state.Schema != ExpectedSchema && (state.PlayerActorValues?.Values.ContainsKey(22) == true ||
            state.References?.Any(reference => reference.ActorValues?.ContainsKey("fatigue") == true) == true))
            throw new InvalidDataException("Earlier campaign schemas cannot own fatigue damage/recovery pools.");
        if (state.Schema == BeforeFatigueSchema) state = state with { Schema = ExpectedSchema };
        if (state.Schema != ExpectedSchema && HasGeneratedWeaponCharge(state))
            throw new InvalidDataException("Earlier campaign schemas cannot own generated weapon charge or recharge clocks.");
        if (state.Schema == BeforeWeaponRechargeSchema) state = state with { Schema = ExpectedSchema };
        if (state.Schema != ExpectedSchema &&
            (state.PlayerActorValues?.KarmaSource is not null || state.PlayerActorValues?.Values.ContainsKey(23) == true ||
             state.Scripts?.Notifications?.Pending?.Any(value => FalloutKarma.IsNotice(value.Event.Kind)) == true ||
             state.Scripts?.Notifications?.Current is { } karmaNotice && FalloutKarma.IsNotice(karmaNotice.Event.Kind)))
            throw new InvalidDataException("Earlier campaign schemas cannot own Karma pool receipts or source notices.");
        if (state.Schema == BeforeKarmaSchema) state = state with { Schema = ExpectedSchema };
        if (state.Schema != ExpectedSchema &&
            (state.Scripts?.Notifications?.Pending?.Any(value => value.Event.Kind is FalloutHudEventKind.ItemUnequipped or FalloutHudEventKind.ItemEquipped) == true ||
             state.Scripts?.Notifications?.Current?.Event.Kind is FalloutHudEventKind.ItemUnequipped or FalloutHudEventKind.ItemEquipped))
            throw new InvalidDataException("Earlier campaign schemas cannot own source equipment notices.");
        if (state.Schema == BeforeUnequipNoticeSchema) state = state with { Schema = ExpectedSchema };
        if (state.Schema != ExpectedSchema && (state.PlayerInventoryChangeEntries is not null || state.PlayerInventoryScriptInitializations is not null))
            throw new InvalidDataException("Earlier campaign schemas cannot own retained inventory script traversal/calls.");
        if (state.Schema == BeforeInventoryScriptsSchema) state = state with { Schema = ExpectedSchema };
        if (state.Schema != ExpectedSchema && state.References?.Any(reference => reference.PendingSandboxStart?.SelectionAttempts is not null) == true)
            throw new InvalidDataException("Earlier campaign schemas cannot own a creature pending Sandbox start.");
        if (state.Schema == BeforeCreaturePendingSandboxSchema) state = state with { Schema = ExpectedSchema };
        if (state.Schema != ExpectedSchema && state.References?.Any(reference => reference.PackageStartLocation is not null) == true)
            throw new InvalidDataException("Earlier campaign schemas cannot own an actor package-start location.");
        if (state.Schema == BeforePackageStartLocationSchema) state = state with { Schema = ExpectedSchema };
        if (state.Schema != ExpectedSchema &&
            (state.Scripts?.Notifications?.Pending?.Any(value => value.Event.Kind == FalloutHudEventKind.ExecutableNotice) == true ||
             state.Scripts?.Notifications?.Current?.Event.Kind == FalloutHudEventKind.ExecutableNotice))
            throw new InvalidDataException("Earlier campaign schemas cannot own executable HUD notices.");
        if (state.Schema == BeforeExecutableNoticeSchema) state = state with { Schema = ExpectedSchema };
        ValidatePlayerCaravanSchema(state);
        ValidatePlayerRegionCache(state);
        state.PlayerProjectileLaunch?.Validate();
        if (state.Schema == BeforeCaravanCardsSchema) state = state with { Schema = ExpectedSchema };
        if (state.Schema != ExpectedSchema && state.References?.Any(reference => reference.ProjectileLaunch is not null ||
            reference.CorpseEquipment?.LaunchRefusal is not null) == true)
            throw new InvalidDataException("Earlier campaign schemas cannot own projectile launch process state.");
        if (state.Schema == BeforeProjectileLaunchSchema) state = state with { Schema = ExpectedSchema };
        if (state.Schema != ExpectedSchema && state.References?.Any(reference => reference.PendingSandboxStart is not null) == true)
            throw new InvalidDataException("Earlier campaign schemas cannot own a pending native Sandbox start.");
        if (state.Schema == BeforePendingSandboxStartSchema) state = state with { Schema = ExpectedSchema };
        ValidatePlayerNotesSchema(state);
        if (state.Schema == BeforePlayerNotesSchema) state = state with { Schema = ExpectedSchema };
        ValidateReputationSchema(state);
        if (state.Schema == BeforeReputationSchema) state = state with { Schema = ExpectedSchema };
        ValidateTerminalHackStateSchema(state);
        if (state.Schema == BeforeTerminalHackStateSchema) state = state with { Schema = ExpectedSchema };
        if (state.Schema != ExpectedSchema && state.References?.Any(reference => reference.SandboxAdmissionFailure is not null) == true)
            throw new InvalidDataException("Earlier campaign schemas cannot own stopped Sandbox admission.");
        if (state.Schema == BeforeSandboxAdmissionSchema) state = state with { Schema = ExpectedSchema };
        ValidateObjectPhysicsSchema(state);
        if (state.Schema == BeforeObjectPhysicsSchema) state = state with { Schema = ExpectedSchema };
        ValidateIdleObjectSchema(state);
        if (state.Schema == BeforeIdleObjectsSchema) state = state with { Schema = ExpectedSchema };
        if (state.Schema != ExpectedSchema && state.References?.Any(reference => reference.GrabEvents is not null) == true)
            throw new InvalidDataException("Earlier campaign schemas cannot own grab/release event marks.");
        if (state.Schema == BeforeGrabEventsSchema) state = state with { Schema = ExpectedSchema };
        if (state.Schema != ExpectedSchema && state.References?.Any(reference => reference.AggroWarning is not null) == true)
            throw new InvalidDataException("Earlier campaign schemas cannot own aggro warning state.");
        if (state.Schema == BeforeAggroWarningsSchema) return state with { Schema = ExpectedSchema };
        if (state.Schema != ExpectedSchema && (state.Music is not null || state.TransientExplosions is not null || state.FastTravel is not null))
            throw new InvalidDataException("Earlier campaign schemas cannot own music, transient explosion or travel policy state.");
        return state.Schema == BeforeTransientExplosionsSchema ? state with { Schema = ExpectedSchema, TransientExplosions = new(0, []), FastTravel = FalloutFastTravelSnapshot.Initial } : state;
    }

    private static void Validate(
        FalloutNativeCampaignState state,
        string expectedSaveCompatibilityId) => ValidateCore(state, expectedSaveCompatibilityId, null);

    private static void ValidateCore(
        FalloutNativeCampaignState state,
        string expectedSaveCompatibilityId,
        FalloutPlayerAbilitySaveAdmission? originalAbilityAdmission)
    {
        if (state.Schema != ExpectedSchema && HasGeneratedWeaponCharge(state))
            throw new InvalidDataException("Generated weapon charge requires the current campaign schema.");
        if (state.Schema == BeforeInventoryScriptsSchema) state = state with { Schema = ExpectedSchema };
        ValidatePlayerNotesSchema(state);
        ValidatePlayerCaravanSchema(state);
        ValidatePlayerRegionCache(state);
        if (state.DroppedItems is { } dropped)
        {
            foreach (var item in dropped) item.ValidateState();
            if (dropped.Select(item => item.Identity).Distinct().Count() != dropped.Count)
                throw new InvalidDataException("Saved dynamic dropped reference identity is duplicated.");
        }
        ValidateReputationSchema(state);
        ValidateTerminalHackStateSchema(state);
        if (state.Schema != ExpectedSchema && state.References?.Any(reference => reference.SandboxAdmissionFailure is not null) == true)
            throw new InvalidDataException("Earlier campaign schemas cannot own stopped Sandbox admission.");
        ValidateObjectPhysicsSchema(state);
        ValidateIdleObjectSchema(state);
        if (state.Schema != ExpectedSchema && state.References?.Any(reference => reference.GrabEvents is not null) == true)
            throw new InvalidDataException("Earlier campaign schemas cannot own grab/release event marks.");
        if (state.Schema != ExpectedSchema && state.References?.Any(reference => reference.AggroWarning is not null) == true)
            throw new InvalidDataException("Aggro warning state requires the current campaign schema.");
        if (state.Schema != ExpectedSchema && (state.Music is not null || state.TransientExplosions is not null || state.FastTravel is not null))
            throw new InvalidDataException("Music, transient explosions and travel policy require the current campaign schema.");
        if (state.Schema == ExpectedSchema && state.TransientExplosions is null && originalAbilityAdmission is null)
            throw new InvalidDataException("Current campaign save is missing its transient explosion allocator.");
        if (state.Schema == ExpectedSchema && state.FastTravel is null && originalAbilityAdmission is null)
            throw new InvalidDataException("Current campaign save is missing its travel policy.");
        if (state.TransientExplosions is { } transientExplosions) FalloutTransientExplosions.ValidateSnapshot(transientExplosions);
        var abilityAuthorityState = state;
        if (state.Inventory is null) throw new InvalidDataException("Saved campaign inventory is absent.");
        if (state.Schema != ExpectedSchema && state.FinishedSpeech?.ActiveRadio is not null)
            throw new InvalidDataException("Legacy campaign schema contains future active radio continuation.");
        if (state.Schema != ExpectedSchema && (state.References?.Any(reference =>
                reference.AnimationSoundEvents?.Events.Any(entry => entry.Playback?.SourceBone is not null) == true) == true ||
                state.PlayerPackageAudio?.Events.Events.Any(entry => entry.Playback?.SourceBone is not null) == true))
            throw new InvalidDataException("Legacy campaign schema contains future source sound bone continuation.");
        if (state.Schema is not (ExpectedSchema or FinishedRadioSchema) && state.References?.Any(reference => reference.DeferredPackageContinuation is not null) == true)
            throw new InvalidDataException("Legacy campaign schema contains future deferred actor packages.");
        if (state.Schema is not (ExpectedSchema or FinishedRadioSchema) && state.FinishedSpeech?.FinishedRadio is not null)
            throw new InvalidDataException("Legacy campaign schema contains future ended radio history.");
        if (state.Schema is not (ExpectedSchema or FinishedRadioSchema or PlayerAudioSchema) && state.PlayerPackageAudio is not null)
            throw new InvalidDataException("Legacy campaign schema contains future player package sound history.");
        if (state.Schema is ExpectedSchema or FinishedRadioSchema or PlayerAudioSchema && state.References is not null && state.PlayerPackageAudio is null)
            throw new InvalidDataException("Saved campaign is missing its player package sound owner.");
        state.PlayerPackageAudio?.Events.Validate();
        if (state.PlayerPackageAudio is { } playerAudio && state.Scripts?.Session?.PlayerPackage?.SoundRandomState is { } packageRandom &&
            playerAudio.RandomState != packageRandom)
            throw new InvalidDataException("Player package and audio random state disagree.");
        if (state.Schema is FinishedRadioSchema or PlayerAudioSchema or ObjectPcmSchema) state = state with { Schema = ExpectedSchema };
        if (state.Schema != ExpectedSchema && state.References?.Any(reference => reference.DoorMotion?.ScriptSequence is not null) == true)
            throw new InvalidDataException("Legacy campaign schema contains future scripted door animation state.");
        if (state.Schema != ExpectedSchema && state.References?.Any(reference =>
            reference.ObjectAnimations?.Any(clock => !clock.ScriptSelected) == true) == true)
            throw new InvalidDataException("Legacy campaign schema contains future automatic object animation state.");
        if (state.Schema != ExpectedSchema && state.References?.Any(reference =>
            reference.AnimationSoundEvents is { } sounds && (sounds.OpaqueError is not null || sounds.Faults is not null ||
                sounds.Events.Any(entry => entry.Playback is not null))) == true)
            throw new InvalidDataException("Legacy campaign schema contains future PCM or source-fault continuation.");
        if (state.Schema == CorpseTransferSchema) state = state with { Schema = ExpectedSchema };
        if (state.Schema != ExpectedSchema && state.References?.Any(reference => reference.CorpseEquipment is not null) == true)
            throw new InvalidDataException("Legacy campaign schema contains future corpse equipment continuation.");
        if (state.Schema == ActivationRelaySchema) state = state with { Schema = ExpectedSchema };
        if (state.Schema != ExpectedSchema && state.References?.Any(reference => reference.ActivationRelay is not null) == true)
            throw new InvalidDataException("Legacy campaign schema contains future activation-parent cycles.");
        if (state.Schema == NativeSoundHistorySchema) state = state with { Schema = ExpectedSchema };
        if (state.Schema != ExpectedSchema && state.References?.Any(reference =>
            reference.AnimationSoundEvents is not null || reference.HitReactionFaults is not null ||
            reference.PackageBindingFailure?.IndependentIdle is not null) == true)
            throw new InvalidDataException("Legacy campaign schema contains future native sound/hit-reaction history.");
        // A prior save supplies no historical completion. Empty history starts
        // only when a new native event is actually observed after cold loading.
        if (state.Schema == TerminalResultsSchema) state = state with { Schema = ExpectedSchema };
        if (state.Schema != ExpectedSchema && state.TerminalResults is not null)
            throw new InvalidDataException("Legacy campaign schema contains future closed terminal results.");
        if (state.Schema == ExpectedSchema && state.References is not null && state.TerminalResults is null)
            throw new InvalidDataException("Saved campaign is missing its closed terminal result owner.");
        if (state.TerminalResults is not null && state.References is null)
            throw new InvalidDataException("Saved terminal results have no retained reference world.");
        if (state.TerminalResults is { } terminalResults)
        {
            FalloutTerminalMenu.ValidateClosedShape(terminalResults);
            if (terminalResults.Any(menu => state.References!.Count(reference => reference.Reference == menu.Reference) != 1))
                throw new InvalidDataException("Saved terminal has no unique retained placed reference state.");
        }
        if (state.Schema != ExpectedSchema && state.References?.Any(reference => reference.PendingPackageSelection is not null) == true)
            throw new InvalidDataException("Legacy campaign schema contains future pending actor selection.");
        if (state.Schema == ClosedStageSchema) state = state with { Schema = ExpectedSchema };
        if (state.Schema != ExpectedSchema && (state.QuestStageResults is not null || state.StageResultFailure is not null))
            throw new InvalidDataException("Legacy campaign schema contains future quest-stage execution receipts.");
        if (state.Schema != ExpectedSchema && state.References?.Any(reference => reference.HeadTracking is not null) == true)
            throw new InvalidDataException("Legacy campaign schema contains future native head-tracking continuation.");
        if (state.Schema == ExpectedSchema && state.References is not null && state.QuestStageResults is null)
            throw new InvalidDataException("Saved campaign is missing its closed quest-stage result owner.");
        if (state.QuestStageResults is not null && state.References is null)
            throw new InvalidDataException("Saved quest-stage results have no retained reference world.");
        if (state.QuestStageResults is { Count: > 0 } && state.Quests is null)
            throw new InvalidDataException("Saved quest-stage results have no consumed quest state.");
        if (state.QuestStageResults is { } stageResults) FalloutQuestStages.ValidateSnapshotShape(stageResults);
        FalloutQuestStages.ValidateDriverFailure(state.QuestStageResults, state.StageResultFailure);
        // v40 could capture neither pending nor failed stage results. Its absent
        // journal retains no historical error/cursor and invokes no source code.
        // Reject supplied future fields against the original label first.
        if (state.Schema == FinishedSpeechSchema) state = state with { Schema = ExpectedSchema };
        if (state.Schema != ExpectedSchema && state.ActorOverrides?.Any(actor => actor.Alerted is not null) == true)
            throw new InvalidDataException("Legacy campaign schema contains future actor alert state.");
        if (state.Schema != ExpectedSchema && (state.DetectionEvents is not null || state.FinishedSpeech is not null || state.FinishedSpeechStage is not null ||
            state.References?.Any(reference => reference.ScriptStoppedFrame is not null || reference.CompletedScriptContinuation is not null) == true))
            throw new InvalidDataException("Legacy campaign schema contains future detection/speech invocation state.");
        if (state.FinishedSpeechStage is { } stageScope && (stageScope.Stage < 0 || state.FinishedSpeech?.Failure is null))
            throw new InvalidDataException("Saved finished speech stage scope has no ended failure receipt.");
        if ((state.DetectionEvents is not null || state.FinishedSpeech is not null) && state.References is null)
            throw new InvalidDataException("Saved detection/speech has no retained reference world.");
        if (state.References?.Any(reference => reference.ScriptStoppedFrame?.PreparedDetection is not null ||
            reference.CompletedScriptContinuation?.PreparedDetection is not null) == true && state.DetectionEvents is null)
            throw new InvalidDataException("Stopped detection invocation is missing its original simulation clock.");
        // v39 already owns attack selection and occupied animation. Check future
        // fields against the original label before sharing its mature validators.
        if (state.Schema == OccupiedIdleSchema) state = state with { Schema = ExpectedSchema };
        if (state.Schema != ExpectedSchema && (state.WeaponHandling?.AttackRandomState is not null ||
            state.References?.Any(reference => reference.AttackRandomState is not null ||
                reference.Engagement?.AttackRandomState is not null ||
                reference.Engagement?.WeaponHandling?.AttackRandomState is not null) == true))
            throw new InvalidDataException("Legacy campaign schema has attack selection random state.");
        if (state.Schema != ExpectedSchema && state.References?.Any(reference =>
            reference.FurnitureContinuation?.IdleState?.ActiveAnimation is not null ||
            reference.DialogueContinuation?.IdleState.ActiveAnimation is not null ||
            reference.PackageBindingFailure?.IdleState?.ActiveAnimation is not null) == true)
            throw new InvalidDataException("Legacy campaign schema has an active package collection animation.");
        if (state.Schema is not (ExpectedSchema or FactionRelationSchema) && state.FactionRelations is { Count: > 0 })
            throw new InvalidDataException("Legacy campaign schema has mutable faction reactions.");
        if (state.Schema is ExpectedSchema or FactionRelationSchema && state.FactionRelations is null)
            throw new InvalidDataException("Saved campaign is missing its faction reaction state.");
        if (state.FactionRelations is { Count: > 0 } && state.References is null)
            throw new InvalidDataException("Saved faction reactions have no reference world.");
        if (state.Schema == FactionRelationSchema) state = state with { Schema = ExpectedSchema };
        if (state.Schema is not (ExpectedSchema or DeathHistorySchema) && state.References?.Any(reference => reference.DeathCount is not null) == true)
            throw new InvalidDataException("Legacy campaign schema has cumulative actor death history.");
        if (state.Schema is ExpectedSchema or DeathHistorySchema && state.References?.Any(reference =>
            reference.Injury?.DeathInventoryGranted == true && reference.DeathCount is not > 0) == true)
            throw new InvalidDataException("Saved killed actor has no cumulative death history.");
        // v36 owned no resurrection/respawn command. Its once-only granted
        // death inventory proves one consumed death; source corpses prove none.
        if (state.Schema is DeathHistorySchema or ProcedureSchema) state = state with { Schema = ExpectedSchema };
        if (state.Schema is ExpectedSchema or BroadcastSchema or IndexedTagSchema && state.TagSkillSlots is null)
            throw new InvalidDataException("Saved campaign is missing indexed player tag skills.");
        if (state.Schema != ExpectedSchema && state.References?.Any(reference => reference.PackageEvents is { Count: > 0 }) == true)
            throw new InvalidDataException("Legacy campaign schema has pending actor package events.");
        if (state.Schema != ExpectedSchema && state.References?.Any(reference => reference.FurnitureContinuation is not null) == true)
            throw new InvalidDataException("Legacy campaign schema has furniture continuation.");
        if (state.Schema != ExpectedSchema && state.References?.Any(reference => reference.SelectionFailure is not null ||
            reference.DialogueContinuation is not null || reference.PackageBindingFailure?.IdleState is not null) == true)
            throw new InvalidDataException("Legacy campaign schema has NPC selection, dialogue or idle continuation.");
        if (state.Schema is not (ExpectedSchema or BroadcastSchema) && state.References?.Any(reference => reference.BroadcastState is not null) == true)
            throw new InvalidDataException("Legacy campaign schema has mutable radio broadcast state.");
        if (state.TagSkillSlots is { } tags) FalloutPlayerTagSkills.Validate(tags, state.TagSkills);
        // v33 contained membership only. No indexed script writes were owned in
        // that schema; its stored selection is the deterministic legacy order.
        if (state.Schema is UnindexedTagSchema or IndexedTagSchema or BroadcastSchema) state = state with { Schema = ExpectedSchema };
        if (state.Schema != ExpectedSchema && state.Scripts?.Session?.QuestObjects is { Count: > 0 })
            throw new InvalidDataException("Legacy campaign schema has mutable quest-object flags.");
        if (state.Schema is not (ExpectedSchema or StoppedPackageSchema) && state.References?.Any(reference => reference.PackageBindingFailure is not null || reference.PackageMotion?.Guard is not null) == true)
            throw new InvalidDataException("Legacy campaign schema has actor package binding-failure continuation.");
        // Established v31/v32 lanes remain readable. Local validation never
        // rewrites a legacy file or supplies a missing mutable-form change.
        if (state.Schema is StoppedPackageSchema or CreatureTravelSchema) state = state with { Schema = ExpectedSchema };
        if (state.Schema != ExpectedSchema && state.References?.Any(reference => reference.PackageMotion?.Travel is not null ||
            reference.PackageIdle is not null || reference.PackageStarts is { Count: > 0 }) == true)
            throw new InvalidDataException("Legacy campaign schema has Travel, package timing or event-idle state.");
        if (state.Schema != ExpectedSchema && state.Schema != RadioSchema && (state.Scripts?.Radio is not null ||
            state.Scripts?.Notifications?.Pending.Any(value => value.Event.Kind == FalloutHudEventKind.RadioDiscovered) == true ||
            state.Scripts?.Notifications?.Current?.Event.Kind == FalloutHudEventKind.RadioDiscovered))
            throw new InvalidDataException("Legacy campaign schema has radio discovery state.");
        if (state.Schema != ExpectedSchema && state.Schema != RadioSchema && state.Schema != DialoguePackageSchema && state.References?.Any(reference => reference.PackageMotion?.DialogueCompleted == true) == true)
            throw new InvalidDataException("Legacy campaign schema has dialogue completion.");
        if (state.Schema != ExpectedSchema && state.Schema != RadioSchema && state.Schema != DialoguePackageSchema && state.Schema != EditorTravelSchema && state.References?.Any(reference => reference.PackageMotion?.EditorTravel is not null) == true)
            throw new InvalidDataException("Legacy campaign schema has editor travel progress.");
        FalloutPlayerAbilitySaveAdmission.Require(abilityAuthorityState, originalAbilityAdmission);
        state.Vitals?.Validate();
        if (state.PlayerAdvancement is { } advancement)
        {
            advancement.Source.Validate();
            if (state.Schema != ExpectedSchema || state.Vitals is not { } progressionVitals ||
                advancement.Schema != FalloutPlayerAdvancement.SnapshotSchema ||
                advancement.ObservedLevel != progressionVitals.Level ||
                advancement.ObservedExperience != progressionVitals.ExperiencePoints ||
                advancement.OpeningLevel is not null || advancement.Menu is not null || advancement.Error is not null)
                throw new InvalidDataException("Saved settled player advancement differs from its authoritative vitals.");
        }
        if (state.PlayerActorValues is { } playerValues)
        {
            FalloutPlayerActorValues.Validate(playerValues);
            if (state.Special is null || state.Special.Values.Where((value, index) => playerValues.Values[index + 5].Base != (float)value).Any())
                throw new InvalidDataException("Legacy SPECIAL view differs from the saved player BASE pools.");
        }
        if (state.Schema != ExpectedSchema && state.Schema != RadioSchema && state.Schema != DialoguePackageSchema && state.Schema != EditorTravelSchema && state.Schema != SignedRaceSchema && state.Schema != ReferenceAccessSchema && state.References?.Any(reference =>
            reference.LockState is not null || reference.OwnershipOverride is not null) == true)
            throw new InvalidDataException("Legacy campaign save cannot contain reference lock or ownership overrides.");
        if (state.Schema != ExpectedSchema && state.Schema != RadioSchema && state.Schema != DialoguePackageSchema && state.Schema != EditorTravelSchema && state.Schema != SignedRaceSchema && state.ActorOverrides?.Any(actor => actor.Height is not null || actor.Hair is not null) == true)
            throw new InvalidDataException("Legacy campaign save cannot contain stored actor height or race hair state.");
        if (state.Schema != ExpectedSchema && state.Schema != RadioSchema && state.Schema != DialoguePackageSchema && state.Schema != EditorTravelSchema && state.Schema != SignedRaceSchema && state.Scripts?.Challenges is { } challenges &&
            (challenges.Entries is { Count: > 0 } || challenges.ChallengesCompleted != 0))
            throw new InvalidDataException("Challenge state requires the current campaign save schema.");
        if (state.Schema != ExpectedSchema && state.Schema != RadioSchema && state.Schema != DialoguePackageSchema && state.Schema != EditorTravelSchema && state.Schema != SignedRaceSchema && state.Schema != ReferenceAccessSchema && state.Schema != ReferenceAccessLegacySchema && state.ActorOverrides?.Any(actor => actor.FaceGeometry is not null) == true)
            throw new InvalidDataException("Legacy save cannot contain actor face geometry.");
        if (state.Schema is not (ExpectedSchema or RadioSchema or DialoguePackageSchema or EditorTravelSchema or SignedRaceSchema or ReferenceAccessSchema or ReferenceAccessLegacySchema or RaceOverridesSchema) && state.ActorOverrides?.Any(actor => actor.Race is not null) == true)
            throw new InvalidDataException("Legacy campaign save cannot contain actor race state.");
        if (state.Schema != ExpectedSchema && state.Schema != RadioSchema && state.Schema != DialoguePackageSchema && state.Schema != EditorTravelSchema && state.Schema != SignedRaceSchema && state.Schema != ReferenceAccessSchema && state.Schema != ReferenceAccessLegacySchema && state.Schema != RaceOverridesSchema && state.Schema != ScriptValuesSchema && (state.Scripts?.Values?.LastArrayId is > 0 ||
                state.Scripts?.Values?.Arrays is { Count: > 0 }))
            throw new InvalidDataException("Legacy campaign save cannot contain script array state.");
        if (state.Schema is not (ExpectedSchema or RadioSchema or DialoguePackageSchema or EditorTravelSchema or SignedRaceSchema or ReferenceAccessSchema or ReferenceAccessLegacySchema or RaceOverridesSchema or ScriptValuesSchema or ObjectAnimationSchema) && state.References?.Any(reference => reference.ObjectAnimations is { Count: > 0 }) == true)
            throw new InvalidDataException("Legacy save cannot contain object animation state.");
        if (state.Schema is not (ExpectedSchema or RadioSchema or DialoguePackageSchema or EditorTravelSchema or SignedRaceSchema or ReferenceAccessSchema or ReferenceAccessLegacySchema or RaceOverridesSchema or ScriptValuesSchema or ObjectAnimationSchema or DestructionSchema) && (state.References?.Any(reference => reference.KnockedDown || reference.Destruction is not null) == true ||
                state.ExplosionExposure is { Count: > 0 }))
            throw new InvalidDataException("Legacy save cannot contain knockdown, destruction or explosion exposure state.");
        if (state.Schema is not (ExpectedSchema or RadioSchema or DialoguePackageSchema or EditorTravelSchema or SignedRaceSchema or ReferenceAccessSchema or ReferenceAccessLegacySchema or RaceOverridesSchema or ScriptValuesSchema or ObjectAnimationSchema or DestructionSchema or HitReactionSchema) && state.References?.Any(reference =>
                reference.HitReaction is not null || reference.HitReactionRandomState is not null) == true)
            throw new InvalidDataException("Legacy save cannot contain hit-reaction state.");
        if (state.Schema is not (ExpectedSchema or RadioSchema or DialoguePackageSchema or EditorTravelSchema or SignedRaceSchema or ReferenceAccessSchema or ReferenceAccessLegacySchema or RaceOverridesSchema or ScriptValuesSchema or ObjectAnimationSchema or DestructionSchema or HitReactionSchema or DeathEventSchema) && state.References?.Any(reference =>
                reference.Injury is { DeathEventPending: true } or { DeathEventElapsed: > 0 }) == true)
            throw new InvalidDataException("Legacy save cannot contain pending actor death events.");
        if (state.Schema is not (ExpectedSchema or RadioSchema or DialoguePackageSchema or EditorTravelSchema or SignedRaceSchema or ReferenceAccessSchema or ReferenceAccessLegacySchema or RaceOverridesSchema or ScriptValuesSchema or ObjectAnimationSchema or DestructionSchema or HitReactionSchema or DeathEventSchema or PatrolSchema) && state.References?.Any(reference => reference.PackageMotion?.Patrol is not null) == true)
            throw new InvalidDataException("Patrol progress requires the current campaign save schema.");
        if (state.Schema != ExpectedSchema && state.Schema != RadioSchema && state.Schema != DialoguePackageSchema && state.Schema != EditorTravelSchema && state.Schema != SignedRaceSchema && state.Schema != ReferenceAccessSchema && state.References?.Any(reference => reference.PackageMotion?.Escort is not null) == true)
            throw new InvalidDataException("Escort progress requires the current campaign save schema.");
        if (state.Schema != ExpectedSchema && state.Schema != RadioSchema && state.Schema != DialoguePackageSchema && state.Schema != EditorTravelSchema && state.Schema != SignedRaceSchema && (state.Inventory.Any(item => item.UnequipLocked) ||
                state.References?.Any(reference => reference.Inventory?.Contents?.Inventory?.Items?.Any(item => item.UnequipLocked) == true) == true))
            throw new InvalidDataException("Equipment locks require the current campaign save schema.");
        if (state.Schema is ExpectedSchema or RadioSchema or DialoguePackageSchema or EditorTravelSchema or SignedRaceSchema or ReferenceAccessSchema or ReferenceAccessLegacySchema or RaceOverridesSchema or ScriptValuesSchema or ObjectAnimationSchema or DestructionSchema or HitReactionSchema or DeathEventSchema or PatrolSchema or EncounterZoneSchema && state.EncounterZones is null)
            throw new InvalidDataException("Saved campaign is missing encounter-zone state.");
        if (state.Ingestibles is { } ingestibles) FalloutPlayerIngestibles.Validate(ingestibles);
        if (state.DeliveredEffects is { } deliveredEffects) FalloutDeliveredEffects.Validate(deliveredEffects);
        if (state.WeaponHandling is { } handling) FalloutWeaponHandling.Validate(handling);
        FalloutHitKnockback.Validate(state.PlayerHitKnockback);
        state.PlayerFatigueKnockout?.Validate();
        if (state.PlayerFatigueKnockout is not null &&
            (state.Schema != ExpectedSchema || state.Vitals is { HitPoints: <= 0 } ||
                state.PlayerActorValues?.Values.ContainsKey(22) != true))
            throw new InvalidDataException("Player fatigue knockout requires a living current-schema player.");
        if (state.PlayerHitKnockback is not null && state.Vitals is { HitPoints: <= 0 })
            throw new InvalidDataException("A defeated player cannot retain hit knockback.");
        if ((state.Schema != ExpectedSchema && state.Schema != RadioSchema && state.Schema != DialoguePackageSchema && state.Schema != EditorTravelSchema && state.Schema != SignedRaceSchema && state.Schema != ReferenceAccessSchema && state.Schema != ReferenceAccessLegacySchema && state.Schema != RaceOverridesSchema && state.Schema != ScriptValuesSchema && state.Schema != ObjectAnimationSchema && state.Schema != DestructionSchema && state.Schema != HitReactionSchema && state.Schema != DeathEventSchema && state.Schema != PatrolSchema && state.Schema != EncounterZoneSchema && state.Schema != ActorOverridesSchema && state.Schema != PackageMotionSchema && state.Schema != IngestiblesSchema && state.Schema != ViewPitchSchema && state.Schema != ReferenceStateSchema && state.Schema != QuestClockSchema && state.Schema != SkyLightingSchema && state.Schema != GlobalClockSchema && state.Schema != QuestScriptsSchema && state.Schema != FeetAnchoredSchema && state.Schema != CapsuleCenteredSchema) ||
            (state.Scripts is null) != (state.Quests is null) ||
            (state.Globals is null) != (state.GameTime is null) ||
            (state.Schema is ExpectedSchema or RadioSchema or DialoguePackageSchema or EditorTravelSchema or SignedRaceSchema or ReferenceAccessSchema or ReferenceAccessLegacySchema or RaceOverridesSchema or ScriptValuesSchema or ObjectAnimationSchema or DestructionSchema or HitReactionSchema or DeathEventSchema or PatrolSchema or EncounterZoneSchema or ActorOverridesSchema or PackageMotionSchema or IngestiblesSchema or ViewPitchSchema or ReferenceStateSchema or QuestClockSchema or SkyLightingSchema or GlobalClockSchema && state.Globals is null) ||
            (state.Schema is ExpectedSchema or RadioSchema or DialoguePackageSchema or EditorTravelSchema or SignedRaceSchema or ReferenceAccessSchema or ReferenceAccessLegacySchema or RaceOverridesSchema or ScriptValuesSchema or ObjectAnimationSchema or DestructionSchema or HitReactionSchema or DeathEventSchema or PatrolSchema or EncounterZoneSchema or ActorOverridesSchema or PackageMotionSchema or IngestiblesSchema or ViewPitchSchema or ReferenceStateSchema or QuestClockSchema or SkyLightingSchema && state.SkyLighting is null) ||
            (state.Schema is ExpectedSchema or RadioSchema or DialoguePackageSchema or EditorTravelSchema or SignedRaceSchema or ReferenceAccessSchema or ReferenceAccessLegacySchema or RaceOverridesSchema or ScriptValuesSchema or ObjectAnimationSchema or DestructionSchema or HitReactionSchema or DeathEventSchema or PatrolSchema or EncounterZoneSchema or ActorOverridesSchema or PackageMotionSchema or IngestiblesSchema or ViewPitchSchema or ReferenceStateSchema && state.References is null) ||
            (state.Schema is ExpectedSchema or RadioSchema or DialoguePackageSchema or EditorTravelSchema or SignedRaceSchema or ReferenceAccessSchema or ReferenceAccessLegacySchema or RaceOverridesSchema or ScriptValuesSchema or ObjectAnimationSchema or DestructionSchema or HitReactionSchema or DeathEventSchema or PatrolSchema or EncounterZoneSchema or ActorOverridesSchema or PackageMotionSchema or IngestiblesSchema or ViewPitchSchema && state.PlayerViewPitchRadians is null) ||
            (state.Ingestibles is not null && (state.Schema is not (ExpectedSchema or RadioSchema or DialoguePackageSchema or EditorTravelSchema or SignedRaceSchema or ReferenceAccessSchema or ReferenceAccessLegacySchema or RaceOverridesSchema or ScriptValuesSchema or ObjectAnimationSchema or DestructionSchema or HitReactionSchema or DeathEventSchema or PatrolSchema or EncounterZoneSchema or ActorOverridesSchema or PackageMotionSchema or IngestiblesSchema) || state.Vitals is null)) ||
            (state.PlayerViewPitchRadians is { } pitch && (!float.IsFinite(pitch) || MathF.Abs(pitch) > MathF.PI / 2)) ||
            (state.SkyLighting is not null && state.Globals is null) ||
            (state.GameTime is { } time && (!float.IsFinite(time.PreviousHour) || string.IsNullOrWhiteSpace(time.CalendarSha256))) ||
            string.IsNullOrWhiteSpace(expectedSaveCompatibilityId) ||
            state.SaveCompatibilityId != expectedSaveCompatibilityId ||
            string.IsNullOrWhiteSpace(state.ActiveCell.OwnerPlugin) ||
            state.ActiveCell.ObjectId == 0 ||
            string.IsNullOrWhiteSpace(state.QuestEditorId) || state.Stage < 0 ||
            (!state.CharacterCreationComplete && (state.Quests is null || state.Scripts is null || state.References is null)) ||
            string.IsNullOrWhiteSpace(state.PlayerName) ||
            state.PlayerName != state.PlayerName.Trim() ||
            state.PlayerName.Any(char.IsControl) ||
            state.Character is null ||
            state.Character.RaceRuntimeFormId == 0 ||
            state.Character.HairRuntimeFormId == 0 ||
            state.Character.EyesRuntimeFormId == 0 ||
            string.IsNullOrWhiteSpace(state.Character.RaceEditorId) ||
            string.IsNullOrWhiteSpace(state.Character.HairEditorId) ||
            string.IsNullOrWhiteSpace(state.Character.EyesEditorId) ||
            state.Special is null ||
            state.Special.Values.Count != FalloutNativeVigorResolver.AttributeNames.Count ||
            state.TagSkills is null ||
            state.Traits is null ||
            state.Inventory.Any(value =>
                value.RuntimeFormId == 0 || string.IsNullOrWhiteSpace(value.EditorId) ||
                value.RecordType.Length != FalloutPlugin.SignatureSize || value.Count <= 0) ||
            state.Inventory.Any(value => value.UnequipLocked &&
                (value.RecordType is not ("ARMO" or "WEAP") || !state.EquippedRuntimeFormIds.Contains(value.RuntimeFormId))) ||
            state.Inventory.Select(value => value.RuntimeFormId).Distinct().Count() !=
                state.Inventory.Count ||
            state.EquippedRuntimeFormIds.Distinct().Count() != state.EquippedRuntimeFormIds.Count ||
            state.EquippedRuntimeFormIds.Any(value =>
                !state.Inventory.Any(item => item.RuntimeFormId == value)) ||
            state.PlayerControls.Count != PlayerControlCount ||
            state.PlayerPosition.Count != PositionComponents ||
            state.PlayerRotation.Count != RotationComponents ||
            state.PlayerPosition.Any(value => !float.IsFinite(value)) ||
            state.PlayerRotation.Any(value => !float.IsFinite(value)))
            throw new InvalidDataException("Native campaign save state is invalid.");
        var rotationLengthSquared = state.PlayerRotation.Sum(value => value * value);
        if (rotationLengthSquared is < MinimumUnitQuaternionLengthSquared or
            > MaximumUnitQuaternionLengthSquared)
            throw new InvalidDataException("Native campaign save rotation is not normalized.");
        ValidateInventoryScriptShape(state);
        state.Scripts?.Validate();
        if (state.References is not null) FalloutReferenceSnapshot.Validate(state.References);
    }
}
