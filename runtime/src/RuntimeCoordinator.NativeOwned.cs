using OpenNV.Runtime.SceneGraph;
using System.Text.Json;
using System.Diagnostics;
using Godot;
using OpenNV.Runtime.Campaigns.NewVegas.Opening;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.Presentation.Rendering;
using OpenNV.Runtime.Presentation.Rendering.RayTracing;
using OpenNV.Runtime.World.Cells;
using OpenNV.Runtime.World.Actors;
using OpenNV.Runtime.Diagnostics.Parity;
using OpenNV.Runtime.Presentation.Ui;
using OpenNV.Runtime.World;

namespace OpenNV.Runtime;

public partial class RuntimeCoordinator
{
    private const string NativeNewVegasInitialCellPlugin = "FalloutNV" + ".esm";
    private const int NativeMenuCanvasLayer = 100;
    private FalloutStartMenu? _titleSession;
    private RuntimeSettingsView? _titleSettings;
    private NativeDownloadsMenu? _titleDownloads;
    private FalloutPluginStack? _nativePluginStack;
    private FalloutQuestState? _nativeQuestState;
    private FalloutReferenceWorld? _nativeReferences;
    private FalloutScriptStorage? _nativeScriptStorage;
    private FalloutUiComponentStore? _nativeUi;
    private RuntimeNativeReferenceEvents? _nativeReferenceEvents;
    private RuntimeNativeQuestScripts? _nativeQuestScripts;
    private FalloutGlobalState? _nativeGlobals;
    private FalloutGameTime? _nativeGameTime;
    private FalloutSkyLightingState? _nativeSkyLighting;
    private RuntimeNativeGameTime? _nativeGameTimeAdapter;
    private string? _nativeGameTimeUnbound;
    private readonly FalloutPlayerInventory _nativeInventory = new();
    private FalloutCellScene? _nativeInitialCell;
    private FalloutCellScene? _nativeActiveCell;
    private SceneGraph.NativeCellRoot? _nativeCurrentCellRoot;
    private readonly Dictionary<string, RuntimeNativeNifPrototype> _nativeNifPrototypes =
        new(StringComparer.OrdinalIgnoreCase);
    private SceneGraph.NativeCellRoot? _nativePrewarmedInitialCellRoot;
    private RuntimeNativePlayer? _nativePlayer;
    private FalloutOpeningControlGraph? _nativeOpeningControls;
    private FalloutOpeningStageTransitionGraph? _nativeOpeningTransitions;
    private FalloutOpeningInventoryGrant? _nativeOpeningGrant;
    private FalloutNativeRaceSexContract? _nativeRaceSexContract;
    private FalloutNativeVigorContract? _nativeVigorContract;
    private FalloutNativeTagSkillContract? _nativeTagSkillContract;
    private FalloutNativeTraitFarewellContract? _nativeTraitFarewellContract;
    private FalloutNativeCampaignRestore? _nativeOpeningRestore;
    private RuntimeNativeOpeningStageDriver? _nativeOpeningStageDriver;
    private bool _nativeContinueOpening;
    private readonly FalloutImageSpaceState _nativeImageSpaceState = new();
    private World.RuntimeNativeImageSpaceClock? _nativeImageSpaceClock;
    private readonly Dictionary<string, string> _nativeActorDivergences = new(StringComparer.Ordinal);
    private readonly Dictionary<string, string> _nativeReferenceDivergences = new(StringComparer.Ordinal);

    // Keep performance samples cheap while retaining enough source state to
    // distinguish movement and exterior streaming from a stationary window.
    private object? CaptureNativePerformanceContext()
    {
        if (!IsInsideTree()) return null;
        var player = _nativePlayer;
        var live = player is not null && GodotObject.IsInstanceValid(player) && player.IsInsideTree();
        var position = live ? player!.GlobalPosition : (Vector3?)null;
        var velocity = live ? player!.Velocity : (Vector3?)null;
        return new
        {
            cell = _nativeActiveCell?.Cell.FormKey.ToString(),
            position = position is { } p ? new[] { p.X, p.Y, p.Z } : null,
            velocity = velocity is { } v ? new[] { v.X, v.Y, v.Z } : null,
            collisionResident = live ? player!.CollisionResident : (bool?)null,
            doorLoading = _nativeDoorLoading,
            sessionTransitioning = _nativeSessionTransitioning,
            gridReading = _nativeGridRead is not null,
            gridUploadsRemaining = _nativeGridUploads?.Count ?? 0,
            gridTarget = _nativeGridTarget is { } target ? new[] { target.X, target.Y } : null,
            gridMaximumUploadStepMilliseconds = _nativeGridUploadTiming.MaximumStepMilliseconds,
            gridMaximumUploadStepSource = _nativeGridUploadTiming.MaximumStepSource,
            gridMaximumUploadBatchMilliseconds = _nativeGridUploadTiming.MaximumBatchMilliseconds,
            gridLastCommitMilliseconds = _nativeGridCommitMilliseconds,
            gridLastCommitPhasesMilliseconds = _nativeGridCommitPhases,
            gridError = _nativeGridError
        };
    }

    private object CaptureNativePlayerDriveState()
    {
        if (!IsInsideTree() || _nativePlayer is null)
            throw new InvalidOperationException("Player observation has no active gameplay owner.");
        // Explicit action checkpoints do not enumerate the world or replay
        // capture-readiness checks across every retained audio/actor owner.
        return new
        {
            schema = "opennv-player-observation/v1",
            process = System.Environment.ProcessId,
            scope = "player",
            diagnosticTravel = CaptureNativeDiagnosticTravel(),
            paused = GetTree().Paused,
            playerPresentation = _nativePlayer.PresentationState,
            gameplayHud = _nativeGameplayHud?.State,
            tacticalHud = _nativeTacticalConsole?.Snapshot,
            vats = _nativePlayer.VatsState,
            vatsMenu = _nativePlayer.VatsMenuObservation
        };
    }

    private object CaptureNativeDriveState(bool detailed = true)
    {
        static float[] Vector(Vector3 value) => [value.X, value.Y, value.Z];
        static object? MovieField(Node movie, string key) => movie.HasMeta(key) ? movie.GetMeta(key).Obj : null;
        // The observer can outlive this coordinator's scene-tree binding.
        // No gameplay snapshot exists until its real tree and viewport do.
        if (!IsInsideTree()) return null!;
        var tree = GetTree();
        var viewport = GetViewport();
        if (tree is null || viewport is null) return null!;
        var camera = viewport.GetCamera3D();
        var cellChildren = _nativeCurrentCellRoot?.GetChildren();
        using var cellChildrenOwner = cellChildren is null ? null : (Godot.Collections.Array)cellChildren;
        var cellNodes = cellChildren?.ToArray() ?? [];
        // Ordinary publication observes cheap state, never rehearses capture
        // across the retained world. Exhaustive continuation/readiness queries
        // belong to the bounded explicit detailed request. Saves independently
        // run Capture/CaptureSequence and cannot use this diagnostic result.
        var captureReadiness = detailed ? _nativeReferences?.ObserveCaptureReadiness(includeCorpseReadiness: true) : null;
        var pendingCorpseCaptures = captureReadiness?.PendingCorpseCaptures;
        return new
        {
            paused = tree.Paused,
            imageSpaceClock = _nativeImageSpaceClock?.State,
            botPlanning = NativeBotPlanningState,
            manualSave = new { receipt = _nativeManualSaves.Receipt, history = detailed ? _nativeManualSaves.History : null },
            combatWheel = _nativeCombatWheel?.State,
            vats = _nativePlayer?.VatsState,
            vatsTargetMeasurements = detailed ? _nativePlayer?.VatsTargetMeasurements : null,
            xr = _nativeXr?.State,
            detail = detailed ? "complete-runtime-snapshot" : "live-summary;reference-readiness-and-inventories-unsampled;request-state-for-details",
            reviewScope = !detailed || _nativeActiveCell is null ? null : new
            {
                sourceCompatibilityId = RuntimeLiveContentSource.Current!.SaveCompatibilityId,
                runtimeBuild = typeof(RuntimeCoordinator).Assembly.ManifestModule.ModuleVersionId,
                capturedUtc = DateTime.UtcNow,
                references = _nativeActiveCell.References.Select(reference => reference.FormKey.ToString()).ToArray(),
            },
            referenceEvents = _nativeReferenceEvents?.State,
            droppedItems = _nativeDroppedItems?.State,
            dynamicMines = _nativeDynamicMines?.State,
            rigidBodies = detailed ? CaptureNativeRigidBodies() : null,
            modelConstraints = detailed ? _nativeReferencePresentation?.Nodes.SelectMany(reference =>
                OpenNV.Runtime.SceneGraph.NodeTraversal.Descendants<RuntimeNifHingeJoint>(reference.Value)
                    .Select(joint => new { reference = reference.Key.ToString(), joint = joint.State })).ToArray() : null,
            references = _nativeReferences is null ? null : new
            {
                _nativeReferences.InstanceCount,
                _nativeReferences.ResidentCellCount,
                _nativeReferences.ScriptDefinitionCount,
                pendingPackageEvents = _nativeReferences.PendingPackageEventCount,
                captureReadinessScope = detailed ? "exhaustive-live-observation;independent-of-save-admission" :
                    "not-sampled;explicit-engine.state-required;save-admission-remains-independent",
                pendingProcedureCaptures = captureReadiness?.PendingProcedures,
                pendingProcedureCaptureOwners = captureReadiness?.ProcedureOwners,
                pendingCorpseCaptures,
                corpseCaptureBlockers = captureReadiness?.CorpseOwners,
                pendingAnimationSoundCaptures = captureReadiness?.PendingAnimationSounds,
                pendingAnimationSoundCaptureOwners = captureReadiness?.AnimationSoundOwners,
                detection = _nativeReferences.DetectionState,
                stoppedScriptFrames = detailed ? _nativeReferences.StoppedScriptFrames : null,
                stoppedPackageBindings = captureReadiness?.StoppedPackageBindings,
                talkingActivatorBindings = detailed ? _nativeReferences.TalkingActivatorBindings : null,
                unloadedActorPackages = detailed ? _nativeReferences.UnloadedPackages?.State : null,
                state = detailed && !_nativeReferences.PlayerMoves.Pending && _nativeReferences.PendingPackageEventCount == 0 &&
                    captureReadiness!.PendingProcedures == 0 && pendingCorpseCaptures == 0 && captureReadiness!.PendingAnimationSounds == 0
                    ? _nativeReferences.Capture() : null,
                actorOverrides = detailed && !_nativeReferences.PlayerMoves.Pending ? _nativeReferences.CaptureActorOverrides() : null
            },
            ui = _nativeUi?.State,
            terminal = _nativeTerminalMenu?.Observation,
            terminalSessions = _nativeOpeningStageDriver?.TerminalState,
            bootstrap = _nativeBootstrap?.State,
            loading = _nativeLoadingScreens?.State,
            loadingFeedback = _loadingScreen?.State ?? _nativeLoadingProgress?.State,
            cell = _nativeActiveCell?.Cell.FormKey.ToString(),
            exteriorLod = cellNodes.OfType<RuntimeNativeExteriorLod>().SingleOrDefault()?.State,
            exteriorGrass = !detailed ? null : cellNodes.OfType<RuntimeNativeExteriorLod>().SingleOrDefault()?.Grass.State,
            imposters = _nativeReferencePresentation?.ImposterState,
            exteriorStreaming = CaptureNativeStreamingState(cellNodes),
            resourceCache = RuntimeLiveContentSource.Current?.CacheState,
            player = _nativePlayer is null ? null : new
            {
                position = Vector(_nativePlayer.GlobalPosition),
                viewPitchRadians = _nativePlayer.ViewPitchRadians,
                velocity = Vector(_nativePlayer.Velocity),
                hitKnockback = _nativePlayer.CaptureHitKnockback(),
                onFloor = _nativePlayer.IsOnFloor(),
                running = _nativePlayer.Running,
                jumpCount = _nativePlayer.JumpCount,
                stepCount = _nativePlayer.StepCount,
                stepBlocked = _nativePlayer.StepBlocked,
                maximumWalkableSlopeDegrees = Mathf.RadToDeg(_nativePlayer.FloorMaxAngle),
                movementSpeed = detailed ? _nativePlayer.MovementSpeedObservation : null,
                blockingShape = _nativePlayer.BlockingShape,
                collisionResident = _nativePlayer.CollisionResident,
                collisionContacts = _nativePlayer.CollisionContacts,
                physicalShape = _nativePlayer.PhysicalShapeObservation,
                modalInput = _nativePlayer.ModalInput,
                input = _nativePlayer.InputState,
                activation = detailed ? _nativePlayer.ObserveActivation(collider => new
                {
                    collisionReference = _nativeReferenceEvents?.CollisionReference(collider.GetInstanceId())?.ToString(),
                    activatableReference = _nativeReferenceEvents?.AimedReference(collider)?.FormKey.ToString(),
                }) : null,
                furniture = _nativePlayer.FurnitureState,
                movementEnabled = _nativePlayer.GetMeta("opennv_source_movement_enabled", false).AsBool(),
                lookingEnabled = _nativePlayer.GetMeta("opennv_source_looking_enabled", false).AsBool(),
            },
            camera = camera is null ? null : new
            {
                position = Vector(camera.GlobalPosition),
                forward = Vector(-camera.GlobalBasis.Z),
                fov = camera.Fov,
                near = camera.Near,
                far = camera.Far,
            },
            opening = _nativeOpeningStageDriver is null ? null : new
            {
                quest = _nativeOpeningStageDriver.QuestEditorId,
                stage = _nativeOpeningStageDriver.Stage,
                timerSeconds = _nativeOpeningStageDriver.TimerSeconds,
                pending = _nativeOpeningStageDriver.PendingBlockers.ToArray(),
                headTrackingCommands = _nativeOpeningStageDriver.HeadTrackingCommands,
                error = _nativeOpeningStageDriver.ExecutionError,
                blockingError = _nativeOpeningStageDriver.BlockingExecutionError,
                stageResults = _nativeOpeningStageDriver.StageResultState,
                saveRequest = _nativeOpeningStageDriver.SaveRequestState,
            },
            movies = GetChildren().OfType<NativeGamebryoMovie>()
                .Concat(_nativeOpeningStageDriver?.GetChildren().OfType<NativeGamebryoMovie>() ?? [])
                .Where(movie => !movie.IsQueuedForDeletion()).Select(movie => new
                {
                    source = MovieField(movie, "opennv_movie_source"),
                    frame = MovieField(movie, "opennv_movie_frame"),
                    seconds = MovieField(movie, "opennv_movie_seconds"),
                    audioUnderruns = MovieField(movie, "opennv_movie_audio_underruns"),
                    audioFramesQueued = MovieField(movie, "opennv_movie_audio_frames_queued"),
                    error = MovieField(movie, "opennv_movie_error"),
                }).ToArray(),
            missingRuntimeReferences = _nativeActiveCell is null ? [] : _parityObservations.Coverage().Missing.ToArray(),
            actorDivergences = _nativeActorDivergences.ToArray(),
            referenceDivergences = _nativeReferenceDivergences.ToArray(),
            playerMoves = _nativeReferences?.PlayerMoves.State,
            diagnosticTravel = CaptureNativeDiagnosticTravel(),
            mapMarkers = !detailed ? null : _nativeReferences?.KnownMapMarkers.Select(marker => new
            {
                reference = marker.Source.Reference.ToString(),
                marker.Source.Name,
                marker.Source.Type,
                marker.State.Visible,
                marker.State.CanTravel,
            }).ToArray(),
            speech = _nativeOpeningStageDriver?.SpeechState,
            soundVoices = _nativePluginStack?.SoundVoices.State,
            soundPaths = _nativePluginStack?.SoundPaths.State,
            questProgress = _nativeOpeningStageDriver?.Quests.ProgressState,
            conversation = _nativeOpeningStageDriver?.ConversationState,
            questScripts = _nativeQuestScripts?.Observe(detailed),
            numericGameSettings = _nativePluginStack?.NumericSettings.State,
            gameTime = _nativeGameTimeAdapter?.State,
            gameTimeUnbound = _nativeGameTimeUnbound,
            skyLighting = _nativeSkyLighting?.Unbound is null ? _nativeSkyLighting?.Capture() : null,
            skyLightingUnbound = _nativeSkyLighting?.Unbound,
            wind = cellNodes.OfType<RuntimeNativeWind>().SingleOrDefault()?.State,
            playerInventory = _nativeInventory.Items,
            ingestibles = _nativeOpeningStageDriver?.IngestibleState,
            gameplayHud = _nativeGameplayHud?.State,
            tacticalHud = _nativeTacticalConsole?.Snapshot,
            hudMessages = _nativeHudMessages?.State,
            subtitles = _nativeSubtitles?.State,
            pipBoy = _nativePipBoy?.State,
            playerPresentation = detailed ? _nativePlayer?.PresentationState : null,
            questScriptsUnbound = _nativeContinueOpening && _nativeOpeningRestore?.State.Scripts is null ? "Legacy save has no quest script state." : null,
            playerPackage = _nativeOpeningStageDriver?.PlayerPackageState,
            characterCreation = _nativeOpeningStageDriver?.CharacterCreationState,
            traitMenu = _nativeOpeningStageDriver?.TraitMenuState,
            vigor = _nativeOpeningStageDriver?.VigorState,
            caravan = _nativeOpeningStageDriver?.CaravanState,
            specialBook = _nativeOpeningStageDriver?.SpecialBookState,
            imageSpace = cellChildren is null ? null : cellNodes.OfType<RuntimeNativeImageSpace>().Select(presenter => new
            {
                active = presenter.Frame?.Active.Select(modifier => new
                {
                    form = modifier.Source.Form.ToString(),
                    modifier.Source.EditorId,
                    modifier.Source.SourceSha256,
                    modifier.ElapsedSeconds,
                    modifier.Source.Duration,
                }).ToArray(),
                weather = presenter.Frame?.Weather?.Select(modifier => new
                {
                    modifier.Slot,
                    form = modifier.Source?.Form.ToString(),
                    sourceSha256 = modifier.Source?.SourceSha256,
                    modifier.Strength,
                    modifier.EngineDefault,
                }).ToArray(),
                unbound = presenter.Frame?.UnboundChannels,
                lightingDiagnostics = detailed ? presenter.Effect.CaptureLightingDiagnostics() : null,
                finalStageOperational = presenter.GetMeta("opennv_image_space_operational", false).AsBool(),
            }).ToArray(),
            actors = !detailed ? null : _nativeReferencePresentation?.Actors
                .Select(actor =>
                {
                    var rotation = actor.GlobalBasis.GetRotationQuaternion();
                    return new
                    {
                        reference = actor.Appearance.Reference?.ToString(),
                        position = new[] { actor.GlobalPosition.X, actor.GlobalPosition.Y, actor.GlobalPosition.Z },
                        rotation = new[] { rotation.X, rotation.Y, rotation.Z, rotation.W },
                        animation = actor.AnimationState,
                    };
                }).ToArray(),
            creatures = !detailed ? null : _nativeReferencePresentation?.Nodes.Values.OfType<RuntimeNativeCreature>()
                .Select(actor => new
                {
                    position = new[] { actor.GlobalPosition.X, actor.GlobalPosition.Y, actor.GlobalPosition.Z },
                    scale = new[] { actor.Scale.X, actor.Scale.Y, actor.Scale.Z },
                    animation = actor.Observation,
                }).ToArray(),
            exteriorShadows = !detailed ? null : cellNodes.OfType<RuntimeNativeExteriorEnvironment>().SingleOrDefault()?.ShadowState,
            lights = !detailed || cellChildren is null ? null : cellNodes.OfType<OmniLight3D>().Select(light => new
            {
                reference = light.GetMeta("opennv_ligh_reference", "").AsString(),
                emittance = light.GetMeta("opennv_ligh_emittance", "").AsString(),
                shaderRgb = light.GetMeta("opennv_ligh_shader_rgb").AsFloat32Array(),
                position = Vector(light.GlobalPosition),
                light.LightEnergy,
                light.OmniRange,
                light.ShadowEnabled,
            }).ToArray(),
            objectAnimations = !detailed ? null : _nativeCurrentCellRoot?.FindChildren("*", "", true, false).OfType<RuntimeNifControllerPlayer>()
                .Select(controller => new
                {
                    path = controller.GetPath().ToString(),
                    sequence = controller.ActiveSequence,
                    sourceSeconds = controller.SourceTimeSeconds,
                    playing = controller.Playing,
                    processing = controller.IsProcessing() && controller.CanProcess(),
                    startup = controller.ObjectStartupState,
                    registered = controller.SequenceNames.ToArray(),
                }).ToArray(),
            modelSounds = !detailed ? null : _nativeCurrentCellRoot?.FindChildren("*", "", true, false)
                .OfType<NativeOwnedAnimationSoundPlayer>().Select(sounds => new
                {
                    path = sounds.GetPath().ToString(),
                    state = sounds.State,
                }).ToArray(),
        };
    }

    private async void LoadNativeLiveStack()
    {
        try { await LoadNativeLiveStackAsync(); }
        catch (Exception failure)
        {
            if (_pendingSaveActivation is not null) RejectNativePendingLoad(failure);
            GD.PushError($"OPENNV_GODOT_RUNTIME_FAIL {failure}");
            QuitNativeSession(1);
        }
    }

    private async Task LoadNativeLiveStackAsync()
    {
        var headless = DisplayServer.GetName() == "headless";
        var headlessLive = _options.ContainsKey("headless-live");
        if (headlessLive && (!headless || !_options.TryGetValue("live-harness", out var harnessDirectory) ||
            !Path.IsPathFullyQualified(harnessDirectory)))
            throw new ArgumentException("--headless-live requires the headless display server and an absolute --live-harness directory.");
        var source = RuntimeLiveContentSource.Current ??
            throw new InvalidOperationException("Live retail source was not configured.");
        SetLoadingStatus("Reading game data");
        if (headlessLive)
        {
            RuntimeLiveHarness.LayOutWithoutAWindow(GetWindow());
            GD.Print("OPENNV_NATIVE_HEADLESS_LIVE route=ordinary-session harness=explicit");
        }
        if ((headless && !headlessLive) || _options.ContainsKey("new-game"))
        {
            if (_options.ContainsKey("new-game"))
            {
                GetTree().AutoAcceptQuit = false;
                AttachNativeCloseRequest();
            }
            _nativeMenuRead = Task.Run(() => IndexNativeLiveStack(source.PluginSources));
            try { await _nativeMenuRead; }
            catch (OperationCanceledException) when (_nativeSessionTransitioning) { return; }
            if (_nativeSessionTransitioning) return;
            if (_options.ContainsKey("new-game"))
            {
                InitializeNativePlayerInventory();
                if (!NativeUsesOpeningStart)
                {
                    CreateNativeQuestScripts();
                    await BootstrapNativeNewGame();
                }
                _nativeMenuRead = LoadNativeInitialCell();
                await _nativeMenuRead;
            }
            // A direct start owns the same detached prototypes, readers, actors
            // and audio as a session entered through the title menu.
            if (headless && !headlessLive)
                QuitNativeSession();
            return;
        }
        ShowNativeLiveMenu(source.PluginSources);
    }

    private void IndexNativeLiveStack(IReadOnlyList<FalloutPluginSource> sources)
    {
        var content = RuntimeLiveContentSource.Current ??
            throw new InvalidOperationException("Live retail source was not configured.");
        _nativePluginStack = FalloutPluginStack.Load(sources, out var loadMetrics);
        _nativePluginStack.Difficulty.Level = _settings.Difficulty;
        // The whole of the source is looked through for scripts while the rest is read.
        var records = _nativePluginStack;
        var embedded = Task.Run(() => records.CountEmbeddedQuestScripts(_nativeIndexCancellation.Token));
        _ = Task.Run(() => FalloutDialogueTopic.IndexTopics(records));
        var startup = FalloutStartupScripts.Start(_nativePluginStack);
        GD.Print($"OPENNV_SCRIPT_STARTUP files={startup.Files} settings={startup.Writes} " +
            $"missingSettings={startup.MissingSettings} stats={startup.ExtraMiscStats.Count}");
        // Source declarations can also be requested by cold-save validation.
        // Prepare before constructing any such consumers, while this existing
        // index worker owns the source lifetime and the loading UI can draw.
        var declarationsStarted = Stopwatch.GetTimestamp();
        GD.Print("OPENNV_NATIVE_SOURCE_INDEX_PREPARING stage=activation-parents source=stack-index-worker");
        var activation = _nativePluginStack.ReadActivationParentIndex(_nativeIndexCancellation.Token);
        GD.Print($"OPENNV_NATIVE_SOURCE_INDEX_READY stage=activation-parents parents={activation.Children.Count} issues={activation.Issues.Count} " +
            $"elapsedMs={Stopwatch.GetElapsedTime(declarationsStarted).TotalMilliseconds:F1} source=stack-index-worker");
        declarationsStarted = Stopwatch.GetTimestamp();
        GD.Print("OPENNV_NATIVE_SOURCE_INDEX_PREPARING stage=radio-stations source=stack-index-worker");
        var radio = _nativePluginStack.ReadRadioStationIndex(_nativeIndexCancellation.Token);
        GD.Print($"OPENNV_NATIVE_SOURCE_INDEX_READY stage=radio-stations stations={radio.Stations.Count} errors={radio.Errors.Count} " +
            $"elapsedMs={Stopwatch.GetElapsedTime(declarationsStarted).TotalMilliseconds:F1} source=stack-index-worker");
        declarationsStarted = Stopwatch.GetTimestamp();
        var markers = FalloutWorldMap.SourceMarkers(_nativePluginStack, _nativeIndexCancellation.Token);
        GD.Print($"OPENNV_NATIVE_SOURCE_INDEX_READY stage=map-markers markers={markers.Count} " +
            $"elapsedMs={Stopwatch.GetElapsedTime(declarationsStarted).TotalMilliseconds:F1} source=stack-index-worker");
        FalloutExteriorGrid.ReadLandsAhead(_nativePluginStack);
        FalloutAddonNodes.Bind(content, _nativePluginStack);
        _nativeQuestState = new(_nativePluginStack, _nativeInventory.Notifications);
        var savePath = Path.GetFullPath(RequireOption(_options, "save-path"));
        var scriptOverlay = Path.Combine(Path.GetDirectoryName(savePath) ??
            throw new InvalidDataException("Native save path has no profile directory."), "script-config");
        _nativeScriptStorage = FalloutScriptStorage.Open(content, scriptOverlay);
        _nativeUi = FalloutUiComponentStore.Open(_nativePluginStack);
        _nativeReferences?.Dispose();
        _nativeReferences = new(_nativePluginStack, auxiliary: _nativeScriptStorage.Auxiliary,
            ini: _nativeScriptStorage.Ini, ui: _nativeUi, controls: _nativeScriptStorage.Controls);
        _nativeReferences.ReadPortalsAhead();
        _nativeReferences.ReadRoutinesAhead();
        FalloutRadioReceivers.ReadAhead(_nativePluginStack);
        _nativeInitialCell = content.Campaign == RuntimeLiveContentSource.Fallout3Game ? null :
            FalloutCellSceneReader.Read(_nativePluginStack, new(NativeNewVegasInitialCellPlugin, 0x103df9));
        _nativeStartingQuest = FalloutNewGameBootstrap.StartingQuest(_nativePluginStack, FalloutInstallationSettings.Read(content));
        _nativeGlobals = FalloutGlobalState.Read(_nativePluginStack);
        _nativeGameTime = new(_nativeGlobals, FalloutGameTimeBindings.Read(_nativePluginStack),
            FalloutCalendar.Read(Path.Combine(Path.GetDirectoryName(content.ContentRoot)!,
                content.Game == RuntimeLiveContentSource.Fallout3Game ? "Fallout3.exe" : "FalloutNV.exe")));
        _nativeSkyLighting = new(_nativePluginStack, FalloutGameSettingFloats.ReadRetained(_nativePluginStack, "fDaytimeColorExtension", nameof(FalloutSkyLightingState)));
        _nativeRaceSexContract = FalloutNativeRaceSexResolver.Resolve(_nativePluginStack);
        _nativeOpeningControls = new(new Dictionary<string, IReadOnlyDictionary<short, FalloutOpeningControlStage>>(StringComparer.OrdinalIgnoreCase));
        _nativeOpeningTransitions = new([]);
        _nativeOpeningGrant = null;
        _nativeVigorContract = null;
        _nativeTagSkillContract = null;
        _nativeTraitFarewellContract = null;
        if (content.Campaign == RuntimeLiveContentSource.FalloutNewVegasGame)
        {
            _nativeOpeningControls = FalloutOpeningPlayerControlResolver.Resolve(
                _nativePluginStack,
                ["VCG00", "VCG01"]);
            _nativeOpeningGrant = FalloutOpeningInventoryGrantResolver.Resolve(
                _nativePluginStack,
                _nativeOpeningControls,
                "VCG01");
            _nativeVigorContract = FalloutNativeVigorResolver.Resolve(
                _nativePluginStack,
                _nativeInitialCell!);
            _nativeOpeningTransitions = FalloutOpeningStageTransitionResolver.Resolve(
                _nativePluginStack,
                _nativeOpeningControls, executeGameMode: true);
            _nativeOpeningTransitions = FalloutOpeningStageTransitionResolver.AddDialogueWaits(
                _nativeOpeningControls, _nativeOpeningTransitions);
            _nativeTagSkillContract = FalloutNativeTagSkillResolver.Resolve(
                _nativePluginStack, _nativeOpeningControls);
            _nativeTraitFarewellContract = FalloutNativeTraitFarewellResolver.Resolve(
                _nativePluginStack,
                _nativeOpeningControls,
                _nativeInitialCell!);
        }
        _nativeOpeningRestore = null;
        if (File.Exists(savePath))
        {
            try
            {
                var navigationStarted = 0L;
                _nativeOpeningRestore = FalloutNativeCampaignSave.Read(
                    savePath,
                    content.SaveCompatibilityId,
                    _nativePluginStack,
                    _nativeVigorContract, _nativeTagSkillContract, _nativeOpeningGrant, _nativeTraitFarewellContract,
                    _nativeIndexCancellation.Token, phase =>
                    {
                        if (phase == FalloutNativeCampaignReadPhase.NavigationPreparing)
                        {
                            navigationStarted = Stopwatch.GetTimestamp();
                            GD.Print("OPENNV_NATIVE_SOURCE_INDEX_PREPARING stage=saved-navigation source=stack-index-worker");
                        }
                        else GD.Print($"OPENNV_NATIVE_SOURCE_INDEX_READY stage=saved-navigation elapsedMs={Stopwatch.GetElapsedTime(navigationStarted).TotalMilliseconds:F1} source=stack-index-worker");
                    });
                if (_nativeOpeningRestore.State.PlayerSkillValues is null || _nativeOpeningRestore.State.PlayerAbilityScripts is null)
                    throw new InvalidDataException("Continue requires current player skill/effect authority.");
            }
            catch (Exception exception) when (
                exception is IOException or InvalidDataException or JsonException or NotSupportedException)
            {
                _nativeOpeningRestore = null;
                GD.PushWarning($"OPENNV_NATIVE_CONTINUE_REJECTED {exception.Message}");
            }
        }
        var archiveWarmupWait = Stopwatch.StartNew();
        content.ArchiveWarmup.GetAwaiter().GetResult();
        archiveWarmupWait.Stop();
        // This complete source-only scan used to run inside the scene-thread
        // quest host constructor. Warm the same stack-owned index while loading
        // UI can draw; no script clocks or gameplay state execute on the worker.
        var scriptIndexStarted = Stopwatch.GetTimestamp();
        GD.Print("OPENNV_NATIVE_SCRIPT_INDEX_PREPARING source=stack-index-worker denominator=all-winning-records");
        var embeddedScripts = embedded.GetAwaiter().GetResult();
        GD.Print($"OPENNV_NATIVE_SCRIPT_INDEX_READY embedded={embeddedScripts} " +
            $"elapsedMs={Stopwatch.GetElapsedTime(scriptIndexStarted).TotalMilliseconds:F1} source=stack-index-worker");
        GD.Print(
            $"OPENNV_NATIVE_STACK_READY edition={content.Edition} campaign={content.Campaign} " +
            $"game={content.Game} plugins={_nativePluginStack.Plugins.Count} " +
            $"records={_nativePluginStack.EffectiveRecordCount} cell={_nativeInitialCell?.Cell.FormKey.ToString() ?? "source-startup-pending"} " +
            $"references={_nativeInitialCell?.References.Count} " +
            $"models={_nativeInitialCell?.BaseObjects.Values.Count(value => value.ModelPath is not null)} " +
            $"pluginOpenMs={loadMetrics.PluginHeaderScan.TotalMilliseconds:F1} " +
            $"winnerIndexMs={loadMetrics.WinnerConstruction.TotalMilliseconds:F1} " +
            $"archiveWinnerWaitMs={archiveWarmupWait.Elapsed.TotalMilliseconds:F1}");
    }

    private async Task IndexNativeLiveStackForMenu(
        IReadOnlyList<FalloutPluginSource> sources,
        NativeGamebryoStartMenu menu)
    {
        try
        {
            await Task.Run(() => IndexNativeLiveStack(sources));
            if (_nativeSessionTransitioning)
            {
                CancelNativeLauncherEntry();
                return;
            }
            var stack = _nativePluginStack ??
                throw new InvalidOperationException("Native plugin stack was not indexed.");
            var selectedContinue = _nativeOpeningRestore is not null &&
                (_continueAfterRestart || _launcherEntry == NativeGodotLauncherEntry.Continue);
            if (_nativeOpeningControls is not null && !selectedContinue) CreateNativeQuestScripts();
            menu.SetReady(stack, _nativeOpeningRestore is not null);
            if (_continueAfterRestart && _nativeOpeningRestore is not null)
            {
                _continueAfterRestart = false;
                _nativeStartingGame = true;
                _nativeContinueOpening = true;
                await StartNativeGameFromMenu(menu.GetParent<CanvasLayer>(), "sLoad");
            }
            else
            {
                if (_continueAfterRestart)
                    _sessionLoadFailure = RejectNativePendingLoad(new InvalidDataException("The selected save could not be restored from this source stack."));
                DismissLoadingScreen();
                if (_sessionLoadFailure is { } failure)
                {
                    CancelNativeLauncherEntry();
                    menu.ShowLoadFailure(failure, canRetry: true);
                }
                else ConsumeNativeLauncherEntry(menu);
            }
        }
        catch (OperationCanceledException) when (_nativeSessionTransitioning || _retiringNativeSession)
        {
            GD.Print("OPENNV_NATIVE_MENU_INDEX_CANCELLED owner=session-retirement sourceReaders=draining");
        }
        catch (Exception exception)
        {
            CancelNativeLauncherEntry();
            var failure = RejectNativePendingLoad(exception);
            DismissLoadingScreen();
            menu.ShowLoadFailure(failure, canRetry: false);
        }
    }

    private void ShowNativeLiveMenu(IReadOnlyList<FalloutPluginSource> sources)
    {
        GetTree().AutoAcceptQuit = false;
        AttachNativeCloseRequest();
        var layer = new CanvasLayer { Name = "NativeLiveMenu", Layer = NativeMenuCanvasLayer };
        var menu = new NativeGamebryoStartMenu(action =>
        {
            if (_nativeSessionTransitioning) return;
            if (action == "sQuit")
                QuitNativeSession();
            else if (action == "sLoad")
                OpenNativeSessionMenu(showSaves: true, layer.GetChild<Control>(0));
            else if (action == "sSettings")
            {
                var title = layer.GetChild<NativeGamebryoStartMenu>(0);
                var settings = new RuntimeSettingsView(title.Style, _settings, _nativePluginStack!.IniSettings.Float("fMouseSensitivity:Controls"),
                    _nativeXr?.Preferences);
                settings.DifficultyChanged += level => _nativePluginStack!.Difficulty.Level = level;
                settings.CloseRequested += () =>
                {
                    settings.QueueFree();
                    _titleSettings = null;
                    title.ReturnFrom(action);
                };
                _titleSettings = settings;
                // Bind GUI hit testing and layout to the same viewport from
                // first entry. Reparenting would release the settings pause.
                if (_nativeXr is null) AddChild(settings);
                else _nativeXr.AddModal(settings);
            }
            else if (action == "sDownloads")
            {
                var title = layer.GetChild<NativeGamebryoStartMenu>(0);
                _titleDownloads = new NativeDownloadsMenu(title.Style, title.Session.Addons, () =>
                {
                    _titleDownloads = null;
                    title.ReturnFrom(action);
                });
                layer.AddChild(_titleDownloads);
            }
            else if (action is "sNew" or "sContinue")
            {
                if (_nativeStartingGame) return;
                _nativeStartingGame = true;
                _nativeContinueOpening = action != "sNew";
                _nativeMenuRead = StartNativeGameFromMenu(layer, action);
            }
            else
            {
                SetMeta("opennv_ui_divergence", $"StartMenu action has no retail-equivalent owner: {action}");
                GD.PushError($"OPENNV_UI_DIVERGENCE menu=StartMenu action={action} owner=missing");
            }
        });
        _titleSession = menu.Session;
        layer.AddChild(menu);
        AddChild(layer);
        _nativeMenuRead = IndexNativeLiveStackForMenu(sources, menu);
    }

    private bool _nativeStartingGame;
    private async Task StartNativeGameFromMenu(CanvasLayer layer, string action)
    {
        var menu = layer.GetChild<NativeGamebryoStartMenu>(0);
        menu.ShowLoading(_nativeContinueOpening);
        BeginLoadingScreen(_nativeContinueOpening ? "Loading saved game" : "Starting a new game");
        GD.Print($"OPENNV_NATIVE_MENU_LOAD action={action} save={_nativeContinueOpening}");
        try
        {
            // Publish the loading state in flat and the shared XR menu surface
            // before synchronous native scene publication starts.
            await YieldNativeLoadingFrame();
            if (!_nativeContinueOpening)
            {
                InitializeNativePlayerInventory();
                if (!NativeUsesOpeningStart) await BootstrapNativeNewGame();
            }
            await LoadNativeInitialCell();
            menu.Session.Retire();
            _titleSession = null;
            layer.QueueFree();
        }
        catch (OperationCanceledException) when (_nativeSessionTransitioning || _retiringNativeSession)
        {
            GD.Print("OPENNV_NATIVE_MENU_LOAD_CANCELLED owner=session-retirement sourceReaders=draining");
        }
        catch (Exception error)
        {
            _nextSessionLoadFailure = RejectNativePendingLoad(error);
            // Reload from clean owners before offering another load. This task
            // cannot await itself while retiring the failed partial world.
            _nativeMenuRead = null;
            menu.ShowLoadFailure(_nextSessionLoadFailure, canRetry: false);
            RestartNativeSession(false);
        }
    }

    private async Task LoadNativeInitialCell()
    {
        _pendingSaveActivation?.RequireSelected(Path.GetFullPath(RequireOption(_options, "save-path")));
        var existingMovies = SceneGraph.NodeTraversal.SelfAndDescendants<NativeGamebryoMovie>(this)
            .Select(movie => movie.GetInstanceId()).ToHashSet();
        var wasPaused = GetTree().Paused;
        GetTree().Paused = true;
        try
        {
            SetLoadingStatus(_nativeContinueOpening ? "Restoring saved game" : "Preparing the world");
            if (DisplayServer.GetName() != "headless")
                await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
            await PopulateNativeInitialCell();
        }
        finally
        {
            var resumePaused = wasPaused || _nativeSessionTransitioning || _retiringNativeSession;
            var activeMoviePause = false;
            foreach (var movie in SceneGraph.NodeTraversal.SelfAndDescendants<NativeGamebryoMovie>(this))
                activeMoviePause |= existingMovies.Contains(movie.GetInstanceId())
                    ? movie.OwnsWorldPause : movie.RebaseLoadingPause(resumePaused);
            GetTree().Paused = resumePaused || activeMoviePause;
        }
        // Restored opening menus acquire their pause only after the temporary
        // loading pause has ended, and after their driver enters the tree.
        _nativeOpeningStageDriver!.ActivatePresentation();
        _nativeQuestScripts?.ActivateWorld(_nativeContinueOpening);
        if (_pauseAfterCheckpointLoad)
        {
            _pauseAfterCheckpointLoad = false;
            OpenNativeSessionMenu(showSaves: false);
        }
        _restoredNativeCheckpoint = _pendingCheckpointRestore;
        _pendingCheckpointRestore = null;
        _pendingSaveActivation?.Commit();
        _pendingSaveActivation = null;
        DismissLoadingScreen();
    }

    private async Task PopulateNativeInitialCell()
    {
        _ = RuntimeLiveContentSource.Current ??
            throw new InvalidOperationException("Live retail source was cleared during startup.");
        var stack = _nativePluginStack ??
            throw new InvalidOperationException("Native plugin stack was not indexed.");
        var startupPlacement = _nativeContinueOpening ? null : _nativeBootstrap?.Placement();
        var cell = _nativeContinueOpening ? FalloutCellSceneReader.Read(stack, _nativeOpeningRestore!.State.ActiveCell) :
            startupPlacement is not null ? FalloutCellSceneReader.Read(stack, startupPlacement.Cell) :
            _nativeInitialCell ?? throw new InvalidOperationException("Native initial CELL was not decoded.");
        var transition = _nativeContinueOpening || startupPlacement is not null
            ? null
            : FalloutDoorTransitionResolver.ResolveInteriorExits(stack, cell).Single();
        var restore = _nativeContinueOpening
            ? _nativeOpeningRestore ?? throw new InvalidOperationException(
                "Native Continue was selected without a valid cold save.")
            : null;
        if (restore is not null)
        {
            // Prewarmed presentation captured the new-game reference owner.
            // Restore builds presentation against the restored world instead.
            _nativePrewarmedInitialCellRoot?.Free();
            _nativePrewarmedInitialCellRoot = null;
            _nativeReferences?.Dispose();
            _nativeReferences = new(stack, auxiliary: _nativeScriptStorage?.Auxiliary,
                ini: _nativeScriptStorage?.Ini, ui: _nativeUi, controls: _nativeScriptStorage?.Controls);
            _nativeReferences.RestorePlacedAtRuntime(restore.State.PlacedAtRuntime);
            if (restore.State.FormLists is { } formLists) _nativeReferences.FormLists.Restore(formLists);
            if (restore.State.LeveledItems is { } leveledItems) _nativeReferences.LeveledItems.Restore(leveledItems);
            if (restore.State.ActorBaseFlags is { } baseFlags) _nativeReferences.ActorBaseFlags.Restore(baseFlags);
            _nativeReferences.RestoreEncounterZones(restore.State.EncounterZones);
            _nativeReferences.RuntimeReferences.Restore(restore.State.RuntimeReferences, restore.State.TransientExplosions);
            _nativeReferences.TransientExplosions.Restore(restore.State.TransientExplosions);
            _nativeReferences.RestoreDynamicMines(restore.State.DynamicMines);
            if (restore.State.References is { } savedReferences) _nativeReferences.Restore(savedReferences);
            else SetMeta("opennv_reference_state_divergence", "Legacy save has no reference-instance state.");
            _nativeReferences.RestorePlayerRegions(restore.State.PlayerRegions, restore.State.ActiveCell);
            _nativeReferences.RestoreActorOverrides(restore.State.ActorOverrides);
            _nativeReferences.RestoreDetection(restore.State.DetectionEvents);
            _nativeReferences.RestoreFactionRelations(restore.State.FactionRelations);
            _nativeReferences.RestoreReputations(restore.State.Reputations);
            _nativeReferences.RestoreScriptFacts(restore.State.ScriptFacts);
            _nativeReferences.RestorePlacesLeft(restore.State.PlacesLeft);
            _nativeReferences.SetOwnMarker(restore.State.OwnMarker);
            _nativeReferences.PlayerNotes.Restore(restore.State.PlayerNotes);
            _nativeReferences.PlayerCaravanCards.Restore(restore.State.PlayerCaravanCards);
            _nativeReferences.RestoreDroppedItems(restore.State.DroppedItems);
        }
        else if (_nativeBootstrap is null)
        {
            // New Game starts a new save lifetime even when the title/menu
            // owner has remained alive in the same process.
            _nativeScriptStorage?.Auxiliary.ResetForNewGame();
            _nativeUi?.Reset();
        }
        {
            if (restore is not null)
            {
                if (restore.State.SkyLighting is { } sky) _nativeSkyLighting!.Restore(sky);
                else _nativeSkyLighting!.MarkUnbound("Legacy save has no sky/climate state; region emittance cannot be reconstructed.");
            }
            if (restore is null)
            {
                if (_nativeBootstrap is null) _nativeGameTime!.InitializeNewGame();
            }
            else if (restore.State.Globals is { } globals && restore.State.GameTime is { } gameTime)
            {
                _nativeGlobals!.Restore(globals);
                _nativeGameTime!.Restore(gameTime);
            }
            else
            {
                _nativeGameTimeUnbound = "Legacy save has no global/calendar state; its clock cannot be reconstructed.";
                _nativeGlobals = null;
                _nativeGameTime = null;
            }
            if (_nativeGameTime is not null)
            {
                _nativeGameTimeAdapter = new(_nativeGameTime, _nativeReferences!.ObserveSandboxProcessClock);
                AddChild(_nativeGameTimeAdapter);
            }
        }
        if (restore is not null)
        {
            _nativeInventory.Restore(restore.Inventory, restore.State.EquippedRuntimeFormIds.ToArray(), restore.State.InventoryRandomState);
            _nativeReferences!.BindPlayerInventory(_nativeInventory);
            if (restore.State.Quests is not null) _nativeQuestState!.Restore(restore.State.Quests);
        }
        var activeCell = restore?.State.ActiveCell ?? cell.Cell.FormKey;
        var sourceSide = activeCell == cell.Cell.FormKey && !_nativeContinueOpening;
        var activeScene = cell;
        FalloutExteriorGridScene? grid = null;
        float[]? position = null;
        if (!sourceSide)
        {
            if (restore is null)
                throw new NotSupportedException($"Saved CELL {activeCell} has no world streaming owner.");
            var restored = FalloutNativeCampaignSave.RestorePlayerPosition(restore.State, _configuration.Player.SpawnCenterHeightMeters);
            var units = _configuration.World.GameUnitsToMeters;
            position = [restored[0] / units, -restored[2] / units, restored[1] / units];
            if (activeScene.Cell.Worldspace is { } world)
            {
                grid = ResolveExterior(world, position);
                // Older saves retained the streaming grid's anchor while the
                // player had already crossed into another resident cell. The
                // saved cell still selects the world; position selects its
                // authored spatial cell, exactly as ordinary streaming does.
                activeScene = grid.Scene;
            }
        }
        using var regionEntry = _nativeReferences!.BeginRegionCellEntry(activeScene.Cell, position);
        SettleNativeRoutines(activeScene, grid?.Cells);
        activeScene = _nativeReferences!.ComposeResidency(activeScene, _configuration.World.GameUnitsToMeters, grid?.Cells);
        if (grid is not null) grid = grid with { Scene = activeScene };
        _nativeSkyLighting?.EnterCell(activeScene.Cell, _nativeGlobals, position);
        SetLoadingStatus("Loading the world");
        var root = sourceSide && _nativePrewarmedInitialCellRoot is not null
            ? _nativePrewarmedInitialCellRoot
            : await BuildNativeCellRootResponsive(activeScene, transition, sourceSide, position);
        _nativePrewarmedInitialCellRoot = null;
        try
        {
            SetLoadingStatus("Preparing characters and controls");
            if (DisplayServer.GetName() != "headless")
                await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
            if (_nativeSessionTransitioning || _retiringNativeSession)
            {
                root.Free();
                throw new OperationCanceledException("Initial CELL session retired.");
            }
            if (grid is not null) await AddExteriorLandscapeResponsive(root, grid);
            MeasureNativeLoadStep("publish-cell-tree", () => AddChild(root));
            RequireNativeActorPublication(root);
            await YieldNativeLoadingFrame();
            foreach (var sounds in root.FindChildren("*", "", true, false).OfType<NativeOwnedAnimationSoundPlayer>())
                sounds.RequirePcmRestored();
            if (restore is null || restore.State.Scripts is not null)
            {
                // New Game retains the timers already running behind StartMenu.
                // Continue replaces that menu session with the saved clocks.
                if (restore is not null || _nativeQuestScripts is null)
                    MeasureNativeLoadStep("restore-quest-scripts", () => CreateNativeQuestScripts(restore?.State.Scripts));
            }
            else if (_nativeQuestScripts is not null)
            {
                RemoveChild(_nativeQuestScripts);
                _nativeQuestScripts.QueueFree();
                _nativeQuestScripts = null;
            }
            await YieldNativeLoadingFrame();
            if (activeScene.Cell.Lighting is not null)
                MeasureNativeLoadStep("interior-environment", () => AddNativeCellEnvironment(root, activeScene));
            else if (grid is not null)
                MeasureNativeLoadStep("exterior-environment", () => AddExteriorEnvironment(root, activeScene.Cell));
            await YieldNativeLoadingFrame();
            MeasureNativeLoadStep("player-and-state", () => AddNativePlayer(cell, startupPlacement));
            MeasureNativeLoadStep("activate-cell", () => SetNativeActiveCell(root, activeScene));
            if (restore is not null) MeasureNativeLoadStep("restore-player-body", _nativePlayer!.PreparePlayerActors);
            MeasureNativeLoadStep("resident-speech", _nativeOpeningStageDriver!.RestoreResidentSpeech);
            regionEntry.Commit();
            _nativeBootstrap?.AttachPlayerPackages(_nativeOpeningStageDriver!.AttachBootstrapPlayerPackage);
            if (startupPlacement is not null)
                _nativeReferences.PlayerMoves.Complete(_nativeReferences.PlayerMoves.Next ??
                    throw new InvalidOperationException("Initial player placement lost its queued source request."));
            await YieldNativeLoadingFrame();
            MeasureNativeLoadStep("gameplay-hud", AddNativeGameplayHud);
            if (grid is not null)
            {
                SetLoadingStatus("Preparing the distant world");
                await root.DistantLand!
                    .PrepareInitialSelection(GetViewport().GetCamera3D().GlobalPosition);
            }
            GD.Print(
                $"OPENNV_NATIVE_ACTIVE_CELL cell={activeScene.Cell.FormKey} " +
                $"restored={(restore is not null)} sourceSide={sourceSide}");
        }
        catch (Exception error)
        {
            if (GodotObject.IsInstanceValid(root) && root.GetParent() is null &&
                DiscardNativeStagedSubtree(root) is { } retirementError)
                throw new AggregateException("Initial CELL publication and staged actor retirement failed.", error, retirementError);
            throw;
        }
    }

    /// <summary>Where a thing without a shape is heard: a marker, a stretch of air somebody walks through.</summary>
    private Node3D? SoundSpot(FalloutFormKey reference)
    {
        if (_nativeCurrentCellRoot is not { } root || !IsInstanceValid(root) || !root.IsInsideTree()) return null;
        var name = "SoundSpot_" + reference.ToString().Replace(':', '_').Replace('.', '_');
        if (root.GetNodeOrNull<Node3D>(name) is { } known) return known;
        var at = _nativeReferences!.Placement(reference).Position;
        var units = _configuration.World.GameUnitsToMeters;
        var spot = new Node3D { Name = name, Position = new Vector3(at[0], at[2], -at[1]) * units };
        root.AddChild(spot);
        return spot;
    }

    private void CreateNativeQuestScripts(FalloutQuestScriptsSnapshot? restore = null)
    {
        var claimed = _nativeOpeningControls!.Quests.Values.Select(stages => stages.Values.First().Quest).ToHashSet();
        RuntimeNativeQuestScripts scripts = null!;
        MeasureNativeLoadStep("script-owner-construction", () => scripts = new RuntimeNativeQuestScripts(
            _nativePluginStack!, _nativeQuestState!, claimed, _nativeInventory, _nativeGlobals,
            _nativeReferences, NativeScriptEvents(), _nativeScriptStorage));
        scripts.EvaluateMessageCondition = condition => (_nativeOpeningStageDriver ??
            throw new InvalidOperationException("Message conditions have no player gameplay owner.")).EvaluateMessageCondition(condition);
        scripts.ActiveMenus = NativeActiveMenus;
        scripts.MenuFrame = seconds => _nativeReferenceEvents?.AdvanceMenu(seconds);
        scripts.SoundUnitsToMetres = _configuration.World.GameUnitsToMeters;
        scripts.SoundReference = reference => _nativePluginStack!.RuntimeFormId(reference) == 0x14 ? _nativePlayer :
            (_nativeReferencePresentation ?? throw new NotSupportedException("Script sound world presentation is not resident."))
                .Nodes.GetValueOrDefault(reference) ?? SoundSpot(reference);
        if (restore is not null) MeasureNativeLoadStep("script-state-restoration", () => scripts.Scripts.Restore(restore));
        if (_nativeQuestScripts is not null)
        {
            RemoveChild(_nativeQuestScripts);
            _nativeQuestScripts.QueueFree();
        }
        _nativeQuestScripts = scripts;
        MeasureNativeLoadStep("script-presentation-publication", () => AddChild(scripts));
    }

    private SceneGraph.NativeCellRoot BuildNativeCellRoot(
        FalloutCellScene cell,
        FalloutDoorTransition? transition,
        bool sourceSide, float[]? playerSourcePosition = null)
    {
        var root = new SceneGraph.NativeCellRoot { Name = RuntimeNativeExteriorEnvironment.CellRoot + cell.Cell.FormKey };
        try
        {
            PopulateNativeCellRoot(root, cell, transition, sourceSide, playerSourcePosition);
            return root;
        }
        catch (Exception error)
        {
            if (DiscardNativeStagedSubtree(root) is { } retirementError)
                throw new AggregateException("CELL construction and staged actor retirement failed.", error, retirementError);
            throw;
        }
    }

    private void PopulateNativeCellRoot(SceneGraph.NativeCellRoot root, FalloutCellScene cell,
        FalloutDoorTransition? transition, bool sourceSide, float[]? playerSourcePosition)
    {
        BeginNativeCellRoot(cell);
        var arrival = ActorSelectionArrival(cell, playerSourcePosition);
        foreach (var reference in cell.References) PlaceNativeCellReference(root, cell, reference, playerArrival: arrival);
        CompleteNativeCellRoot(root, cell, playerSourcePosition);
    }

    private async Task<SceneGraph.NativeCellRoot> BuildNativeCellRootResponsive(FalloutCellScene cell,
        FalloutDoorTransition? transition, bool sourceSide, float[]? playerSourcePosition = null)
    {
        _ = transition;
        _ = sourceSide;
        var root = new SceneGraph.NativeCellRoot { Name = RuntimeNativeExteriorEnvironment.CellRoot + cell.Cell.FormKey };
        var total = Stopwatch.StartNew();
        var budget = new NativeCellConstructionBudget();
        var referenceWatch = new Stopwatch();
        var yields = 0;
        double maximumReferenceMilliseconds = 0;
        double maximumStepMilliseconds = 0;
        FalloutFormKey? maximumReference = null;
        FalloutFormKey? maximumStepReference = null;
        var builds = new NativePlaceBuilds();
        try
        {
            var preparedModels = await PrepareModels(cell, RuntimeLiveContentSource.Current!,
                _nativeNifPrototypes.Keys.ToHashSet(StringComparer.OrdinalIgnoreCase),
                _configuration.World.GameUnitsToMeters, _nativeIndexCancellation.Token);
            AdoptPrototypes(preparedModels);
            BeginNativeCellRoot(cell);
            foreach (var reference in cell.References) BeginBuild(builds, cell, reference);
            var arrival = ActorSelectionArrival(cell, playerSourcePosition);
            foreach (var reference in cell.References)
            {
                if (_nativeSessionTransitioning || _retiringNativeSession)
                    throw new OperationCanceledException("CELL construction session retired.");
                referenceWatch.Restart();
                await builds.Made(reference.FormKey).ConfigureAwait(ConfigureAwaitOptions.ContinueOnCapturedContext | ConfigureAwaitOptions.SuppressThrowing);
                var step = budget.BeginStep();
                PlaceNativeCellReference(root, cell, reference, builds, arrival,
                    cell.BaseObjects[reference.Base].ModelPath is { } path ? preparedModels.GetValueOrDefault(path)?.Source : null);
                var stepMilliseconds = budget.CompleteStep(step);
                if (stepMilliseconds > maximumStepMilliseconds)
                {
                    maximumStepMilliseconds = stepMilliseconds;
                    maximumStepReference = reference.FormKey;
                }
                referenceWatch.Stop();
                if (referenceWatch.Elapsed.TotalMilliseconds > maximumReferenceMilliseconds)
                {
                    maximumReferenceMilliseconds = referenceWatch.Elapsed.TotalMilliseconds;
                    maximumReference = reference.FormKey;
                }
                // Each reference remains atomic. Publish the same detached root
                // only after all references finish, while letting loading UI draw.
                if (budget.RequestYield())
                {
                    await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
                    yields++;
                }
            }
            if (_nativeSessionTransitioning || _retiringNativeSession)
                throw new OperationCanceledException("CELL construction session retired.");
            CompleteNativeCellRoot(root, cell, playerSourcePosition);
            GD.Print($"OPENNV_NATIVE_CELL_BUILD cell={cell.Cell.FormKey} references={cell.References.Count} " +
                $"elapsedMs={total.Elapsed.TotalMilliseconds:F1} frameYields={yields} " +
                $"assemblyWorkMs={budget.WorkMilliseconds:F1} assemblyWorkFrames={budget.WorkFrames} " +
                $"assemblyMaxFrameWorkMs={budget.MaximumFrameMilliseconds:F1} budgetYields={budget.YieldRequests} " +
                $"maxReferenceMs={maximumReferenceMilliseconds:F1} maxReference={maximumReference} " +
                $"referenceTiming=wall-including-yields maxMainThreadStepMs={maximumStepMilliseconds:F1} maxStepReference={maximumStepReference}");
            return root;
        }
        catch (Exception error)
        {
            if (DiscardNativeStagedSubtree(root) is { } retirementError)
                throw new AggregateException("CELL construction and staged actor retirement failed.", error, retirementError);
            throw;
        }
        finally { await builds.Discard(); }
    }

    private void BeginNativeCellRoot(FalloutCellScene cell)
    {
        _ = RuntimeLiveContentSource.Current ??
            throw new InvalidOperationException("Live retail source was cleared during CELL streaming.");
        _nativeReferences!.EnterEncounterCell(cell.Cell.FormKey,
            _nativeOpeningStageDriver?.PlayerLevel ?? _nativeOpeningRestore?.State.Vitals?.Level ?? 1);
        DiscoverNativeCellReferences(cell);
        _nativeActorDivergences.Clear();
        _nativeReferenceDivergences.Clear();
    }

    private static FalloutReferencePlacement? ActorSelectionArrival(FalloutCellScene cell, float[]? sourcePosition) =>
        sourcePosition is null ? null : new(cell.Cell.FormKey, [.. sourcePosition], [0, 0, 0]);

    private void PlaceNativeCellReference(Node3D root, FalloutCellScene cell, FalloutPlacedReference reference,
        NativePlaceBuilds? builds = null, FalloutReferencePlacement? playerArrival = null, FalloutNifFile? preparedModel = null)
    {
        var previousChildren = root.GetChildCount();
        Node3D? copy = null;
        RuntimeNativeNpc? person = null;
        RuntimeNativeCreature.Body? creature = null;
        try
        {
            copy = builds?.Scenery.Take(reference.FormKey);
            person = builds?.People.Take(reference.FormKey);
            creature = builds?.Creatures.Take(reference.FormKey);
            PlaceNativeReference(root, cell, reference, preparedModel: preparedModel, preparedNpc: person, preparedStaticRoot: copy, preparedCreature: creature,
                playerArrival: playerArrival);
        }
        catch (Exception error) when (error is IOException or InvalidDataException or NotSupportedException or InvalidOperationException)
        {
            // Reject the whole failed reference. Other source references
            // retain independent ownership; the rejected identity remains
            // missing in the parity denominator, never a substitute draw.
            RejectNativeCellReference(root, reference, previousChildren, error);
        }
        finally
        {
            FreeUnplaced(copy);
            FreeUnplaced(person);
            creature?.Dispose();
        }
    }

    private void CompleteNativeCellRoot(SceneGraph.NativeCellRoot root, FalloutCellScene cell, float[]? playerSourcePosition)
    {
        const string parityScope = "world/active-cell";
        var presentation = new RuntimeNativeReferencePresentation(_nativeReferences!, cell.References,
            reference => MaterializeNativeReference(root, cell, reference));
        EnterNativeImposterCell(presentation, root, cell, playerSourcePosition);
        var identities = cell.References.ToDictionary(reference => reference.FormKey.ToString(), reference => reference.FormKey);
        foreach (var node in root.GetChildren().OfType<Node3D>())
        {
            var key = node is RuntimeNativeNpc actor ? actor.Appearance.Reference :
                identities.TryGetValue(node.GetMeta("opennv_reference_form_key", "").AsString(), out var identity) ? identity : (FalloutFormKey?)null;
            if (key is { } found) presentation.Register(found, node);
        }
        root.AddChild(presentation);
        presentation.PublishImposterRegions();
        // Trees and shrubs indoors stand there for good; only the open land hands its pieces over with the distance.
        if (cell.Cell.Worldspace is null)
            foreach (var piece in root.FindChildren("*", nameof(GeometryInstance3D), true, false).OfType<GeometryInstance3D>().Where(NativeExteriorDetailBlend.Outdoors))
                NativeExteriorDetailBlend.Mark(piece, 0);
        var coverage = _parityObservations.Snapshot();
        var missing = coverage.Missing.Count(identity =>
            identity.StartsWith(parityScope + "/", StringComparison.Ordinal));
        GD.Print(
            $"OPENNV_NATIVE_CELL_READY cell={cell.Cell.FormKey} " +
            $"residentPrototypes={_nativeNifPrototypes.Count} discovered={cell.References.Count} " +
            $"observed={cell.References.Count - missing} missing={missing} " +
            $"runtimePresence={(!ParityObserved ? "unobserved" : missing == 0 ? "complete" : "incomplete")} parity=unmeasured " +
            "source=live-retail-files");

    }

    private void PlaceNativeReference(Node3D root, FalloutCellScene cell, FalloutPlacedReference reference,
        bool materializeDisabled = false, bool observe = true, FalloutNifFile? preparedModel = null, RuntimeNativeNpc? preparedNpc = null,
        Node3D? preparedStaticRoot = null, RuntimeNativeCreature.Body? preparedCreature = null,
        FalloutReferencePlacement? playerArrival = null)
    {
        var source = RuntimeLiveContentSource.Current ?? throw new InvalidOperationException("Owned source is absent.");
        if (!cell.BaseObjects.TryGetValue(reference.Base, out var baseObject))
            throw new InvalidDataException(
                $"Live CELL reference {reference.FormKey} has no decoded base object.");
        void Observe(string disposition)
        {
            if (observe) ObserveNativeReference(cell, reference, disposition);
        }
        if (!materializeDisabled && !_nativeReferences!.IsEnabled(reference.FormKey))
        {
            Observe("disabled");
            return;
        }
        if (FalloutNewVegasBuiltinForms.IsInternalStatic(baseObject.Signature,
                (_nativePluginStack ?? throw new InvalidOperationException("Native stack is absent."))
                    .RuntimeFormId(baseObject.FormKey)))
        {
            // Internal markers remain real source references for packages,
            // placement and scripts. Their editor meshes are not game draws.
            var marker = new Node3D
            {
                Name = $"Reference_{reference.FormKey}",
                Transform = ReferenceTransform(reference),
            };
            marker.SetMeta("opennv_reference_form_key", reference.FormKey.ToString());
            marker.SetMeta("opennv_internal_static", true);
            root.AddChild(marker);
            Observe("internal-static");
            return;
        }
        if (baseObject.Light is not null && baseObject.ModelPath is null)
        {
            AddNativePlacedLight(root, reference, baseObject);
            Observe("light");
            return;
        }
        // Whoever cannot take up again what they were at begins it anew from where they stand. That is tried once; a second refusal has another cause.
        void PlaceAnew(string reason)
        {
            _nativeReferences!.BeginAnew(reference.FormKey);
            GD.Print($"OPENNV_NATIVE_ROUTINE_ANEW actor={reference.FormKey} reason={reason}");
            var stands = _nativeReferences.Placement(reference.FormKey);
            PlaceNativeReference(root, cell, reference with { Position = stands.Position, RotationRadians = stands.RotationRadians }, materializeDisabled, observe, playerArrival: playerArrival);
        }
        if (baseObject.Signature == "NPC_")
        {
            RuntimeNativeNpc? actor = preparedNpc;
            var previousActor = _nativeReferencePresentation?.Nodes.GetValueOrDefault(reference.FormKey);
            var leftOver = previousActor is null && _nativeReferences!.LeftOver(reference.FormKey);
            string? refused = null;
            var launchState = _nativeReferences!.Get(reference.FormKey);
            var newLaunchProcess = launchState.MayInitializeLaunchProcess(previousActor is not null);
            var newIdleProcess = launchState.MayInitializeIdleRequestHistory(previousActor is not null);
            try
            {
                var selection = _nativeReferences!.InitializeActorTemplates(reference.FormKey,
                    _nativeOpeningStageDriver?.PlayerLevel ?? _nativeOpeningRestore?.State.Vitals?.Level ?? 1, _nativeGlobals);
                if (selection.Absent)
                {
                    Observe("source-leveled-none");
                    return;
                }
                var equippedArmor = _nativeReferences!.EquippedArmor(reference.FormKey,
                    _nativeOpeningStageDriver?.PlayerLevel ?? _nativeOpeningRestore?.State.Vitals?.Level ?? 1, _nativeGlobals);
                actor ??= RuntimeNativeNpc.Create(_nativePluginStack!, source, reference,
                    _configuration.World.GameUnitsToMeters, (appearance, part, nif, geometry) =>
                        NativeNpcMaterial.Resolve(appearance, part, nif, geometry, _nativePluginStack!,
                            NativeAmbient(cell.Cell)), equippedArmor, selection, _nativeReferences.ActorAppearanceOverride(reference.FormKey), _nativeReferences.FormLists);
                if (preparedNpc is not null) actor.BindSourceBehavior(_nativePluginStack!, selection);
                SynchronizeNativeNpcAppearance(actor, cell);
                actor.Transform = ReferenceTransform(reference);
                try { actor.ConfigureContactShapes(_configuration.Player.CollisionLayer); }
                catch (Exception error) when (error is InvalidDataException or NotSupportedException)
                {
                    actor.SetMeta("opennv_contact_divergence", error.Message);
                    GD.PushError($"OPENNV_NATIVE_NPC_CONTACT_DIVERGENCE reference={reference.FormKey}: {error.Message}");
                }
                actor.ConfigureHeadTracking(_nativePluginStack!, source, target =>
                {
                    if (_nativePluginStack!.RuntimeFormId(target) == 0x14)
                        return _nativePlayer?.ConversationLookPoint;
                    var body = _nativeReferencePresentation?.Nodes.GetValueOrDefault(target);
                    if (!GodotObject.IsInstanceValid(body) || !body!.IsInsideTree()) return null;
                    return body switch
                    {
                        RuntimeNativeNpc person => person.HeadTargetPoint,
                        RuntimeNativeCreature creature => creature.Combat?.DialogueTargetPoint,
                        _ when _nativeReferences?.IsTalkingActivator(target) == true => body.GlobalPosition,
                        _ => null
                    };
                });
                actor.ResolvePackageTarget = target => _nativeReferencePresentation?.Nodes.GetValueOrDefault(target);
                actor.ResolveDialogueTarget = target => _nativePluginStack!.RuntimeFormId(target) == 0x14 ?
                    _nativePlayer : _nativeReferencePresentation?.Nodes.GetValueOrDefault(target);
                actor.BeginPackageDialogue = (package, completed) => (_nativeOpeningStageDriver ??
                    throw new InvalidOperationException("Package dialogue has no gameplay owner."))
                    .TryBeginPackageDialogue(reference.FormKey, package, completed);
                if (_nativeOpeningStageDriver is not null)
                {
                    actor.PackageSpeechBusy = () => _nativeOpeningStageDriver.IsDialogueBusy(reference.FormKey);
                    actor.NpcDialogueActive = () => _nativeOpeningStageDriver.IsNpcDialogueActive(reference.FormKey);
                    actor.ExecutePackageEvent = (program, caller) => _nativeOpeningStageDriver.ExecutePackageEvent(program, caller);
                }
                actor.Combat = RuntimeNativeActorCombat.Attach(actor, actor.Skeleton, actor.Appearance.SkeletonPath,
                    _nativeReferences!, _nativeReferences!.Get(reference.FormKey), _nativePluginStack!, source,
                    _configuration.Player.CollisionLayer, _configuration.Player.CollisionMask | _configuration.Player.CollisionLayer, NativeCombatContext, newLaunchProcess, newIdleProcess);
                actor.ResolveBindingLookActor = key => root.GetChildren().OfType<RuntimeNativeNpc>()
                    .SingleOrDefault(npc => !npc.IsQueuedForDeletion() && npc.Appearance.Reference == key);
                try
                {
                    actor.Combat.BindPackagesAtArrival(playerArrival, () =>
                        actor.ConfigureAi(_nativePluginStack!, _nativeQuestState!, cell, ReferenceTransform,
                            () => _nativeReferences!.ActorFactions(reference.FormKey), _nativeGameTime, _nativeGlobals, _nativeReferences,
                            NativeActorItemCount));
                }
                finally { actor.ResolveBindingLookActor = null; }
                root.AddChild(actor);
                if (root.IsInsideTree()) RequireNativeActorPublication(actor);
                AddNativeReferenceEmittance(actor, reference);
                _nativeActorDivergences[reference.FormKey.ToString()] =
                    "animation-selection-blending, face-pose, gameplay, material-lighting-output parity unbound";
                Observe("skinned-npc-presentation");
                if (ObjectLog) GD.Print($"OPENNV_NATIVE_NPC_READY reference={reference.FormKey} npc={reference.Base} " +
                    $"bones={actor.Skeleton.Node.GetBoneCount()} parts={actor.Parts.Count} " +
                    "animation=unresolved gameplay=unresolved parity=unmeasured");
                actor = null;
            }
            catch (Exception error) when (leftOver && FalloutReferenceWorld.RoutineFault(error)) { refused = error.Message; }
            catch (Exception error) when (error is InvalidDataException or NotSupportedException or FileNotFoundException)
            {
                _nativeActorDivergences[reference.FormKey.ToString()] = error.Message;
                GD.PushError($"OPENNV_NATIVE_NPC_DIVERGENCE reference={reference.FormKey}: {error.Message}");
            }
            finally
            {
                if (actor is not null) DiscardNativeActor(actor, previousActor);
            }
            if (refused is not null) PlaceAnew(refused);
            return;
        }
        if (baseObject.Signature == "CREA")
        {
            RuntimeNativeCreature? actor = null;
            var previousActor = _nativeReferencePresentation?.Nodes.GetValueOrDefault(reference.FormKey);
            var leftOver = previousActor is null && _nativeReferences!.LeftOver(reference.FormKey);
            string? refused = null;
            var launchState = _nativeReferences!.Get(reference.FormKey);
            var newLaunchProcess = launchState.MayInitializeLaunchProcess(previousActor is not null);
            var newIdleProcess = launchState.MayInitializeIdleRequestHistory(previousActor is not null);
            var tracePublication = _options.ContainsKey("live-harness");
            var publicationStarted = tracePublication ? System.Diagnostics.Stopwatch.GetTimestamp() : 0;
            var publicationLast = publicationStarted;
            var publicationPhases = tracePublication ? new List<string>() : null;
            void MarkPublication(string phase)
            {
                if (publicationPhases is null) return;
                var now = System.Diagnostics.Stopwatch.GetTimestamp();
                publicationPhases.Add($"{phase}={System.Diagnostics.Stopwatch.GetElapsedTime(publicationLast, now).TotalMilliseconds:F3}");
                publicationLast = now;
            }
            try
            {
                var selection = _nativeReferences!.InitializeActorTemplates(reference.FormKey,
                    _nativeOpeningStageDriver?.PlayerLevel ?? _nativeOpeningRestore?.State.Vitals?.Level ?? 1, _nativeGlobals);
                if (selection.Absent)
                {
                    Observe("source-leveled-none");
                    return;
                }
                MarkPublication("template");
                actor = RuntimeNativeCreature.Create(_nativePluginStack!, source, reference,
                    _nativeReferences!.Get(reference.FormKey), _configuration.World.GameUnitsToMeters,
                    body: preparedCreature);
                MarkPublication("create");
                actor.Transform = ReferenceTransform(reference);
                try { RuntimeNativeActorContacts.Configure(actor, actor.Skeleton, _configuration.Player.CollisionLayer); }
                catch (Exception error) when (error is InvalidDataException or NotSupportedException)
                {
                    actor.SetMeta("opennv_contact_divergence", error.Message);
                    GD.PushError($"OPENNV_NATIVE_CREATURE_CONTACT_DIVERGENCE reference={reference.FormKey}: {error.Message}");
                }
                MarkPublication("contacts");
                root.AddChild(actor);
                MarkPublication("attach");
                actor.Combat = RuntimeNativeActorCombat.Attach(actor, actor.Skeleton, actor.Appearance.SkeletonPath,
                    _nativeReferences!, _nativeReferences.Get(reference.FormKey), _nativePluginStack!, source,
                    _configuration.Player.CollisionLayer, _configuration.Player.CollisionMask | _configuration.Player.CollisionLayer, NativeCombatContext, newLaunchProcess, newIdleProcess);
                MarkPublication("combat");
                actor.Combat.BindPackagesAtArrival(playerArrival, () =>
                    actor.ConfigureAi(_nativePluginStack!, _nativeQuestState!, _nativeReferences, _nativeGameTime, _nativeGlobals,
                        NativeActorItemCount));
                MarkPublication("ai");
                actor.ResolvePackageTarget = target => _nativeReferencePresentation?.Nodes.GetValueOrDefault(target);
                actor.ExecutePackageEvent = (program, caller) => (_nativeOpeningStageDriver ??
                    throw new InvalidOperationException("Creature package results have no gameplay owner."))
                    .ExecutePackageEvent(program, caller);
                actor.BeginPackageDialogue = (package, completed) => (_nativeOpeningStageDriver ??
                    throw new InvalidOperationException("Creature dialogue has no gameplay owner."))
                    .TryBeginPackageDialogue(reference.FormKey, package, completed);
                if (root.IsInsideTree()) RequireNativeActorPublication(actor);
                MarkPublication("source-publication");
                AddNativeReferenceEmittance(actor, reference);
                MarkPublication("emittance");
                _nativeActorDivergences[reference.FormKey.ToString()] = string.Join("; ", actor.Unbound);
                MarkPublication("divergence");
                Observe("skinned-creature-presentation");
                MarkPublication("observation");
                if (ObjectLog) GD.Print($"OPENNV_NATIVE_CREATURE_READY reference={reference.FormKey} creature={reference.Base} " +
                    $"bones={actor.Skeleton.Node.GetBoneCount()} parts={actor.Parts.Count} idle=source-KF gameplay=unresolved parity=unmeasured");
                MarkPublication("ready-log");
                if (ObjectLog && publicationPhases is not null)
                    GD.Print($"OPENNV_CREATURE_PUBLICATION_TIMING reference={reference.FormKey} prepared={preparedCreature is not null} " +
                        $"totalMs={System.Diagnostics.Stopwatch.GetElapsedTime(publicationStarted).TotalMilliseconds:F3} " + string.Join(" ", publicationPhases));
                actor = null;
            }
            catch (Exception error) when (leftOver && FalloutReferenceWorld.RoutineFault(error)) { refused = error.Message; }
            catch (Exception error) when (error is InvalidDataException or NotSupportedException or FileNotFoundException)
            {
                _nativeActorDivergences[reference.FormKey.ToString()] = error.Message;
                GD.PushError($"OPENNV_NATIVE_CREATURE_DIVERGENCE reference={reference.FormKey}: {error.Message}");
            }
            finally
            {
                if (actor is not null) DiscardNativeActor(actor, previousActor);
            }
            if (refused is not null) PlaceAnew(refused);
            return;
        }
        if (baseObject.Signature == "PWAT" && baseObject.ModelPath is { } poolPath)
        {
            var poolModel = preparedModel ?? (source.TryRead(poolPath, null, out var poolBytes, out _) ? FalloutNifFile.Read(poolBytes) :
                throw new FileNotFoundException($"Winning model {poolPath} for {baseObject.FormKey} is missing."));
            var pool = RuntimeNativeWater.Pool(_nativePluginStack!, source, baseObject.FormKey, poolModel, _configuration.World.GameUnitsToMeters);
            pool.Name = $"Reference_{reference.FormKey}";
            pool.Transform = ReferenceTransform(reference);
            pool.SetMeta("opennv_reference_form_key", reference.FormKey.ToString());
            root.AddChild(pool);
            Observe("placed-water");
            return;
        }
        if (baseObject.Signature == "TREE" && baseObject.ModelPath is { } treePath && treePath.EndsWith(".spt", StringComparison.OrdinalIgnoreCase))
        {
            var tree = RuntimeNativeSpeedTree.Place(_nativePluginStack!, source, baseObject.FormKey, reference.FormKey, treePath,
                _configuration.World.GameUnitsToMeters, _configuration.Player.CollisionMask);
            tree.Transform = ReferenceTransform(reference);
            tree.SetMeta("opennv_reference_form_key", reference.FormKey.ToString());
            root.AddChild(tree);
            Observe("grown-tree");
            return;
        }
        if (baseObject.Signature == "SOUN")
        {
            var sound = new NativeOwnedPlacedSound(_nativePluginStack!, source, _nativeReferences!, reference,
                _configuration.World.GameUnitsToMeters, error =>
                {
                    _nativeReferenceDivergences[reference.FormKey.ToString()] = error;
                    GD.PushError($"OPENNV_NATIVE_PLACED_SOUND_DIVERGENCE reference={reference.FormKey}: {error}");
                })
            { Transform = ReferenceTransform(reference), Hour = () => _nativeGameTime!.ClockHour };
            root.AddChild(sound);
            Observe("placed-source-sound-owner");
            return;
        }
        if (baseObject.ModelPath is null)
            return;
        if (baseObject.Light is not null)
            _ = FalloutPlacedLightResolver.Resolve(reference, baseObject, _nativePluginStack,
                region => (_nativeSkyLighting ?? throw new InvalidOperationException("Sky lighting state is absent."))
                    .RegionEmittance(region, (_nativeGameTime ?? throw new InvalidOperationException("Sky has no simulation clock.")).Hour));
        if (preparedStaticRoot is null && !_nativeNifPrototypes.TryGetValue(baseObject.ModelPath, out _))
        {
            if (!source.TryRead(baseObject.ModelPath, null, out var nif, out var nifSource))
                throw new FileNotFoundException(
                    $"Winning model {baseObject.ModelPath} for {baseObject.FormKey} is missing.");
            if (ObjectLog) GD.Print(
                $"OPENNV_NATIVE_NIF_LOADING model={baseObject.ModelPath} source={nifSource} " +
                $"base={baseObject.FormKey}");
            var model = preparedModel ?? FalloutNifFile.Read(nif);
            if (FalloutNifScriptVolume.Candidate(model) && _nativeReferences!.Get(reference.FormKey).Script is not null &&
                FalloutNifScriptVolume.UsesReferenceContacts(model, FalloutReferencePrimitive.Read(
                    _nativePluginStack!.GetEffective(reference.FormKey))))
            {
                // RuntimeNativeReferenceEvents publishes one real Area3D and
                // reports source-primitive-contact-owner after residency.
                Observe("awaiting-source-primitive-contact");
                return;
            }
            var prototype = new RuntimeNativeNifPrototype(model, _configuration.World.GameUnitsToMeters);
            var built = prototype.Scene;
            prototype.Scene.Root.Name = $"Prototype_{baseObject.FormKey}";
            _nativeNifPrototypes.Add(baseObject.ModelPath, prototype);
            if (ObjectLog) GD.Print(
                $"OPENNV_NATIVE_NIF_READY model={baseObject.ModelPath} source={nifSource} " +
                $"nodes={built.Nodes} surfaces={built.Surfaces} vertices={built.Vertices} triangles={built.Triangles} " +
                $"collisionBodies={built.CollisionBodies} collisionShapes={built.CollisionShapes} " +
                $"collisionTriangles={built.CollisionTriangles}");
        }
        // Register managed groups first, then apply canonical object defaults
        // after their source event handlers are bound. Direct clocks and
        // explicit source playback retain their independent ownership.
        // The same startup selector applies to every placed record class.
        var instance = preparedStaticRoot is not null
            ? RuntimeNativeNifPrototype.PlaceOwnedRoot(preparedStaticRoot, _nativeNifPrototypes[baseObject.ModelPath].Source, ReferenceTransform(reference))
            : _nativeNifPrototypes[baseObject.ModelPath].InstantiatePlaced(ReferenceTransform(reference),
                autoStartManagedLoops: false);
        instance.Name = $"Reference_{reference.FormKey}";
        instance.SetMeta("opennv_reference_form_key", reference.FormKey.ToString());
        instance.SetMeta("opennv_source_model", baseObject.ModelPath);
        instance.SetMeta("opennv_source_form", baseObject.FormKey.ToString());
        root.AddChild(instance);
        RuntimeNativeDestructible.Attach(instance, _nativeReferences!.Get(reference.FormKey), _nativePluginStack!, source,
            _configuration.World.GameUnitsToMeters, _configuration.Player.CollisionMask | _configuration.Player.CollisionLayer, NativeCombatContext);
        RuntimeNativePlacedMine.Attach(instance, _nativeReferences!, reference.FormKey, _nativePluginStack!, source,
            _configuration.World.GameUnitsToMeters, _configuration.Player.CollisionMask | _configuration.Player.CollisionLayer,
            NativeCombatContext, cell.Cell.Worldspace is not null,
            () => (_nativeOpeningStageDriver ?? throw new NotSupportedException("Mine player skill owner is unavailable.")).PlayerSkillValue("explosives"),
            () => (_nativeOpeningStageDriver ?? throw new NotSupportedException("Mine player perk owner is unavailable.")).PlayerMineTriggerChance,
            error => _nativeReferenceDivergences[reference.FormKey.ToString()] = error);
        AddNativeReferenceEmittance(instance, reference);
        if (baseObject.Light is not null) AddNativePlacedLight(root, reference, baseObject, instance);
        var controllers = instance.FindChildren("*", "", true, false).OfType<RuntimeNifControllerPlayer>().ToArray();
        if (controllers.Any(controller => controller.HasTextKeys))
        {
            var sounds = new NativeOwnedAnimationSoundPlayer(_nativePluginStack!, source, instance,
                _configuration.World.GameUnitsToMeters, _nativeReferences!.Get(reference.FormKey).SoundRandom,
                _nativeReferences.Get(reference.FormKey).AnimationSoundEvents);
            instance.AddChild(sounds);
            foreach (var controller in controllers.Where(controller => controller.HasTextKeys))
                controller.TextKeyHandler = sounds.Dispatch;
        }
        foreach (var controller in controllers) controller.ConfigureObjectDefaultStartup();
        if (ObjectLog && controllers.Length != 0)
            GD.Print($"OPENNV_NATIVE_REFERENCE_CONTROLLERS source={reference.FormKey} " +
                $"sequences={string.Join(',', controllers.SelectMany(controller => controller.SequenceNames))} binding=per-instance");
        if (baseObject.Light is not null) RecordNativeLightSoundBoundary(instance, reference, baseObject);
        Observe(baseObject.Light is null ? "model" : "light/model");
        if (baseObject.Signature == "DOOR" && reference.Teleport is not null)
            AddNativeDoorPortal(instance, reference);
        else if (RuntimeNativeDoorMotion.HasOpenClose(controllers) && !RuntimeNativeDoorMotion.OpensAndCloses(controllers))
            GD.PushWarning($"OPENNV_NATIVE_OPEN_CLOSE_DIVERGENCE reference={reference.FormKey} base={baseObject.FormKey}: only one of the two ways moves.");
        else if (RuntimeNativeDoorMotion.HasOpenClose(controllers))
            RuntimeNativeDoorMotion.Attach(instance, _nativeReferences!.Get(reference.FormKey), controllers, SaveNativeInteraction);
    }

    private static ParityCategory ParityCategoryFor(string signature) => signature switch
    {
        "NPC_" or "CREA" => ParityCategory.Actor,
        "LIGH" => ParityCategory.Renderer,
        "SOUN" => ParityCategory.Audio,
        _ => ParityCategory.World,
    };

    private static byte[] NativeReferenceState(
        FalloutPlacedReference reference,
        FalloutBaseObjectDefinition baseObject,
        string disposition) => NativeReferenceObservation.Serialize(reference, baseObject, disposition);

    private void AddNativeDoorPortal(
        Node3D doorInstance,
        FalloutPlacedReference reference)
    {
        var destination = _nativePluginStack!.GetEffective(reference.Teleport!.Door);
        var destinationCell = FalloutCellSceneReader.ParentCell(destination) ?? throw new InvalidDataException("XTEL destination has no CELL.");
        var destinationWorld = FalloutCellSceneReader.ParentWorldspace(destination);
        var portal = new RuntimeNativeDoorPortal();
        portal.Configure(
            reference.FormKey,
            destination.FormKey,
            destinationCell,
            destinationWorld,
            () => RequestNativeDoorTransition(reference));
        doorInstance.AddChild(portal);
    }

    private bool _nativeDoorLoading;
    private void RequestNativeDoorTransition(FalloutPlacedReference reference)
    {
        if (_nativeDoorLoading || _nativeSessionTransitioning || _retiringNativeSession) return;
        _nativeDoorLoading = true;
        RememberNativePursuers(reference);
        var player = _nativePlayer!;
        var previousModal = player.ModalInput;
        player.SetModalInput(true);
        var portalRequest = NativeBotPortal(reference.FormKey) is { } portal
            ? _botInteractions.RequestPortal(reference.FormKey.ToString(), portal.DestinationCell.ToString()) : 0;
        // Activation queues streaming. A presentation failure must not become a
        // permanent source-script fault or consume the reciprocal door's state.
        _nativeDoorRead = ConsumeNativeDoorTransition(reference, player, previousModal, portalRequest);
    }

    private async Task ConsumeNativeDoorTransition(FalloutPlacedReference reference,
        RuntimeNativePlayer player, bool previousModal, long portalRequest)
    {
        try
        {
            await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
            if (_nativeSessionTransitioning || _retiringNativeSession) throw new OperationCanceledException("Door session retired.");
            await StreamNativeDoorTransition(reference, portalRequest);
        }
        catch (Exception error)
        {
            SetMeta("opennv_door_stream_error", error.Message);
            GD.PushError($"OPENNV_NATIVE_DOOR_STREAM_FAIL {error}");
        }
        finally
        {
            _nativeDoorLoading = false;
            player.SetModalInput(previousModal);
        }
    }

    private async System.Threading.Tasks.Task StreamNativeDoorTransition(
        FalloutPlacedReference reference, long portalRequest)
    {
        var current = _nativeCurrentCellRoot ??
            throw new InvalidOperationException("Native door activation has no current CELL root.");
        var active = _nativeActiveCell ??
            throw new InvalidOperationException("Native door activation has no authoritative CELL state.");
        if (!active.References.Any(value => value.FormKey == reference.FormKey))
            throw new InvalidOperationException(
                $"Native door activation has mismatched source CELL {active.Cell.FormKey}.");
        var transition = FalloutDoorDestinationResolver.Resolve(_nativePluginStack!, reference);
        var entry = reference.Teleport!;
        _ = _nativePlayer ??
            throw new InvalidOperationException("Native door activation has no authoritative player.");
        var sky = _nativeSkyLighting ?? throw new InvalidOperationException("Door transition has no sky owner.");
        var previousSky = sky.Capture();
        var previousMode = current.ProcessMode;
        var scripts = _nativeQuestScripts!;
        var previousScriptMode = scripts.ProcessMode;
        var grid = transition.DestinationScene.Cell.Worldspace is { } world ? ResolveExterior(world, entry.Position) : null;
        var targetScene = grid?.Scene ?? transition.DestinationScene;
        var followerEntry = new FalloutReferencePlacement(targetScene.Cell.FormKey, entry.Position, entry.RotationRadians);
        var followers = BeginFollowerTransfer(current, followerEntry);
        SceneGraph.NativeCellRoot? targetRoot = null;
        var previousPresentation = _nativeReferencePresentation!;
        IReadOnlyList<(FalloutFormKey Reference, Transform3D Pose, Vector3 Velocity)> retiredActors = [];
        FalloutReferenceWorld.RegionCellEntry? regionEntry = null;
        (CollisionObject3D Body, CollisionObject3D.DisableModeEnum Mode)[] arrivalCollision = [];
        try
        {
            await ShowNativeLoadingScreens(targetScene.Cell.FormKey);
            regionEntry = _nativeReferences!.BeginRegionCellEntry(targetScene.Cell, entry.Position);
            SettleNativeRoutines(targetScene, grid?.Cells);
            targetScene = _nativeReferences!.ComposeResidency(targetScene, _configuration.World.GameUnitsToMeters, grid?.Cells);
            if (grid is not null) grid = grid with { Scene = targetScene };
            sky.EnterCell(targetScene.Cell, _nativeGlobals, entry.Position);
            SetLoadingStatus("Loading the world");
            RetireNativeGridPreparation();
            await previousPresentation.PrepareActorAudioTransferAsync([scripts]);
            current.ProcessMode = ProcessModeEnum.Disabled;
            scripts.ProcessMode = ProcessModeEnum.Disabled;
            previousPresentation.RetireOverlappingActors(targetScene.References, out retiredActors);
            targetRoot = await BuildNativeCellRootResponsive(targetScene, null, sourceSide: false, entry.Position);
            targetRoot.ProcessMode = ProcessModeEnum.Disabled;
            if (grid is not null) await AddExteriorLandscapeResponsive(targetRoot, grid);
            AddChild(targetRoot);
            RequireNativeActorPublication(targetRoot);
            if (targetScene.Cell.Lighting is not null) AddNativeCellEnvironment(targetRoot, targetScene);
            else AddExteriorEnvironment(targetRoot, targetScene.Cell);
            var arrival = TeleportTransform(entry);
            arrivalCollision = await PrepareFollowerArrival(current, targetRoot, targetScene, grid?.Cells,
                followerEntry, arrival, followers);
            if (grid is not null)
            {
                SetLoadingStatus("Preparing the distant world");
                await targetRoot.DistantLand!.PrepareInitialSelection(arrival.Origin);
            }
            CommitNativeWorldTransfer(current, active, targetRoot, targetScene, arrival);
            regionEntry.Commit();
            // Persistent exterior doors can be authored in a different CELL
            // from the grid selected by their XTEL arrival coordinates.
            _botInteractions.CommitPortal(reference.FormKey.ToString(), portalRequest, targetScene.Cell.FormKey.ToString());
        }
        catch (Exception error) when (targetRoot is not null && ReferenceEquals(_nativeCurrentCellRoot, targetRoot))
        {
            regionEntry?.Commit();
            _nativeOpeningStageDriver!.RetainDriverFailure(error);
            foreach (var (body, mode) in arrivalCollision) body.DisableMode = mode;
            GetTree().Paused = true;
            throw;
        }
        catch (Exception error)
        {
            regionEntry?.Dispose();
            if (targetRoot is not null) DetachDistantLand(targetRoot);
            var retirementError = DiscardNativeStagedSubtree(targetRoot);
            ReturnDistantLand(current, active);
            sky.Restore(previousSky);
            // The staged destination changed shared material uniforms. Restore
            // their surviving owner even when source values have not changed.
            current.GetChildren().OfType<RuntimeNativeCellLighting>().SingleOrDefault()?.Publish();
            current.Environment?.Republish();
            RollbackFollowerTransfer(followers);
            previousPresentation.RestoreRetiredActors(retiredActors);
            current.GetChildren().OfType<RuntimeNativeReferenceEvents>().Single().SetResidency(active, current);
            current.ProcessMode = previousMode;
            DiscoverNativeCellReferences(active);
            ObserveNativeResidentReferences(active);
            if (retirementError is not null)
                throw new AggregateException("Door transfer and staged actor retirement failed after rollback.", error, retirementError);
            throw;
        }
        finally
        {
            regionEntry?.Dispose();
            scripts.ProcessMode = previousScriptMode;
            CloseNativeLoadingScreens();
        }
        foreach (var (body, mode) in arrivalCollision) body.DisableMode = mode;
        // The destination's actors have only just entered the tree. Use the
        // shared autosave owner so their first updates can publish capturable
        // state before saving the committed destination and player transform.
        _nativeOpeningStageDriver!.RequestWorldSave();
        GD.Print(
            $"OPENNV_NATIVE_DOOR_STREAM source={active.Cell.FormKey} destination={targetScene.Cell.FormKey} " +
            $"door={reference.FormKey} " +
            $"entry={entry.Door} world={targetScene.Cell.Worldspace} " +
            "source=live-retail-files");
    }

    private void SetNativeActiveCell(SceneGraph.NativeCellRoot root, FalloutCellScene cell)
    {
        RequireNativeActorPublication(root);
        ArgumentNullException.ThrowIfNull(root);
        ArgumentNullException.ThrowIfNull(cell);
        var residentCells = cell.Cell.Worldspace is null ? Array.Empty<FalloutCellDefinition>() : NativeExteriorCells(root);
        if (_nativeReferences is { } references)
        {
            if (_nativeActiveCell?.Cell.FormKey != cell.Cell.FormKey) _nativeReferenceEvents?.SetProcess(false);
            if (_nativeActiveCell?.Cell.FormKey != cell.Cell.FormKey) _nativeReferenceEvents?.SettleHits();
            if (!references.IsCellResident(cell.Cell.FormKey)) references.LoadCell(cell);
            if (_nativeActiveCell is { } previous && previous.Cell.FormKey != cell.Cell.FormKey &&
                references.IsCellResident(previous.Cell.FormKey)) references.UnloadCell(previous.Cell.FormKey);
        }
        _nativeCurrentCellRoot = root;
        _nativeActiveCell = cell;
        StandInNativeCells(cell, residentCells);
        if (cell.Cell.Worldspace is null && cell.References.Count != 0)
        {
            // A room's water reaches as far as anything stands in it; the walls hide the rest.
            var places = cell.References.Select(reference => ReferenceTransform(reference).Origin).ToArray();
            var room = new Aabb(places[0], Vector3.Zero);
            foreach (var place in places) room = room.Expand(place);
            RuntimeNativeWater.Lay(root, _nativePluginStack!, RuntimeLiveContentSource.Current!, [cell.Cell], _configuration.World.GameUnitsToMeters, room.Grow(12));
        }
        _nativeWalkableGrid.Clear();
        foreach (var resident in residentCells) _nativeWalkableGrid.Add(resident.Coordinates!.Value);
        BindNativeReferenceEvents(root, cell);
    }

    private void AddNativeReferenceEmittance(Node3D instance, FalloutPlacedReference reference)
    {
        if (reference.Emittance is not { } emittance) return;
        var binding = new RuntimeNativeReferenceEmittance { Name = "NativeMaterialEmittance" };
        binding.Configure(NativeEmittance(emittance));
        binding.SetMeta("opennv_material_emittance_source", emittance.ToString());
        instance.AddChild(binding);
    }

    /// <summary>The colour that a region or a lamp lends to whatever glows after it, as it is at the moment.</summary>
    private Func<float[]> NativeEmittance(FalloutFormKey source) => new FalloutExternalEmittance(_nativePluginStack!, source, NativeRegionEmittance).Sample;

    private float[] NativeRegionEmittance(FalloutFormKey region) => (_nativeSkyLighting ?? throw new InvalidOperationException("Sky lighting state is absent."))
        .RegionEmittance(region, (_nativeGameTime ?? throw new InvalidOperationException("Sky has no simulation clock.")).Hour);

    private void AddNativePlacedLight(
        Node3D root,
        FalloutPlacedReference reference,
        FalloutBaseObjectDefinition baseObject,
        Node3D? sourceModel = null)
    {
        var attachment = sourceModel is null ? root : RuntimeNativePlacedLightBuilder.ModelAttachment(sourceModel);
        var light = RuntimeNativePlacedLightBuilder.Build(
            reference,
            baseObject,
            sourceModel is null ? ReferenceTransform(reference) : Transform3D.Identity,
            _configuration.World.GameUnitsToMeters,
            _configuration.Renderer.PointLightEnergyScale,
            _configuration.Renderer.MinimumPointLightEnergy,
            _nativePluginStack,
            NativeRegionEmittance, sourceModel);
        if (sourceModel is null) light.SetMeta("opennv_reference_form_key", reference.FormKey.ToString());
        try { attachment.AddChild(light); }
        catch
        {
            light.Free();
            throw;
        }
        LampShadows.Join(light);
    }

    private void AddNativePlayer(FalloutCellScene initialCell, FalloutReferencePlacement? startupPlacement = null)
    {
        if (_nativePlayer is not null)
            throw new InvalidOperationException("Native player was already created.");
        var start = startupPlacement is null && !_nativeContinueOpening ? FalloutNewGamePlayerStartResolver.Resolve(
            _nativePluginStack ?? throw new InvalidOperationException("Native plugin stack was not indexed."),
            initialCell) : null;
        var transform = startupPlacement is not null ? NativePlayerPlacementTransform(startupPlacement) :
            start is not null ? ReferenceTransform(start.Reference) : Transform3D.Identity;
        _nativePlayer = new RuntimeNativePlayer
        {
            HexPresentation = _options.GetValueOrDefault("presentation") == "hex-tactical",
            ReadHexSurvey = ReadHexSurvey,
            HexInterior = () => _nativeActiveCell?.Cell is { Worldspace: null },
            ResumeHexProjection = _nativeContinueOpening,
            HexActors = HexActors
        };
        _nativePlayer.CreateFurnitureBody = () => RuntimeNativeNpc.Create(
            (_nativeOpeningStageDriver ?? throw new InvalidOperationException("Player appearance owner is absent.")).PlayerAppearance
                with
            { Reference = _nativePluginStack!.RuntimeFormKey(0x14) },
            RuntimeLiveContentSource.Current!, _configuration.World.GameUnitsToMeters,
            (appearance, part, nif, geometry) => NativeNpcMaterial.Resolve(appearance, part, nif, geometry, _nativePluginStack!,
                NativeAmbient(_nativeActiveCell?.Cell ?? throw new InvalidOperationException("Player body has no active cell."))));
        _nativePlayer.ActivateReference = collider => TryActivateNativeDynamicMine(collider) || _nativeDroppedItems?.TryActivate(collider) == true || _nativeReferenceEvents?.TryActivate(collider) == true;
        _nativePlayer.NoActivationFeedback = () =>
            (_nativeQuestScripts ?? throw new InvalidOperationException("Native activation feedback has no quest session."))
                .Scripts.NoActivationSound.RejectActivation(_nativePluginStack!.RuntimeFormKey(0x14));
        _nativePlayer.SaveGame = SaveNativeManualSlot;
        _nativePlayer.LoadGame = QuickLoadNativeSlot;
        _nativePlayer.OpenPauseMenu += ToggleNativeSessionMenu;
        _nativePlayer.Configure(_configuration, transform);
        _nativePlayer.ConfigureInputControls(_nativeScriptStorage?.Controls ??
            throw new InvalidOperationException("Native input has no profile control owner."),
            key => _nativeQuestScripts?.Scripts.Events.IsKeyPressed(key) == true);
        _nativePlayer.ConfigureLocomotion(_nativePluginStack!, () => _nativeOpeningStageDriver?.Vitals, _settings.MouseSensitivityScale);
        _nativePlayer.ConfigurePresentation(_nativePluginStack!, _nativeInventory,
            () => _nativeOpeningStageDriver!.PlayerAppearance, () => NativeAmbient(_nativeActiveCell!.Cell),
            _nativeContinueOpening ? _nativeOpeningRestore?.State.WeaponHandling : null,
            () => _nativeOpeningStageDriver!.PlayerAppearanceRevision,
            () => (_nativeQuestScripts ?? throw new InvalidOperationException("Player presentation has no shared script session.")).Scripts.Session,
            _nativeReferences!.FormLists);
        _nativePlayer.RestorePipBoyLight(_nativeContinueOpening ? _nativeOpeningRestore?.State.PipBoyLight : null);
        _nativePlayer.ConfigureCombat(_nativePluginStack!, _nativeGlobals!,
            () => _nativeOpeningStageDriver!.PlayerLevel, value => _nativeOpeningStageDriver!.PlayerCombatValue(value),
            () => _nativeOpeningStageDriver!.PlayerPerkEntries,
            condition => _nativeOpeningStageDriver!.EvaluateRecipeCondition(condition),
            (damage, part) => _nativeOpeningStageDriver!.DamagePlayer(damage, part));
        _nativePlayer.ConfigureHitEvents(_nativeReferences!, collider => _nativeReferenceEvents?.CollisionReference(collider));
        _nativePlayer.CanOccupyPosition = NativeCollisionResident;
        _nativePlayer.IsDefeated = () => _nativeOpeningStageDriver?.Vitals.HitPoints == 0;
        var restore = _nativeContinueOpening
            ? _nativeOpeningRestore ?? throw new InvalidOperationException(
                "Native Continue was selected without a valid cold save.")
            : null;
        if (restore is not null)
            _nativePlayer.RestoreTransform(
                FalloutNativeCampaignSave.RestorePlayerPosition(restore.State,
                    _configuration.Player.SpawnCenterHeightMeters),
                restore.State.PlayerRotation, FalloutNativeCampaignSave.RestorePlayerViewPitch(restore.State));
        AddChild(_nativePlayer);
        if (_nativeXr is not null) _nativePlayer.AttachXr(_nativeXr);
        _nativeSubtitles = new(_nativePluginStack!, () => _nativeOpeningStageDriver?.Subtitle,
            () => _nativeXr is null && !_nativeDoorLoading && !GetTree().Paused, _nativeUi);
        _nativeOpeningStageDriver = new RuntimeNativeOpeningStageDriver
        {
            PrepareSubtitle = _nativeSubtitles.Prepare,
            ScriptEngine = this,
            SourceManualSaveWriter = CreateNativeCheckpoint,
            SourceManualSaveBlocker = NativeSourceManualSaveBlocker,
            PlaceEvents = () => _nativeReferenceEvents ?? throw new NotSupportedException("There is no place yet whose things could do anything."),
            ReferencePresentation = () => _nativeReferencePresentation ??
                throw new InvalidOperationException("Native reference presentation is absent."),
            SayToCompleted = receipt => _nativeOpeningStageDriver!.DispatchSpeechCompletion(receipt),
        };
        _nativeOpeningStageDriver.Configure(
            _nativeOpeningTransitions ??
                throw new InvalidOperationException("Native opening transition graph was not resolved."),
            _nativeOpeningControls ??
                throw new InvalidOperationException("Native opening control graph was not resolved."),
            _nativePlayer,
            _nativeRaceSexContract ??
                throw new InvalidOperationException("Native race/sex contract was not resolved."),
            _nativeVigorContract, _nativeTagSkillContract, _nativeTraitFarewellContract,
            _nativePluginStack ??
                throw new InvalidOperationException("Native plugin stack was not indexed."),
            RequireOption(_options, "save-path"),
            RuntimeLiveContentSource.Current?.SaveCompatibilityId ??
                throw new InvalidOperationException("Native save compatibility identity is absent."),
            initialCell.Cell.FormKey,
            restore,
            _configuration.ActorCompiler.FaceGenAnimation.Lip,
            _nativeImageSpaceState,
            _nativeQuestState!,
            _nativeQuestScripts?.Scripts ?? throw new InvalidOperationException("Native quest script owner is absent."),
            _nativeInventory,
            () => _nativeQuestScripts?.Capture(),
            _nativeGlobals,
            _nativeGameTime,
            _nativeSkyLighting,
            () => _nativeCurrentCellRoot?.GetChildren().OfType<RuntimeNativeImageSpace>().SingleOrDefault() ??
                throw new InvalidOperationException("Rendered creation has no world image-space owner."),
            _nativeStartingQuest?.ReadSubrecords().Where(field => field.Signature == "EDID")
                .Select(field => FalloutDialogueTopic.Text(field.Data.Span)).Single() ?? "VCG00",
            0, _nativeBootstrap?.Controls, restore is null ? _nativeBootstrap?.CaptureStageResults() : null);
        AddChild(_nativeOpeningStageDriver);
        AddNativeWorldAudio();
        // This owner is part of the load transaction. Native bridge dispatch
        // logs _Ready exceptions without propagating them to that transaction.
        _nativeOpeningStageDriver.InitializeOwnedState();
        AddNativeDroppedItems();
        AddNativeDynamicMines();
        _nativeImageSpaceClock = new(_nativeImageSpaceState);
        AddChild(_nativeImageSpaceClock);
        GD.Print(
            $"OPENNV_NATIVE_PLAYER_START reference={start?.Reference.FormKey ?? _nativeReferences!.PlayerMoves.Next?.Destination} " +
            $"quest={start?.Quest ?? _nativeStartingQuest!.FormKey} stage={start?.Stage ?? 0} " +
            $"restored={(restore is not null)} inventory={restore?.Inventory.Items.Count ?? 0} " +
            "owner=character-body controls=live-qust-sctx source=live-retail-files");
    }

    private void AddNativeCellEnvironment(SceneGraph.NativeCellRoot root, FalloutCellScene cell)
    {
        var lighting = cell.Cell.Lighting ??
            throw new InvalidDataException(
                $"Native CELL {cell.Cell.FormKey} has no resolved XCLL/LGTM lighting.");
        var materialEnvironment = new RuntimeNativeCellLighting { Name = "NativeMaterialEnvironment" };
        materialEnvironment.Configure(lighting, _configuration.World.GameUnitsToMeters);
        materialEnvironment.SetMeta("opennv_cell_lighting_source", cell.Cell.FormKey.ToString());
        root.AddChild(materialEnvironment);
        var environment = new Godot.Environment
        {
            BackgroundMode = Godot.Environment.BGMode.Color,
            BackgroundColor = ByteColor(lighting.FogRgb),
            AmbientLightSource = Godot.Environment.AmbientSource.Color,
            AmbientLightColor = ByteColor(lighting.AmbientRgb),
            AmbientLightEnergy = _configuration.Renderer.AmbientEnergyScale,
            TonemapMode = RuntimeRendering.ParseToneMapper(_configuration.Renderer.ToneMapper),
            FogEnabled = true,
            FogMode = Godot.Environment.FogModeEnum.Depth,
            FogLightColor = ByteColor(lighting.FogRgb),
            FogLightEnergy = _configuration.Renderer.FogLightEnergy,
            FogDensity = _configuration.Renderer.FogDensity,
            FogDepthBegin = lighting.FogNear * _configuration.World.GameUnitsToMeters,
            FogDepthEnd = lighting.FogFar * _configuration.World.GameUnitsToMeters,
            FogDepthCurve = lighting.FogPower,
        };
        var world = new WorldEnvironment
        {
            Name = $"NativeEnvironment_{cell.Cell.FormKey}",
            Environment = NativeHold.Keep(environment),
        };
        world.Compositor = AddNativeImageSpace(root, NativeScriptedImageSpace(cell.Cell.FormKey) ?? FalloutImageSpaceReader.ForCell(_nativePluginStack!, cell.Cell.FormKey)) ?? NativeHold.Keep(new Compositor());
        if (RuntimeNativeRayLighting.For(root.Rays, world.Compositor, towardSun: null) is { } rays) root.AddChild(rays);
        root.AddChild(world);
        var surfaceToLight = RetailLighting.SurfaceToLightFromXcllDegrees(
            lighting.DirectionalXDegrees,
            lighting.DirectionalZDegrees);
        root.AddChild(new DirectionalLight3D
        {
            Name = $"NativeDirectional_{cell.Cell.FormKey}",
            Transform = new Transform3D(
                RetailLighting.DirectionalLightBasis(surfaceToLight), Vector3.Zero),
            LightColor = RetailLighting.GodotLightColor(ByteColor(lighting.DirectionalRgb)),
            LightEnergy = lighting.DirectionalFade * _configuration.Renderer.DirectionalEnergyScale,
            ShadowEnabled = _configuration.ActorReview.DirectionalShadows,
        });
    }

    private Compositor? AddNativeImageSpace(Node3D root, FalloutImageSpace? imageSpace,
        Func<IReadOnlyList<FalloutWeatherImageModifier>>? weather = null, Action<float>? sunlightDimmer = null,
        Action<float>? skyScale = null)
    {
        if (imageSpace is null) return null;
        var application = RetailImageSpaceRenderer.CreateFromSource(imageSpace,
            _configuration.FalloutEnvironment.ImageSpace, _configuration.Capture,
            _configuration.ActorCompiler.FaceGenMaterial.RuntimeAlbedoTransfer);
        var presenter = new RuntimeNativeImageSpace();
        presenter.Configure(imageSpace, _nativeImageSpaceState, application.Effect, _nativeGameTime, weather, sunlightDimmer, skyScale);
        root.AddChild(presenter);
        root.SetMeta("opennv_source_image_space", imageSpace.Form.ToString());
        root.SetMeta("opennv_source_image_space_version", imageSpace.FormVersion);
        root.SetMeta("opennv_source_image_space_dnam_sha256", imageSpace.DnamSha256);
        GD.Print($"OPENNV_NATIVE_IMAGE_SPACE source={imageSpace.Form} version={imageSpace.FormVersion} " +
            $"cinematic={application.Frame.Cinematic} tint={application.Frame.Tint} eye={application.Frame.Eye} " +
            "adaptation=runtime depthOfField=unbound parity=unmeasured");
        return application.Compositor;
    }

    private Transform3D ReferenceTransform(FalloutPlacedReference reference) => new(
        GamebryoCoordinate.ConvertReferenceEuler(
            new Vector3(reference.RotationRadians[0], reference.RotationRadians[1], reference.RotationRadians[2]),
            reference.Scale),
        GamebryoCoordinate.ConvertVector(
            new Vector3(reference.Position[0], reference.Position[1], reference.Position[2])) *
        _configuration.World.GameUnitsToMeters);

    private Transform3D TeleportTransform(FalloutTeleportDestination destination) => new(
        GamebryoCoordinate.ConvertReferenceEuler(
            new Vector3(
                destination.RotationRadians[0],
                destination.RotationRadians[1],
                destination.RotationRadians[2]),
            1.0f),
        GamebryoCoordinate.ConvertVector(new Vector3(
            destination.Position[0], destination.Position[1], destination.Position[2])) *
        _configuration.World.GameUnitsToMeters);

    private static Color ByteColor(IReadOnlyList<byte> rgb) => new(
        rgb[0] / (float)byte.MaxValue,
        rgb[1] / (float)byte.MaxValue,
        rgb[2] / (float)byte.MaxValue);
}
