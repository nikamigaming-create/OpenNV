using System.Security.Cryptography;
using Godot;
using OpenNV.Runtime;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.Presentation.Rendering;
using OpenNV.Runtime.World.Actors;
using OpenNV.Runtime.World.Cells;

public partial class NativeRenderedMenuAudit
{
    // Real owned bodies, INFOs and audio in a disposable speech-owner fixture.
    // The failure variant stops the terminal callback after one consumed prefix.
    private async Task NpcSpeechSettled(string game, string mod, string root, string speakerId,
        string listenerId, string topicId, string questId, short stage, string[] dependencies, bool failCompletion,
        bool ambientFailure = false, bool ambientResultFailure = false)
    {
        Node3D? fixture = null;
        try
        {
            if (ambientFailure && mod == "vanilla")
                RuntimeLiveContentSource.Configure(game, RuntimeLiveContentSource.FalloutNewVegasGame);
            else
            {
                var selection = new FalloutModStackSelection([new(mod, root, dependencies)]).Resolve(game);
                RuntimeLiveContentSource.Configure(game, RuntimeLiveContentSource.FalloutNewVegasGame,
                    selection.ContentRoots.Skip(1).ToArray(), selection.ActivePlugins, selection.Settings);
            }
            var content = RuntimeLiveContentSource.Current!;
            using var resultSource = ambientResultFailure ? new AmbientResultSource(content.PluginSources) : null;
            if (resultSource is not null)
            {
                var roots = content.ContentRoots.Skip(1).Append(resultSource.Root).ToArray();
                var plugins = content.PluginSources.Select(source => source.Name).Append(resultSource.Name).ToArray();
                var settings = content.Settings.ToArray();
                RuntimeLiveContentSource.Configure(game, RuntimeLiveContentSource.FalloutNewVegasGame,
                    roots, plugins, settings, includeImplicitPlugins: false);
                content = RuntimeLiveContentSource.Current!;
            }
            using var records = FalloutPluginStack.Load(content.PluginSources);
            using var world = new FalloutReferenceWorld(records);
            var globals = FalloutGlobalState.Read(records);
            var speaker = FalloutDialogueTopic.Find(records, "ACHR", speakerId);
            var listener = FalloutDialogueTopic.Find(records, "ACHR", listenerId);
            if (speaker.FormKey == listener.FormKey || FalloutCellSceneReader.ParentCell(speaker) != FalloutCellSceneReader.ParentCell(listener))
                throw new InvalidDataException("NPC speech fixture requires two distinct actual references in one source cell.");
            var topic = FalloutDialogueTopic.Read(records, resultSource is null ? topicId : AmbientResultSource.TopicEditorId);
            if (!ambientFailure && FalloutDialogueTopic.Type(records, topic.Topic.FormKey) != 1)
                throw new InvalidDataException("NPC speech fixture requires a source conversation topic.");
            var sourceHash = SHA256.HashData(topic.Topic.ReadData());
            var quests = new FalloutQuestState(records);
            var quest = FalloutDialogueTopic.Find(records, "QUST", questId).FormKey;
            quests.SetRunning(quest, true);
            quests.EnterStage(quest, stage);
            if (resultSource is not null) quests.SetRunning(resultSource.Quest, true);
            var cell = FalloutCellSceneReader.Read(records, FalloutCellSceneReader.ParentCell(speaker)!.Value);
            world.LoadCell(cell);
            var configuration = RuntimeConfiguration.Load();
            var units = configuration.World.GameUnitsToMeters;
            fixture = new Node3D();
            AddChild(fixture);
            foreach (var reference in new[] { speaker, listener })
            {
                var enableRoot = reference.FormKey;
                var rootEnabled = true;
                var visited = new HashSet<FalloutFormKey>();
                while (world.Get(enableRoot).EnableParent is { } parent)
                {
                    if (!visited.Add(enableRoot) || parent.Reference == records.RuntimeFormKey(0x14))
                        throw new InvalidDataException("NPC speech fixture has an unsupported enable-parent chain.");
                    rootEnabled ^= parent.Opposite;
                    enableRoot = parent.Reference;
                }
                world.SetEnabled(enableRoot, rootEnabled);
                world.AdvanceEnableChanges(0, new(1, 1), _ => false);
                if (!world.IsEnabled(reference.FormKey)) throw new InvalidDataException("NPC fixture source enable chain did not settle.");
                var placed = cell.References.Single(value => value.FormKey == reference.FormKey);
                var templates = world.InitializeActorTemplates(reference.FormKey, 1);
                var body = RuntimeNativeNpc.Create(records, content, placed, units,
                    (appearance, part, nif, geometry) => NativeNpcMaterial.Resolve(appearance, part, nif, geometry, records, new Color(.4f, .4f, .4f)),
                    world.EquippedArmor(reference.FormKey, 1, globals), templates);
                body.Transform = new(GamebryoCoordinate.ConvertReferenceEuler(new(placed.RotationRadians[0], placed.RotationRadians[1], placed.RotationRadians[2]), placed.Scale),
                    GamebryoCoordinate.ConvertVector(new(placed.Position[0], placed.Position[1], placed.Position[2])) * units);
                fixture.AddChild(body);
                body.SetProcess(false);
                body.SetPhysicsProcess(false);
                if (ambientFailure)
                {
                    world.Retained(reference.FormKey).QuerySitting = () => body.SittingState;
                    world.Retained(reference.FormKey).QueryCurrentPackage = () => body.CurrentPackage;
                }
                if (body.AnimationError is not null || body.AppearanceError is not null)
                    throw new InvalidDataException(body.AnimationError ?? body.AppearanceError);
            }
            var speech = new RuntimeNativeSpeech();
            var divergences = new List<string>();
            speech.ReportDivergence = divergences.Add;
            speech.Configure(records, configuration.ActorCompiler.FaceGenAnimation.Lip, key => quests.Stage(key),
                condition => condition.Function == 74 ? globals.Get(condition.FormArgument1) : quests.Evaluate(condition),
                templates: reference => world.Retained(reference).Templates,
                quests: quests, references: world, playerFemale: () => false,
                dialogueRandom: world.ScriptValues.RandomBounded);
            speech.PrepareSubtitle = _ => { };
            var scripts = new FalloutReferenceScripts(records, world, quests, new((_, _) => false,
                _ => throw new NotSupportedException("Selected NPC fixture reached an unbound source effect.")));
            speech.ExecuteResults = scripts.ExecuteResult;
            speech.SayToCompleted += _ => throw new InvalidDataException("Package NPC speech invented scripted SayToDone.");
            fixture.AddChild(speech);
            if (world.IsTalking(speaker.FormKey) || world.IsTalking(listener.FormKey))
                throw new InvalidDataException("Idle speech owner invented an active speaker.");
            speech.BeginPlayerDialogue(speaker.FormKey);
            if (!world.IsTalking(speaker.FormKey) || world.IsTalking(listener.FormKey) || speech.IsTalking(speaker.FormKey))
                throw new InvalidDataException("Quiet player-dialogue speaker was confused with a voice reservation or unrelated listener.");
            speech.EndPlayerDialogue(speaker.FormKey);
            if (world.IsTalking(speaker.FormKey) || world.IsTalking(listener.FormKey))
                throw new InvalidDataException("Closing player dialogue retained its speaker flag.");
            if (ambientFailure)
            {
                NpcSpeechAmbientFailure(speech, scripts, world, speaker.FormKey, listener.FormKey, topic, divergences,
                    resultSource is null ? null : () => quests.Variable(resultSource.Quest, 1));
                return;
            }
            var terminalPrefix = 0;
            var settled = 0;
            var linkedNotifications = 0;
            speech.InfoCompleted += _ =>
            {
                if (speech.IsNpcDialogueActive(speaker.FormKey) || speech.IsNpcDialogueActive(listener.FormKey))
                {
                    if (!speech.Active || terminalPrefix != 0) throw new InvalidDataException("Linked speech was announced settled before its next source turn.");
                    ++linkedNotifications;
                }
                else
                {
                    if (speech.Active || speech.Error is not null || terminalPrefix != 1 || failCompletion)
                        throw new InvalidDataException("NPC settled notification preceded participant retirement and successful terminal completion.");
                    ++settled;
                }
            };
            speech.StartNpcConversation(speaker.FormKey, listener.FormKey, topic.Topic.FormKey, () =>
            {
                if (speech.IsNpcDialogueActive(speaker.FormKey) || speech.IsNpcDialogueActive(listener.FormKey))
                    throw new InvalidDataException("NPC source terminal callback retained active participants.");
                if (world.IsTalking(speaker.FormKey) || world.IsTalking(listener.FormKey))
                    throw new InvalidDataException("Completed NPC exchange retained a talking actor.");
                ++terminalPrefix;
                if (failCompletion) throw new NotSupportedException("NPC terminal completion fixture stopped after its prefix.");
            });
            if (!speech.Active || !speech.IsNpcDialogueActive(speaker.FormKey) || terminalPrefix != 0 || settled != 0)
                throw new InvalidDataException("NPC source audio/exchange did not begin its actual continuation.");
            if (world.IsGreetingPlayer(speaker.FormKey) || world.IsGreetingPlayer(listener.FormKey))
                throw new InvalidDataException("An actual NPC-to-NPC exchange was mistaken for a player greeting.");
            if (!world.IsTalking(speaker.FormKey) || world.IsTalking(listener.FormKey))
                throw new InvalidDataException("Actual source utterance failed to distinguish the NPC speaker from its reserved listener.");
            var deadline = Time.GetTicksMsec() + 60000;
            while (speech.Active && speech.Error is null && Time.GetTicksMsec() < deadline)
                await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
            if (failCompletion)
            {
                if (speech.Error != "NPC terminal completion fixture stopped after its prefix." || terminalPrefix != 1 || settled != 0 || !speech.Active)
                    throw new InvalidDataException("Failed NPC terminal prefix replayed or announced settled speech.");
            }
            else if (speech.Active || speech.Error is not null || terminalPrefix != 1 || settled != 1 || divergences.Count != 0)
                throw new InvalidDataException(speech.Error ?? "NPC speech missed or repeated its terminal settled notification.");
            speech._Process(0);
            speech._Process(0);
            if (terminalPrefix != 1 || settled != (failCompletion ? 0 : 1) ||
                !sourceHash.AsSpan().SequenceEqual(SHA256.HashData(topic.Topic.ReadData())))
                throw new InvalidDataException("Settled/failed NPC speech replayed or changed owned source bytes.");
            if (!failCompletion && (world.IsTalking(speaker.FormKey) || world.IsTalking(listener.FormKey)))
                throw new InvalidDataException("Settled speech retained a stale talking query.");
            speech.Free();
            try
            {
                world.IsTalking(speaker.FormKey);
                throw new InvalidDataException("Retired speech owner silently answered a talking query.");
            }
            catch (NotSupportedException) { }
            GD.Print($"OPENNV_NATIVE_NPC_SPEECH_SETTLED_PASS sourceBodies=true sourceAudio=true linkedNotifications={linkedNotifications} " +
                $"terminalPrefixOnce=true notificationAfterRetirement=true failureFixture={failCompletion} talkingSpeakerLifecycle=true noReplay=true sourceUnchanged=true recording=false campaignAndParity=unverified");
        }
        finally
        {
            fixture?.Free();
            RuntimeLiveContentSource.Clear();
        }
    }

    private static void NpcSpeechAmbientFailure(RuntimeNativeSpeech speech, FalloutReferenceScripts scripts, FalloutReferenceWorld world,
        FalloutFormKey speaker, FalloutFormKey listener, FalloutDialogueTopic topic,
        List<string> divergences, Func<double>? authoritativeCounter = null)
    {
        const string failure = "Ambient speech fixture stopped after its result prefix.";
        var sourceHash = SHA256.HashData(topic.Topic.ReadData());
        var results = 0;
        var subtitles = 0;
        var completed = 0;
        if (authoritativeCounter is not null && authoritativeCounter() != 0)
            throw new InvalidDataException("Original synthetic result counter did not begin at zero.");
        speech.ExecuteResults = (info, actor, begin) =>
        {
            scripts.ExecuteResult(info, actor, begin);
            ++results;
        };
        speech.InfoCompleted += _ => ++completed;
        speech.PrepareSubtitle = _ =>
        {
            ++subtitles;
            if (!speech.IsNpcDialogueActive(speaker) || !speech.IsNpcDialogueActive(listener) ||
                !speech.IsDialogueBusy(speaker) || !speech.IsDialogueBusy(listener))
                throw new InvalidDataException("Ambient failure injection did not reach both reserved participants.");
            if (authoritativeCounter is not null && (authoritativeCounter() != 1 || results != 1))
                throw new InvalidDataException("Ambient failure injection preceded its once-only authoritative source result.");
            if (authoritativeCounter is not null)
                GD.Print($"OPENNV_NATIVE_AMBIENT_RESULT_PREFIX speaker={speaker} listener={listener} " +
                    $"topic={topic.Topic.FormKey} resultCallbacks={results} authoritativeCounter={authoritativeCounter()} injectedAfterResults=true");
            throw new NotSupportedException(failure);
        };
        var actor = world.Get(speaker);
        actor.ConversationSuppressionSeconds = 0;
        foreach (var busy in new[] { speaker, listener })
        {
            speech.BeginPlayerDialogue(busy);
            try
            {
                if (speech.TryStartNpcConversation(speaker, listener, topic.Topic.FormKey) ||
                    speech.Error is not null || results != 0 || subtitles != 0 ||
                    authoritativeCounter is not null && authoritativeCounter() != 0)
                    throw new InvalidDataException("Busy ambient participant started or failed a conversation.");
            }
            finally { speech.EndPlayerDialogue(busy); }
        }
        if (!speech.CanCaptureState || !speech.CanCaptureFinishedState)
            throw new InvalidDataException("Refused busy ambient attempts left uncapturable speech state.");
        _ = speech.CaptureState();
        _ = speech.CaptureFinishedState();
        var random = actor.SoundRandom.State;
        var history = actor.ConversationHistory;
        actor.ConversationSuppressionSeconds = 1;
        for (var attempt = 0; attempt < 180; attempt++)
            if (speech.TryStartNpcConversation(speaker, listener, topic.Topic.FormKey) ||
                speech.Error is not null || results != 0 || subtitles != 0 || completed != 0 ||
                actor.SoundRandom.State != random || actor.ConversationSuppressionSeconds != 1 ||
                !ReferenceEquals(actor.ConversationHistory, history))
                throw new InvalidDataException("Suppressed ambient retries consumed selection, history, randomness or speech effects.");
        actor.ConversationSuppressionSeconds = FalloutConversationSuppression.Advance(1, 1);
        try
        {
            _ = speech.TryStartNpcConversation(speaker, listener, topic.Topic.FormKey);
            throw new InvalidDataException("Ambient fixture did not reach its injected startup failure.");
        }
        catch (NotSupportedException error) when (error.Message == failure) { }
        GD.Print("OPENNV_NATIVE_AMBIENT_SUPPRESSION_PASS repeatedRetries=true noEffects=true noRandomDraw=true " +
            "noHistoryMutation=true sourceTimerRetained=true expiryAdmitted=true recording=false");
        if (subtitles != 1 || speech.Error != failure || divergences.Count != 1 ||
            speech.IsNpcDialogueActive(speaker) || speech.IsNpcDialogueActive(listener) ||
            !speech.IsTalking(speaker) || !speech.IsDialogueBusy(speaker) || speech.IsDialogueBusy(listener) ||
            !speech.Active || speech.CanCaptureState || speech.CanCaptureFinishedState)
            throw new InvalidDataException("Ambient failure did not retire reservations while retaining its unresolved voice/result state.");
        var committedResults = results;
        if (authoritativeCounter is not null && (authoritativeCounter() != 1 || results != 1))
            throw new InvalidDataException("Failed ambient speech lost its committed authoritative result.");
        void RequireSaveRefusal(Func<FalloutNativeFinishedSpeechSnapshot> capture)
        {
            try { _ = capture(); }
            catch (NotSupportedException) { return; }
            throw new InvalidDataException("Failed ambient speech admitted a save without its result continuation.");
        }
        RequireSaveRefusal(speech.CaptureState);
        RequireSaveRefusal(speech.CaptureFinishedState);
        speech._Process(0);
        speech._Process(0);
        try
        {
            _ = speech.TryStartNpcConversation(speaker, listener, topic.Topic.FormKey);
            throw new InvalidDataException("Failed ambient speech allowed another startup attempt.");
        }
        catch (InvalidOperationException error) when (error.Message == failure) { }
        if (results != committedResults || subtitles != 1 || completed != 0 || divergences.Count != 1 ||
            authoritativeCounter is not null && (authoritativeCounter() != 1 || results != 1) ||
            !sourceHash.AsSpan().SequenceEqual(SHA256.HashData(topic.Topic.ReadData())))
            throw new InvalidDataException("Failed ambient speech replayed results, announced completion or changed owned source bytes.");
        GD.Print($"OPENNV_NATIVE_NPC_SPEECH_AMBIENT_FAILURE_PASS sourceBodies=true selectedInfo=true results={results} " +
            "bothBusyRefused=true reservationsRetired=true unresolvedSpeakerRetained=true saveRefused=true noReplay=true " +
            "sourceUnchanged=true recording=false campaignAndParity=unverified");
        if (authoritativeCounter is not null)
            GD.Print("OPENNV_NATIVE_NPC_SPEECH_AMBIENT_RESULT_FAILURE_PASS originalSyntheticInfo=true sourceBoundQuestLocal=true " +
                "resultCallbacks=1 authoritativeCounter=1 injectedAfterResults=true ticksAndRetryNoReplay=true ownedBodies=true recording=false");
    }
}
