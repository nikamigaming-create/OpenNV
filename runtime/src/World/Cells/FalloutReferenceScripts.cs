using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.World.Actors;

namespace OpenNV.Runtime.World.Cells;

internal enum FalloutReferenceEffectKind
{
    Conversation, PlayerControls, Message, DefaultActivate, SetStage, SpecialMenu, ReferenceEnable, Texture,
    SayTo, HeadTracking, EvaluatePackages, ScriptPackage, ImageSpace, AddItem, EquipItem, AddNote, RemoveItem,
    ScriptActivate, PipBoyReset, Hardcore, AutoDisplayObjectives, Achievement, LoadingScreenPolicy, CharacterGeneration, Say, PlayerYouth,
    PlayerToddler, PlayerScale, DoorOpenState, PackageEventTopic, RemoveNote
}
internal sealed record FalloutReferenceScriptEffect(FalloutReferenceEffectKind Kind, FalloutFormKey Source,
    FalloutFormKey? Target = null, FalloutFormKey? Argument = null, IReadOnlyList<bool>? Controls = null,
    bool Enable = false, short Stage = 0, int Value = 0, FalloutFormKey? Topic = null,
    bool Fade = false, string? NodeName = null, string? TexturePath = null, bool ForceSubtitles = false, float Scale = 1,
    string? PackageEvent = null, string? Words = null);
internal sealed record FalloutReferenceScriptHost(Func<FalloutFormKey, FalloutFormKey, bool> IsCurrentFurniture,
    Action<FalloutReferenceScriptEffect> Apply, Func<FalloutFormKey, int>? GetButtonPressed = null,
    Func<FalloutFormKey, bool>? IsTalking = null, Func<FalloutFormKey, string, double>? ActorValue = null,
    Func<string, bool>? IsPlayerTagSkill = null, FalloutGlobalState? Globals = null,
    Action<FalloutFormKey, FalloutScriptBindings, string, IReadOnlyList<string>>? Command = null,
    Func<FalloutFormKey, bool>? IsInCombat = null,
    Func<FalloutFormKey, FalloutFormKey, bool>? IsInSameCell = null, FalloutScriptEvents? Events = null,
    Func<FalloutFormKey, FalloutFormKey, float>? Distance = null,
    Func<FalloutFormKey, bool>? IsInInterior = null,
    Action<FalloutFormKey, string, int>? PlayGroup = null,
    Func<FalloutFormKey, string?, bool>? IsAnimPlaying = null,
    Func<int>? PlayerLevel = null, Func<bool>? LocationSpecificLoadScreensOnly = null, Func<bool>? InCharGen = null,
    Func<FalloutFormKey, int>? GetOpenState = null,
    Func<FalloutFormKey, string, FalloutActorValueRead, double>? ReadActorValue = null,
    Action<FalloutFormKey, string, string, double>? ChangeActorValue = null,
    FalloutInventoryCommands? Inventory = null, FalloutChallenges? Challenges = null,
    Func<FalloutFormKey, FalloutFormKey, float>? HeadingAngle = null,
    Action? ResetPlayerHealth = null, Func<FalloutFormKey, FalloutFormKey?>? CurrentPackage = null,
    Func<FalloutFormKey, int>? Sitting = null, FalloutPlayerTagSkills? TagSkills = null,
    Func<FalloutFormKey, FalloutFormKey, bool>? IsInCell = null, Func<bool>? IsHardcore = null,
    Action<double>? RewardXp = null, FalloutGameTime? GameTime = null,
    Func<FalloutFormKey, bool>? IsDead = null,
    Func<FalloutFormKey, float>? HealthPercentage = null,
    Func<string, int>? MiscStatistic = null, Func<FalloutFormKey, bool>? IsSneaking = null,
    Func<FalloutFormKey, FalloutFormKey?>? InventoryContainer = null,
    Action<FalloutFormKey, FalloutFormKey?>? RemoveInventoryInstance = null, Action<double>? RewardKarma = null,
    IFalloutScriptEngine? Engine = null, Action<string>? CountStatistic = null,
    Func<FalloutReferencePlacement?>? PlayerPlacement = null, Func<float>? UnitsToMetres = null);
internal sealed record FalloutReferenceScriptEventResult(FalloutFormKey Reference, string Event, int Blocks, string? Error,
    string? RecoveredError = null);
internal sealed record FalloutReferenceScriptEvent(string Name, FalloutFormKey? ActionReference = null,
    IReadOnlySet<FalloutFormKey>? TriggerReferences = null, FalloutFormKey? Topic = null,
    IReadOnlySet<FalloutFormKey>? Topics = null, FalloutFormKey? Package = null,
    IReadOnlySet<FalloutFormKey>? Packages = null, IReadOnlySet<FalloutFormKey>? HitWeapons = null,
    IReadOnlySet<FalloutFormKey>? HitAttackers = null, IReadOnlySet<FalloutFormKey>? MagicEffects = null,
    FalloutFormKey? Item = null, int? Stage = null);

// Dispatches authored object-script blocks against world-owned locals. Functions
// and effects use the same authoritative owners in a lab or a presentation host.
// An unsupported reached operation stops this instance, preserving the executed
// prefix and its error; it never silently advances past the missing behavior.
internal sealed partial class FalloutReferenceScripts(FalloutPluginStack records, FalloutReferenceWorld world,
    FalloutQuestState quests, FalloutReferenceScriptHost host)
{
    private sealed record InstanceProgram(FalloutScriptBindings Bindings, IReadOnlyList<FalloutScriptEventProgram> Events)
    {
        internal bool RunsEveryFrame { get; } = Events.Any(block => block.Event.Equals("GameMode", StringComparison.OrdinalIgnoreCase));
    }
    private readonly Dictionary<FalloutFormKey, InstanceProgram> _programs = [];
    private readonly Dictionary<FalloutFormKey, IReadOnlyList<FalloutScriptEventProgram>> _definitions = [];
    private readonly Dictionary<(FalloutFormKey Owner, FalloutFormKey Script), FalloutScriptBindings> _questBindings = [];
    private FalloutDetectionEventRequest? _preparedDetection;
    private FalloutDetectionEventRequest? _restoringDetection;
    private FalloutFinishedSpeechReceipt? _speechInvocation;

    internal FalloutReferenceScriptEventResult Dispatch(FalloutFormKey reference, string eventName,
        FalloutFormKey? actor = null, double elapsedSeconds = 0, FalloutFormKey? topic = null,
        FalloutFormKey? package = null) =>
        DispatchFrame(reference, [new(eventName, actor, Topic: topic, Package: package)], elapsedSeconds).Single();

    internal FalloutReferenceScriptEventResult Activate(FalloutFormKey reference, FalloutFormKey actor) =>
        Dispatch(reference, "OnActivate", actor);

    // Event admission and script block order are different things. A frame can
    // admit a contact event and GameMode together; execute their blocks in the
    // authored order, never in the order callbacks arrived from presentation.
    internal IReadOnlyList<FalloutReferenceScriptEventResult> DispatchFrame(FalloutFormKey reference,
        IReadOnlyList<FalloutReferenceScriptEvent> events, double elapsedSeconds,
        Action? observeActivationBegin = null, Action? observeActivationEnd = null)
    {
        if (!double.IsFinite(elapsedSeconds) || elapsedSeconds < 0)
            throw new ArgumentOutOfRangeException(nameof(elapsedSeconds));
        if (!world.IsResident(reference)) throw new InvalidOperationException($"Reference {reference} cannot receive events while its cell is unloaded.");
        return DispatchFrameCore(world.Get(reference), events, elapsedSeconds, observeActivationBegin, observeActivationEnd);
    }

    private IReadOnlyList<FalloutReferenceScriptEventResult> DispatchFrameCore(FalloutReferenceInstance instance,
        IReadOnlyList<FalloutReferenceScriptEvent> events, double elapsedSeconds,
        Action? observeActivationBegin = null, Action? observeActivationEnd = null)
    {
        var reference = instance.Reference;
        var admitted = new Dictionary<string, FalloutReferenceScriptEvent>(StringComparer.OrdinalIgnoreCase);
        foreach (var item in events)
        {
            if (item is null || string.IsNullOrWhiteSpace(item.Name))
                throw new InvalidDataException("A reference frame has absent or duplicate event admission.");
            var name = FalloutReferencePackageEvents.CanonicalName(item.Name);
            if (!admitted.TryAdd(name, item))
                throw new InvalidDataException("A reference frame has absent or duplicate event admission.");
            if (IsHitEvent(name)) admitted[name] = AdmitHitEvent(reference, item);
            else if (item.HitWeapons is not null || item.HitAttackers is not null)
                throw new InvalidDataException("Hit identities belong to a typed source hit event.");
            if (FalloutReferencePackageEvents.TryKind(name, out _))
            {
                FalloutReferencePackageEvents.RequireActor(records, reference);
                if (item.ActionReference is not null || item.TriggerReferences is not null || item.Topic is not null || item.Topics is not null)
                    throw new InvalidDataException("Package events have a typed PACK identity and no action reference, contact or dialogue topic.");
                if (item.Packages is { } packages)
                {
                    if (item.Package is not null || packages.Count == 0)
                        throw new InvalidDataException("Package events have absent or conflicting source packages.");
                    foreach (var package in packages) FalloutReferencePackageEvents.RequirePackage(records, package);
                    admitted[name] = item with { Packages = new HashSet<FalloutFormKey>(packages) };
                }
                else if (item.Package is { } package) FalloutReferencePackageEvents.RequirePackage(records, package);
                else throw new InvalidDataException("Package event has no typed source package.");
            }
            else if (item.Package is not null || item.Packages is not null)
                throw new InvalidDataException("Package registration belongs to an actor package event.");
            if (name.Equals("SayToDone", StringComparison.OrdinalIgnoreCase))
            {
                if (item.Topics is { } topics)
                {
                    if (item.Topic is not null || topics.Count == 0 || topics.Any(topic => records.GetEffective(topic).Signature != "DIAL"))
                        throw new InvalidDataException("SayToDone has absent, conflicting or untyped source dialogue topics.");
                    admitted[item.Name] = item with { Topics = new HashSet<FalloutFormKey>(topics) };
                }
                else if (item.Topic is not { } topic || records.GetEffective(topic).Signature != "DIAL")
                    throw new InvalidDataException("SayToDone has no typed source dialogue topic.");
            }
            else if (item.Topics is not null) throw new InvalidDataException("Topic registration belongs to SayToDone.");
        }
        // A parsed program without OnActivate leaves the native default action
        // independent of its other invocations, including a retained VM fault.
        if (!instance.DeletePending && !instance.Deleted && admitted.TryGetValue("OnActivate", out var defaultActivation) &&
            HasIndependentDefaultActivation(instance))
            return DispatchIndependentDefaultActivation(instance, events, defaultActivation, elapsedSeconds,
                observeActivationBegin, observeActivationEnd);
        var recovered = instance.ScriptStoppedFrame is null ? RecoverMissingRead(instance, events) ?? RecoverMissingCommand(instance, events) : null;
        // A new activation/contact cannot acknowledge a failed invocation.
        // Its consumed effects remain owned by the retained fault or a typed
        // continuation; repeating player input must not replay that prefix.
        var counts = admitted.Keys.ToDictionary(name => name, _ => 0, StringComparer.OrdinalIgnoreCase);
        var failure = instance.ScriptError;
        IReadOnlyList<FalloutReferenceScriptEventResult> Results() => events.Select(item =>
            new FalloutReferenceScriptEventResult(reference, item.Name, counts[FalloutReferencePackageEvents.CanonicalName(item.Name)], failure,
                recovered?.StartsWith(item.Name + ":", StringComparison.OrdinalIgnoreCase) == true ? recovered : null)).ToArray();
        if (instance.ScriptError is not null || instance.DeletePending || instance.Deleted || events.Count == 0) return Results();
        var runningEvent = "Parse";
        FalloutScriptEventProgram? runningBlock = null;
        var runningOrdinal = -1;
        // Several activation blocks can report the very same modal to
        // the same calling reference before a button can be consumed.
        // Keep each block's writes, but admit one pending question. The
        // scope ends with this dispatch. Separate presses, repeated calls
        // within a block, nonmodal notices and other callers keep their FIFO.
        FalloutFormKey? previousPrompt = null;
        var promptBlock = -1;
        bool AdmitPrompt(FalloutSourceMessage message)
        {
            var duplicate = message.Modal && previousPrompt == message.Form && promptBlock != runningOrdinal;
            previousPrompt = message.Modal ? message.Form : null;
            promptBlock = runningOrdinal;
            return !duplicate;
        }
        FalloutFormKey? runningAction = null;
        _preparedDetection = null;
        try
        {
            var program = instance.Script is null ? null : Program(instance);
            var ordinal = -1;
            foreach (var block in program?.Events ?? [])
            {
                ++ordinal;
                var name = FalloutReferencePackageEvents.CanonicalName(block.Event);
                if (!admitted.TryGetValue(name, out var item)) continue;
                runningEvent = block.Event;
                // The engine ignores an OnActivate header argument. OnTrigger
                // filters contact membership but does not establish an action ref.
                var activation = block.Event.Equals("OnActivate", StringComparison.OrdinalIgnoreCase);
                var trigger = block.Event.Equals("OnTrigger", StringComparison.OrdinalIgnoreCase);
                var packageEvent = FalloutReferencePackageEvents.TryKind(name, out _);
                var hitEvent = IsHitEvent(name);
                if (hitEvent)
                {
                    if (!MatchesHitBlock(reference, program!.Bindings, block, item)) continue;
                }
                else if (packageEvent)
                {
                    if (block.Filter is null) throw new InvalidDataException("Actor package event requires one source PACK filter.");
                    var package = program!.Bindings.Form(block.Filter);
                    FalloutReferencePackageEvents.RequirePackage(records, package.FormKey);
                    if (!(item.Packages?.Contains(package.FormKey) ?? package.FormKey == item.Package)) continue;
                }
                else if (!activation && block.Filter is not null)
                {
                    if (block.Event.Equals("SayToDone", StringComparison.OrdinalIgnoreCase))
                    {
                        var topic = program!.Bindings.Form(block.Filter);
                        if (topic.Signature != "DIAL") throw new InvalidDataException("SayToDone source filter is not a DIAL form.");
                        if (!(item.Topics?.Contains(topic.FormKey) ?? topic.FormKey == item.Topic)) continue;
                    }
                    else if (name.Equals("MenuMode", StringComparison.OrdinalIgnoreCase))
                    {
                        if (world.Menus.Query(double.Parse(block.Filter, System.Globalization.CultureInfo.InvariantCulture)) == 0) continue;
                    }
                    else if (name.Equals("OnDestructionStageChange", StringComparison.OrdinalIgnoreCase))
                    {
                        if (int.Parse(block.Filter, System.Globalization.CultureInfo.InvariantCulture) != item.Stage) continue;
                    }
                    else if (name.Equals("OnMagicEffectHit", StringComparison.OrdinalIgnoreCase))
                    {
                        if (item.MagicEffects?.Contains(program!.Bindings.Form(block.Filter).FormKey) != true) continue;
                    }
                    else if (name.Equals("OnActorEquip", StringComparison.OrdinalIgnoreCase) || name.Equals("OnActorUnequip", StringComparison.OrdinalIgnoreCase))
                    {
                        if (item.Item is not { } worn || !IsOrHolds(program!.Bindings.Form(block.Filter), worn)) continue;
                    }
                    else
                    {
                        var filter = program!.Bindings.Reference(block.Filter);
                        if (trigger && item.TriggerReferences is { } contacts ? !contacts.Contains(filter) : filter != item.ActionReference) continue;
                    }
                }
                var actionReference = hitEvent || packageEvent || trigger || block.Event.Equals("OnDeath", StringComparison.OrdinalIgnoreCase)
                    ? null : item.ActionReference;
                runningBlock = block;
                runningOrdinal = ordinal;
                runningAction = actionReference;
                if (activation) observeActivationBegin?.Invoke();
                Execute(instance.Reference, program!.Bindings, block.Program, actionReference, elapsedSeconds,
                    activation ? AdmitPrompt : null);
                if (activation) observeActivationEnd?.Invoke();
                ++counts[name];
            }
            if (admitted.TryGetValue("OnActivate", out var activationEvent) && counts["OnActivate"] == 0)
            {
                runningEvent = "OnActivate";
                observeActivationBegin?.Invoke();
                host.Apply(new(FalloutReferenceEffectKind.DefaultActivate, reference, reference, activationEvent.ActionReference));
                observeActivationEnd?.Invoke();
            }
        }
        catch (Exception error) when (error is InvalidDataException or InvalidOperationException or NotSupportedException or KeyNotFoundException or OverflowException)
        {
            failure = $"{runningEvent}: {error.Message}";
            // Failed native actions do not poison an absent source program.
            // Authored programs still retain their failure and executed prefix.
            if (instance.Script is not null)
            {
                instance.ScriptError = failure;
                if (runningBlock is not null && runningBlock.Program.LastStatement >= 0 &&
                    (runningEvent.Equals("GameMode", StringComparison.OrdinalIgnoreCase) ||
                    runningEvent.Equals("SayToDone", StringComparison.OrdinalIgnoreCase) && _speechInvocation is not null))
                    instance.ScriptStoppedFrame = new FalloutReferenceScriptStoppedFrame(failure, instance.Script.Sha256, runningOrdinal,
                        runningBlock!.Program.LastStatement, runningEvent, runningBlock.Filter, elapsedSeconds,
                        runningAction, runningEvent.Equals("SayToDone", StringComparison.OrdinalIgnoreCase) ? _speechInvocation : null,
                        _preparedDetection).Copy();
            }
        }
        finally { _preparedDetection = null; }
        return Results();
    }

    internal IReadOnlyList<FalloutReferenceScriptEventResult> Advance(double seconds) =>
        world.ResidentInstances.Where(instance => instance.Script is not null)
            .Select(instance => Dispatch(instance.Reference, "GameMode", elapsedSeconds: seconds)).ToArray();

    /// <summary>Whether a frame in which nothing happens to somebody or something can still matter to their script. Most only wait to be used or
    /// walked into. One that has not been read yet has to be, and one that has stopped may be able to go on.</summary>
    internal bool RunsEveryFrame(FalloutReferenceInstance instance) =>
        instance.ScriptError is not null || !_programs.TryGetValue(instance.Reference, out var program) || program.RunsEveryFrame;

    /// <summary>Whether what stands here has something to do while a menu is open.</summary>
    internal bool WatchesMenus(FalloutReferenceInstance instance) => instance.Script is not null && instance.ScriptError is null &&
        Program(instance).Events.Any(block => block.Event.Equals("MenuMode", StringComparison.OrdinalIgnoreCase));

    internal void UnloadCell(FalloutFormKey cell)
    {
        foreach (var key in _programs.Keys.Where(key => world.Get(key).Cell == cell).ToArray()) _programs.Remove(key);
        // Programs are immutable decode products; they may be rebuilt from the
        // winning records. Mutable locals remain exclusively in the world.
        _definitions.Clear();
    }

    private bool IsOrHolds(FalloutPluginRecord filter, FalloutFormKey form) =>
        filter.FormKey == form || filter.Signature == "FLST" && world.FormLists.Entries(filter.FormKey).Any(entry => entry == form);

    private InstanceProgram Program(FalloutReferenceInstance instance)
    {
        if (_programs.TryGetValue(instance.Reference, out var program)) return program;
        var script = instance.Script!.Record;
        if (!_definitions.TryGetValue(script.FormKey, out var events))
        {
            var sources = script.ReadSubrecords().Where(field => field.Signature == "SCTX").ToArray();
            if (sources.Length != 1) throw new NotSupportedException("Object script needs one available source program.");
            events = FalloutGameModeProgram.ReadEvents(FalloutDialogueTopic.ScriptText(sources[0].Data.Span));
            _definitions.Add(script.FormKey, events);
        }
        program = new(Bindings(records.GetEffective(instance.Reference), script, script.ReadSubrecords()), events);
        _programs.Add(instance.Reference, program);
        return program;
    }

    internal void ExecuteResult(FalloutDialogueInfo info, FalloutFormKey speaker, bool begin)
    {
        var source = begin ? info.BeginScript : info.EndScript;
        var compiled = begin ? info.BeginCompiled : info.EndCompiled;
        if (!FalloutDialogueTopic.CodeLines(source).Any() && compiled.IsEmpty) return;
        var fields = info.Record.ReadSubrecords().ToArray();
        var split = Array.FindIndex(fields, field => field.Signature == "NEXT");
        var selected = begin ? (split < 0 ? fields : fields[..split]) : (split < 0 ? [] : fields[(split + 1)..]);
        var bindings = Bindings(records.GetEffective(info.Quest), info.Record, selected);
        if (FalloutDialogueTopic.CodeLines(source).Any())
        {
            var program = FalloutGameModeProgram.Read("begin Result\n" + source + "\nend", "Result");
            Execute(speaker, bindings, program, null, 0, own: FalloutScriptEffectLocals.OfResult(info.Record.FormKey, selected));
        }
        else
        {
            ExecuteCompiled(speaker, bindings, new FalloutCompiledScriptVm(compiled.Span), null, 0, FalloutScriptEffectLocals.OfResult(info.Record.FormKey, selected));
        }
    }

    /// <summary>Runs a piece of a script's own text by itself, for a check that must reach what no single playthrough does.</summary>
    internal void ExecutePiece(FalloutPluginRecord owner, FalloutPluginRecord script, IReadOnlyList<FalloutPluginSubrecord> fields, string source, FalloutFormKey? speaker = null) =>
        Execute(speaker ?? owner.FormKey, Bindings(owner, script, fields), FalloutGameModeProgram.Read("begin Result\n" + source + "\nend", "Result"), null, .1,
            own: script.Signature == "SCPT" ? null : FalloutScriptEffectLocals.OfResult(script.FormKey, fields));

    /// <summary>Does what a perk does with somebody or something the player has chosen it for.</summary>
    internal void ExecutePerkAction(FalloutPerkAction action, FalloutFormKey target)
    {
        var text = action.Script.Single(field => field.Signature == "SCTX").Data.Span;
        Execute(target, Bindings(action.Owner, action.Owner, action.Script), FalloutGameModeProgram.Read("begin Result\n" + FalloutDialogueTopic.ScriptText(text) + "\nend", "Result"),
            records.RuntimeFormKey(0x14), .1, own: FalloutScriptEffectLocals.OfResult(action.Owner.FormKey, action.Script));
    }

    // A rank of a perk may set quests going, for the player alone.
    private int GivePerk(FalloutFormKey source, FalloutFormKey target, FalloutPluginRecord perk, bool add, bool forTeammates)
    {
        var before = world.AcquiredPerkRank(target, perk.FormKey);
        var rank = world.ChangePerk(target, perk.FormKey, add, forTeammates);
        if (add && records.RuntimeFormId(target) == 0x14 && (forTeammates || rank > before))
            foreach (var (quest, stage) in FalloutAbilityModifiers.PerkStages(perk, rank)) host.Apply(new(FalloutReferenceEffectKind.SetStage, source, quest, Stage: stage));
        return rank;
    }

    internal void ExecuteProgram(FalloutPluginRecord owner, FalloutPluginRecord script, FalloutGameModeProgram program, double seconds)
    {
        var key = (owner.FormKey, script.FormKey);
        if (!_questBindings.TryGetValue(key, out var bindings))
            _questBindings.Add(key, bindings = Bindings(owner, script, script.ReadSubrecords()));
        Execute(owner.FormKey, bindings, program, null, seconds);
    }

    internal bool CanRetryPlayerDeathRead(FalloutPluginRecord owner, FalloutPluginRecord script, FalloutGameModeProgram program)
    {
        if (host.IsDead is null) return false;
        var safe = false;
        _ = Steps(owner.FormKey, Bindings(owner, script, script.ReadSubrecords()), program, null, 0,
            inspectFunctions: functions => safe = program.CanRetryInitialPlayerDeathRead(functions));
        if (!safe) return false;
        var source = FalloutDialogueTopic.ScriptText(script.ReadSubrecords().Single(field => field.Signature == "SCTX").Data.Span);
        foreach (var block in FalloutGameModeProgram.ReadEvents(source).Where(block =>
            block.Event.Equals("MenuMode", StringComparison.OrdinalIgnoreCase) && block.Program.HasStatements))
        {
            _ = Steps(owner.FormKey, Bindings(owner, script, script.ReadSubrecords()), block.Program, null, 0,
                inspectFunctions: functions => safe = block.Program.CanRetryInitialPlayerDeathRead(functions));
            if (!safe) return false;
        }
        return safe;
    }

    internal void ExecutePackageEvent(FalloutPackageEvent program, FalloutFormKey actor) =>
        ExecutePackageResults(program, actor, unloaded: false);

    internal FalloutFormKey? ExecuteUnloadedPackageEvent(FalloutPackageEvent program, FalloutFormKey actor)
    {
        if (world.IsResident(actor))
            throw new NotSupportedException("A resident actor requires its native package event owner.");
        return ExecutePackageResults(program, actor, unloaded: true);
    }

    private FalloutFormKey? ExecutePackageResults(FalloutPackageEvent program, FalloutFormKey actor, bool unloaded)
    {
        program.ValidateScript();
        var reference = records.GetEffective(actor);
        if (reference.Signature is not ("ACHR" or "ACRE"))
            throw new InvalidDataException("Package results require a placed actor as their calling reference.");
        var bindings = Bindings(reference, program.Package, program.Fields);
        var own = FalloutScriptEffectLocals.OfResult(program.Package.FormKey, program.Fields);
        if (FalloutDialogueTopic.CodeLines(program.Source).Any())
        {
            Execute(actor, bindings,
                FalloutGameModeProgram.Read("begin Result\n" + program.Source + "\nend", "Result"), null, 0, own: own);
        }
        else if (!program.Compiled.IsEmpty)
        {
            ExecuteCompiled(actor, bindings, new FalloutCompiledScriptVm(program.Compiled.Span), null, 0, own);
        }
        // Topic selection observes the committed script result. Native speech
        // owns its voice/results; the following event IDLE stays with the actor.
        // A failed owner retains this prefix in the package lifecycle latch.
        if (program.Topic is { } topic)
        {
            if (records.GetEffective(topic).Signature != "DIAL")
                throw new InvalidDataException("Package event topic is not DIAL.");
            // Background assignment has no high-process body on which to start
            // a local utterance. Keep the event, script and topic identity,
            // without selecting INFO, running response results or queuing a
            // stale greeting to replay when the cell eventually streams in.
            if (unloaded) return topic;
            host.Apply(new(FalloutReferenceEffectKind.PackageEventTopic, actor, actor,
                program.Package.FormKey, Topic: topic, PackageEvent: program.Kind));
        }
        return null;
    }

    internal void ExecuteStage(FalloutPluginRecord quest, IReadOnlyList<FalloutPluginSubrecord> fields, string source)
    {
        foreach (var _ in StageSteps(quest, fields, source)) { }
    }

    internal IEnumerable<bool> StageSteps(FalloutPluginRecord quest, IReadOnlyList<FalloutPluginSubrecord> fields, string source)
    {
        var bindings = Bindings(quest, quest, fields);
        var own = FalloutScriptEffectLocals.OfResult(quest.FormKey, fields);
        if (FalloutDialogueTopic.CodeLines(source).Any())
            return Steps(quest.FormKey, bindings,
                FalloutGameModeProgram.Read("begin Result\n" + source + "\nend", "Result"), null, 0, effectLocals: own);
        var compiled = fields.SingleOrDefault(field => field.Signature == "SCDA").Data;
        return compiled.IsEmpty ? [] : CompiledSteps(quest.FormKey, bindings, new FalloutCompiledScriptVm(compiled.Span), null, 0, own: own);
    }

    internal IReadOnlyList<FalloutScriptStatementInspection> Inspect(FalloutPluginRecord owner,
        FalloutPluginRecord source, IEnumerable<FalloutPluginSubrecord> fields,
        FalloutGameModeProgram program, Action<string> inspectValue)
    {
        IReadOnlyList<FalloutScriptStatementInspection>? result = null;
        // Metadata-only binding never admits a reference to world/save state.
        _ = Steps(owner.FormKey, new(records, owner, source, fields), program, null, 0,
            inspectProgram: context => result = program.Inspect(context, inspectValue));
        return result ?? throw new InvalidOperationException("Script inspection did not publish its coverage.");
    }

    private FalloutScriptBindings Bindings(FalloutPluginRecord owner, FalloutPluginRecord source,
        IEnumerable<FalloutPluginSubrecord> fields) => new(records, owner, source, fields,
        target => target.Signature is "REFR" or "ACHR" or "ACRE" ? world.Get(target.FormKey).Script?.Record :
            FalloutScriptLocals.AttachedScript(records, target));

    private void Execute(FalloutFormKey source, FalloutScriptBindings bindings, FalloutGameModeProgram program,
        FalloutFormKey? actor, double seconds, Func<FalloutSourceMessage, bool>? admitPrompt = null, FalloutScriptEffectLocals? own = null)
    {
        foreach (var _ in Steps(source, bindings, program, actor, seconds, admitPrompt: admitPrompt, effectLocals: own)) { }
    }

    internal void ExecuteCompiled(FalloutFormKey source, FalloutScriptBindings bindings, FalloutCompiledScriptVm compiledProgram,
        FalloutFormKey? actor, double seconds, FalloutScriptEffectLocals? own = null)
    {
        foreach (var _ in CompiledSteps(source, bindings, compiledProgram, actor, seconds, own: own)) { }
    }

    internal IEnumerable<bool> CompiledSteps(FalloutFormKey source, FalloutScriptBindings bindings,
        FalloutCompiledScriptVm compiledProgram, FalloutFormKey? actor, double seconds,
        FalloutScriptExecutionBudget? budget = null, FalloutScriptEffectLocals? own = null) =>
        Steps(source, bindings, null!, actor, seconds, budget: budget, compiledProgram: compiledProgram, effectLocals: own);

    private IEnumerable<bool> Steps(FalloutFormKey source, FalloutScriptBindings bindings, FalloutGameModeProgram program,
        FalloutFormKey? actor, double seconds, FalloutUserFunctionFrame? frame = null, FalloutScriptExecutionBudget? budget = null,
        Action<Func<string, FalloutScriptFunction?>>? inspectFunctions = null,
        Action<FalloutScriptInspectionContext>? inspectProgram = null, FalloutScriptEffectLocals? effectLocals = null,
        FalloutInventoryScriptContext? inventoryContext = null, FalloutCompiledScriptVm? compiledProgram = null,
        Func<FalloutSourceMessage, bool>? admitPrompt = null)
    {
        budget ??= new();
        var valueStore = world.ScriptValues;
        FalloutScriptEvents Events() => host.Events ?? throw new NotSupportedException("Script event has no process owner.");
        FalloutFormKey? CallingReference() => records.RuntimeFormId(source) == 0x14 ||
            records.GetEffective(source).Signature is "REFR" or "ACHR" or "ACRE" ? source : null;
        string FormName(uint runtimeFormId)
        {
            if (runtimeFormId == 0) return "0";
            var key = records.RuntimeFormKey(runtimeFormId);
            var record = records.GetEffective(key);
            var ids = record.ReadSubrecords().Where(field => field.Signature == "EDID").ToArray();
            return ids.Length == 1 ? FalloutDialogueTopic.Text(ids[0].Data.Span) : key.ToString();
        }
        FalloutScriptValue ReadValue(string name)
        {
            if (effectLocals?.Contains(name) == true) return effectLocals.Read(name);
            if (frame?.Contains(name) == true) return frame.ReadValue(name);
            if (name.Equals("this", StringComparison.OrdinalIgnoreCase))
                return FalloutScriptValue.Form(CallingReference() is { } caller ? records.RuntimeFormId(caller) : 0);
            if (FalloutScriptBindings.IsPlayer(name))
                return FalloutScriptValue.Form(records.RuntimeFormId(bindings.Reference(name)));
            if (bindings.TryForm(name) is { Signature: "GLOB" } global)
                return (host.Globals ?? throw new NotSupportedException("Script global has no state owner.")).Get(global.FormKey);
            if (bindings.TryForm(name) is { } form)
                return FalloutScriptValue.Form(records.RuntimeFormId(form.FormKey));
            var key = bindings.Variable(name);
            var raw = records.GetEffective(key.Owner).Signature == "QUST" ? quests.Variable(key.Owner, key.Index) :
                world.Get(key.Owner).Read(key.Index);
            return valueStore.Read(bindings.VariableKind(name), raw);
        }
        double Read(string name) => ReadValue(name).Number;
        void WriteValue(string name, FalloutScriptValue value)
        {
            if (effectLocals?.Contains(name) == true)
            {
                effectLocals.Write(name, value);
                return;
            }
            if (frame?.Contains(name) == true)
            {
                frame.WriteValue(name, value);
                return;
            }
            if (bindings.TryForm(name) is { Signature: "GLOB" } global)
            {
                var number = value.Number;
                (host.Globals ?? throw new NotSupportedException("Script global has no state owner.")).Set(global.FormKey, (float)number);
                return;
            }
            var key = bindings.Variable(name);
            var previous = records.GetEffective(key.Owner).Signature == "QUST" ? quests.Variable(key.Owner, key.Index) :
                world.Get(key.Owner).Read(key.Index);
            var raw = valueStore.Write(bindings.VariableKind(name), previous, bindings.Kept(name, value), bindings.Source.OwnerPlugin,
                $"{key.Owner}:{key.Index}");
            if (records.GetEffective(key.Owner).Signature == "QUST") quests.SetVariable(key.Owner, key.Index, raw);
            else world.Get(key.Owner).Write(key.Index, raw);
        }
        void DestroyString(string name)
        {
            if (frame?.Contains(name) == true)
            {
                if (frame.Definition.Kind(name) != FalloutScriptLocalKind.String)
                    throw new InvalidDataException("Script destruction target is not a string local.");
                frame.WriteValue(name, FalloutScriptValue.String(string.Empty));
                return;
            }
            var key = bindings.Variable(name);
            var previous = records.GetEffective(key.Owner).Signature == "QUST" ? quests.Variable(key.Owner, key.Index) :
                world.Get(key.Owner).Read(key.Index);
            var cleared = valueStore.DestroyString(bindings.VariableKind(name), previous);
            if (records.GetEffective(key.Owner).Signature == "QUST") quests.SetVariable(key.Owner, key.Index, cleared);
            else world.Get(key.Owner).Write(key.Index, cleared);
        }
        void Write(string name, double value) => WriteValue(name, value);
        bool IsForm(string name) => effectLocals?.Contains(name) == true
            ? effectLocals.Kind(name) == FalloutScriptLocalKind.Form
            : frame?.Contains(name) == true
            ? frame.Definition.Kind(name) == FalloutScriptLocalKind.Form
            : FalloutScriptBindings.IsPlayer(name) || bindings.TryForm(name) is { Signature: not "GLOB" } ||
                bindings.HasVariable(name) && bindings.VariableKind(name) == FalloutScriptLocalKind.Form;
        bool HasValueOwner(string name) => effectLocals?.Contains(name) == true || frame?.Contains(name) == true ||
            name.Equals("this", StringComparison.OrdinalIgnoreCase) || FalloutScriptBindings.IsPlayer(name) ||
            bindings.TryForm(name) is not null || bindings.HasVariable(name);
        var values = new FalloutScriptValueContext(ReadValue, WriteValue, FormName, valueStore.Arrays,
            ReferenceFunction, IsForm, HasValueOwner);
        FalloutFormKey Reference(string name)
        {
            if (FalloutScriptBindings.IsPlayer(name) || bindings.TryForm(name) is not null) return bindings.Reference(name);
            var value = Read(name);
            if (value == 0) throw new FalloutScriptNoReferenceException(name);
            if (value <= 0 || value > uint.MaxValue || value != Math.Truncate(value))
                throw new InvalidDataException("Script reference variable has no valid form identity.");
            var key = records.RuntimeFormKey((uint)value);
            if ((uint)value != 0x14 && records.GetEffective(key).Signature is not ("REFR" or "ACHR" or "ACRE" or "PGRE" or "PMIS"))
                throw new InvalidDataException("Script reference variable is not a placed reference.");
            return key;
        }
        FalloutScriptFunction UserFunction(string command, string name)
        {
            var parts = command.Split('.');
            if (parts.Length > 2) throw new NotSupportedException("Function caller path is unbound.");
            var definition = this.UserFunction(Named(name).FormKey);
            var kinds = definition.Parameters.Select(parameter => definition.Kind(parameter) switch
            {
                FalloutScriptLocalKind.String => FalloutScriptArgumentKind.String,
                FalloutScriptLocalKind.Form or FalloutScriptLocalKind.Array => FalloutScriptArgumentKind.Value,
                _ => FalloutScriptArgumentKind.Number,
            }).ToArray();
            return FalloutScriptFunction.Typed(kinds, arguments => InvokeFunctionValue(
                definition.Script.FormKey, parts.Length == 2 ? Reference(parts[0]) : CallingReference(),
                arguments.Select(argument => argument.Value).ToArray(), seconds, budget));
        }
        // A form that is written out, or that one of the script's own variables holds.
        FalloutPluginRecord Named(string name)
        {
            if (bindings.TryForm(name) is not null || !HasValueOwner(name)) return bindings.Form(name);
            var held = Read(name);
            return held == 0 ? throw new FalloutScriptNoReferenceException(name) : records.GetEffective(records.RuntimeFormKey(checked((uint)held)));
        }
        FalloutFormKey Quest(string name)
        {
            // A quest may be held in a variable, like anybody else.
            var record = bindings.TryForm(name) ?? records.GetEffective(FormOf(name, argument => Read(argument), bindings));
            return record.Signature == "QUST" ? record.FormKey : throw new InvalidDataException("Script quest argument is not QUST.");
        }
        uint Index(double value) => value >= 0 && value <= uint.MaxValue && value == Math.Truncate(value) ?
            (uint)value : throw new InvalidDataException("Script objective index is invalid.");
        FalloutScriptFunction? ReferenceFunction(string name)
        {
            var signature = FunctionFor("this." + name, null);
            return signature is null ? null : FalloutScriptFunction.Reference(signature,
                (caller, arguments) => FunctionFor("this." + name, caller)!.InvokeValue(arguments));
        }
        FalloutScriptFunction? Function(string name) => FunctionFor(name, null);
        FalloutScriptFunction? FunctionFor(string name, FalloutScriptValue? caller)
        {
            name = Spoken(FalloutCompiledScriptCommands.FullName(name));
            var asked = name[(name.LastIndexOf('.') + 1)..];
            if (HelperWords.Contains(asked) && HelperFunction(name, asked.ToLowerInvariant(), new(source, bindings, caller, Read), () => FunctionOf(name, caller)) is { } helper) return helper;
            if (FunctionOf(name, caller) is not { } question) return null;
            var actors = ActorQuestions.Contains(asked);
            if (!actors && (caller is not null || name.Contains('.') || inventoryContext is not null)) return question;
            // Asked of a thing that is nobody, or of no one at all, such a question answers nothing.
            return FalloutScriptFunction.Typed(question.Arguments, arguments =>
            {
                if (caller is null && !name.Contains('.') && Signature(source) == "QUST" && !WorldWords.Contains(asked) && FalloutCompiledScriptCommands.NeedsReference(asked))
                {
                    Diverges(source, asked, "is asked of nobody and answers nothing");
                    return 0d;
                }
                if (actors && inventoryContext is null)
                {
                    var whom = caller?.FormKey(records) ?? (name.Contains('.') ? Reference(name[..name.LastIndexOf('.')]) : source);
                    if (!IsPlacedActor(whom) && Signature(whom) is "REFR") return 0d;
                }
                return question.InvokeValue(arguments);
            }, question.ReadOnly, question.Variadic);
        }

        // Said of the world and not of whoever stands before the dot.
        static string Spoken(string name) => name.IndexOf('.') is var dot && dot > 0 && WorldWords.Contains(name[(dot + 1)..]) ? name[(dot + 1)..] : name;

        FalloutScriptFunction? FunctionOf(string name, FalloutScriptValue? caller)
        {
            var parts = name.Split('.');
            var operation = parts[^1].ToLowerInvariant();
            if (parts.Length == 1 && FalloutScriptFormLists.Function(operation, records, () => world.FormLists) is { } formListFunction)
                return formListFunction;
            if (parts.Length == 1 && FalloutScriptLeveledItems.Function(operation, records, () => world.LeveledItems) is { } leveledFunction)
                return leveledFunction;
            if (parts.Length <= 2 && FalloutScriptPosition.Function(operation, () => world,
                () => caller?.FormKey(records) ?? (parts.Length == 2 ? Reference(parts[0]) : source)) is { } positionFunction)
                return positionFunction;
            FalloutFormKey? suppliedTarget = null;
            if (caller is { } value)
            {
                FalloutScriptFunction.RequireReference(value);
                suppliedTarget = value.FormKey(records);
                if (value.Number != 0x14 && records.GetEffective(suppliedTarget.Value).Signature is not ("REFR" or "ACHR" or "ACRE" or "PGRE" or "PMIS"))
                    throw new InvalidDataException("Reference function caller is not a placed reference.");
            }
            if (parts.Length <= 2 && FalloutScriptActorFlags.Function(operation, parts.Length == 2 || caller is not null, records,
                () => world, () => Target()) is { } actorFlags) return actorFlags;
            if (parts.Length == 1 && FalloutSoundCommands.Function(records, operation) is { } soundFunction)
                return soundFunction;
            if (parts.Length == 1 && FalloutQuestObjectCommands.Function(records, operation) is { } questObjectFunction)
                return questObjectFunction;
            if (parts.Length == 1 && FalloutNumericGameSettingCommands.Function(records, operation) is { } settingFunction)
                return settingFunction;
            if (parts.Length == 1 && FalloutNumericIniSettingCommands.Function(records, operation) is { } iniSettingFunction)
                return iniSettingFunction;
            if (parts.Length == 1 && FalloutGameTimeCommands.Function(operation, host.GameTime, host.IsHardcore) is { } timeFunction)
                return timeFunction;
            if (parts.Length == 1 && FalloutModQueryCommands.Function(records, operation) is { } modQueryFunction)
                return modQueryFunction;
            if (parts.Length == 1 && operation == "menumode")
                return new([FalloutScriptArgumentKind.OptionalNumber], arguments => world.Menus.Query(arguments.Count == 0 ? null : arguments[0].Number)) { ReadOnly = true };
            if (parts.Length == 1 && operation == "getdeadcount")
                return new([FalloutScriptArgumentKind.Value], arguments => world.GetDeadCount(arguments[0].Value.FormKey(records)))
                { ReadOnly = true };
            if (parts.Length == 1 && operation == "getpcmiscstat")
                return new([FalloutScriptArgumentKind.String], arguments =>
                    (host.MiscStatistic ?? throw new NotSupportedException("Miscellaneous statistic query has no authoritative count owner."))
                    (arguments[0].Text))
                { ReadOnly = true };
            if (parts.Length == 1 && operation == "setonhiteventhandler")
                return FalloutScriptHitHandlers.RegistrationFunction(records, () => Events().Hits, world.FormLists);
            if (parts.Length == 1 && operation == "getlocationspecificloadscreensonly")
                return new([], _ => (host.LocationSpecificLoadScreensOnly ??
                    throw new NotSupportedException("Loading-screen policy query has no session owner."))() ? 1 : 0)
                { ReadOnly = true };
            if (parts.Length == 1 && operation == "ishardcore")
                return new([], _ => (host.IsHardcore ??
                    throw new NotSupportedException("IsHardcore has no shared player session owner."))() ? 1 : 0)
                { ReadOnly = true };
            if (parts.Length == 1 && operation == "getinchargen")
                return new([], _ => (host.InCharGen ??
                    throw new NotSupportedException("Character-generation query has no session owner."))() ? 1 : 0)
                { ReadOnly = true };
            if (parts.Length == 1 && valueStore.Arrays.Function(name) is { } arrayFunction) return arrayFunction;
            if (parts.Length <= 2 && operation == "gethasnote")
                return new([FalloutScriptArgumentKind.Identifier], arguments =>
                {
                    if (caller is not null) throw new NotSupportedException("Dynamic GetHasNote receivers are not admitted.");
                    if (parts.Length == 2) _ = bindings.Reference(parts[0]);
                    var note = Named(arguments[0].Identifier!);
                    if (note.Signature != "NOTE") throw new InvalidDataException("GetHasNote argument is not NOTE.");
                    return world.PlayerNotes.Contains(note.FormKey) ? 1 : 0;
                })
                { ReadOnly = true };
            FalloutFormKey Target() => suppliedTarget ?? (parts.Length == 1 ? source : Reference(parts[0]));
            if (parts.Length <= 2 && operation == "getownerlasttarget")
                return FalloutScriptFunction.Typed([], _ =>
                {
                    var container = parts.Length == 1 && inventoryContext is { } item ? item.Container : Target();
                    var target = world.OwnerLastTarget(container);
                    return FalloutScriptValue.Form(target is { } actual ? records.RuntimeFormId(actual) : 0);
                }, readOnly: true);
            if (parts.Length <= 2 && operation == "getiscreaturetype")
                return new([FalloutScriptArgumentKind.Number], arguments =>
                {
                    var value = arguments[0].Number;
                    if (!double.IsFinite(value) || value != Math.Truncate(value) || value < int.MinValue || value > int.MaxValue)
                        throw new InvalidDataException("Creature type query requires an integer classification.");
                    return world.IsCreatureType(Target(), (int)value) ? 1 : 0;
                })
                { ReadOnly = true };
            if (parts.Length <= 2 && Conditions.ScriptFunction(operation, records.GetEffective(bindings.Source), Target,
                name => Named(name).FormKey, bindings.Variable, parts.Length == 2 || caller is not null) is { } shared) return shared;
            if (parts.Length <= 2 && FalloutScriptActorValues.Function(operation, Target, records.RuntimeFormKey(0x14), () => world,
                (actor, value, kind) => host.ReadActorValue is { } read ? read(actor, value, kind) : world.ActorValue(actor, value, kind),
                referenceWrite: host.ChangeActorValue) is { } actorValueFunction) return actorValueFunction;
            if (parts.Length == 1 && operation == "getcontainer" && inventoryContext is { } itemContext)
                return FalloutScriptFunction.Typed([], _ => FalloutScriptValue.Form(itemContext.Container is { } itemContainer ? records.RuntimeFormId(itemContainer) : 0), readOnly: true);
            if (parts.Length <= 2 && operation == "getcontainer")
                return FalloutScriptFunction.Typed([], _ => FalloutScriptValue.Form(
                    (host.InventoryContainer ?? (_ => null))(Target()) is { } container
                        ? records.RuntimeFormId(container) : 0), readOnly: true);
            if (parts.Length <= 2 && operation == "placeatme")
                return world.PlaceAtMe(Target, () => Conditions.PlayerPlacement?.Invoke(), () => Conditions.UnitsToMetres());
            if (parts.Length <= 2 && operation == "placeatreticle") return world.PlaceAtReticle();
            if (parts.Length <= 2 && operation == "additem") return FalloutInventoryCommands.Adding(() => host.Inventory, records, Target);
            if (parts.Length <= 2 && operation == "playsound3d")
                return new([FalloutScriptArgumentKind.Value], arguments =>
                {
                    world.Sounds.PlayAtReference(Target(), arguments[0].Value.FormKey(records));
                    return 0;
                });
            if (parts.Length <= 2 && operation == "getweaponhealthperc")
                return new([], _ => (host.Inventory ?? throw new NotSupportedException("Weapon condition query has no shared inventory owner."))
                    .WeaponHealthPercentage(Target()))
                { ReadOnly = true };
            if (parts.Length <= 2 && operation is "getequippedobject" or "geteqobj")
                return FalloutScriptFunction.Typed([FalloutScriptArgumentKind.Number], arguments =>
                {
                    var form = (host.Inventory ?? throw new NotSupportedException("Equipment query has no shared inventory owner."))
                        .EquippedObject(Target(), FalloutInventoryCommands.Slot(arguments[0].Number));
                    return FalloutScriptValue.Form(form is { } equipped ? records.RuntimeFormId(equipped) : 0);
                });
            FalloutFormKey AuxiliaryTarget(IReadOnlyList<FalloutScriptArgument> arguments)
            {
                if (arguments.Count >= 3)
                {
                    if (arguments[2].Value.Kind != FalloutScriptValueKind.Form)
                        throw new InvalidDataException("Auxiliary variable owner is not a form.");
                    var form = arguments[2].Value.Number;
                    if (form <= 0 || form > uint.MaxValue || form != Math.Truncate(form))
                        throw new InvalidDataException("Auxiliary variable owner has no valid form identity.");
                    return records.RuntimeFormKey((uint)form);
                }
                return Target();
            }
            if (parts.Length <= 2 && operation is "auxiliaryvariablegetfloat" or "auxvargetflt" or
                "auxiliaryvariablegettype" or "auxvartype" or "auxiliaryvariablegetref" or "auxvargetref" or
                "auxiliaryvariablegetstring" or "auxvargetstr")
            {
                return operation switch
                {
                    "auxiliaryvariablegetfloat" or "auxvargetflt" =>
                        new([FalloutScriptArgumentKind.String, FalloutScriptArgumentKind.OptionalNumber,
                            FalloutScriptArgumentKind.OptionalValue],
                            arguments => world.Auxiliary.GetFloat(AuxiliaryTarget(arguments), bindings.Source.OwnerPlugin,
                                arguments[0].Text, arguments.Count >= 2 ? AuxiliaryIndex(arguments[1].Number) : 0)),
                    "auxiliaryvariablegettype" or "auxvartype" =>
                        new([FalloutScriptArgumentKind.String, FalloutScriptArgumentKind.OptionalNumber,
                            FalloutScriptArgumentKind.OptionalValue],
                            arguments => world.Auxiliary.GetType(AuxiliaryTarget(arguments), bindings.Source.OwnerPlugin,
                                arguments[0].Text, arguments.Count >= 2 ? AuxiliaryIndex(arguments[1].Number) : 0)),
                    "auxiliaryvariablegetref" or "auxvargetref" =>
                        FalloutScriptFunction.Typed([FalloutScriptArgumentKind.String, FalloutScriptArgumentKind.OptionalNumber,
                            FalloutScriptArgumentKind.OptionalValue],
                            arguments =>
                            {
                                var form = world.Auxiliary.GetForm(AuxiliaryTarget(arguments), bindings.Source.OwnerPlugin,
                                    arguments[0].Text, arguments.Count >= 2 ? AuxiliaryIndex(arguments[1].Number) : 0);
                                return FalloutScriptValue.Form(form is { } value ? records.RuntimeFormId(value) : 0);
                            }),
                    _ => FalloutScriptFunction.Typed([FalloutScriptArgumentKind.String, FalloutScriptArgumentKind.OptionalNumber,
                        FalloutScriptArgumentKind.OptionalValue],
                        arguments => FalloutScriptValue.String(world.Auxiliary.GetString(AuxiliaryTarget(arguments),
                             bindings.Source.OwnerPlugin, arguments[0].Text,
                             arguments.Count >= 2 ? AuxiliaryIndex(arguments[1].Number) : 0))),
                };
            }
            if (parts.Length == 1 && operation is "getinifloat" or "getinistring")
            {
                var ini = world.Ini ?? throw new NotSupportedException("INI functions have no user/profile storage owner.");
                return operation == "getinifloat"
                    ? new([FalloutScriptArgumentKind.String, FalloutScriptArgumentKind.OptionalString],
                        arguments => ini.GetFloat(arguments[0].Text, arguments.Count == 2 ? arguments[1].Text : null,
                            bindings.Source.OwnerPlugin))
                    : FalloutScriptFunction.Typed([FalloutScriptArgumentKind.String, FalloutScriptArgumentKind.OptionalString],
                        arguments => FalloutScriptValue.String(ini.GetString(arguments[0].Text,
                            arguments.Count == 2 ? arguments[1].Text : null, bindings.Source.OwnerPlugin)));
            }
            if (parts.Length == 1 && operation is "getuifloat" or "getuifloatalt" or "getuistring")
            {
                var ui = world.Ui ?? throw new NotSupportedException("UI functions have no menu-session owner.");
                return operation switch
                {
                    "getuifloat" => new([FalloutScriptArgumentKind.String], arguments => ui.GetFloat(arguments[0].Text)),
                    "getuifloatalt" => new([FalloutScriptArgumentKind.String], arguments => ui.GetFloat(arguments[0].Text, alt: true)),
                    _ => FalloutScriptFunction.Typed([FalloutScriptArgumentKind.String],
                        arguments => FalloutScriptValue.String(ui.GetString(arguments[0].Text))),
                };
            }
            if (parts.Length == 1 && FalloutInputControlCommands.IsQuery(operation))
                return FalloutInputControlCommands.Query(operation, world.Controls ?? throw new NotSupportedException("Control queries have no profile input owner."));
            if (parts.Length == 1 && operation is "getnthperkentryvalue1" or "getnthperkentryvalue2" or
                "getnthperkentrytype" or "getnthperkentryfunction")
                return new([FalloutScriptArgumentKind.Value, FalloutScriptArgumentKind.Number], arguments =>
                {
                    var form = arguments[0].Value.FormKey(records);
                    var index = FalloutPerkParameters.Index(arguments[1].Number);
                    return operation switch
                    {
                        "getnthperkentrytype" => records.PerkParameters.Type(form, index),
                        "getnthperkentryfunction" => records.PerkParameters.EntryPoint(form, index),
                        _ => records.PerkParameters.Get(form, index, operation == "getnthperkentryvalue2" ? 1 : 0),
                    };
                });
            if (parts.Length == 1 && operation is "getreputation" or "getreputationpct")
                return new([FalloutScriptArgumentKind.Value, FalloutScriptArgumentKind.Number], arguments =>
                    operation == "getreputationpct"
                        ? world.ReputationPercentage(arguments[0].Value.FormKey(records), arguments[1].Number)
                        : world.Reputation(arguments[0].Value.FormKey(records), arguments[1].Number))
                { ReadOnly = true };
            if (parts.Length == 1 && operation == "getperkentrycount")
                return new([FalloutScriptArgumentKind.Value], arguments =>
                    records.PerkParameters.Count(arguments[0].Value.FormKey(records)));
            if (parts.Length <= 2 && operation == "getheadingangle")
                return new([FalloutScriptArgumentKind.Value], arguments =>
                    (host.HeadingAngle ?? throw new NotSupportedException("GetHeadingAngle has no spatial owner."))
                    (Target(), arguments[0].Value.FormKey(records)))
                { ReadOnly = true };
            if (parts.Length <= 2 && operation == "getlinkedref")
                return FalloutScriptFunction.Typed([], _ => FalloutScriptValue.Form(
                    world.GetLinkedRef(Target()) is { } linked ? records.RuntimeFormId(linked) : 0), readOnly: true);
            if (parts.Length <= 2 && operation == "getbroadcaststate")
                return new([], _ => world.GetBroadcastState(Target()) ? 1 : 0) { ReadOnly = true };
            if (parts.Length <= 2 && operation == "isanimplaying")
                return new([FalloutScriptArgumentKind.OptionalIdentifier], arguments =>
                    (host.IsAnimPlaying ?? throw new NotSupportedException("IsAnimPlaying has no animation owner."))
                    (Target(), arguments.Count == 0 ? null : arguments[0].Identifier) ? 1 : 0)
                { ReadOnly = true };
            if (parts.Length <= 2 && parts[^1].Equals("GetIgnoreCrime", StringComparison.OrdinalIgnoreCase))
                return new([], _ => world.IgnoresCrime(Target()) ? 1 : 0);
            if (parts.Length <= 2 && parts[^1].Equals("GetIgnoreFriendlyHits", StringComparison.OrdinalIgnoreCase))
                return new([], _ => world.IgnoresFriendlyHits(Target()) ? 1 : 0);
            if (parts.Length <= 2 && parts[^1].Equals("AddPerk", StringComparison.OrdinalIgnoreCase))
                return new([FalloutScriptArgumentKind.Identifier], args => GivePerk(source, Target(), bindings.Form(args[0].Identifier!), true, args.Count == 2 && args[1].Number != 0))
                { Variadic = FalloutScriptArgumentKind.Number };
            if (parts.Length <= 2 && parts[^1].Equals("HasPerk", StringComparison.OrdinalIgnoreCase))
                return new([FalloutScriptArgumentKind.Identifier], args =>
                {
                    if (args.Count > 2) throw new InvalidDataException("HasPerk requires a perk and optional teammate flag.");
                    return world.AcquiredPerks(Target(), args.Count == 2 && args[1].Number != 0)
                        .Contains(bindings.Form(args[0].Identifier!).FormKey) ? 1 : 0;
                })
                { Variadic = FalloutScriptArgumentKind.Number, ReadOnly = true };
            if (parts.Length <= 2 && parts[^1].Equals("IsCurrentFurnitureRef", StringComparison.OrdinalIgnoreCase))
                return new([FalloutScriptArgumentKind.Identifier], arguments =>
                    host.IsCurrentFurniture(Target(), Reference(arguments[0].Identifier!)) ? 1 : 0);
            if (parts.Length <= 2 && parts[^1].Equals("GetPlayerTeammate", StringComparison.OrdinalIgnoreCase))
                return new([], _ => world.Get(Target()).PlayerTeammate ? 1 : 0);
            if (parts.Length <= 2 && parts[^1].Equals("IsTalking", StringComparison.OrdinalIgnoreCase))
                return new([], _ => (host.IsTalking ?? throw new NotSupportedException("IsTalking has no speech owner."))
                    (Target()) ? 1 : 0);
            if (parts.Length <= 2 && operation == "getdestroyed")
                return new([], _ => (suppliedTarget ??
                    (parts.Length == 1 ? CallingReference() : Reference(parts[0]))) is { } target &&
                    world.Get(target).Destroyed ? 1 : 0)
                { ReadOnly = true };
            if (parts.Length <= 2 && operation == "getdestructionstage")
                return new([], _ => world.DestructionStage(suppliedTarget ??
                    (parts.Length == 1 ? CallingReference() : Reference(parts[0]))))
                { ReadOnly = true };
            if (parts.Length <= 2 && operation == "getkiller")
                return FalloutScriptFunction.Typed([], _ => FalloutScriptValue.Form(
                    world.Get(Target()).Injury?.Killer is { } killer ? records.RuntimeFormId(killer) : 0));
            if (parts.Length == 1 && FalloutInputQueries.Resolve(operation, host.Events, world.Controls) is { } inputQuery) return inputQuery;
            if (parts.Length <= 2 && EngineFunction(operation, Target, bindings) is { } engineFunction) return engineFunction;
            return name.ToLowerInvariant() switch
            {
                "getgameloaded" => new([], _ => Events().GetGameLoaded(bindings.Source) ? 1 : 0),
                "getgamerestarted" => new([], _ => Events().GetGameRestarted(bindings.Source) ? 1 : 0),
                "getself" or "getselfalt" => FalloutScriptFunction.Typed([], _ => FalloutScriptValue.Form(
                    CallingReference() is { } reference ? records.RuntimeFormId(reference) : 0)),
                "getbuttonpressed" => new([], _ => (host.GetButtonPressed ??
                    throw new NotSupportedException("GetButtonPressed has no message result owner."))(
                        CallingReference() is { } caller && records.RuntimeFormId(caller) != 0x14 ? caller : bindings.Source)),
                "getsecondspassed" => new([], _ => inventoryContext is { ElapsedTimeOwned: false }
                    ? throw new NotSupportedException("Inventory initialization/menu event has no admitted script elapsed-time producer.") : seconds),
                "isplayertagskill" => new([FalloutScriptArgumentKind.Identifier], arguments =>
                    (host.TagSkills?.IsTagged(arguments[0].Identifier!) ??
                        (host.IsPlayerTagSkill ?? throw new NotSupportedException("Player tag skills have no owner."))(arguments[0].Identifier!)) ? 1 : 0)
                { ReadOnly = true },
                "isactionref" => new([FalloutScriptArgumentKind.Identifier], arguments =>
                {
                    // Nobody is not the one who did it.
                    try
                    {
                        return actor == (arguments[0].Identifier!.Equals("self", StringComparison.OrdinalIgnoreCase) ? source : Reference(arguments[0].Identifier!)) ? 1 : 0;
                    }
                    catch (FalloutScriptNoReferenceException) when (!RefuseNobody) { return 0; }
                }),
                "getactionref" => FalloutScriptFunction.Typed([], _ => FalloutScriptValue.Form(
                    actor is { } activator ? records.RuntimeFormId(activator) : 0)),
                "abs" => new([FalloutScriptArgumentKind.Number], arguments => Math.Abs(arguments[0].Number)),
                _ => null,
            };
        }
        double Number(string argument) => FalloutGameModeProgram.Evaluate([argument], Read, Function);
        string StringValue(string token) => token.Length >= 2 && token[0] == '"' && token[^1] == '"'
            ? token[1..^1]
            : values.Read(token).Text;
        int AuxiliaryIndex(double value) => value >= -1 && value <= int.MaxValue && value == Math.Truncate(value) ?
            (int)value : throw new InvalidDataException("Auxiliary variable index is invalid.");
        bool Boolean(string argument) => Number(argument) switch
        {
            0 => false,
            // Any other whole number is as good as one.
            var other when double.IsFinite(other) && other == Math.Truncate(other) => true,
            _ => throw new InvalidDataException("Script boolean argument is invalid."),
        };
        void Call(string command, IReadOnlyList<string> arguments)
        {
            command = Spoken(FalloutCompiledScriptCommands.FullName(command));
            arguments = FalloutCompiledScriptCommands.Taken(command, arguments);
            var parts = command.Split('.');
            var operation = parts[^1].ToLowerInvariant();
            if (parts.Length == 2 && bindings.TryForm(parts[0]) is null && bindings.HasVariable(parts[0]) && Read(parts[0]) is var held && world.TransientExplosions.Knows(held))
            {
                TellBlast(held, operation, arguments, source, Number);
                return;
            }
            if (HelperWords.Contains(operation) && HelperCommand(command, operation, arguments, source, bindings, values, Function, UserFunction)) return;
            if (parts.Length <= 2 && FalloutActorValueCommands.Operation(operation) is not null ||
                parts.Length == 1 && FalloutScriptFormLists.Supports(operation) ||
                parts.Length == 1 && FalloutScriptLeveledItems.Supports(operation) ||
                parts.Length <= 2 && FalloutScriptPosition.Supports(operation) ||
                parts.Length <= 2 && FalloutScriptActorFlags.Supports(operation, parts.Length == 2))
            {
                _ = FalloutNvseNumericExpression.EvaluateValue([command, .. arguments], values, Function, UserFunction);
                return;
            }
            var target = parts.Length == 1 ? source : parts.Length == 2 ?
                operation is "addnote" or "removenote" ? bindings.Reference(parts[0]) : Reference(parts[0]) :
                throw new NotSupportedException("Script command target path is unbound.");
            if (parts.Length == 1 && inventoryContext is null && !WorldWords.Contains(operation) && FalloutCompiledScriptCommands.NeedsReference(operation) && operation != "placeatme" && Signature(source) == "QUST")
            {
                Diverges(source, operation, "is told to nobody and does nothing");
                return;
            }
            if (inventoryContext is null && ActorCommands.Contains(operation) && !IsPlacedActor(target) && Signature(target) is "REFR") return; // A thing can do no such thing.
            if (inventoryContext is null && operation is "additem" or "removeitem" or "removeallitems" && records.RuntimeFormId(target) != 0x14 &&
                records.GetEffective(target).Signature == "REFR" && records.GetEffective(world.Get(target).Base).Signature != "CONT") return; // It holds nothing.
            if (operation == "detonateplacedexplosives")
            {
                if (arguments.Count != 0) throw new InvalidDataException("DetonatePlacedExplosives has no arguments.");
                world.DetonatePlacedExplosives(target);
                return;
            }
            if (operation == "forcesave")
            {
                if (parts.Length != 1 || arguments.Count != 0)
                    throw new InvalidDataException("ForceSave is a global zero-argument command.");
                world.ScriptManualSaves.Request(compiledProgram?.LastStatement ?? program.LastStatement);
                return;
            }
            if (operation == "call")
            {
                _ = FalloutNvseNumericExpression.EvaluateValue([command, .. arguments], values,
                    Function, UserFunction);
                return;
            }
            if (operation == "setfunctionvalue" && parts.Length == 1)
            {
                if (frame is null) throw new NotSupportedException("SetFunctionValue needs an active function call.");
                frame.ResultValue = FalloutNvseNumericExpression.EvaluateValue(arguments, values,
                    Function, UserFunction);
                return;
            }
            if (parts.Length <= 2 && operation is "placeatme" or "placeatreticle")
            {
                _ = FalloutNvseNumericExpression.EvaluateValue([command, .. arguments], values, Function, UserFunction);
                return;
            }
            if (parts.Length == 1 && operation is "setnumericgamesetting" or "setnumericinisetting" or "setquestobject" or "setgamehour" or "getgamedayspassed" or "setonhiteventhandler")
            {
                _ = FalloutNvseNumericExpression.EvaluateValue([command, .. arguments], values,
                    Function, UserFunction);
                return;
            }
            arguments = FalloutGameModeProgram.ResolveCommandArguments(arguments, values, Function, UserFunction);
            if (operation == "rewardxp")
            {
                if (arguments.Count != 1) throw new InvalidDataException("RewardXP requires one signed integer.");
                (host.RewardXp ?? throw new NotSupportedException("RewardXP has no shared player XP owner."))(Number(arguments[0]));
                return;
            }
            if (operation == "rewardkarma")
            {
                if (parts.Length > 2 || arguments.Count != 1) throw new InvalidDataException("RewardKarma requires one signed integer.");
                if (parts.Length == 2) _ = Reference(parts[0]);
                (host.RewardKarma ?? throw new NotSupportedException("RewardKarma has no shared player Karma owner."))
                    (FalloutActorValueCommands.Integer(Number(arguments[0])));
                return;
            }
            if (parts.Length == 1 && operation == "setplayertagskill")
            {
                if (arguments.Count != 2) throw new InvalidDataException("SetPlayerTagSkill requires a skill and slot.");
                (host.TagSkills ?? throw new NotSupportedException("SetPlayerTagSkill has no shared player tag owner."))
                    .Set(arguments[0], Number(arguments[1]));
                return;
            }
            if (operation == "setalert")
            {
                if (parts.Length > 2 || arguments.Count != 1)
                    throw new InvalidDataException("SetAlert requires a calling actor and one integer.");
                world.SetActorAlert(target, Number(arguments[0]));
                return;
            }
            var callerPlugin = bindings.Source.OwnerPlugin;
            if (operation == "createdetectionevent" && parts.Length <= 2)
            {
                if (arguments.Count is < 2 or > 3)
                    throw new InvalidDataException("CreateDetectionEvent requires an actor, signed level and optional signed type.");
                static int Signed(double number) => double.IsFinite(number) && number >= int.MinValue && number <= int.MaxValue &&
                    number == Math.Truncate(number) ? (int)number :
                    throw new InvalidDataException("CreateDetectionEvent integer argument is invalid.");
                var owner = Reference(arguments[0]);
                var level = Signed(Number(arguments[1]));
                var type = arguments.Count == 3 ? Signed(Number(arguments[2])) : 3;
                var request = _restoringDetection ?? world.Detection.Prepare(owner, target, level, type);
                if (request.Owner != owner || request.Location != target || request.SoundLevel != level || request.RequestedType != type)
                    throw new InvalidDataException("Stopped detection request differs from its source command.");
                _preparedDetection = request;
                if (world.Detection.Create(request, command, arguments.Count) is not null) world.Hear(request);
                _restoringDetection = null;
                _preparedDetection = null;
                return;
            }
            if (parts.Length == 1 && operation is "triggerscreenblood" or "tsb")
            {
                if (arguments.Count != 1) throw new InvalidDataException("TriggerScreenBlood requires one count.");
                world.ScreenBlood.Trigger(source, FalloutScreenBlood.Count(Number(arguments[0])));
                return;
            }
            if (parts.Length <= 2 && operation == "playsound3d")
            {
                if (arguments.Count != 1) throw new InvalidDataException("PlaySound3D requires one SOUN form.");
                var sound = FalloutNvseNumericExpression.EvaluateValue([arguments[0]], values, Function, UserFunction);
                if (sound.Kind == FalloutScriptValueKind.Number) sound = FalloutScriptValue.Form(sound.Number);
                world.Sounds.PlayAtReference(target, sound.FormKey(records));
                return;
            }
            if (parts.Length == 1 && operation == "playsound")
            {
                if (arguments.Count is < 1 or > 2) throw new InvalidDataException("PlaySound requires a sound and optional system flag.");
                var sound = FalloutNvseNumericExpression.EvaluateValue([arguments[0]], values, Function, UserFunction);
                if (sound.Kind == FalloutScriptValueKind.Number) sound = FalloutScriptValue.Form(sound.Number);
                world.Sounds.Play(source, sound.FormKey(records), arguments.Count == 2 &&
                    FalloutScriptSounds.SystemFlag(Number(arguments[1])));
                return;
            }
            if (parts.Length == 1 && operation is "stopsound" or "setsoundsourcefile" or "getsoundsourcefile")
            {
                FalloutNvseNumericExpression.EvaluateValue([parts[^1], .. arguments], values, Function, UserFunction);
                return;
            }
            if (parts.Length == 1 && operation == "setnoactivationsound")
            {
                if (arguments.Count != 1) throw new InvalidDataException("SetNoActivationSound requires one SOUN form.");
                var sound = FalloutNvseNumericExpression.EvaluateValue([arguments[0]], values, Function, UserFunction);
                if (sound.Kind == FalloutScriptValueKind.Number) sound = FalloutScriptValue.Form(sound.Number);
                world.NoActivationSound.Set(sound.FormKey(records));
                return;
            }
            if (parts.Length == 1 && operation == "clearnoactivationsound")
            {
                if (arguments.Count != 0) throw new InvalidDataException("ClearNoActivationSound takes no arguments.");
                world.NoActivationSound.Clear();
                return;
            }
            if (parts.Length == 1 && FalloutInputControlCommands.IsCommand(operation))
            {
                FalloutInputControlCommands.Execute(operation, world.Controls ?? throw new NotSupportedException("Control commands have no profile input owner."),
                    arguments.Select(Number).ToArray());
                return;
            }
            if (parts.Length == 1 && operation is "setnthperkentryvalue1" or "setnthperkentryvalue2")
            {
                if (arguments.Count != 3) throw new InvalidDataException($"{command} has an invalid argument count.");
                var form = FalloutNvseNumericExpression.EvaluateValue([arguments[0]], values, Function, UserFunction);
                if (form.Kind == FalloutScriptValueKind.Number) form = FalloutScriptValue.Form(form.Number);
                _ = records.PerkParameters.Set(form.FormKey(records),
                    FalloutPerkParameters.Index(Number(arguments[1])), (float)Number(arguments[2]),
                    operation == "setnthperkentryvalue2" ? 1 : 0);
                return;
            }
            if (parts.Length <= 2 && operation is "setinifloat" or "setinistring")
            {
                var ini = world.Ini ?? throw new NotSupportedException("INI functions have no user/profile storage owner.");
                if (arguments.Count is < 2 or > 3) throw new InvalidDataException($"{command} has an invalid argument count.");
                var key = StringValue(arguments[0]);
                var file = arguments.Count == 3 ? StringValue(arguments[2]) : null;
                if (operation == "setinifloat") ini.SetFloat(key, Number(arguments[1]), file, callerPlugin);
                else ini.SetString(key, StringValue(arguments[1]), file, callerPlugin);
                return;
            }
            if (parts.Length == 1 && operation == "setuifloatgradual")
            {
                var ui = world.Ui ?? throw new NotSupportedException("UI commands have no menu-session owner.");
                if (arguments.Count is < 1 or > 5) throw new InvalidDataException($"{command} has an invalid argument count.");
                _ = ui.SetFloatGradual(StringValue(arguments[0]),
                    arguments.Count >= 2 ? (float)Number(arguments[1]) : null,
                    arguments.Count >= 3 ? (float)Number(arguments[2]) : null,
                    arguments.Count >= 4 ? (float)Number(arguments[3]) : null,
                    arguments.Count == 5 ? checked((int)Index(Number(arguments[4]))) : 0);
                return;
            }
            if (parts.Length == 1 && operation is "setuifloat" or "setuifloatalt" or "setuistring" or
                "setuistringalt" or "setuistringex" or "unloaduicomponent")
            {
                var ui = world.Ui ?? throw new NotSupportedException("UI commands have no menu-session owner.");
                if (operation == "unloaduicomponent")
                {
                    if (arguments.Count != 1) throw new InvalidDataException($"{command} has an invalid argument count.");
                    _ = ui.Unload(StringValue(arguments[0]));
                    return;
                }
                if (arguments.Count < 2 || operation == "setuistringex" && arguments.Count > 3 ||
                    operation != "setuistringex" && arguments.Count != 2)
                    throw new InvalidDataException($"{command} has an invalid argument count.");
                var path = StringValue(arguments[0]);
                var alt = operation is "setuifloatalt" or "setuistringalt";
                if (operation is "setuifloat" or "setuifloatalt") _ = ui.SetFloat(path, (float)Number(arguments[1]), alt);
                else _ = ui.SetString(path, StringValue(arguments[1]), alt,
                    arguments.Count == 3 ? StringValue(arguments[2]) : null);
                return;
            }
            if (parts.Length <= 2 && operation is "auxiliaryvariablesetfloat" or "auxvarsetflt" or
                "auxiliaryvariablesetref" or "auxvarsetref" or "auxiliaryvariablesetstring" or "auxvarsetstr" or
                "auxiliaryvariableerase" or "auxvarerase")
            {
                var auxiliary = world.Auxiliary;
                if (operation is "auxiliaryvariableerase" or "auxvarerase")
                {
                    if (arguments.Count is < 1 or > 3) throw new InvalidDataException($"{command} has an invalid argument count.");
                    var owner = arguments.Count == 3 ? Reference(arguments[2]) : target;
                    auxiliary.Erase(owner, callerPlugin, StringValue(arguments[0]),
                        arguments.Count >= 2 ? AuxiliaryIndex(Number(arguments[1])) : -1);
                }
                else
                {
                    if (arguments.Count is < 2 or > 4) throw new InvalidDataException($"{command} has an invalid argument count.");
                    var name = StringValue(arguments[0]);
                    var owner = arguments.Count == 4 ? Reference(arguments[3]) : target;
                    var index = arguments.Count >= 3 ? AuxiliaryIndex(Number(arguments[2])) : 0;
                    if (operation is "auxiliaryvariablesetfloat" or "auxvarsetflt") auxiliary.SetFloat(owner, callerPlugin, name, Number(arguments[1]), index);
                    else if (operation is "auxiliaryvariablesetref" or "auxvarsetref") auxiliary.SetForm(owner, callerPlugin, name, Reference(arguments[1]), index);
                    else auxiliary.SetString(owner, callerPlugin, name, StringValue(arguments[1]), index);
                }
                return;
            }
            switch (operation)
            {
                case "settalkingactivatoractor" when arguments.Count <= 1:
                    world.SetTalkingActivatorActor(target, arguments.Count == 0 ? null : Reference(arguments[0]));
                    break;
                case "setopenstate" when arguments.Count == 1:
                    _ = world.Get(target);
                    host.Apply(new(FalloutReferenceEffectKind.DoorOpenState, source, target, Enable: Boolean(arguments[0])));
                    break;
                case "lock":
                    if (arguments.Count > 2) throw new InvalidDataException("Lock takes a difficulty and optional CELL access flag.");
                    world.LockReference(target, arguments.Count == 0 ? 0 : Number(arguments[0]),
                        arguments.Count == 2 ? Number(arguments[1]) : 0);
                    break;
                case "unlock":
                    if (arguments.Count > 1) throw new InvalidDataException("Unlock takes an optional CELL access flag.");
                    world.UnlockReference(target, arguments.Count == 0 ? 0 : Number(arguments[0]));
                    break;
                case "setownership":
                    if (arguments.Count > 1) throw new InvalidDataException("SetOwnership takes an optional NPC_ or FACT owner.");
                    var ownershipId = arguments.Count == 0 ? 0 : Number(arguments[0]);
                    if (!double.IsFinite(ownershipId) || ownershipId < 0 || ownershipId > uint.MaxValue || ownershipId != Math.Truncate(ownershipId))
                        throw new InvalidDataException("SetOwnership owner has no valid form identity.");
                    world.SetOwnership(target, ownershipId == 0 ? null : records.RuntimeFormKey((uint)ownershipId));
                    break;
                case "kill" or "killactor":
                    if (arguments.Count > 3) throw new InvalidDataException("KillActor has an invalid argument count.");
                    if (records.RuntimeFormId(target) == 0x14)
                    {
                        if (host.Engine?.Do("killplayer", target, [], []) != true) throw new NotSupportedException("Script player death requires the player vitals owner.");
                        break;
                    }
                    var killer = arguments.Count == 0 || Number(arguments[0]) == 0 ? (FalloutFormKey?)null : Reference(arguments[0]);
                    var died = world.KillActor(target, killer,
                        (host.PlayerLevel ?? throw new NotSupportedException("Script death has no player-level owner."))(), host.Globals);
                    // Which limb goes with them. What killed them only chooses the words for it, and none are shown here.
                    if (died && arguments.Count > 1 && Number(arguments[1]) is >= 0 and <= 14 and var limb && limb == Math.Truncate(limb)) world.Sever(target, (byte)limb);
                    break;
                case "playgroup" when arguments.Count == 2:
                    var initialization = Number(arguments[1]);
                    // Anything but the two ways of cutting in lets the group before it finish.
                    if (initialization is not (1 or 2)) initialization = 0;
                    (host.PlayGroup ?? throw new NotSupportedException("PlayGroup has no animation owner."))
                        (target, arguments[0].Trim('"'), (int)initialization);
                    break;
                case "sv_destruct" when arguments.Count > 0:
                    foreach (var argument in arguments) DestroyString(argument);
                    break;
                case "setgamemainloopcallback" or "sgmlc" when arguments.Count is >= 2 and <= 4:
                    var register = Boolean(arguments[1]);
                    var loopScript = Named(arguments[0]);
                    if (loopScript.Signature != "SCPT") throw new InvalidDataException("Main-loop handler is not SCPT.");
                    if (register && this.UserFunction(loopScript.FormKey).Parameters.Count != 0)
                        throw new InvalidDataException("Main-loop callback must have no parameters.");
                    Events().SetMainLoop(loopScript.FormKey, parts.Length == 2 ? target : CallingReference() ?? records.RuntimeFormKey(0x14),
                        register, arguments.Count >= 3 ? checked((int)Index(Number(arguments[2]))) : 1,
                        arguments.Count == 4 ? checked((int)Index(Number(arguments[3]))) : 3);
                    break;
                case "setonkeydowneventhandler" or "setonkeyupeventhandler" when parts.Length == 1 && arguments.Count is 2 or 3:
                    var keyScript = Named(arguments[0]);
                    if (keyScript.Signature != "SCPT") throw new InvalidDataException("Key handler is not SCPT.");
                    var addKey = Boolean(arguments[1]);
                    if (addKey)
                    {
                        var definition = this.UserFunction(keyScript.FormKey);
                        if (definition.Parameters.Count != 1 || definition.Types[definition.Parameters[0]] is not ("int" or "short" or "long" or "float"))
                            throw new InvalidDataException("Key handler must take one numeric parameter.");
                    }
                    Events().SetKey(keyScript.FormKey, records.RuntimeFormKey(0x14), addKey, operation == "setonkeydowneventhandler",
                        arguments.Count == 3 ? checked((int)Index(Number(arguments[2]))) : null);
                    break;
                case "setjohnnyonrenderupdateeventhandler" or "setonrenderupdateeventhandler" when parts.Length == 1 && arguments.Count is >= 2 and <= 4:
                    var addRender = Boolean(arguments[0]);
                    var renderScript = Named(arguments[1]);
                    if (renderScript.Signature != "SCPT") throw new InvalidDataException("Render handler is not SCPT.");
                    // Removal only needs the compiled identity. An unsupported
                    // function body must not prevent unregistering its old hook.
                    if (addRender && this.UserFunction(renderScript.FormKey).Parameters.Count != 0)
                        throw new InvalidDataException("Render callback must have no parameters.");
                    Events().SetRender(renderScript.FormKey, addRender,
                        arguments.Count >= 3 ? checked((int)Index(Number(arguments[2]))) : 0,
                        arguments.Count == 4 ? checked((int)Index(Number(arguments[3]))) : 0);
                    break;
                case "resethealth" when arguments.Count == 0:
                    if (records.RuntimeFormId(target) == 0x14)
                        (host.ResetPlayerHealth ?? throw new NotSupportedException("Player ResetHealth has no shared vitals owner."))();
                    else world.ResetHealth(target);
                    break;
                case "stopcombatalarmonactor" or "scaonactor" when arguments.Count == 0:
                    if (records.RuntimeFormId(target) == 0x14 || world.IsPerson(target)) world.StopCombatAlarmOnActor(target);
                    break;
                case "startcombat" when arguments.Count == 1:
                    var foe = Reference(arguments[0]);
                    // Some of the games' own scripts set somebody on a marker, or on themselves; nobody fights then.
                    if (foe == target || !(records.RuntimeFormId(foe) == 0x14 || world.IsPerson(foe)) || !(records.RuntimeFormId(target) == 0x14 || world.IsPerson(target)))
                        Console.WriteLine($"OPENNV_SCRIPT_DIVERGES source={source} command=StartCombat {target} on {foe}, with whom nobody can fight");
                    else world.StartCombat(target, foe);
                    break;
                case "matchrace" when arguments.Count == 1:
                    world.MatchRace(target, Reference(arguments[0]));
                    break;
                case "agerace" when arguments.Count == 1:
                    world.AgeRace(target, FalloutReferenceWorld.RaceAgeSteps(Number(arguments[0])));
                    break;
                case "matchfacegeometry" when arguments.Count == 2:
                    var facePercentage = Number(arguments[1]);
                    if (!double.IsFinite(facePercentage) || Math.Truncate(facePercentage) is < int.MinValue or > int.MaxValue)
                        throw new InvalidDataException("Face matching percentage is outside its signed-integer domain.");
                    world.MatchFaceGeometry(target, Reference(arguments[0]), (int)Math.Truncate(facePercentage));
                    break;
                case "ignorecrime" when arguments.Count == 1:
                    world.SetActorFlag(target, Boolean(arguments[0]), false);
                    break;
                case "sifh" or "setignorefriendlyhits" when arguments.Count == 1:
                    world.SetActorFlag(target, Boolean(arguments[0]), true);
                    break;
                case "addperk" or "removeperk" when arguments.Count is 1 or 2:
                    var perk = Named(arguments[0]);
                    _ = GivePerk(source, target, perk, operation == "addperk", arguments.Count == 2 && Number(arguments[1]) != 0);
                    break;
                case "setcs" or "setcombatstyle" when arguments.Count == 1:
                    world.SetCombatStyle(target, Named(arguments[0]).FormKey);
                    break;
                case "addtofaction" or "addfac" or "setfactionrank" when arguments.Count == 2:
                    var rank = Number(arguments[1]);
                    if (rank != Math.Truncate(rank) || rank is < -1 or > 127) throw new InvalidDataException("Faction rank is invalid.");
                    world.ChangeFaction(target, Named(arguments[0]).FormKey, (int)rank, operation == "setfactionrank");
                    break;
                case "removefromfaction" when arguments.Count == 1:
                    world.ChangeFaction(target, Named(arguments[0]).FormKey, -1, false);
                    break;
                case "setunconscious" when arguments.Count == 1:
                    world.SetUnconscious(target, Boolean(arguments[0]));
                    break;
                case "setrestrained" when arguments.Count == 1:
                    if (records.RuntimeFormId(target) == 0x14)
                        host.Apply(new(FalloutReferenceEffectKind.PlayerControls, source, Controls: [true, false, false, false, false, false, false], Enable: !Boolean(arguments[0])));
                    else world.SetRestrained(target, Boolean(arguments[0]));
                    break;
                case "setplayerteammate" when arguments.Count == 1:
                    world.SetPlayerTeammate(target, Boolean(arguments[0]));
                    break;
                case "moveto" or "movetomarker" or "movetomarkerwithfade" or "movetofade" when arguments.Count is >= 1 and <= 4:
                    var moveDestination = Reference(arguments[0]);
                    var moveX = arguments.Count > 1 ? (float)Number(arguments[1]) : 0;
                    var moveY = arguments.Count > 2 ? (float)Number(arguments[2]) : 0;
                    var moveZ = arguments.Count > 3 ? (float)Number(arguments[3]) : 0;
                    if (records.RuntimeFormId(target) == 0x14)
                        world.QueuePlayerMoveTo(source, moveDestination, moveX, moveY, moveZ);
                    else if (records.RuntimeFormId(moveDestination) == 0x14)
                        world.MoveTo(target, Conditions.PlayerPlacement?.Invoke() ?? throw new NotSupportedException("MoveTo player has no player placement."), moveX, moveY, moveZ);
                    else world.MoveTo(target, moveDestination, moveX, moveY, moveZ);
                    break;
                case "short" or "int" or "long" or "float" or "ref" when parts.Length == 1 && arguments.Count == 1:
                    if (effectLocals?.Contains(arguments[0]) != true && frame?.Contains(arguments[0]) != true)
                        _ = bindings.Variable(arguments[0]);
                    break;
                case "startquest" or "stopquest" when parts.Length == 1 && arguments.Count == 1:
                    quests.SetRunning(Quest(arguments[0]), operation == "startquest");
                    break;
                case "completequest" when parts.Length == 1 && arguments.Count == 1:
                    quests.Complete(Quest(arguments[0]));
                    break;
                case "forceactivequest" when parts.Length == 1 && arguments.Count == 1:
                    quests.ForceActive(Quest(arguments[0]));
                    break;
                case "setdestroyed" when arguments.Count == 1:
                    world.Get(target).Destroyed = Boolean(arguments[0]);
                    break;
                case "markfordelete" when arguments.Count == 0:
                    // Retain the tombstone through save/reload. Physical removal
                    // is deferred to the reference's residency teardown.
                    if (!world.Get(target).Deleted) world.Get(target).DeletePending = true;
                    break;
                case "resetpipboymanager" when parts.Length == 1 && arguments.Count == 0:
                    host.Apply(new(FalloutReferenceEffectKind.PipBoyReset, source));
                    break;
                case "pipboyradiooff" when parts.Length == 1 && arguments.Count == 0:
                    world.PipBoyRadio.Off();
                    break;
                case "setnpcradio" when arguments.Count == 2:
                    world.SetNpcRadio(target, Boolean(arguments[0]), Reference(arguments[1]));
                    break;
                case "setbroadcaststate" when arguments.Count == 1:
                    world.SetBroadcastState(target, Number(arguments[0]));
                    break;
                case "setreputation" when parts.Length == 1 && arguments.Count == 3:
                    world.SetReputation(Named(arguments[0]).FormKey, Number(arguments[1]), Number(arguments[2]));
                    break;
                case "setally" or "setenemy" when parts.Length == 1 && arguments.Count is >= 2 and <= 4:
                    world.SetFactionRelationship(Named(arguments[0]).FormKey, Named(arguments[1]).FormKey,
                        operation == "setally", arguments.Count > 2 ? Number(arguments[2]) : 0,
                        arguments.Count > 3 ? Number(arguments[3]) : 0);
                    break;
                case "sethardcore" when parts.Length == 1 && arguments.Count == 1:
                    host.Apply(new(FalloutReferenceEffectKind.Hardcore, source, Enable: Boolean(arguments[0])));
                    break;
                case "setlocationspecificloadscreensonly" when parts.Length == 1 && arguments.Count == 1:
                    host.Apply(new(FalloutReferenceEffectKind.LoadingScreenPolicy, source, Enable: Boolean(arguments[0])));
                    break;
                case "setinchargen" when parts.Length == 1 && arguments.Count == 1:
                    host.Apply(new(FalloutReferenceEffectKind.CharacterGeneration, source, Enable: Boolean(arguments[0])));
                    break;
                case "setscale" when parts.Length == 2 && arguments.Count == 1 && records.RuntimeFormId(target) == 0x14:
                    host.Apply(new(FalloutReferenceEffectKind.PlayerScale, source, Target: target,
                        Scale: FalloutScriptSession.PlayerScaleValue(Number(arguments[0]))));
                    break;
                case "setpctoddler" when parts.Length == 1 && arguments.Count == 1:
                    host.Apply(new(FalloutReferenceEffectKind.PlayerToddler, source,
                        Enable: FalloutScriptSession.PlayerToddlerFlag(Number(arguments[0]))));
                    break;
                case "setpcyoung" when parts.Length == 1 && arguments.Count == 1:
                    host.Apply(new(FalloutReferenceEffectKind.PlayerYouth, source,
                        Enable: FalloutScriptSession.PlayerYouthFlag(Number(arguments[0]))));
                    break;
                case "autodisplayobjectives" when parts.Length == 1 && arguments.Count == 1:
                    host.Apply(new(FalloutReferenceEffectKind.AutoDisplayObjectives, source, Enable: Boolean(arguments[0])));
                    break;
                case "addachievement" when parts.Length == 1 && arguments.Count == 1:
                    host.Apply(new(FalloutReferenceEffectKind.Achievement, source, Value: checked((int)Index(Number(arguments[0])))));
                    break;
                case "removeitem" when arguments.Count is 2 or 3:
                    var removed = Math.Truncate(Number(arguments[1])); // Half a thing is none.
                    if (removed <= 0) break; // Nothing to take.
                    if (!(removed <= int.MaxValue)) throw new InvalidDataException("RemoveItem count is no number of things.");
                    var removedItem = Named(arguments[0]).FormKey;
                    var hideRemoval = arguments.Count == 3 && Boolean(arguments[2]);
                    if (host.Inventory is { } removalOwner)
                        removalOwner.Execute(new(FalloutInventoryCommandKind.Remove, target, Item: removedItem, Count: (int)removed, Silent: hideRemoval));
                    else host.Apply(new(FalloutReferenceEffectKind.RemoveItem, source, target, removedItem,
                        Value: (int)removed, Enable: hideRemoval));
                    break;
                // The compiler kept the first number of "200 * something" and dropped the rest, so that many is what is handed over.
                case "additem" when arguments.Count >= 2:
                    var quantity = Math.Truncate(Number(arguments[1]));
                    var addition = Named(arguments[0]);
                    if (quantity == 0 && addition.Signature == "NOTE" && target == records.RuntimeFormKey(0x14)) break;
                    if (quantity <= 0) break; // Nothing to give.
                    if (!(quantity <= int.MaxValue)) throw new InvalidDataException("AddItem count is no number of things.");
                    var addedItem = addition.FormKey;
                    var hideAddition = arguments.Count == 3 && Boolean(arguments[2]);
                    if (host.Inventory is { } additionOwner)
                        additionOwner.Execute(new(FalloutInventoryCommandKind.Add, target, Item: addedItem, Count: (int)quantity, Silent: hideAddition));
                    else host.Apply(new(FalloutReferenceEffectKind.AddItem, source, target, addedItem,
                        Value: (int)quantity, Enable: hideAddition));
                    break;
                case "equipitem" or "equipobject" when arguments.Count is >= 1 and <= 3:
                    var equipItem = Named(arguments[0]).FormKey;
                    var noUnequip = arguments.Count >= 2 && FalloutInventoryCommands.ReadEquipmentFlag(Number(arguments[1]), true);
                    var hideEquip = arguments.Count >= 3 && FalloutInventoryCommands.ReadEquipmentFlag(Number(arguments[2]), false);
                    if (host.Inventory is { } equipment)
                        equipment.Execute(new(FalloutInventoryCommandKind.Equip, target, Item: equipItem, NoUnequip: noUnequip, Silent: hideEquip));
                    else if (arguments.Count == 1)
                        host.Apply(new(FalloutReferenceEffectKind.EquipItem, source, target, equipItem));
                    else throw new NotSupportedException("EquipItem flags have no shared inventory owner.");
                    break;
                case "unequipitem" when arguments.Count is >= 1 and <= 3:
                    (host.Inventory ?? throw new NotSupportedException("UnequipItem has no shared inventory owner."))
                        .Execute(new(FalloutInventoryCommandKind.Unequip, target, Item: Named(arguments[0]).FormKey,
                            NoEquip: arguments.Count >= 2 && FalloutInventoryCommands.ReadEquipmentFlag(Number(arguments[1]), true), Silent: arguments.Count >= 3 && FalloutInventoryCommands.ReadEquipmentFlag(Number(arguments[2]), false)));
                    break;
                case "removeallitems" when arguments.Count <= 3:
                    var destination = arguments.Count == 0 || arguments[0] == "0" ? (FalloutFormKey?)null : Reference(arguments[0]);
                    var retain = arguments.Count >= 2 && Boolean(arguments[1]);
                    var silentRemoval = arguments.Count >= 3 && Boolean(arguments[2]);
                    (host.Inventory ?? throw new NotSupportedException("RemoveAllItems has no shared inventory owner."))
                        .Execute(new(FalloutInventoryCommandKind.RemoveAll, target, Destination: destination,
                            RetainOwnership: retain, Silent: silentRemoval));
                    break;
                case "resetinventory" when arguments.Count == 0:
                    (host.Inventory ?? throw new NotSupportedException("ResetInventory has no shared inventory owner."))
                        .Execute(new(FalloutInventoryCommandKind.Reset, target));
                    break;
                // AddNote always mutates player membership. A static qualifier
                // still requires its actual compiled reference binding above.
                case "addnote" when arguments.Count == 1:
                    var note = Named(arguments[0]);
                    if (note.Signature != "NOTE") throw new InvalidDataException("AddNote target is not NOTE.");
                    host.Apply(new(FalloutReferenceEffectKind.AddNote, source, note.FormKey));
                    break;
                case "removenote" when arguments.Count == 1:
                    var removedNote = Named(arguments[0]);
                    if (removedNote.Signature != "NOTE") throw new InvalidDataException("RemoveNote target is not NOTE.");
                    host.Apply(new(FalloutReferenceEffectKind.RemoveNote, source, removedNote.FormKey));
                    break;
                case "sayto" when arguments.Count is >= 2 and <= 4:
                    var sayTopic = Named(arguments[1]);
                    if (sayTopic.Signature != "DIAL") throw new InvalidDataException("SayTo topic is not DIAL.");
                    host.Apply(new(FalloutReferenceEffectKind.SayTo, source, target, Reference(arguments[0]), Topic: sayTopic.FormKey,
                        ForceSubtitles: arguments.Count >= 3 && FalloutSayToCommand.SubtitleFlag(Number(arguments[2]))));
                    break;
                case "say" when arguments.Count is >= 1 and <= 5:
                    var speechTopic = Named(arguments[0]);
                    if (speechTopic.Signature != "DIAL") throw new InvalidDataException("Say topic is not DIAL.");
                    host.Apply(new(FalloutReferenceEffectKind.Say, source, target, Topic: speechTopic.FormKey,
                        ForceSubtitles: arguments.Count >= 2 && FalloutSayToCommand.SubtitleFlag(Number(arguments[1]))));
                    break;
                case "look" when arguments.Count is 1 or 2:
                    host.Apply(new(FalloutReferenceEffectKind.HeadTracking, source, target, Reference(arguments[0]),
                        Enable: arguments.Count == 2 && Number(arguments[1]) != 0));
                    break;
                case "stoplook" when arguments.Count <= 1:
                    host.Apply(new(FalloutReferenceEffectKind.HeadTracking, source, target));
                    break;
                case "evp" or "evaluatepackage" when arguments.Count <= 1:
                    host.Apply(new(FalloutReferenceEffectKind.EvaluatePackages, source, target, Enable: arguments.Count == 1 && Boolean(arguments[0])));
                    break;
                case "resetai" when arguments.Count == 0:
                    host.Apply(new(FalloutReferenceEffectKind.EvaluatePackages, source, target, Enable: true));
                    break;
                case "addscriptpackage" when arguments.Count == 1:
                    var package = Named(arguments[0]);
                    if (package.Signature != "PACK") throw new InvalidDataException("Script package is not PACK.");
                    host.Apply(new(FalloutReferenceEffectKind.ScriptPackage, source, target, package.FormKey));
                    break;
                case "removescriptpackage" when arguments.Count <= 1:
                    // The retail compiler accepts a redundant package argument;
                    // removal concerns the caller's script override, not its base list.
                    host.Apply(new(FalloutReferenceEffectKind.ScriptPackage, source, target));
                    break;
                case "applyimagespacemodifier" or "imod" or "removeimagespacemodifier" or "rimod" when
                    parts.Length == 1 && (arguments.Count == 1 || arguments.Count == 2 && arguments[1] == "*"):
                    var modifier = Named(arguments[0]);
                    if (modifier.Signature != "IMAD") throw new InvalidDataException("Image-space modifier is not IMAD.");
                    host.Apply(new(FalloutReferenceEffectKind.ImageSpace, source, modifier.FormKey,
                        Enable: operation is "applyimagespacemodifier" or "imod"));
                    break;
                case "enable" or "disable" when arguments.Count <= 1:
                    var enable = operation == "enable";
                    var fade = arguments.Count == 1 ? Boolean(arguments[0]) : enable;
                    if (world.SetEnabled(target, enable, fade))
                        host.Apply(new(FalloutReferenceEffectKind.ReferenceEnable, source, target, Enable: enable, Fade: fade));
                    break;
                case "swaptexture" or "swaptextureonref" when parts.Length == 1 && arguments.Count == 3:
                    host.Apply(new(FalloutReferenceEffectKind.Texture, source, Reference(arguments[0]),
                        NodeName: StringArgument(arguments[1]), TexturePath: StringArgument(arguments[2])));
                    break;
                case "showmap" when parts.Length == 1 && arguments.Count is 1 or 2:
                    world.ShowMap(Reference(arguments[0]), arguments.Count == 2 && Boolean(arguments[1]));
                    break;
                case "setobjectivedisplayed" or "setobjectivecompleted" when parts.Length == 1 && arguments.Count == 3:
                    quests.ApplyObjective(Quest(arguments[0]), Index(Number(arguments[1])),
                        operation == "setobjectivedisplayed", Boolean(arguments[2]));
                    break;
                case "completeallobjectives" when parts.Length == 1 && arguments.Count == 1:
                    quests.CompleteAllObjectives(Quest(arguments[0]));
                    break;
                case "unlockchallenge" when parts.Length == 1 && arguments.Count == 1:
                    (host.Challenges ?? throw new NotSupportedException("UnlockChallenge has no shared challenge owner."))
                        .Unlock(Named(arguments[0]).FormKey);
                    break;
                case "incrementscriptedchallenge" when parts.Length == 1 && arguments.Count == 1:
                    (host.Challenges ?? throw new NotSupportedException("IncrementScriptedChallenge has no shared challenge owner."))
                        .IncrementScripted(Named(arguments[0]).FormKey);
                    break;
                case "killquestupdates" or "kqu" when parts.Length == 1 && arguments.Count == 0:
                    quests.KillQuestUpdates();
                    break;
                case "startconversation" when arguments.Count is >= 1 and <= 6:
                    var topic = arguments.Count >= 2 ? Named(arguments[1]) : null;
                    if (topic is not null && topic.Signature != "DIAL") throw new InvalidDataException("StartConversation topic is not DIAL.");
                    host.Apply(new(FalloutReferenceEffectKind.Conversation, source, target,
                        Reference(arguments[0]), Topic: topic?.FormKey));
                    break;
                case "enableplayercontrols" or "disableplayercontrols" when parts.Length == 1 && arguments.Count <= 7:
                    host.Apply(new(FalloutReferenceEffectKind.PlayerControls, source,
                        Controls: arguments.Select(Boolean).ToArray(), Enable: operation == "enableplayercontrols"));
                    break;
                case "showmessage" when arguments.Count is >= 1 and <= 10:
                    var message = Named(arguments[0]);
                    if (message.Signature != "MESG") throw new InvalidDataException("ShowMessage target is not MESG.");
                    var prompt = FalloutSourceMessage.Read(message);
                    var worded = FalloutMessageWords.Contains(prompt.Text) ? FalloutMessageWords.Fill(prompt.Text, [.. arguments.Skip(1).Select(Number)]) : null;
                    if (admitPrompt?.Invoke(prompt) != false)
                        host.Apply(new(FalloutReferenceEffectKind.Message, source, message.FormKey, Words: worded));
                    break;
                case "showlovetestermenuparams" when parts.Length == 1 && arguments.Count == 1:
                    var total = checked((int)Index(Number(arguments[0])));
                    host.Apply(new(FalloutReferenceEffectKind.SpecialMenu, source, Value: total));
                    break;
                case "showbartermenu" or "sbm" when arguments.Count <= 1:
                    var discount = arguments.Count == 0 ? 0 : Number(arguments[0]);
                    if (!double.IsFinite(discount) || discount is < -100 or > 100 || discount != Math.Truncate(discount))
                        throw new InvalidDataException("ShowBarterMenu discount must be an integer from -100 through 100.");
                    (host.Command ?? throw new NotSupportedException("ShowBarterMenu has no native menu owner."))(
                        source, bindings, command,
                        [((int)discount).ToString(System.Globalization.CultureInfo.InvariantCulture)]);
                    break;
                case "showcaravanmenu" when arguments.Count == 3:
                    var caravan = FalloutCaravanCommandRequest.Read(records, target, Named(arguments[0]),
                        Number(arguments[1]), Number(arguments[2]));
                    (host.Command ?? throw new NotSupportedException("ShowCaravanMenu has no native menu owner."))(
                        source, bindings, command,
                        [arguments[0], caravan.AiType.ToString(System.Globalization.CultureInfo.InvariantCulture),
                            caravan.BetPercentage.ToString("R", System.Globalization.CultureInfo.InvariantCulture)]);
                    break;
                case "addcardtoplayer" or "addcard" when arguments.Count == 0:
                    // The command's caller is a real reference whose effective
                    // base record supplies the card identity. Inventory event
                    // delivery and RemoveMe are separate owners.
                    // A card already in the bag is its own identity.
                    world.PlayerCaravanCards.Add(inventoryContext?.Caller.Item ?? world.Get(target).Base);
                    break;
                case "removeme" when parts.Length == 1 && inventoryContext is not null && arguments.Count == 0:
                    inventoryContext.Remove();
                    break;
                case "removeme" when arguments.Count <= 1:
                    var removeMeDestination = arguments.Count == 0 || arguments[0] == "0" ? (FalloutFormKey?)null : Reference(arguments[0]);
                    // Something that lies in the world is in nobody's bag to be taken out of.
                    host.RemoveInventoryInstance?.Invoke(target, removeMeDestination);
                    break;
                case "activate" when arguments.Count == 0:
                    host.Apply(new(FalloutReferenceEffectKind.DefaultActivate, source, target, actor));
                    break;
                case "activate" when arguments.Count is 1 or 2:
                    host.Apply(new(FalloutReferenceEffectKind.ScriptActivate, source, target, Reference(arguments[0]),
                        Enable: arguments.Count == 2 && Boolean(arguments[1])));
                    break;
                case "setstage" when parts.Length == 1 && arguments.Count == 2:
                    var stage = Number(arguments[1]);
                    if (stage < 0 || stage > short.MaxValue || stage != Math.Truncate(stage))
                        throw new InvalidDataException("Script quest stage is invalid.");
                    host.Apply(new(FalloutReferenceEffectKind.SetStage, source, Quest(arguments[0]), Stage: (short)stage));
                    break;
                default:
                    if (EngineCommand(operation, target, arguments, new(source, bindings, Number, Reference))) break;
                    // A question that stands by itself is asked and its answer dropped.
                    if (Function(command) is { } dropped)
                    {
                        _ = FalloutNvseNumericExpression.EvaluateValue([command, .. arguments], values, Function, UserFunction);
                        break;
                    }
                    if (host.Command is null) throw new NotSupportedException($"Reached object-script command {command} ({arguments.Count} arguments) has no owner.");
                    host.Command(source, bindings, command, arguments);
                    break;
            }
        }
        if (inspectFunctions is not null)
        {
            inspectFunctions(Function);
            return [];
        }
        if (inspectProgram is not null)
        {
            inspectProgram(new(values, Function, UserFunction));
            return [];
        }
        if (compiledProgram is not null)
        {
            var env = new FalloutCompiledExecutionEnvironment(
                records,
                bindings,
                globalKey => (host.Globals ?? throw new NotSupportedException("Script global has no state owner.")).Get(globalKey),
                (globalKey, stored) => (host.Globals ?? throw new NotSupportedException("Script global has no state owner.")).Set(globalKey, stored),
                (owner, index) => records.GetEffective(owner).Signature == "QUST" ? quests.Variable(owner, index) : world.Get(owner).Read(index),
                (owner, index, value) =>
                {
                    if (records.GetEffective(owner).Signature == "QUST") quests.SetVariable(owner, index, value);
                    else world.Get(owner).Write(index, value);
                },
                Call,
                Function,
                values,
                index => records.GetEffective(source).Signature == "QUST" ? quests.Variable(source, index) : world.Get(source).Read(index));
            return UntilNobody(source, world.ScriptManualSaves.Execute(source, records.GetEffective(bindings.Source),
                compiledProgram.ProgramSha256, compiledProgram.Steps(env, budget), inventoryContext?.Caller));
        }
        return UntilNobody(source, world.ScriptManualSaves.Execute(source, records.GetEffective(bindings.Source), program,
            program.Steps(Read, Write, Call, Function, UserFunction, budget, values), inventoryContext?.Caller));
    }

    private static readonly HashSet<string> WorldWords = new(StringComparer.OrdinalIgnoreCase)
    { "PlaySound", "ShowMap", "IsHardcore", "SetPlayerTagSkill", "RewardXP", "RewardKarma", "WakeUpPC", "SetPCSleepHours", "GetGlobalValue", "GetSecondsPassed" };
    private static readonly HashSet<string> ActorCommands = new(StringComparer.OrdinalIgnoreCase)
    {
        "Kill", "KillActor", "StartCombat", "StopCombat", "SetAV", "SetActorValue", "ModAV", "ModActorValue", "ForceAV", "ForceActorValue", "DamageAV", "DamageActorValue", "RestoreAV",
        "RestoreActorValue", "RemoveFromFaction", "AddToFaction", "SetFactionRank", "ModFactionRank", "EquipItem", "UnequipItem", "EvaluatePackage", "EVP", "AddScriptPackage", "RemoveScriptPackage",
        "PushActorAway", "SetUnconscious", "SetRestrained", "SetActorsAI", "SetActorFullName", "SetGhost", "SetAlert", "ResurrectActor", "Resurrect", "SetEssential", "ForceFlee", "ResetHealth",
        "AddPerk", "RemovePerk", "AddSpell", "RemoveSpell", "SetPlayerTeammate", "SetForceSneak", "SetCombatStyle", "SetCS", "SendAssaultAlarm", "SendTrespassAlarm", "ResetInventory",
    };
    private static readonly HashSet<string> ActorQuestions = new(StringComparer.OrdinalIgnoreCase)
    {
        "GetInFaction", "GetFactionRank", "HasMagicEffect", "IsWeaponOut", "GetActorValue", "GetAV", "GetBaseActorValue", "GetBaseAV", "GetPermanentActorValue", "GetPermAV", "GetDead", "GetIsCurrentPackage",
        "GetCurrentAIPackage", "GetCurrentAIProcedure", "IsInCombat", "GetIsSex", "GetIsRace", "GetEquipped", "GetHealthPercentage", "GetUnconscious", "GetRestrained", "IsSneaking", "GetSitting",
        "GetSleeping", "IsTalking", "GetTalkedToPC", "GetDisposition", "GetLevel", "HasPerk", "GetIsCreature", "GetIsCreatureType", "GetWeaponAnimType", "GetKnockedState", "IsMoving", "IsRunning",
        "GetDetected", "GetPlayerTeammate", "GetAlarmed", "GetCombatTarget", "IsKiller", "GetIsClass", "GetIsVoiceType", "IsSpellTarget", "GetIsPlayableRace", "GetIsAlignment",
    };

    // The player stands in no file, and is somebody all the same.
    private string Signature(FalloutFormKey key) => records.RuntimeFormId(key) == 0x14 ? "ACHR" : records.GetEffective(key).Signature;

    /// <summary>Set by a check that must know when a run ended because a variable held nobody.</summary>
    internal bool RefuseNobody { get; init; }

    // The game's own scripts end their run where a variable holds nobody, and begin afresh the next time.
    private IEnumerable<bool> UntilNobody(FalloutFormKey source, IEnumerable<bool> steps)
    {
        using var step = steps.GetEnumerator();
        while (true)
        {
            try
            {
                if (!step.MoveNext()) yield break;
            }
            catch (FalloutScriptNoReferenceException error) when (!RefuseNobody)
            {
                Diverges(source, "reference", error.Message);
                yield break;
            }
            yield return step.Current;
        }
    }

    // Said once for each script and thing, so that what is not done yet can be read in the log and never fills it.
    private readonly HashSet<(FalloutFormKey, string)> _said = [];
    private void Diverges(FalloutFormKey source, string command, string how)
    {
        if (_said.Count < 4096 && _said.Add((source, command))) Console.WriteLine($"OPENNV_SCRIPT_DIVERGES source={source} command={command} {how}");
    }

    private static string StringArgument(string token) => token.Length >= 2 && token[0] == '"' && token[^1] == '"' &&
        !token[1..^1].Contains('"') ? token[1..^1] : throw new NotSupportedException("Script string expression is unbound.");
}
