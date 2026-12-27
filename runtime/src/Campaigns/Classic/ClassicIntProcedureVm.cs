using System.Globalization;
using System.Text.Json;

namespace OpenNV.Runtime.Campaigns.Classic;

internal sealed record ClassicIntInstruction(int Offset, ushort Opcode, int? Operand);

internal sealed record ClassicIntProcedure(
    string Name,
    int BodyOffset,
    int? CanonicalEpilogueOffset,
    IReadOnlyList<ClassicIntInstruction> Instructions)
{
    internal int ArgumentCount { get; init; }

    // Every executed instruction asks where the next one is. The answers depend
    // only on the immutable list, so they are kept beside it.
    private static readonly System.Runtime.CompilerServices.ConditionalWeakTable<IReadOnlyList<ClassicIntInstruction>, Dictionary<int, int>> Following = [];
    private Dictionary<int, int> Offsets => Following.GetValue(Instructions, rows =>
    {
        var offsets = rows.Select(row => row.Offset).Distinct().Order().ToArray();
        return offsets.Select((offset, index) => (offset, Next: index + 1 < offsets.Length ? offsets[index + 1] : -1)).ToDictionary(row => row.offset, row => row.Next);
    });
    internal bool Contains(int offset) => Offsets.ContainsKey(offset);
    internal int After(int offset) => Offsets.TryGetValue(offset, out var next) ? next
        : Instructions.Select(row => row.Offset).Where(value => value > offset).DefaultIfEmpty(-1).Min();
}

/// <summary>Watches which instructions run and may pick the side a branch takes. Only the development lab installs one.</summary>
internal abstract class ClassicIntExplorer
{
    [ThreadStatic] private static ClassicIntExplorer? _current;
    internal static ClassicIntExplorer? Current { get => _current; set => _current = value; }
    internal abstract void Visit(string program, int offset);
    internal abstract bool Decide(string program, int offset, bool condition);
}

internal sealed record ClassicIntProgram(
    string Identity,
    IReadOnlyList<ClassicIntProcedure> ProcedureOrder,
    IReadOnlyDictionary<string, ClassicIntProcedure> Procedures,
    IReadOnlyDictionary<int, ClassicIntInstruction> Instructions,
    IReadOnlyDictionary<int, string> IdentifierReferences,
    IReadOnlyDictionary<int, string> StringReferences)
{
    internal string? StartupProcedure { get; init; }
    internal ClassicIntProcedure? ModuleInitializer { get; init; }
}

internal sealed record ClassicIntDoorObjectState(bool Open, bool Locked);

internal sealed record ClassicIntObjectCreation(
    int Pid,
    int Tile,
    int Elevation,
    int ScriptId);

internal sealed record ClassicIntObjectCreationRequest(
    string ProgramIdentity,
    string Procedure,
    int InstructionOffset,
    ClassicIntObjectCreation Source);

internal sealed record ClassicIntCreatedObject(
    int ObjectHandle,
    ClassicIntObjectCreation Source);

internal sealed record ClassicIntInventoryEntry(
    int OwnerHandle,
    int ObjectHandle,
    int Quantity);

internal sealed record ClassicIntMapStartOverride(
    int TileX,
    int TileY,
    int Elevation,
    int Rotation);

internal sealed record ClassicIntAttackRequest(
    int ActorHandle,
    int TargetHandle,
    IReadOnlyList<int> SourceArguments);

internal sealed record ClassicIntWorldObject(
    int Handle,
    int? Pid,
    int Tile,
    int Elevation,
    bool Visible);

internal sealed record ClassicIntMovement(
    int ObjectHandle,
    int SourceTile,
    int DestinationTile,
    int? Speed,
    int? DestinationElevation = null)
{
    // A registration may include a movement between BEGIN and END. Keep its
    // position relative to the animation list even when a procedure branches.
    [System.Text.Json.Serialization.JsonIgnore(Condition = System.Text.Json.Serialization.JsonIgnoreCondition.WhenWritingDefault)]
    public int PriorAnimationCommands { get; init; }
    /// <summary>Ticks after the previous registered animation started, or -1 to follow its end.</summary>
    public int Delay { get; init; } = -1;
}

internal sealed record ClassicIntTraitAssignment(
    int ObjectHandle,
    int TraitType,
    int Trait,
    int Amount);

internal sealed record ClassicIntDialogueStart(
    int MessageList,
    int ObjectHandle,
    int Mood,
    int Head,
    int Background);

/// <summary>Words a script put together itself, and the message lines it took them from.</summary>
internal sealed record ClassicIntText(string Words, int[] Lines)
{
    internal static ClassicIntText Unsaid(string words) => new(words, []);
}

internal sealed record ClassicIntDialogueReply(int MessageList, int MessageId)
{
    public ClassicIntText? Composed { get; init; }
    /// <summary>How hearing this is taken when it leaves nothing to answer.</summary>
    public int Reaction { get; init; } = ClassicMoods.Indifferent;
}

internal sealed record ClassicIntDialogueOption(
    int Intelligence,
    int MessageList,
    int MessageId,
    int TargetProcedureIndex,
    int Reaction)
{
    public ClassicIntText? Composed { get; init; }
}

/// <summary>Lasting injuries a script inflicts or heals: crippled legs, crippled arms and blindness.</summary>
internal static class ClassicIntInjury
{
    internal const int Trait = 1000;
    internal const int Mask = 0x7f;
    internal const int Heal = 0x800000;
}

internal interface IClassicIntActorQueries
{
    bool Sheltered(int fromTile, int toTile, int elevation) => false;
    bool CanHear(int observer, int target) => throw new NotSupportedException("This owner has no hearing query.");
    bool CanSee(int observerHandle, int targetHandle);
}

internal sealed record ClassicIntActorQueryTable(
    IReadOnlyDictionary<(int Observer, int Target), bool> Visibility) :
    IClassicIntActorQueries
{
    public bool CanSee(int observerHandle, int targetHandle) =>
        Visibility.TryGetValue((observerHandle, targetHandle), out var visible)
            ? visible
            : throw new InvalidOperationException(
                $"Classic INT actor visibility is not admitted: " +
                $"{observerHandle}->{targetHandle}.");
}

internal sealed class ClassicIntActorHandleTable
{
    private const int NullObjectHandle = 0;
    private readonly Dictionary<object, int> _handles =
        new(ReferenceEqualityComparer.Instance);

    internal int Register(object actor)
    {
        ArgumentNullException.ThrowIfNull(actor);
        if (_handles.TryGetValue(actor, out var handle))
            return handle;
        handle = checked(NullObjectHandle + _handles.Count + 1);
        _handles.Add(actor, handle);
        return handle;
    }

    internal int Require(object actor) =>
        _handles.TryGetValue(actor, out var handle)
            ? handle
            : throw new InvalidOperationException(
                "Classic INT live actor handle is not registered.");
}

internal interface IClassicIntObjectFactory
{
    int Create(ClassicIntObjectCreationRequest request);
    ClassicIntItemInstance? DescribeItem(int handle) => null;
}

// A transaction may provide placement, facing and equipment for actors
// it just created. These effects stay private until the entire event commits.
internal interface IClassicIntActorCreation : IClassicIntObjectFactory
{
    void Wield(int actor, int item, IReadOnlyList<ClassicIntInventoryEntry> inventory);
    /// <summary>Whether this owner arms new residents itself instead of the item ledger.</summary>
    bool OwnsEquipment => true;
    void Face(int actor, int rotation);
    int Place(int actor, int tile, int elevation, IReadOnlyDictionary<int, ClassicIntWorldObject> objects);
}

internal sealed record ClassicIntObjectHandleTable(
    IReadOnlyDictionary<ClassicIntObjectCreation, int> Handles) :
    IClassicIntObjectFactory
{
    internal IReadOnlyDictionary<ClassicIntObjectCreationRequest, int> Requests
    { get; init; } = new Dictionary<ClassicIntObjectCreationRequest, int>();

    public int Create(ClassicIntObjectCreationRequest request) =>
        Requests.TryGetValue(request, out var requestedHandle)
            ? requestedHandle
            : Handles.TryGetValue(request.Source, out var handle)
            ? handle
            : throw new InvalidOperationException(
                $"Classic INT object creation is not admitted: {request}.");
}

internal sealed record ClassicIntInventoryContract(
    string Identity,
    int CurrencyPid);

// Original neutral requests emitted by source INTs. The native owner validates
// and commits them with the containing script event, never from presentation.
internal sealed record ClassicIntAnimationCommand(int Command, int Parameter, int ObjectHandle = 0,
    bool SuppressedByCombat = false, int Delay = -1, string? Sound = null);

internal interface IClassicIntWorldObjectState
{
    bool? CombatActive => null;
    IReadOnlyList<ClassicIntAnimationCommand> AnimationCommands => [];

    bool ScriptOverrides { get; }
    IReadOnlyDictionary<int, ClassicIntDoorObjectState> Doors { get; }
    int? LightLevel { get; }
    IReadOnlyDictionary<int, ClassicIntCreatedObject> CreatedObjects { get; }
    IReadOnlyList<ClassicIntInventoryEntry> Inventory { get; }
    IReadOnlyDictionary<int, ClassicIntItemInstance> ItemInstances { get; }

    IReadOnlyDictionary<int, IReadOnlyDictionary<int, int>> HeldItems { get; }

    IReadOnlyDictionary<int, int> CurrencyGrants { get; }

    IReadOnlyList<int> Destroyed { get; }
    ClassicIntMapStartOverride? MapStartOverride { get; }
    IReadOnlyList<ClassicIntAttackRequest> AttackRequests { get; }
    IReadOnlyDictionary<int, ClassicIntWorldObject> Objects { get; }
    IReadOnlyList<ClassicIntMovement> Movements { get; }
    IReadOnlyList<ClassicIntTraitAssignment> TraitAssignments { get; }
    ClassicIntTimerState Timers { get; }
    bool DialogueSystemEntered { get; }
    ClassicIntDialogueStart? DialogueStart { get; }
    IReadOnlyList<ClassicIntDialogueReply> DialogueReplies { get; }
    IReadOnlyList<ClassicIntDialogueOption> DialogueOptions { get; }
    bool DialogueReady { get; }
    ClassicIntScriptEffects Effects => ClassicIntScriptEffects.Empty;
}

internal sealed record ClassicIntWorldObjectState(
    bool ScriptOverrides,
    IReadOnlyDictionary<int, ClassicIntDoorObjectState> Doors,
    int? LightLevel = null) :
    IClassicIntWorldObjectState
{
    public bool? CombatActive { get; init; }
    public IReadOnlyList<ClassicIntAnimationCommand> AnimationCommands { get; init; } = [];

    public IReadOnlyDictionary<int, ClassicIntCreatedObject> CreatedObjects
    { get; init; } = new Dictionary<int, ClassicIntCreatedObject>();

    public IReadOnlyList<ClassicIntInventoryEntry> Inventory
    { get; init; } = [];

    public IReadOnlyDictionary<int, ClassicIntItemInstance> ItemInstances
    { get; init; } = new Dictionary<int, ClassicIntItemInstance>();

    /// <summary>Live stacks this event touched, as whole items per owner. Owner zero holds items that left the world.</summary>
    public IReadOnlyDictionary<int, IReadOnlyDictionary<int, int>> HeldItems
    { get; init; } = new Dictionary<int, IReadOnlyDictionary<int, int>>();

    /// <summary>New currency by owner. It has no source object until the item ledger creates one.</summary>
    public IReadOnlyDictionary<int, int> CurrencyGrants
    { get; init; } = new Dictionary<int, int>();

    public IReadOnlyList<int> Destroyed { get; init; } = [];

    public ClassicIntMapStartOverride? MapStartOverride { get; init; }

    public IReadOnlyList<ClassicIntAttackRequest> AttackRequests
    { get; init; } = [];

    public IReadOnlyDictionary<int, ClassicIntWorldObject> Objects
    { get; init; } = new Dictionary<int, ClassicIntWorldObject>();

    public IReadOnlyList<ClassicIntMovement> Movements
    { get; init; } = [];

    public IReadOnlyList<ClassicIntTraitAssignment> TraitAssignments
    { get; init; } = [];

    public ClassicIntTimerState Timers
    { get; init; } = ClassicIntTimerState.Initial;

    public bool DialogueSystemEntered { get; init; }

    public ClassicIntDialogueStart? DialogueStart { get; init; }

    public IReadOnlyList<ClassicIntDialogueReply> DialogueReplies
    { get; init; } = [];

    public IReadOnlyList<ClassicIntDialogueOption> DialogueOptions
    { get; init; } = [];

    public bool DialogueReady { get; init; }

    public ClassicIntScriptEffects Effects { get; init; } = ClassicIntScriptEffects.Empty;

    internal static ClassicIntWorldObjectState Empty { get; } = new(
        false, new Dictionary<int, ClassicIntDoorObjectState>());

    internal object Save()
    {
        var baseline = new
        {
            ScriptOverrides,
            Doors = Doors.OrderBy(row => row.Key).Select(row => new
            {
                ObjectHandle = row.Key,
                row.Value.Open,
                row.Value.Locked,
            }).ToArray(),
            LightLevel,
            CreatedObjects = CreatedObjects.OrderBy(row => row.Key).Select(row => new
            {
                row.Value.ObjectHandle,
                row.Value.Source.Pid,
                row.Value.Source.Tile,
                row.Value.Source.Elevation,
                row.Value.Source.ScriptId,
            }).ToArray(),
            Inventory = Inventory.OrderBy(row => row.OwnerHandle)
            .ThenBy(row => row.ObjectHandle).ToArray(),
            MapStartOverride,
            AttackRequests,
            Objects = Objects.OrderBy(row => row.Key).Select(row => row.Value).ToArray(),
            Movements,
            TraitAssignments,
            Timers,
            DialogueSystemEntered,
            DialogueStart,
            DialogueReplies,
            DialogueOptions,
            DialogueReady,
        };
        // Keep existing campaign initialization identities byte-compatible
        // when no item-instance owner was bound in that source execution.
        if (ItemInstances.Count == 0 && AnimationCommands.Count == 0 && CombatActive is null) return baseline;
        var expanded = JsonSerializer.SerializeToNode(baseline)!.AsObject();
        if (CombatActive is not null) expanded.Add("CombatActive", JsonSerializer.SerializeToNode(CombatActive));
        if (AnimationCommands.Count != 0) expanded.Add("AnimationCommands", JsonSerializer.SerializeToNode(AnimationCommands));
        expanded["Inventory"] = JsonSerializer.SerializeToNode(Inventory);
        expanded.Add("ItemInstances", JsonSerializer.SerializeToNode(ItemInstances.OrderBy(row => row.Key)
            .Select(row => new { Handle = row.Key, Instance = row.Value }).ToArray()));
        return expanded;
    }

    internal static ClassicIntWorldObjectState Restore(JsonElement source)
    {
        var attackRequests = source.TryGetProperty("AttackRequests", out var attacks)
            ? attacks.EnumerateArray().Select(row =>
                new ClassicIntAttackRequest(
                    row.GetProperty("ActorHandle").GetInt32(),
                    row.GetProperty("TargetHandle").GetInt32(),
                    row.GetProperty("SourceArguments").EnumerateArray()
                        .Select(value => value.GetInt32()).ToArray())).ToArray()
            : [];
        if (attackRequests.Any(row =>
                row.SourceArguments.Count != ClassicIntProcedureVm.AttackArgumentCount))
            throw new InvalidOperationException(
                "Classic INT saved attack request is invalid.");
        var result = new ClassicIntWorldObjectState(
            source.GetProperty("ScriptOverrides").GetBoolean(),
            source.GetProperty("Doors").EnumerateArray().ToDictionary(
            row => row.GetProperty("ObjectHandle").GetInt32(),
            row => new ClassicIntDoorObjectState(
                row.GetProperty("Open").GetBoolean(),
                row.GetProperty("Locked").GetBoolean())),
            source.TryGetProperty("LightLevel", out var lightLevel) &&
            lightLevel.ValueKind != JsonValueKind.Null
                ? lightLevel.GetInt32()
                : null);
        var restored = result with
        {
            CombatActive = source.TryGetProperty("CombatActive", out var combat) && combat.ValueKind != JsonValueKind.Null ? combat.GetBoolean() : null,
            AnimationCommands = source.TryGetProperty("AnimationCommands", out var animations)
                ? animations.Deserialize<ClassicIntAnimationCommand[]>() ?? throw new InvalidOperationException("Missing saved animation commands.") : [],
            ItemInstances = source.TryGetProperty("ItemInstances", out var instances)
                ? instances.EnumerateArray().ToDictionary(row => row.GetProperty("Handle").GetInt32(),
                    row => row.GetProperty("Instance").Deserialize<ClassicIntItemInstance>() ?? throw new InvalidOperationException("Missing saved item instance."))
                : new Dictionary<int, ClassicIntItemInstance>(),
            CreatedObjects = source.TryGetProperty("CreatedObjects", out var objects)
                ? objects.EnumerateArray().ToDictionary(
                    row => row.GetProperty("ObjectHandle").GetInt32(),
                    row => new ClassicIntCreatedObject(
                        row.GetProperty("ObjectHandle").GetInt32(),
                        new ClassicIntObjectCreation(
                            row.GetProperty("Pid").GetInt32(),
                            row.GetProperty("Tile").GetInt32(),
                            row.GetProperty("Elevation").GetInt32(),
                            row.GetProperty("ScriptId").GetInt32())))
                : new Dictionary<int, ClassicIntCreatedObject>(),
            Inventory = source.TryGetProperty("Inventory", out var inventory)
                ? inventory.EnumerateArray().Select(row =>
                    new ClassicIntInventoryEntry(
                        row.GetProperty("OwnerHandle").GetInt32(),
                        row.GetProperty("ObjectHandle").GetInt32(),
                        row.GetProperty("Quantity").GetInt32())).ToArray()
                : [],
            MapStartOverride = source.TryGetProperty(
                    "MapStartOverride", out var mapStart) &&
                mapStart.ValueKind != JsonValueKind.Null
                    ? new ClassicIntMapStartOverride(
                        mapStart.GetProperty("TileX").GetInt32(),
                        mapStart.GetProperty("TileY").GetInt32(),
                        mapStart.GetProperty("Elevation").GetInt32(),
                        mapStart.GetProperty("Rotation").GetInt32())
                    : null,
            AttackRequests = attackRequests,
            Objects = source.TryGetProperty("Objects", out var worldObjects)
                ? worldObjects.EnumerateArray().ToDictionary(
                    row => row.GetProperty("Handle").GetInt32(),
                    row => new ClassicIntWorldObject(
                        row.GetProperty("Handle").GetInt32(),
                        row.GetProperty("Pid").ValueKind == JsonValueKind.Null
                            ? null
                            : row.GetProperty("Pid").GetInt32(),
                        row.GetProperty("Tile").GetInt32(),
                        row.GetProperty("Elevation").GetInt32(),
                        row.GetProperty("Visible").GetBoolean()))
                : new Dictionary<int, ClassicIntWorldObject>(),
            Movements = source.TryGetProperty("Movements", out var movements)
                ? movements.Deserialize<ClassicIntMovement[]>() ?? []
                : [],
            TraitAssignments = source.TryGetProperty(
                    "TraitAssignments", out var traitAssignments)
                ? traitAssignments.Deserialize<ClassicIntTraitAssignment[]>() ?? []
                : [],
            Timers = source.TryGetProperty("Timers", out var timers)
                ? timers.Deserialize<ClassicIntTimerState>() ??
                    throw new InvalidOperationException(
                        "Classic INT saved timer state is invalid.")
                : ClassicIntTimerState.Initial,
            DialogueSystemEntered = source.TryGetProperty(
                "DialogueSystemEntered", out var entered) && entered.GetBoolean(),
            DialogueStart = source.TryGetProperty("DialogueStart", out var dialogueStart) &&
                dialogueStart.ValueKind != JsonValueKind.Null
                    ? dialogueStart.Deserialize<ClassicIntDialogueStart>()
                    : null,
            DialogueReplies = source.TryGetProperty(
                    "DialogueReplies", out var dialogueReplies)
                ? dialogueReplies.Deserialize<ClassicIntDialogueReply[]>() ?? []
                : [],
            DialogueOptions = source.TryGetProperty(
                    "DialogueOptions", out var dialogueOptions)
                ? dialogueOptions.Deserialize<ClassicIntDialogueOption[]>() ?? []
                : [],
            DialogueReady = source.TryGetProperty(
                "DialogueReady", out var dialogueReady) && dialogueReady.GetBoolean(),
        };
        restored.Timers.Validate();
        foreach (var (handle, instance) in restored.ItemInstances)
        {
            instance.Validate();
            if (!restored.Objects.TryGetValue(handle, out var owner) || owner.Pid != instance.Pid ||
                restored.Inventory.Count(row => row.OwnerHandle == handle) != instance.Data[0])
                throw new InvalidOperationException("Saved item-instance ownership is invalid.");
        }
        if (restored.Objects.Any(row => row.Key == 0 || row.Key != row.Value.Handle) ||
            restored.Movements.Any(row =>
                !restored.Objects.ContainsKey(row.ObjectHandle)) ||
            restored.Inventory.Any(row =>
                row.Quantity <= 0 ||
                !restored.Objects.ContainsKey(row.OwnerHandle) ||
                !restored.Objects.ContainsKey(row.ObjectHandle)) ||
            restored.Inventory.Select(row => row.ObjectHandle).Distinct().Count() !=
                restored.Inventory.Count ||
            restored.TraitAssignments.Any(row =>
                !restored.Objects.ContainsKey(row.ObjectHandle)) ||
            restored.TraitAssignments.Select(row =>
                    (row.ObjectHandle, row.TraitType, row.Trait)).Distinct().Count() !=
                restored.TraitAssignments.Count ||
            restored.DialogueStart is { } savedDialogue &&
                !restored.Objects.ContainsKey(savedDialogue.ObjectHandle) ||
            restored.DialogueReplies.Any(row =>
                row.MessageList < 0 || row.MessageId < 0) ||
            restored.DialogueOptions.Any(row =>
                row.MessageList < 0 || row.MessageId < 0 ||
                row.TargetProcedureIndex < 0) ||
            restored.DialogueReady &&
                (restored.DialogueStart is null ||
                    restored.DialogueReplies.Count == 0))
            throw new InvalidOperationException(
                "Classic INT saved world object state is invalid.");
        return restored;
    }
}

internal sealed record ClassicIntProcedureState(
    IReadOnlyDictionary<int, int> ProgramVariables,
    IReadOnlyDictionary<int, int> LocalVariables,
    IReadOnlyDictionary<int, int> ScriptLocalVariables,
    IReadOnlyDictionary<int, int> MapVariables,
    IReadOnlyDictionary<int, int> GlobalVariables,
    IReadOnlyList<int> ValueStack,
    ClassicRetailRandomLifecycleState? RandomState)
{
    internal object Save() => this;

    internal static ClassicIntProcedureState Restore(
        JsonElement source,
        ClassicRetailRandomContract randomContract)
    {
        var result = source.Deserialize<ClassicIntProcedureState>() ??
            throw new InvalidOperationException(
                "Classic INT procedure save state is invalid.");
        if (result.ProgramVariables is null || result.LocalVariables is null ||
            result.ScriptLocalVariables is null || result.MapVariables is null ||
            result.GlobalVariables is null || result.ValueStack is null ||
            result.RandomState is null ||
            result.ScriptLocalVariables.Keys.Any(index => index < 0))
            throw new InvalidOperationException(
                "Classic INT procedure save state is invalid.");
        result.RandomState.Validate(randomContract);
        return result;
    }
}

// Private interpreter frames. Only used while a conversation owns the
// player's input. The dialogue UI never supplies an instruction address.
internal sealed record ClassicIntDialogueFrame(ClassicIntProgram Program, string Entry, ClassicIntProcedure Procedure,
    int Offset, int ReturnValue, int? GlobalBase, int[] Values, int[] Addresses, int[] Bases, Dictionary<int, ClassicIntText> Strings,
    (int Offset, ClassicIntProcedure Procedure, int BaseDepth, int AddressDepth)[] Calls);

internal sealed record ClassicIntProcedureResult(
    ClassicIntProcedureState State,
    int ExecutedInstructions,
    int ReturnValue,
    IReadOnlyList<ClassicIntMessageEffect> MessageEffects,
    IReadOnlyList<string> SoundEffects,
    ClassicIntWorldObjectState WorldObjects)
{
    internal IReadOnlyDictionary<string, int> ExternalVariables { get; init; } = new Dictionary<string, int>();
    internal IReadOnlyDictionary<string, string> ExternalOwners { get; init; } = new Dictionary<string, string>();
    internal int ModuleInitializationInstructions { get; init; }
    internal ClassicIntDialogueFrame? DialogueFrame { get; init; }
}

internal sealed record ClassicIntMessageEffect(
    int MessageList,
    int MessageId,
    int MessageHandle,
    int? ObjectHandle,
    int? Color)
{
    internal string? Text { get; init; }
    /// <summary>The message lines a text was put together from.</summary>
    internal int[] Lines { get; init; } = [];
}

internal static class ClassicIntProcedureVm
{
    private const ushort Jump = 0x8004;
    private const ushort Call = 0x8005;
    private const ushort AToData = 0x800C;
    private const ushort DataToA = 0x800D;
    private const ushort SwapReturn = 0x8019;
    private const ushort PopOpcode = 0x801A;
    private const ushort Return = 0x801C;
    private const ushort FetchProgram = 0x8012;
    private const ushort StoreProgram = 0x8013;
    private const ushort FetchExternal = 0x8014;
    private const ushort StoreExternal = 0x8015;
    private const ushort PushBase = 0x802B;
    private const ushort PopBase = 0x8029;
    private const ushort PopToBase = 0x802A;
    private const ushort Branch = 0x802F;
    private const ushort StoreLocal = 0x8031;
    private const ushort FetchLocal = 0x8032;
    private const ushort Equal = 0x8033;
    private const ushort NotEqual = 0x8034;
    private const ushort LessThanOrEqual = 0x8035;
    private const ushort GreaterThanOrEqual = 0x8036;
    private const ushort LessThan = 0x8037;
    private const ushort GreaterThan = 0x8038;
    private const ushort Add = 0x8039;
    private const ushort Subtract = 0x803A;
    private const ushort Multiply = 0x803B;
    private const ushort Divide = 0x803C;
    private const ushort Modulo = 0x803D;
    private const ushort And = 0x803E;
    private const ushort Or = 0x803F;
    private const ushort BitwiseAnd = 0x8040;
    private const ushort Not = 0x8045;
    private const ushort Negate = 0x8046;
    private const ushort Random = 0x80B4;
    private const ushort TileContainsPidObject = 0x80A7;
    private const ushort MoveTo = 0x80B6;
    private const ushort CreateObject = 0x80B7;
    private const ushort OverrideMapStart = 0x80A9;
    private const ushort HasSkill = 0x80AA;
    private const ushort DisplayMessage = 0x80B8;
    private const ushort ScriptOverrides = 0x80B9;
    private const ushort TileContainsObjectPid = 0x80BB;
    private const ushort SelfObject = 0x80BC;
    private const ushort SourceObject = 0x80BD;
    private const ushort DudeObject = 0x80BF;
    private const ushort ScriptLocal = 0x80C1;
    private const ushort SetScriptLocal = 0x80C2;
    private const ushort MapVariable = 0x80C3;
    private const ushort SetMapVariable = 0x80C4;
    private const ushort GlobalVariable = 0x80C5;
    private const ushort SetGlobalVariable = 0x80C6;
    private const ushort ScriptAction = 0x80C7;
    private const ushort AnimateMoveObjectToTile = 0x80CE;
    private const ushort Attack = 0x80D0;
    private const ushort TileDistanceObjects = 0x80D3;
    private const ushort TileInDirection = 0x80D5;
    private const ushort TileNumber = 0x80D4;
    private const ushort ObjectCanSeeObject = 0x80DC;
    private const ushort SetObjectVisibility = 0x80E3;
    private const ushort ObjectItemSubtype = 0x80C9;
    private const ushort CritterStat = 0x80CA;
    private const ushort CritterInventoryObject = 0x8106;
    private const ushort Metarule = 0x810B;
    private const ushort MessageString = 0x8105;
    private const ushort AddMultipleToInventory = 0x8116;
    private const ushort AddToInventory = 0x80D8;
    private const ushort GetMonth = 0x8118;
    private const ushort FloatMessage = 0x810A;
    private const ushort PlaySound = 0x80A3;
    private const ushort ObjectName = 0x80A4;
    private const ushort ObjectArt = 0x8149;
    private const ushort HasTrait = 0x80F3;
    private const ushort SetLightLevel = 0x80E9;
    private const ushort GameTime = 0x80EA;
    private const ushort ObjectElevation = 0x80EC;
    private const ushort CritterState = 0x80FB;
    private const ushort GameTimeHour = 0x80F6;
    private const ushort AddTimerEvent = 0x80F0;
    private const ushort RemoveTimerEvent = 0x80F1;
    private const ushort UseObject = 0x80DB;
    private const ushort GameTicks = 0x80F2;
    private const ushort FixedParameter = 0x80F7;
    private const ushort DialogueSystemEnter = 0x80F9;
    private const ushort ObjectPid = 0x8100;
    private const ushort PrototypeData = 0x8104;
    private const ushort CurrentMapIndex = 0x8101;
    private const ushort CritterAddTrait = 0x8102;
    private const ushort DoorLock = 0x812E;
    private const ushort DoorIsLocked = 0x812D;
    private const ushort DoorUnlock = 0x812F;
    private const ushort DoorIsOpen = 0x8130;
    private const ushort DoorOpen = 0x8131;
    private const ushort DoorClose = 0x8132;
    private const ushort StartGameDialogue = 0x80DE;
    private const ushort EndDialogue = 0x80DF;
    private const ushort GsayStart = 0x811C;
    private const ushort GsayEnd = 0x811D;
    private const ushort GsayReply = 0x811E;
    private const ushort GsayMessage = 0x8120;
    private const ushort GiqOption = 0x8121;
    private const int CurrencyPid = 41;
    private const ushort ItemCapsTotal = 0x8138;
    private const ushort ItemCapsAdjust = 0x8139;
    private const ushort DebugMessage = 0x8154;
    private const ushort DifficultyLevel = 0x812A;
    private const ushort PartyMemberObject = 0x814B;
    private const ushort CombatDifficulty = 0x814F;
    private const ushort SfallArrayLength = 0x8231;
    private const ushort PushInteger = 0xC001;
    private const ushort PushReference = 0x9001;
    internal const int AttackArgumentCount = 7;

    internal static ClassicIntProgram Parse(JsonElement inventory, string identity)
    {
        if (string.IsNullOrWhiteSpace(identity))
            throw new InvalidOperationException("Classic INT program identity is empty.");
        var procedures = new Dictionary<string, ClassicIntProcedure>();
        var instructions = new Dictionary<int, ClassicIntInstruction>();
        foreach (var row in inventory.GetProperty("procedures").EnumerateArray())
        {
            var name = row.GetProperty("name").GetString();
            if (string.IsNullOrWhiteSpace(name))
                throw new InvalidOperationException("Classic INT procedure name is empty.");
            var code = row.GetProperty("instructions").EnumerateArray().Select(item =>
            {
                var opcodeText = item.GetProperty("opcode").GetString();
                if (!ushort.TryParse(
                        opcodeText,
                        NumberStyles.AllowHexSpecifier,
                        CultureInfo.InvariantCulture,
                        out var opcode))
                    throw new InvalidOperationException(
                        $"Classic INT opcode is invalid: {identity}:{name}.");
                var operandElement = item.GetProperty("operand");
                return new ClassicIntInstruction(
                    item.GetProperty("offset").GetInt32(),
                    opcode,
                    operandElement.ValueKind == JsonValueKind.Null
                        ? null
                        : operandElement.GetInt32());
            }).ToArray();
            if (code.Length == 0 || code[0].Offset != row.GetProperty("bodyOffset").GetInt32() ||
                !procedures.TryAdd(name, new ClassicIntProcedure(
                    name,
                    code[0].Offset,
                    row.GetProperty("canonicalEpilogueOffset").ValueKind ==
                        JsonValueKind.Null
                        ? null
                        : row.GetProperty("canonicalEpilogueOffset").GetInt32(),
                    code)))
                throw new InvalidOperationException(
                    $"Classic INT procedure inventory is invalid: {identity}:{name}.");
            foreach (var instruction in code)
                if (!instructions.TryAdd(instruction.Offset, instruction) &&
                    instructions[instruction.Offset] != instruction)
                    throw new InvalidOperationException(
                        $"Classic INT instruction offset is duplicated: {identity}:" +
                        $"0x{instruction.Offset:x}.");
        }
        return new ClassicIntProgram(
            identity,
            procedures.Values.ToArray(),
            procedures,
            instructions,
            ParseReferences(inventory, "identifierReferences", identity),
            ParseReferences(inventory, "stringReferences", identity));
    }

    internal static ClassicIntProcedureResult Execute(
        ClassicIntProgram program,
        string procedure,
        ClassicIntProcedureState source,
        ClassicIntExpressionContext game,
        IClassicIntWorldObjectState sourceWorldObjects,
        ClassicRetailRandomContract? randomContract,
        int instructionBudget,
        bool initializeModule = false, bool yieldDialogue = false, ClassicIntDialogueFrame? resume = null)
    {
        if (!program.Procedures.TryGetValue(procedure, out var entry) || entry.ArgumentCount != 0 ||
            instructionBudget <= 0)
            throw new InvalidOperationException(
                $"Classic INT procedure dispatch is invalid: {program.Identity}:{procedure}.");
        var explorer = ClassicIntExplorer.Current;
        var programVariables = new Dictionary<int, int>(source.ProgramVariables);
        var locals = new Dictionary<int, int>(source.LocalVariables);
        var scriptLocals = new Dictionary<int, int>(source.ScriptLocalVariables);
        var mapVariables = new Dictionary<int, int>(source.MapVariables);
        var globals = new Dictionary<int, int>(source.GlobalVariables);
        var externalVariables = new Dictionary<string, int>(game.ExternalVariables, StringComparer.Ordinal);
        var externalOwners = new Dictionary<string, string>(game.ExternalOwners ?? new Dictionary<string, string>(), StringComparer.Ordinal);
        var stack = source.ValueStack.ToList();
        var addressStack = new Stack<int>();
        var bases = new Stack<int>();
        var calls = new Stack<(int Offset, ClassicIntProcedure Procedure, int BaseDepth, int AddressDepth)>();
        var random = source.RandomState;
        var messageEffects = new List<ClassicIntMessageEffect>();
        var soundEffects = new List<string>();
        var doors = new Dictionary<int, ClassicIntDoorObjectState>(
            sourceWorldObjects.Doors);
        var combatActive = sourceWorldObjects.CombatActive;
        var animationCommands = sourceWorldObjects.AnimationCommands.ToList();
        var scriptOverrides = sourceWorldObjects.ScriptOverrides;
        var lightLevel = sourceWorldObjects.LightLevel;
        var createdObjects = new Dictionary<int, ClassicIntCreatedObject>(
            sourceWorldObjects.CreatedObjects);
        var inventory = sourceWorldObjects.Inventory.ToList();
        var itemInstances = new Dictionary<int, ClassicIntItemInstance>(sourceWorldObjects.ItemInstances);
        var heldItems = sourceWorldObjects.HeldItems.ToDictionary(row => row.Key, row => new Dictionary<int, int>(row.Value));
        var currencyGrants = new Dictionary<int, int>(sourceWorldObjects.CurrencyGrants);
        var destroyed = sourceWorldObjects.Destroyed.ToList();
        var mapStartOverride = sourceWorldObjects.MapStartOverride;
        var attackRequests = sourceWorldObjects.AttackRequests.ToList();
        var objects = new Dictionary<int, ClassicIntWorldObject>(
            sourceWorldObjects.Objects);
        var movements = sourceWorldObjects.Movements.ToList();
        var traitAssignments = sourceWorldObjects.TraitAssignments.ToDictionary(
            row => (row.ObjectHandle, row.TraitType, row.Trait));
        var timers = sourceWorldObjects.Timers;
        timers.Validate();
        var dialogueSystemEntered = sourceWorldObjects.DialogueSystemEntered;
        var dialogueStart = sourceWorldObjects.DialogueStart;
        var dialogueReplies = sourceWorldObjects.DialogueReplies.ToList();
        var dialogueOptions = sourceWorldObjects.DialogueOptions.ToList();
        var dialogueReady = sourceWorldObjects.DialogueReady;
        var effects = sourceWorldObjects.Effects;
        var returnValue = 0;
        var initializing = initializeModule && program.ModuleInitializer is not null;
        if (initializeModule && (procedure != program.StartupProcedure || source.ValueStack.Count != 0))
            throw new InvalidOperationException("Module initialization requires its startup procedure and an empty value stack.");
        var strings = new Dictionary<int, ClassicIntText>(resume?.Strings ?? []);
        var fractions = new Dictionary<int, double>();
        var current = initializing ? program.ModuleInitializer! : entry;
        var offset = current.BodyOffset;
        int? globalBase = null;
        var pendingArguments = 0;
        if (resume is not null)
        {
            if (!yieldDialogue || initializeModule || !ReferenceEquals(program, resume.Program) ||
                procedure != resume.Entry || stack.Count != 0 || dialogueStart is null || !dialogueReady)
                throw new InvalidDataException("Invalid dialogue continuation owner.");
            stack.AddRange(resume.Values);
            foreach (var value in resume.Addresses) addressStack.Push(value);
            foreach (var value in resume.Bases) bases.Push(value);
            foreach (var value in resume.Calls) calls.Push(value);
            offset = resume.Offset;
            current = resume.Procedure;
            globalBase = resume.GlobalBase;
            returnValue = resume.ReturnValue;
        }
        var executed = 0;
        var initializerInstructions = 0;
        while (true)
        {
            if (current.CanonicalEpilogueOffset == offset)
            {
                var epilogueLength = ValidateCanonicalEpilogue(
                    program, procedure, current, offset);
                if (executed + epilogueLength > instructionBudget)
                    throw Failure(program, procedure, offset, "instruction-budget");
                executed += epilogueLength;
                returnValue = current.Instructions
                    .Single(row => row.Offset == offset).Operand!.Value;
                if (bases.Count != 0)
                {
                    var valueBase = bases.Pop();
                    if (stack.Count > valueBase)
                        stack.RemoveRange(valueBase, stack.Count - valueBase);
                }
                if (calls.Count == 0)
                    return Result();
                var frame = calls.Pop();
                stack.Add(returnValue);
                offset = frame.Offset;
                current = frame.Procedure;
                continue;
            }
            if (++executed > instructionBudget ||
                !program.Instructions.TryGetValue(offset, out var instruction) ||
                !current.Contains(offset))
                throw Failure(program, procedure, offset, "instruction-budget-or-target");
            explorer?.Visit(program.Identity, offset);
            var next = NextOffset(current, instruction.Offset);
            // The original reports a command given no object and carries on with a fixed answer.
            // A name kept for something that has since left the world is treated the same way.
            if (Objectless.TryGetValue(instruction.Opcode, out var absent) && stack.Count >= absent.Arguments && absent.Objects.Any(depth => Gone(stack[^(depth + 1)])))
            {
                stack.RemoveRange(stack.Count - absent.Arguments, absent.Arguments);
                if (instruction.Opcode == CritterAddTrait ? !game.VoidCritterAddTrait : absent.Answer is not null) stack.Add(absent.Answer ?? -1);
                offset = next;
                continue;
            }
            // Without an open conversation there is nowhere to say anything, so the original says nothing.
            if (dialogueStart is null && Unspoken.TryGetValue(instruction.Opcode, out var words) && stack.Count >= words)
            {
                stack.RemoveRange(stack.Count - words, words);
                offset = next;
                continue;
            }
            switch (instruction.Opcode)
            {
                case 0x802c:
                    if (!initializing || globalBase is not null)
                        throw Failure(program, procedure, offset, "global-frame-lifecycle");
                    globalBase = stack.Count;
                    break;
                case 0x8003:
                    // Execution is synchronous and unpublished until the entire
                    // event succeeds. Ending critical execution does not exit it.
                    if (!initializing) throw Failure(program, procedure, offset, "critical-section-owner");
                    break;
                case PushInteger:
                    stack.Add(instruction.Operand ?? throw Failure(
                        program, procedure, offset, "missing-integer-operand"));
                    break;
                case PushReference:
                    stack.Add(instruction.Operand ?? throw Failure(
                        program, procedure, offset, "missing-reference-operand"));
                    break;
                case PushBase:
                    // Arguments are the first locals of the called frame.
                    if (stack.Count < pendingArguments)
                        throw Failure(program, procedure, offset, "call-arguments");
                    bases.Push(stack.Count - pendingArguments);
                    pendingArguments = 0;
                    break;
                case PopOpcode:
                    Pop(stack, program, procedure, offset);
                    break;
                case DataToA:
                    addressStack.Push(Pop(stack, program, procedure, offset));
                    break;
                case SwapReturn:
                    {
                        // An explicit return can occur in any branch, before
                        // the trailing compiler-generated return-zero block.
                        // We hold return addresses in calls instead of on A.
                        // Accept only an entire value-return sequence, including
                        // its matching base, and leave caller data intact.
                        var unwind = current.Instructions.Where(row => row.Offset >= offset - 2)
                            .Take(6).ToArray();
                        var parentBases = calls.Count > 0 ? calls.Peek().BaseDepth : 0;
                        var parentAddresses = calls.Count > 0 ? calls.Peek().AddressDepth : 0;
                        if (initializing && calls.Count == 0 ||
                            !unwind.Select(row => row.Opcode).SequenceEqual(new ushort[]
                            { DataToA, SwapReturn, PopToBase, PopBase, AToData, Return }) ||
                            unwind.Where((row, index) => row.Offset != offset - 2 + index * 2).Any() ||
                            bases.Count != parentBases + 1 || addressStack.Count != parentAddresses + 1 ||
                            stack.Count < bases.Peek())
                            throw Failure(program, procedure, offset, "value-return-abi");
                        if (executed > instructionBudget - 4)
                            throw Failure(program, procedure, offset, "instruction-budget");
                        executed += 4;
                        returnValue = addressStack.Pop();
                        var start = bases.Pop();
                        stack.RemoveRange(start, stack.Count - start);
                        if (calls.Count == 0) return Result();
                        var caller = calls.Pop();
                        stack.Add(returnValue);
                        next = caller.Offset;
                        current = caller.Procedure;
                        break;
                    }
                case AToData:
                    if (!addressStack.TryPop(out var addressValue))
                        throw Failure(program, procedure, offset,
                            "address-stack-underflow");
                    stack.Add(addressValue);
                    break;
                case FetchProgram:
                    if (initializing)
                    {
                        var index = Pop(stack, program, procedure, offset);
                        stack.Add(stack[GlobalIndex(index)]);
                    }
                    else stack.Add(ReadOrInitialize(
                        programVariables,
                        Pop(stack, program, procedure, offset),
                        program, procedure, offset, "program-variable"));
                    break;
                case StoreProgram:
                    if (initializing)
                    {
                        var index = Pop(stack, program, procedure, offset);
                        var value = Pop(stack, program, procedure, offset);
                        stack[GlobalIndex(index)] = value;
                    }
                    else Store(programVariables, stack, program, procedure, offset, true);
                    break;
                case 0x8016:
                    {
                        var reference = Pop(stack, program, procedure, offset);
                        var name = Read(program.IdentifierReferences, reference, program, procedure, offset, "identifier-reference");
                        var existing = externalVariables.Keys.SingleOrDefault(key => ClassicIntExportNames.Equal(key, name));
                        if (existing is not null && externalOwners.TryGetValue(existing, out var owner) &&
                            !ClassicIntExportNames.Equal(owner, program.Identity))
                            throw Failure(program, procedure, offset, "external-variable-owner-conflict");
                        var key = existing ?? name;
                        externalVariables[key] = 0;
                        externalOwners[key] = program.Identity;
                        break;
                    }
                case FetchExternal:
                    {
                        var reference = Pop(stack, program, procedure, offset);
                        var name = ExternalName(Read(program.IdentifierReferences, reference,
                            program, procedure, offset, "identifier-reference"));
                        // Another map's program may own this name; here it holds nothing until this map sets it.
                        stack.Add(!externalVariables.ContainsKey(name) && game.DeclaredElsewhere?.Invoke(name) == true ? 0
                            : Read(externalVariables, name, program, procedure, offset, "external-variable"));
                        break;
                    }
                case StoreExternal:
                    {
                        var reference = Pop(stack, program, procedure, offset);
                        var name = ExternalName(Read(program.IdentifierReferences, reference, program, procedure, offset, "identifier-reference"));
                        if (!externalVariables.ContainsKey(name) && game.DeclaredElsewhere?.Invoke(name) != true)
                            throw Failure(program, procedure, offset, "undeclared-external-variable:" + name);
                        externalVariables[name] = Pop(stack, program, procedure, offset);
                        break;
                    }
                case ScriptAction:
                    stack.Add(game.ScriptAction ?? throw Failure(program, procedure, offset, "missing-script-action"));
                    break;
                case FetchLocal:
                    {
                        var index = Pop(stack, program, procedure, offset);
                        // Source procedures reserve and initialize their locals
                        // on the value stack above the frame base. The keyed
                        // table is only the storage of a frameless fragment.
                        if (bases.Count == 0)
                            stack.Add(ReadOrInitialize(locals, index, program, procedure, offset, "procedure-local"));
                        else
                        {
                            stack.Add(stack[LocalIndex(index)]);
                            locals.TryAdd(index, 0);
                        }
                        break;
                    }
                case StoreLocal:
                    if (bases.Count == 0) Store(locals, stack, program, procedure, offset, true);
                    else
                    {
                        var index = Pop(stack, program, procedure, offset);
                        var value = Pop(stack, program, procedure, offset);
                        stack[LocalIndex(index)] = value;
                        locals[index] = value; // last written values, for the retained event record
                    }
                    break;
                case ScriptLocal:
                    {
                        var variableIndex = Pop(stack, program, procedure, offset);
                        if (variableIndex < 0)
                            throw Failure(program, procedure, offset,
                                "script-local-index");
                        if (!scriptLocals.TryGetValue(variableIndex, out var value))
                        {
                            value = 0;
                            scriptLocals.Add(variableIndex, value);
                        }
                        stack.Add(value);
                        break;
                    }
                case SetScriptLocal:
                    Store(scriptLocals, stack, program, procedure, offset, false);
                    break;
                case MapVariable:
                    // A variable the map never declared reads as zero.
                    stack.Add(mapVariables.GetValueOrDefault(Pop(stack, program, procedure, offset)));
                    break;
                case SetMapVariable:
                    Store(mapVariables, stack, program, procedure, offset, false);
                    break;
                case GlobalVariable:
                    // A campaign variable that does not exist reads as nothing and is never written.
                    stack.Add(globals.GetValueOrDefault(Pop(stack, program, procedure, offset)));
                    break;
                case SetGlobalVariable:
                    if (stack.Count < 2 || globals.ContainsKey(stack[^2])) Store(globals, stack, program, procedure, offset, false);
                    else stack.RemoveRange(stack.Count - 2, 2);
                    break;
                case DudeObject:
                    stack.Add(game.DudeObject);
                    break;
                case SelfObject:
                    stack.Add(game.SelfObject);
                    break;
                case SourceObject:
                    stack.Add(game.SourceObject ?? throw Failure(
                        program, procedure, offset, "missing-source-object"));
                    break;
                case ObjectCanSeeObject:
                    {
                        var target = Pop(stack, program, procedure, offset);
                        var observer = Pop(stack, program, procedure, offset);
                        var queries = game.ActorQueries ?? throw Failure(
                            program, procedure, offset, "missing-actor-queries");
                        stack.Add(Bool(queries.CanSee(observer, target)));
                        break;
                    }
                case CombatDifficulty:
                    stack.Add(game.CombatDifficulty ?? throw Failure(
                        program, procedure, offset, "missing-combat-difficulty"));
                    break;
                case DifficultyLevel:
                    stack.Add(game.DifficultyLevel ?? throw Failure(
                        program, procedure, offset, "missing-difficulty-level"));
                    break;
                case CritterInventoryObject:
                    {
                        var slot = Pop(stack, program, procedure, offset);
                        var owner = Pop(stack, program, procedure, offset);
                        // Only characters wear and wield anything.
                        if (WorldObject(owner).Pid >> 24 != 1)
                        {
                            stack.Add(0);
                            break;
                        }
                        var equipment = game.Equipment ?? throw Failure(program, procedure, offset, "missing-equipment-view");
                        var item = equipment.ReadSlot(owner, slot);
                        if (item != 0 && slot is >= 0 and <= 2 && WorldObject(item).Pid is not (>= 0 and < 0x01000000))
                            throw Failure(program, procedure, offset, "equipped-object-not-item");
                        stack.Add(item);
                        break;
                    }
                case ObjectItemSubtype:
                    {
                        var item = Pop(stack, program, procedure, offset);
                        if (item == 0)
                        {
                            stack.Add(-1);
                            break;
                        }
                        if (WorldObject(item).Pid is not { } pid || pid >> 24 != 0)
                            throw Failure(program, procedure, offset, "item-subtype-requires-item");
                        var equipment = game.Equipment ?? throw Failure(program, procedure, offset, "missing-equipment-view");
                        stack.Add(equipment.ItemSubtype(pid));
                        break;
                    }
                case 0x80cf: // tile_in_tile_rect(upper left, upper right, lower left, lower right, tile)
                    {
                        var tile = Pop(stack, program, procedure, offset);
                        var last = Pop(stack, program, procedure, offset);
                        _ = Pop(stack, program, procedure, offset);
                        _ = Pop(stack, program, procedure, offset);
                        var first = Pop(stack, program, procedure, offset);
                        // The corners follow the tile grid, whose columns count
                        // from the right. Opposite corners bound the area.
                        bool Between(int value, int one, int other) => value >= Math.Min(one, other) && value <= Math.Max(one, other);
                        stack.Add(Bool(tile >= 0 && Between(tile % 200, first % 200, last % 200) && Between(tile / 200, first / 200, last / 200)));
                        break;
                    }
                case 0x8127: // critter_injure(object, injuries)
                    {
                        var change = Pop(stack, program, procedure, offset);
                        var handle = Pop(stack, program, procedure, offset);
                        if (WorldObject(handle).Pid >> 24 != 1)
                            throw Failure(program, procedure, offset, "unbound-injury-owner");
                        if ((change & ~(ClassicIntInjury.Mask | ClassicIntInjury.Heal)) != 0)
                            throw Failure(program, procedure, offset, $"unsupported-injury-{change:x}");
                        var injuries = change & ClassicIntInjury.Mask;
                        if (handle == game.DudeObject)
                        {
                            var (hurt, healed) = effects.PlayerInjuries;
                            effects = effects with
                            {
                                PlayerInjuries = (change & ClassicIntInjury.Heal) != 0 ? (hurt & ~injuries, healed | injuries) : (hurt | injuries, healed & ~injuries)
                            };
                            break;
                        }
                        var suffered = traitAssignments.TryGetValue((handle, 1, ClassicIntInjury.Trait), out var pending) ? pending.Amount
                            : game.Traits?.GetValueOrDefault((1, handle, ClassicIntInjury.Trait)) ?? 0;
                        traitAssignments[(handle, 1, ClassicIntInjury.Trait)] = new(handle, 1, ClassicIntInjury.Trait,
                            (change & ClassicIntInjury.Heal) != 0 ? suffered & ~injuries : suffered | injuries);
                        break;
                    }
                case 0x80c8: // obj_type(object): item, critter, scenery, wall, tile or misc
                    {
                        var handle = Pop(stack, program, procedure, offset);
                        stack.Add(handle == 0 ? -1 : WorldObject(handle).Pid is >= 0 and { } pid ? pid >> 24
                            : throw Failure(program, procedure, offset, "object-has-no-type"));
                        break;
                    }
                case 0x80ba: // obj_is_carrying_obj_pid(owner, pid)
                    {
                        var pid = Pop(stack, program, procedure, offset);
                        var owner = Pop(stack, program, procedure, offset);
                        // Money handed over earlier in the same event is already theirs.
                        stack.Add(owner == 0 ? 0 : checked(CarriedBy(owner, pid).Sum(row => row.Quantity) + (pid == CurrencyPid ? currencyGrants.GetValueOrDefault(owner) : 0)));
                        break;
                    }
                case 0x810d: // obj_carrying_pid_obj(owner, pid)
                    {
                        var pid = Pop(stack, program, procedure, offset);
                        var owner = Pop(stack, program, procedure, offset);
                        stack.Add(owner == 0 ? 0 : CarriedBy(owner, pid).Select(row => row.ObjectHandle).FirstOrDefault());
                        break;
                    }
                case 0x80e7: // anim_busy(object)
                    {
                        var handle = Pop(stack, program, procedure, offset);
                        _ = WorldObject(handle);
                        // A walk this event already asked for counts once it can actually start.
                        var asked = movements.LastOrDefault(row => row.ObjectHandle == handle && row.DestinationElevation is null);
                        stack.Add(Bool((game.AnimationBusy ?? throw Failure(
                            program, procedure, offset, "missing-animation-owner"))(handle) ||
                            asked is not null && game.CanWalk?.Invoke(handle, asked.DestinationTile) == true));
                        break;
                    }
                case 0x8150: // obj_on_screen(object)
                    {
                        // The authored playfield window follows the player. Zoom,
                        // eye-level and headset cameras must not change a script.
                        var target = WorldObject(Pop(stack, program, procedure, offset));
                        var viewer = WorldObject(game.DudeObject);
                        stack.Add(Bool(target.Tile >= 0 && target.Elevation == viewer.Elevation &&
                            ClassicMapProjection.InPlayfield(viewer.Tile, target.Tile)));
                        break;
                    }
                case CritterStat:
                    {
                        var stat = Pop(stack, program, procedure, offset);
                        var obj = Pop(stack, program, procedure, offset);
                        stack.Add(effects.Stats.TryGetValue((obj, stat), out var altered) ? altered : Read(game.CritterStats,
                            (obj, stat),
                            program, procedure, offset, "critter-stat"));
                        break;
                    }
                case Metarule:
                    {
                        var argument = Pop(stack, program, procedure, offset);
                        var rule = Pop(stack, program, procedure, offset);
                        if (rule == 15 && game.RequestElevator is not null)
                        {
                            next = DiscardUnobservedResult(next);
                            game.RequestElevator(argument);
                            break;
                        }
                        switch (rule)
                        {
                            case 13:
                                effects = effects with { Finished = true };
                                stack.Add(0);
                                goto ruled;
                            case 31:
                                effects = effects with { CarGiven = true };
                                stack.Add(0);
                                goto ruled;
                            case 42:
                                _ = WorldObject(argument);
                                effects = effects with { Drops = [.. effects.Drops, argument] };
                                stack.Add(0);
                                goto ruled;
                            case 43:
                                _ = WorldObject(argument);
                                effects = effects with { Wields = new Dictionary<int, int>(effects.Wields) { [argument] = 0 } };
                                stack.Add(0);
                                goto ruled;
                            case 52:
                                effects = effects with { CarCargo = argument };
                                stack.Add(0);
                                goto ruled;
                            case 53 when effects.CarCargo is { } cargo:
                                stack.Add(cargo);
                                goto ruled;
                        }
                        stack.Add(game.MetaruleValues.TryGetValue((rule, argument), out var answer) ? answer
                            : game.Metarule?.Invoke(rule, argument) ?? Read(game.MetaruleValues, (rule, argument), program, procedure, offset, "metarule"));
                    ruled:
                        break;
                    }
                case 0x80e1: // metarule3(rule, first, second, third)
                    {
                        var third = Pop(stack, program, procedure, offset);
                        var second = Pop(stack, program, procedure, offset);
                        var first = Pop(stack, program, procedure, offset);
                        var rule = Pop(stack, program, procedure, offset);
                        switch (rule)
                        {
                            case 101:
                                effects = effects with { Revealed = [.. effects.Revealed, (first, second, third)] };
                                stack.Add(0);
                                goto worldRuled;
                            case 106: // the next character standing on a hex, after the one already seen
                                stack.Add(objects.Values.Where(row => row.Tile == first && row.Elevation == second && row.Pid >> 24 == 1 && row.Visible && row.Handle > third)
                                    .Select(row => row.Handle).DefaultIfEmpty(0).Min());
                                goto worldRuled;
                            case 108:
                                effects = effects with { CameraTile = first };
                                stack.Add(0);
                                goto worldRuled;
                            case not 100 when game.WorldRule?.Invoke(rule, first, second) is { } fact:
                                stack.Add(fact);
                                goto worldRuled;
                        }
                        if (rule != 100)
                            throw Failure(program, procedure, offset, $"unsupported-metarule3-{rule}:{first},{second},{third}");
                        // Rule 100 cancels an object's pending events that carry one parameter.
                        if (!objects.ContainsKey(first))
                        {
                            stack.Add(0);
                            goto worldRuled;
                        }
                        timers = ClassicIntTimerOwner.RemoveForObject(timers, first, second);
                        stack.Add(0);
                    worldRuled:
                        break;
                    }
                case SfallArrayLength:
                    stack.Add(Read(game.SfallArrayLengths,
                        Pop(stack, program, procedure, offset),
                        program, procedure, offset, "sfall-array"));
                    break;
                case Add or Subtract or Multiply or Divide when fractions.Count != 0 && stack.Count > 1 && (fractions.ContainsKey(stack[^1]) || fractions.ContainsKey(stack[^2])):
                    {
                        var right = Pop(stack, program, procedure, offset);
                        var left = Pop(stack, program, procedure, offset);
                        double first = fractions.TryGetValue(left, out var part) ? part : left, second = fractions.TryGetValue(right, out part) ? part : right;
                        if (instruction.Opcode == Divide && second == 0) throw Failure(program, procedure, offset, "division-by-zero");
                        stack.Add(checked((int)(instruction.Opcode switch { Add => first + second, Subtract => first - second, Multiply => first * second, _ => first / second })));
                        break;
                    }
                case Equal:
                    Binary(stack, (left, right) => Bool(left == right), program, procedure, offset);
                    break;
                case NotEqual:
                    Binary(stack, (left, right) => Bool(left != right), program, procedure, offset);
                    break;
                case LessThanOrEqual:
                    Binary(stack, (left, right) => Bool(left <= right), program, procedure, offset);
                    break;
                case GreaterThanOrEqual:
                    Binary(stack, (left, right) => Bool(left >= right), program, procedure, offset);
                    break;
                case LessThan:
                    Binary(stack, (left, right) => Bool(left < right), program, procedure, offset);
                    break;
                case GreaterThan:
                    Binary(stack, (left, right) => Bool(left > right), program, procedure, offset);
                    break;
                case Add:
                    Binary(stack, Sum, program, procedure, offset);
                    break;
                case Subtract:
                    Binary(stack, (left, right) => unchecked(left - right), program, procedure, offset);
                    break;
                case Multiply:
                    Binary(stack, (left, right) => unchecked(left * right), program, procedure, offset);
                    break;
                case Divide:
                    Binary(stack, (left, right) => right == 0 ? throw Failure(program, procedure, offset, "division-by-zero") : unchecked((int)((long)left / right)), program, procedure, offset);
                    break;
                // Wanderers divide by the distance to a goal they may already stand on; nothing is left over then.
                case Modulo:
                    Binary(stack, (left, right) => right == 0 ? 0 : (int)((long)left % right), program, procedure, offset);
                    break;
                case And:
                    Binary(stack, (left, right) => Bool(left != 0 && right != 0), program, procedure, offset);
                    break;
                case Or:
                    Binary(stack, (left, right) => Bool(left != 0 || right != 0), program, procedure, offset);
                    break;
                case BitwiseAnd:
                    Binary(stack, (left, right) => left & right, program, procedure, offset);
                    break;
                case 0x8041:
                    Binary(stack, (left, right) => left | right, program, procedure, offset);
                    break;
                case Not:
                    stack.Add(Bool(Pop(stack, program, procedure, offset) == 0));
                    break;
                case Negate:
                    stack.Add(unchecked(-Pop(stack, program, procedure, offset)));
                    break;
                case Random:
                    {
                        if (random is null || randomContract is null) throw Failure(program, procedure, offset, "campaign-random-owner-unbound");
                        var maximum = Pop(stack, program, procedure, offset);
                        var minimum = Pop(stack, program, procedure, offset);
                        var result = ClassicRetailRandomLifecycle.Consume(
                            random, randomContract,
                            $"int-random:{program.Identity}:{procedure}:{offset:x}",
                            $"int-procedure:{program.Identity}:{procedure}",
                            minimum, maximum);
                        random = result.State;
                        stack.Add(result.Value);
                        break;
                    }
                case CreateObject:
                    {
                        var scriptId = Pop(stack, program, procedure, offset);
                        var elevation = Pop(stack, program, procedure, offset);
                        var tile = Pop(stack, program, procedure, offset);
                        var pid = Pop(stack, program, procedure, offset);
                        // The first number names a kind of thing, not something in the world. Kind zero makes nothing.
                        if (pid == 0)
                        {
                            stack.Add(0);
                            break;
                        }
                        var creation = new ClassicIntObjectCreation(
                            pid, tile, elevation, scriptId);
                        var handle = game.ObjectFactory.Create(
                            new ClassicIntObjectCreationRequest(
                                program.Identity, procedure, offset, creation));
                        if (createdObjects.ContainsKey(handle) ||
                            objects.ContainsKey(handle))
                            throw Failure(program, procedure, offset,
                                "duplicate-created-object-handle");
                        createdObjects.Add(handle,
                            new ClassicIntCreatedObject(handle, creation));
                        objects.Add(handle, new ClassicIntWorldObject(
                            handle, pid, tile, elevation, true));
                        if (game.ObjectFactory.DescribeItem(handle) is { } instance)
                        {
                            instance.Validate();
                            if (instance.Pid != pid) throw Failure(program, procedure, offset, "created-item-pid-mismatch");
                            itemInstances.Add(handle, instance with { Data = (int[])instance.Data.Clone() });
                        }
                        stack.Add(handle);
                        break;
                    }
                case 0x80da: // wield_obj_critter
                    {
                        var item = Pop(stack, program, procedure, offset);
                        var actor = Pop(stack, program, procedure, offset);
                        if (game.ObjectFactory is IClassicIntActorCreation { OwnsEquipment: true } creation && createdObjects.ContainsKey(actor))
                        {
                            creation.Wield(actor, item, inventory);
                            break;
                        }
                        if (WorldObject(actor).Pid >> 24 != 1) throw Failure(program, procedure, offset, "wielding-object-not-critter");
                        if (item != 0) effects = effects with { Wields = new Dictionary<int, int>(effects.Wields) { [actor] = item } };
                        break;
                    }
                case 0x80ff: // critter_attempt_placement
                    {
                        var elevation = Pop(stack, program, procedure, offset);
                        var tile = Pop(stack, program, procedure, offset);
                        var handle = Pop(stack, program, procedure, offset);
                        var actor = WorldObject(handle);
                        var destination = tile;
                        if (game.ObjectFactory is IClassicIntActorCreation creation && createdObjects.ContainsKey(handle))
                            destination = creation.Place(handle, tile, elevation, objects);
                        else
                        {
                            var canPlace = game.CanPlaceActor ?? throw Failure(program, procedure, offset, "unbound-critter-placement");
                            var taken = objects.Values.Where(row => row.Handle != handle && row.Visible && row.Pid >> 24 == 1 && row.Elevation == elevation).Select(row => row.Tile).ToHashSet();
                            destination = NearestFree(tile, candidate => !taken.Contains(candidate) && canPlace(handle, candidate, elevation));
                            // With no room anywhere near, the character stays where it is.
                            if (destination < 0)
                            {
                                stack.Add(-1);
                                break;
                            }
                            movements.Add(new(handle, actor.Tile, destination, null, elevation));
                        }
                        objects[handle] = actor with { Tile = destination, Elevation = elevation };
                        next = DiscardUnobservedResult(next);
                        break;
                    }
                case 0x810c: // anim(obj, 1000, direction) changes its facing
                    {
                        var direction = Pop(stack, program, procedure, offset);
                        var animation = Pop(stack, program, procedure, offset);
                        var handle = Pop(stack, program, procedure, offset);
                        if (animation != 1000)
                        {
                            // 1010 selects a frame; other codes play forward, or backward when a frame is given.
                            if (animation is < 0 or (> 64 and not 1010)) throw Failure(program, procedure, offset, "unbound-animation-" + animation);
                            _ = WorldObject(handle);
                            animationCommands.Add(animation == 1010 ? new(12, direction, handle) : new(direction == 0 ? 5 : 6, animation, handle));
                            break;
                        }
                        if (game.ObjectFactory is IClassicIntActorCreation creation && createdObjects.ContainsKey(handle))
                        {
                            creation.Face(handle, direction);
                            break;
                        }
                        if (direction is < 0 or > 5) break;
                        if (WorldObject(handle).Pid >> 24 != 1)
                        {
                            effects = effects with { Facings = [.. effects.Facings, (handle, direction)] };
                            break;
                        }
                        traitAssignments[(handle, 1, 10)] = new(handle, 1, 10, direction);
                        break;
                    }
                case TileContainsPidObject:
                case TileContainsObjectPid:
                    {
                        var pid = Pop(stack, program, procedure, offset);
                        var elevation = Pop(stack, program, procedure, offset);
                        var tile = Pop(stack, program, procedure, offset);
                        var matches = objects.Values.Where(row =>
                            row.Pid == pid && row.Tile == tile &&
                            row.Elevation == elevation).Take(2).ToArray();
                        // One command answers with the object, the other only whether there is one.
                        stack.Add(instruction.Opcode == TileContainsObjectPid ? Bool(matches.Length != 0) : matches.Length == 0 ? 0 : matches[0].Handle);
                        break;
                    }
                case MoveTo:
                    {
                        var elevation = Pop(stack, program, procedure, offset);
                        var destination = Pop(stack, program, procedure, offset);
                        var handle = Pop(stack, program, procedure, offset);
                        var worldObject = WorldObject(handle);
                        movements.Add(new ClassicIntMovement(
                            handle, worldObject.Tile, destination, null, elevation));
                        objects[handle] = worldObject with
                        {
                            Tile = destination,
                            Elevation = elevation,
                        };
                        stack.Add(destination);
                        break;
                    }
                case 0x8128: // is_in_combat
                    stack.Add(Bool(RequireCombat()));
                    break;
                case 0x810e: // reg_anim_func(command, parameter)
                    {
                        var parameter = Pop(stack, program, procedure, offset);
                        var command = Pop(stack, program, procedure, offset);
                        var active = RequireCombat();
                        if (command is not (1 or 2 or 3))
                            throw Failure(program, procedure, offset, "unsupported-animation-registration-command");
                        animationCommands.Add(new(command, parameter, SuppressedByCombat: active));
                        break;
                    }
                case 0x8126: // reg_anim_animate_forever(object, animation)
                    {
                        var animation = Pop(stack, program, procedure, offset);
                        var target = Pop(stack, program, procedure, offset);
                        var active = RequireCombat();
                        if (!active && (target == 0 || !objects.ContainsKey(target)))
                            throw Failure(program, procedure, offset, "missing-animation-object");
                        animationCommands.Add(new(4, animation, target, active));
                        break;
                    }
                case ScriptOverrides:
                    scriptOverrides = true;
                    break;
                case UseObject:
                    {
                        if (initializing) throw Failure(program, procedure, offset, "module-nested-use-owner");
                        var target = Pop(stack, program, procedure, offset);
                        _ = WorldObject(target);
                        var dispatcher = game.ObjectUse ?? throw Failure(
                            program, procedure, offset, "missing-object-use-owner");
                        var used = dispatcher.Use(game.SelfObject, target, Result(), instructionBudget - executed);
                        if (used.ExecutedInstructions < executed || used.ExecutedInstructions > instructionBudget)
                            throw Failure(program, procedure, offset, "nested-use-instruction-budget");
                        executed = used.ExecutedInstructions;
                        // Nested procedures share program/script/world state, but
                        // cannot replace the suspended caller's local frame or
                        // value stack. Their override applies to their own use.
                        programVariables = new(used.State.ProgramVariables);
                        scriptLocals = new(used.State.ScriptLocalVariables);
                        mapVariables = new(used.State.MapVariables);
                        globals = new(used.State.GlobalVariables);
                        random = used.State.RandomState;
                        externalVariables = new(used.ExternalVariables, StringComparer.Ordinal);
                        externalOwners = new(used.ExternalOwners, StringComparer.Ordinal);
                        messageEffects = used.MessageEffects.ToList();
                        soundEffects = used.SoundEffects.ToList();
                        var changed = used.WorldObjects;
                        if (changed.CombatActive != combatActive)
                            throw Failure(program, procedure, offset, "nested-use-changed-combat-context");
                        animationCommands = changed.AnimationCommands.ToList();
                        doors = new(changed.Doors);
                        lightLevel = changed.LightLevel;
                        createdObjects = new(changed.CreatedObjects);
                        inventory = changed.Inventory.ToList();
                        itemInstances = new(changed.ItemInstances);
                        heldItems = changed.HeldItems.ToDictionary(row => row.Key, row => new Dictionary<int, int>(row.Value));
                        currencyGrants = new(changed.CurrencyGrants);
                        destroyed = changed.Destroyed.ToList();
                        mapStartOverride = changed.MapStartOverride;
                        attackRequests = changed.AttackRequests.ToList();
                        objects = new(changed.Objects);
                        movements = changed.Movements.ToList();
                        traitAssignments = changed.TraitAssignments.ToDictionary(row => (row.ObjectHandle, row.TraitType, row.Trait));
                        timers = changed.Timers;
                        timers.Validate();
                        dialogueSystemEntered = changed.DialogueSystemEntered;
                        dialogueStart = changed.DialogueStart;
                        dialogueReplies = changed.DialogueReplies.ToList();
                        dialogueOptions = changed.DialogueOptions.ToList();
                        effects = changed.Effects;
                        dialogueReady = changed.DialogueReady;
                        break;
                    }
                case ObjectArt:
                case ObjectName:
                    {
                        var obj = Pop(stack, program, procedure, offset);
                        _ = WorldObject(obj);
                        if (instruction.Opcode == ObjectArt)
                            stack.Add(game.ObjectArt?.Invoke(obj) ?? throw Failure(program, procedure, offset, "missing-object-art"));
                        else
                            stack.Add(Compose(game.ObjectName?.Invoke(obj) ?? throw Failure(program, procedure, offset, "missing-object-name")));
                        break;
                    }
                case PlaySound:
                    {
                        var reference = Pop(stack, program, procedure, offset);
                        soundEffects.Add(Text(reference));
                        break;
                    }
                case DebugMessage:
                    _ = Pop(stack, program, procedure, offset);
                    break;
                case GameTime:
                    stack.Add(TimeMoved() ? ClassicIntTimerOwner.ScriptTime(timers.CurrentTick) : game.GameTime ?? throw Failure(
                        program, procedure, offset, "missing-game-time"));
                    break;
                case ObjectElevation:
                    {
                        var handle = Pop(stack, program, procedure, offset);
                        stack.Add(handle == 0 ? 0 : WorldObject(handle).Elevation);
                        break;
                    }
                case TileInDirection:
                    {
                        var distance = Pop(stack, program, procedure, offset);
                        var rotation = Pop(stack, program, procedure, offset);
                        var origin = Pop(stack, program, procedure, offset);
                        if (origin == -1 || rotation is < 0 or >= 6 || distance == 0)
                        {
                            stack.Add(-1);
                            break;
                        }
                        if (origin is < 0 or >= ClassicHexGrid.Count)
                        {
                            stack.Add(-1);
                            break;
                        }
                        var tile = origin;
                        // The way ends on the outermost hexes of the map.
                        for (var step = 0; step < distance && !ClassicHexGrid.Outermost(tile); step++) tile = ClassicHexGrid.Neighbor(tile, rotation);
                        stack.Add(tile);
                        break;
                    }
                case CritterState:
                    {
                        var handle = Pop(stack, program, procedure, offset);
                        if (handle == 0 || WorldObject(handle).Pid is not { } pid || (uint)pid >> 24 != 1)
                        {
                            stack.Add(1);
                            break;
                        }
                        if (effects.Deaths.ContainsKey(handle))
                        {
                            stack.Add(1);
                            break;
                        }
                        if (game.CritterStates is null || !game.CritterStates.TryGetValue(handle, out var value))
                            throw Failure(program, procedure, offset, "missing-critter-state-owner");
                        stack.Add(value);
                        break;
                    }
                case HasSkill:
                    {
                        var skill = Pop(stack, program, procedure, offset);
                        var handle = Pop(stack, program, procedure, offset);
                        if (handle == 0)
                        {
                            stack.Add(0);
                            break;
                        }
                        var pid = WorldObject(handle).Pid ?? throw Failure(program, procedure, offset, "missing-object-pid");
                        if ((uint)pid >> 24 != 1)
                        {
                            stack.Add(0);
                            break;
                        }
                        if (skill is < 0 or >= 18)
                        {
                            stack.Add(-5);
                            break;
                        }
                        if (game.Skills is null || !game.Skills.TryGetValue((handle, skill), out var value))
                            throw Failure(program, procedure, offset, "missing-effective-skill-owner");
                        stack.Add(value);
                        break;
                    }
                case GameTimeHour:
                    stack.Add(TimeMoved() && game.TimerContract is { } hourClock ? ClassicIntTimerOwner.GameTimeHour(hourClock, timers.CurrentTick) : game.GameTimeHour ?? throw Failure(
                        program, procedure, offset, "missing-game-time-hour"));
                    break;
                case GameTicks:
                    stack.Add(ClassicIntTimerOwner.GameTicks(
                        game.TimerContract ?? throw Failure(
                            program, procedure, offset, "missing-timer-contract"),
                        Pop(stack, program, procedure, offset)));
                    break;
                case AddTimerEvent:
                    {
                        var fixedParameter = Pop(stack, program, procedure, offset);
                        var delay = Pop(stack, program, procedure, offset);
                        var target = Pop(stack, program, procedure, offset);
                        // Nothing would ever answer an event for something that is not on the map.
                        if (!objects.ContainsKey(target)) break;
                        timers = ClassicIntTimerOwner.Schedule(
                            timers, target, delay, fixedParameter);
                        break;
                    }
                case RemoveTimerEvent:
                    {
                        var target = Pop(stack, program, procedure, offset);
                        if (!objects.ContainsKey(target)) break;
                        timers = ClassicIntTimerOwner.RemoveForObject(timers, target);
                        break;
                    }
                case FixedParameter:
                    // Events that carry no number leave it at zero.
                    stack.Add(game.FixedParameter ?? 0);
                    break;
                case CurrentMapIndex:
                    stack.Add(game.CurrentMapIndex ?? throw Failure(
                        program, procedure, offset, "missing-current-map"));
                    break;
                case CritterAddTrait:
                    {
                        var amount = Pop(stack, program, procedure, offset);
                        var trait = Pop(stack, program, procedure, offset);
                        var traitType = Pop(stack, program, procedure, offset);
                        var handle = Pop(stack, program, procedure, offset);
                        // Teams and AI packets exist only on characters. Scripts
                        // shared with containers assign them to nothing.
                        if (traitType == 0 && handle == game.DudeObject)
                            effects = effects with { Perks = new Dictionary<int, int>(effects.Perks) { [trait] = effects.Perks.GetValueOrDefault(trait) + amount } };
                        else if (WorldObject(handle).Pid is not { } pid || pid >> 24 is not (0 or 2 or 3 or 5))
                            traitAssignments[(handle, traitType, trait)] =
                                new ClassicIntTraitAssignment(
                                    handle, traitType, trait, amount);
                        // FO1 emits consecutive trait statements without a result slot.
                        // FO2 callers must still discard an unimplemented return value.
                        if (!game.VoidCritterAddTrait) next = DiscardUnobservedResult(next);
                        break;
                    }
                case GetMonth:
                    stack.Add(TimeMoved() && game.Calendar is { } months ? months(timers.CurrentTick).Month : game.Month ?? throw Failure(
                        program, procedure, offset, "missing-month"));
                    break;
                case 0x8119: // get_day
                    stack.Add(TimeMoved() && game.Calendar is { } days ? days(timers.CurrentTick).Day : game.Day ?? throw Failure(program, procedure, offset, "missing-day"));
                    break;
                case SetLightLevel:
                    lightLevel = Pop(stack, program, procedure, offset);
                    break;
                case OverrideMapStart:
                    {
                        var rotation = Pop(stack, program, procedure, offset);
                        var elevation = Pop(stack, program, procedure, offset);
                        var tileY = Pop(stack, program, procedure, offset);
                        var tileX = Pop(stack, program, procedure, offset);
                        mapStartOverride = new ClassicIntMapStartOverride(
                            tileX, tileY, elevation, rotation);
                        break;
                    }
                case MessageString:
                    {
                        var messageId = Pop(stack, program, procedure, offset);
                        var messageList = Pop(stack, program, procedure, offset);
                        stack.Add(game.MessageSource?.Handle(messageList, messageId) ?? Read(game.MessageHandles,
                            (messageList, messageId), program, procedure, offset,
                            "message"));
                        break;
                    }
                case DoorIsOpen:
                    stack.Add(Bool(Door(Pop(stack, program, procedure, offset)).Open));
                    break;
                case DoorIsLocked:
                    stack.Add(Bool(Door(Pop(stack, program, procedure, offset)).Locked));
                    break;
                case DoorOpen:
                    SetDoor(Pop(stack, program, procedure, offset), open: true);
                    break;
                case DoorClose:
                    SetDoor(Pop(stack, program, procedure, offset), open: false);
                    break;
                case DoorLock:
                    SetDoor(Pop(stack, program, procedure, offset), locked: true);
                    break;
                case DoorUnlock:
                    SetDoor(Pop(stack, program, procedure, offset), locked: false);
                    break;
                case TileNumber:
                    stack.Add(WorldObject(
                        Pop(stack, program, procedure, offset)).Tile);
                    break;
                case 0x814c: // rotation_to_tile(first, second)
                    {
                        var second = Pop(stack, program, procedure, offset);
                        var first = Pop(stack, program, procedure, offset);
                        // From or to nowhere has no direction; the first one stands in for it.
                        stack.Add(first is < 0 or >= ClassicHexGrid.Count || second is < 0 or >= ClassicHexGrid.Count ? 0
                            : ClassicMapProjection.RotationToward(first, second));
                        break;
                    }
                case 0x811b: // days_since_visited
                    stack.Add(game.DaysSinceVisited ?? throw Failure(program, procedure, offset, "missing-map-visit-owner"));
                    break;
                case 0x80d2: // tile_distance(first, second)
                    {
                        var second = Pop(stack, program, procedure, offset);
                        var first = Pop(stack, program, procedure, offset);
                        stack.Add(first is < 0 or >= ClassicHexGrid.Count || second is < 0 or >= ClassicHexGrid.Count
                            ? 9999 : ClassicHexGrid.Distance(first, second));
                        break;
                    }
                case TileDistanceObjects:
                    {
                        var target = WorldObject(
                            Pop(stack, program, procedure, offset));
                        var sourceObject = WorldObject(
                            Pop(stack, program, procedure, offset));
                        // Nothing on another floor is ever near.
                        if (sourceObject.Elevation != target.Elevation)
                        {
                            stack.Add(9999);
                            break;
                        }
                        stack.Add(Fallout1.Fo1HexMath.Distance(
                            sourceObject.Tile, target.Tile));
                        break;
                    }
                case AnimateMoveObjectToTile:
                    {
                        var speed = Pop(stack, program, procedure, offset);
                        var destination = Pop(stack, program, procedure, offset);
                        var handle = Pop(stack, program, procedure, offset);
                        var worldObject = WorldObject(handle);
                        movements.Add(new ClassicIntMovement(
                            handle, worldObject.Tile, destination, speed)
                        { PriorAnimationCommands = animationCommands.Count });
                        // Registering a walk is not a teleport. The live actor
                        // owner publishes each reached hex on its source clock.
                        break;
                    }
                case 0x8113: // reg_anim_obj_move_to_tile(object, tile, delay)
                    {
                        var delay = Pop(stack, program, procedure, offset);
                        var destination = Pop(stack, program, procedure, offset);
                        var handle = Pop(stack, program, procedure, offset);
                        // Registration is discarded while combat owns movement.
                        if (RequireCombat()) break;
                        movements.Add(new ClassicIntMovement(handle, WorldObject(handle).Tile, destination, 0)
                        { PriorAnimationCommands = animationCommands.Count, Delay = delay });
                        break;
                    }
                case SetObjectVisibility:
                    {
                        var invisible = Pop(stack, program, procedure, offset);
                        var handle = Pop(stack, program, procedure, offset);
                        var worldObject = WorldObject(handle);
                        if (invisible is not (0 or 1))
                            throw Failure(program, procedure, offset,
                                "object-visibility-flag");
                        // Nothing brings back what this event has already done away with.
                        if (!destroyed.Contains(handle)) objects[handle] = worldObject with { Visible = invisible == 0 };
                        break;
                    }
                case DialogueSystemEnter:
                    dialogueSystemEntered = true;
                    break;
                case PartyMemberObject:
                    {
                        var pid = Pop(stack, program, procedure, offset);
                        var party = game.PartyMembersByPid ?? throw Failure(program, procedure, offset, "missing-party-roster");
                        var handle = party.GetValueOrDefault(pid);
                        if (party.ContainsKey(pid) && (handle <= 0 || (uint)pid >> 24 != 1 || WorldObject(handle).Pid != pid))
                            throw Failure(program, procedure, offset, "invalid-party-member");
                        stack.Add(handle);
                        break;
                    }
                case PrototypeData:
                    {
                        var member = Pop(stack, program, procedure, offset);
                        var pid = Pop(stack, program, procedure, offset);
                        // The selected character owns the runtime name of the player prototype.
                        if (member == 1 && pid == 0x01000000 && WorldObject(game.DudeObject).Pid == pid)
                        {
                            stack.Add(Compose(game.ObjectName?.Invoke(game.DudeObject) ??
                                throw Failure(program, procedure, offset, "missing-object-name")));
                            break;
                        }
                        var data = game.Prototype?.Invoke(pid, member) ?? throw Failure(program, procedure, offset, $"unsupported-prototype-field-{pid:x8}-{member}");
                        stack.Add(data.Text is { } text ? Compose(text) : data.Number);
                        break;
                    }
                case ObjectPid:
                    {
                        // An empty hand or slot is no object, and no object has no prototype.
                        var handle = Pop(stack, program, procedure, offset);
                        stack.Add(handle == 0 ? -1 : WorldObject(handle).Pid ?? throw Failure(program, procedure, offset, "missing-object-pid"));
                        break;
                    }
                case HasTrait:
                    {
                        var trait = Pop(stack, program, procedure, offset);
                        var obj = Pop(stack, program, procedure, offset);
                        var traitType = Pop(stack, program, procedure, offset);
                        var traits = game.Traits ?? throw Failure(
                            program, procedure, offset, "missing-trait-provider");
                        if (traitType == 1 && trait == 666) // visible, not a stored value
                        {
                            stack.Add(Bool(WorldObject(obj).Visible));
                            break;
                        }
                        // Perks and character traits may be absent. An object
                        // value always exists, so a gap there is ours.
                        stack.Add(traits.TryGetValue(
                            (traitType, obj, trait), out var traitValue)
                                ? traitValue
                                : traitType != 1 || trait is not (5 or 6 or 10) || WorldObject(obj).Pid >> 24 != 1 ? 0
                                : throw Failure(program, procedure, offset, $"missing-object-trait-{trait}"));
                        break;
                    }
                case StartGameDialogue:
                    {
                        var background = Pop(stack, program, procedure, offset);
                        var head = Pop(stack, program, procedure, offset);
                        var mood = Pop(stack, program, procedure, offset);
                        var obj = Pop(stack, program, procedure, offset);
                        var messageList = Pop(stack, program, procedure, offset);
                        _ = WorldObject(obj);
                        if (combatActive == true) break; // Nobody stops a fight to talk.
                        // Starting again inside a conversation only changes who is speaking.
                        if (dialogueReplies.Count != 0 || dialogueOptions.Count != 0)
                            throw Failure(program, procedure, offset,
                                "dialogue-already-started");
                        dialogueStart = new ClassicIntDialogueStart(
                            messageList, obj, (int)ClassicMoods.Opening(mood, game.OpinionVariable is { } opinion ? scriptLocals.GetValueOrDefault(opinion) : null),
                            head, background);
                        dialogueReady = false;
                        break;
                    }
                case GsayStart:
                    if (dialogueStart is not null && dialogueReady)
                        throw Failure(program, procedure, offset,
                            "dialogue-sequence-start");
                    break;
                case GsayReply:
                    {
                        if (dialogueStart is null)
                            throw Failure(program, procedure, offset,
                                "dialogue-reply-before-start");
                        var messageId = Pop(stack, program, procedure, offset);
                        var messageList = Pop(stack, program, procedure, offset);
                        dialogueReplies.Add(new ClassicIntDialogueReply(
                            messageList, messageId)
                        { Composed = strings.GetValueOrDefault(messageId) });
                        break;
                    }
                case GiqOption:
                    {
                        if (dialogueStart is null)
                            throw Failure(program, procedure, offset,
                                "dialogue-option-before-start");
                        var reaction = Pop(stack, program, procedure, offset);
                        var target = Pop(stack, program, procedure, offset);
                        var messageId = Pop(stack, program, procedure, offset);
                        var messageList = Pop(stack, program, procedure, offset);
                        var intelligence = Pop(stack, program, procedure, offset);
                        if (target < 0 || target >= program.ProcedureOrder.Count)
                            throw Failure(program, procedure, offset,
                                "dialogue-option-target");
                        dialogueOptions.Add(new ClassicIntDialogueOption(
                            intelligence, messageList, messageId, target, reaction)
                        { Composed = strings.GetValueOrDefault(messageId) });
                        break;
                    }
                case GsayMessage:
                    {
                        if (dialogueStart is null)
                            throw Failure(program, procedure, offset,
                                "dialogue-message-before-start");
                        var reaction = Pop(stack, program, procedure, offset);
                        var messageId = Pop(stack, program, procedure, offset);
                        var messageList = Pop(stack, program, procedure, offset);
                        dialogueReplies.Add(new ClassicIntDialogueReply(
                            messageList, messageId)
                        { Composed = strings.GetValueOrDefault(messageId), Reaction = reaction });
                        dialogueReady = true;
                        if (yieldDialogue) return Suspend(next);
                        break;
                    }
                case GsayEnd:
                    if (yieldDialogue && dialogueReady && dialogueStart is not null && dialogueReplies.Count == 0 && dialogueOptions.Count == 0)
                        break;
                    if (dialogueStart is null)
                        throw Failure(program, procedure, offset,
                            "dialogue-sequence-end");
                    // Answers without anything said are still offered; nothing at all is no turn.
                    if (dialogueReplies.Count == 0)
                    {
                        if (dialogueOptions.Count == 0)
                        {
                            dialogueReady = true;
                            break;
                        }
                        dialogueReplies.Add(new ClassicIntDialogueReply(0, 0) { Composed = ClassicIntText.Unsaid("") });
                    }
                    dialogueReady = true;
                    if (yieldDialogue) return Suspend(next);
                    break;
                case EndDialogue:
                    if (!dialogueReady && !yieldDialogue)
                        throw Failure(program, procedure, offset,
                            "dialogue-end-before-ready");
                    if (yieldDialogue)
                    {
                        // Whatever was prepared but never shown goes with the conversation.
                        dialogueReplies.Clear();
                        dialogueOptions.Clear();
                        dialogueStart = null;
                        dialogueReady = false;
                        dialogueSystemEntered = false;
                    }
                    break;
                case DisplayMessage:
                    {
                        var handle = Pop(stack, program, procedure, offset);
                        messageEffects.Add(MessageEffect(handle, null, null));
                        break;
                    }
                case FloatMessage:
                    {
                        var color = Pop(stack, program, procedure, offset);
                        var handle = Pop(stack, program, procedure, offset);
                        var objectHandle = Pop(stack, program, procedure, offset);
                        // Words over something that is not on the map have nowhere to float.
                        if (objects.ContainsKey(objectHandle)) messageEffects.Add(MessageEffect(handle, objectHandle, color));
                        break;
                    }
                case AddToInventory:
                    {
                        var item = Pop(stack, program, procedure, offset);
                        var owner = Pop(stack, program, procedure, offset);
                        if (IsHeld(item)) GiveHeld(owner, item, 1);
                        else TransferItem(owner, item, 1);
                        break;
                    }
                case AddMultipleToInventory:
                    {
                        var quantity = Pop(stack, program, procedure, offset);
                        var objectHandle = Pop(stack, program, procedure, offset);
                        var ownerHandle = Pop(stack, program, procedure, offset);
                        if (IsHeld(objectHandle))
                        {
                            GiveHeld(ownerHandle, objectHandle, quantity);
                            break;
                        }
                        if (itemInstances.Count != 0)
                        {
                            TransferItem(ownerHandle, objectHandle, quantity, single: false);
                            break;
                        }
                        if (quantity <= 0 || !objects.ContainsKey(ownerHandle) ||
                            !createdObjects.ContainsKey(objectHandle) ||
                            inventory.Any(row => row.ObjectHandle == objectHandle))
                            throw Failure(program, procedure, offset,
                                "inventory-transfer");
                        inventory.Add(new ClassicIntInventoryEntry(
                            ownerHandle, objectHandle, quantity));
                        objects[objectHandle] = objects[objectHandle] with
                        {
                            Visible = false,
                        };
                        break;
                    }
                case 0x80d9: // rm_obj_from_inven(owner, item)
                    {
                        var item = Pop(stack, program, procedure, offset);
                        var owner = Pop(stack, program, procedure, offset);
                        if (owner != 0 && item != 0) TakeItem(owner, item, 1);
                        break;
                    }
                case 0x8117: // rm_mult_objs_from_inven(owner, item, count) returns the number removed
                    {
                        var count = Pop(stack, program, procedure, offset);
                        var item = Pop(stack, program, procedure, offset);
                        var owner = Pop(stack, program, procedure, offset);
                        stack.Add(owner == 0 || item == 0 || count <= 0 ? 0 : TakeItem(owner, item, count));
                        break;
                    }
                case 0x80f4: // destroy_object(object)
                    {
                        var item = Pop(stack, program, procedure, offset);
                        if (item != 0) DestroyObject(item);
                        break;
                    }
                case ItemCapsTotal:
                    {
                        var ownerHandle = Pop(stack, program, procedure, offset);
                        _ = WorldObject(ownerHandle);
                        stack.Add(CurrencyTotal(ownerHandle));
                        break;
                    }
                case ItemCapsAdjust:
                    {
                        var amount = Pop(stack, program, procedure, offset);
                        var ownerHandle = Pop(stack, program, procedure, offset);
                        _ = WorldObject(ownerHandle);
                        if (game.InventoryContract is null)
                        {
                            stack.Add(AdjustHeldCurrency(ownerHandle, amount) ? 0 : -1);
                            break;
                        }
                        AdjustCurrency(ownerHandle, amount);
                        next = DiscardUnobservedResult(next);
                        break;
                    }
                case Attack:
                    {
                        var arguments = new int[AttackArgumentCount];
                        for (var index = arguments.Length - 1; index >= 0; index--)
                            arguments[index] = Pop(
                                stack, program, procedure, offset);
                        var target = Pop(stack, program, procedure, offset);
                        attackRequests.Add(new ClassicIntAttackRequest(
                            game.SelfObject, target, arguments));
                        break;
                    }
                case Jump:
                    next = Pop(stack, program, procedure, offset);
                    if (initializing && current == program.ModuleInitializer && next == entry.BodyOffset)
                    {
                        if (globalBase is not 0 || calls.Count != 0 || bases.Count != 0 || addressStack.Count != 0)
                            throw Failure(program, procedure, offset, "module-startup-frame");
                        programVariables = stack.Select((value, index) => (value, index)).ToDictionary(row => row.index, row => row.value);
                        stack.Clear();
                        initializerInstructions = executed;
                        initializing = false;
                        current = entry;
                    }
                    break;
                case Branch:
                    {
                        var condition = Pop(stack, program, procedure, offset);
                        var target = Pop(stack, program, procedure, offset);
                        if (!(explorer?.Decide(program.Identity, offset, condition != 0) ?? condition != 0))
                            next = target;
                        break;
                    }
                case 0x8030: // while(condition)
                    // The exit address is pushed once, before the first test.
                    // The loop returns to the test, so only its exit consumes it.
                    var repeat = Pop(stack, program, procedure, offset) != 0;
                    if (!(explorer?.Decide(program.Identity, offset, repeat) ?? repeat))
                        next = Pop(stack, program, procedure, offset);
                    break;
                case Call:
                    {
                        var procedureIndex = Pop(stack, program, procedure, offset);
                        var argumentCount = Pop(stack, program, procedure, offset);
                        if (procedureIndex < 0 ||
                            procedureIndex >= program.ProcedureOrder.Count)
                            throw Failure(program, procedure, offset, "call-target");
                        var called = program.ProcedureOrder[procedureIndex];
                        // The caller says how many arguments it hands over, whatever the procedure declares.
                        if (called.Instructions.Count == 0 || argumentCount < 0 || stack.Count < argumentCount)
                            throw Failure(program, procedure, offset, "call-arguments");
                        if (!addressStack.TryPop(out var returnOffset) ||
                            returnOffset != next)
                            throw Failure(program, procedure, offset,
                                "call-return-address");
                        pendingArguments = argumentCount;
                        // A procedure that keeps calling itself runs out of room, as it does in the original.
                        if (calls.Count >= 512) throw Failure(program, procedure, offset, "endless-recursion");
                        calls.Push((returnOffset, current, bases.Count, addressStack.Count));
                        current = called;
                        next = called.BodyOffset;
                        break;
                    }
                case Return:
                    {
                        if (calls.Count == 0)
                        {
                            if (initializing) throw Failure(program, procedure, offset, "module-exited-before-startup");
                            return Result();
                        }
                        var returned = calls.Pop();
                        next = returned.Offset;
                        current = returned.Procedure;
                        break;
                    }
                case 0x801b: // duplicate the top value
                    stack.Add(stack.Count == 0 ? throw Failure(program, procedure, offset, "stack-underflow") : stack[^1]);
                    break;
                case 0x8028: // procedure index by name
                    {
                        var handle = Pop(stack, program, procedure, offset);
                        var name = strings.GetValueOrDefault(handle)?.Words ?? program.StringReferences.GetValueOrDefault(handle)
                            ?? throw Failure(program, procedure, offset, "called-procedure-name");
                        var found = program.ProcedureOrder.Select((row, index) => (row, index))
                            .Where(row => row.row.Name.Equals(name, StringComparison.OrdinalIgnoreCase)).ToArray();
                        if (found.Length != 1) throw Failure(program, procedure, offset, "called-procedure-" + name);
                        stack.Add(found[0].index);
                        break;
                    }
                case 0x8027: // require an argument count
                    {
                        var arguments = Pop(stack, program, procedure, offset);
                        var target = Pop(stack, program, procedure, offset);
                        if (target < 0 || target >= program.ProcedureOrder.Count || program.ProcedureOrder[target].ArgumentCount != arguments)
                            throw Failure(program, procedure, offset, "called-procedure-arguments");
                        break;
                    }
                case 0x8044: // floor: every value kept on the stack is already whole
                    break;
                case 0xa001:
                    {
                        // Fractions occur only as the second factor or term of
                        // whole arithmetic whose result is used as an integer.
                        var fraction = (double)BitConverter.Int32BitsToSingle(instruction.Operand ??
                            throw Failure(program, procedure, offset, "missing-float-operand"));
                        // One that is handed on instead, such as an odds table's answer, waits for its sum.
                        if (!program.Instructions.TryGetValue(next, out var arithmetic) || !current.Contains(next) || arithmetic.Opcode is not (>= 0x8039 and <= 0x803c))
                        {
                            var kept = 0x7f7f0000 + fractions.Count;
                            fractions.Add(kept, fraction);
                            stack.Add(kept);
                            break;
                        }
                        var after = NextOffset(current, next);
                        if (program.Instructions.TryGetValue(after, out var chained) && chained.Opcode is 0x803b or 0x803c)
                            throw Failure(program, procedure, offset, "chained-fraction");
                        double whole = Pop(stack, program, procedure, offset);
                        var total = arithmetic.Opcode switch
                        {
                            0x8039 => whole + fraction,
                            0x803a => whole - fraction,
                            0x803b => whole * fraction,
                            0x803c when fraction != 0 => whole / fraction,
                            _ => throw Failure(program, procedure, offset, "fraction-consumer"),
                        };
                        stack.Add(checked((int)total));
                        executed++;
                        next = after;
                        break;
                    }
                case 0x811f: // gsay_option(list, message, procedure, reaction)
                    {
                        if (dialogueStart is null) throw Failure(program, procedure, offset, "dialogue-option-before-start");
                        var reaction = Pop(stack, program, procedure, offset);
                        var target = Pop(stack, program, procedure, offset);
                        var messageId = Pop(stack, program, procedure, offset);
                        var messageList = Pop(stack, program, procedure, offset);
                        if (target < 0 || target >= program.ProcedureOrder.Count) throw Failure(program, procedure, offset, "dialogue-option-target");
                        dialogueOptions.Add(new ClassicIntDialogueOption(0, messageList, messageId, target, reaction)
                        { Composed = strings.GetValueOrDefault(messageId) });
                        break;
                    }
                case 0x80e4: // load_map(name or index, entrance)
                    {
                        var entrance = Pop(stack, program, procedure, offset);
                        var destination = Pop(stack, program, procedure, offset);
                        // The value's type decides between a name and an index.
                        var pushed = current.Instructions.Where(row => row.Offset < offset).TakeLast(2).ToArray();
                        var name = strings.GetValueOrDefault(destination)?.Words ??
                            (pushed.Length == 2 && pushed[0].Opcode == PushReference ? Read(program.StringReferences, destination, program, procedure, offset, "map-name") : null);
                        if (name is null && (pushed.Length != 2 || pushed[0].Opcode != PushInteger))
                            throw Failure(program, procedure, offset, "map-destination-type");
                        var variable = game.TravelVariable ?? throw Failure(program, procedure, offset, "missing-travel-owner");
                        globals[variable] = entrance;
                        effects = effects with { Travel = new(name, name is null ? destination : -1, entrance) };
                        break;
                    }
                case 0x8147: // move_obj_inven_to_obj(from, to)
                    {
                        var receiver = Pop(stack, program, procedure, offset);
                        var giver = Pop(stack, program, procedure, offset);
                        if (giver == 0 || receiver == 0) break;
                        foreach (var item in EverythingCarriedBy(giver).ToArray())
                        {
                            var moved = TakeItem(giver, item.ObjectHandle, item.Quantity);
                            if (moved == 0) continue;
                            if (IsHeld(item.ObjectHandle)) GiveHeld(receiver, item.ObjectHandle, moved);
                            else TransferItem(receiver, item.ObjectHandle, moved, false);
                        }
                        if (currencyGrants.Remove(giver, out var coins)) currencyGrants[receiver] = checked(currencyGrants.GetValueOrDefault(receiver) + coins);
                        break;
                    }
                case 0x8151: // critter_is_fleeing(critter)
                    {
                        var handle = Pop(stack, program, procedure, offset);
                        _ = WorldObject(handle);
                        stack.Add(traitAssignments.TryGetValue((handle, 1, ClassicIntScriptEffects.FleeTrait), out var state) ? state.Amount
                            : game.Traits?.GetValueOrDefault((1, handle, ClassicIntScriptEffects.FleeTrait)) ?? 0);
                        break;
                    }
                case 0x8152: // critter_set_flee_state(critter, state)
                    {
                        var state = Pop(stack, program, procedure, offset);
                        var handle = Pop(stack, program, procedure, offset);
                        if (handle == game.DudeObject || WorldObject(handle).Pid >> 24 != 1) throw Failure(program, procedure, offset, "unbound-flee-owner");
                        traitAssignments[(handle, 1, ClassicIntScriptEffects.FleeTrait)] = new(handle, 1, ClassicIntScriptEffects.FleeTrait, Bool(state != 0));
                        break;
                    }
                case 0x80cc: // animate_stand_obj(object)
                case 0x80cd: // animate_stand_reverse_obj(object)
                    {
                        var handle = Pop(stack, program, procedure, offset);
                        if (handle == 0) handle = game.SelfObject;
                        _ = WorldObject(handle);
                        animationCommands.Add(new(instruction.Opcode == 0x80cc ? 5 : 6, 0, handle, combatActive == true));
                        break;
                    }
                case 0x810f: // reg_anim_animate(object, animation, delay)
                case 0x8110: // reg_anim_animate_reverse(object, animation, delay)
                case 0x8111: // reg_anim_obj_move_to_obj(object, target, delay)
                case 0x8112: // reg_anim_obj_run_to_obj(object, target, delay)
                case 0x8114: // reg_anim_obj_run_to_tile(object, tile, delay)
                    {
                        var delay = Pop(stack, program, procedure, offset);
                        var value = Pop(stack, program, procedure, offset);
                        var handle = Pop(stack, program, procedure, offset);
                        if (RequireCombat()) break;
                        _ = WorldObject(handle);
                        if (instruction.Opcode is 0x8111 or 0x8112) _ = WorldObject(value);
                        animationCommands.Add(new(instruction.Opcode switch { 0x810f => 5, 0x8110 => 6, 0x8111 => 7, 0x8112 => 11, _ => 8 }, value, handle, Delay: delay));
                        break;
                    }
                case 0x813b: // reg_anim_play_sfx(object, sound, delay)
                    {
                        var delay = Pop(stack, program, procedure, offset);
                        var sound = Text(Pop(stack, program, procedure, offset));
                        var handle = Pop(stack, program, procedure, offset);
                        if (RequireCombat()) break;
                        animationCommands.Add(new(9, 0, handle, Delay: delay, Sound: sound));
                        break;
                    }
                case 0x813d: // sfx_build_char_name(critter, animation, effect)
                    {
                        var effect = Pop(stack, program, procedure, offset);
                        var animation = Pop(stack, program, procedure, offset);
                        var handle = Pop(stack, program, procedure, offset);
                        var build = game.CharacterSound ?? throw Failure(program, procedure, offset, "missing-character-sound-owner");
                        stack.Add(Compose(build(handle, animation, effect)));
                        break;
                    }
                case 0x8141: // sfx_build_weapon_name(effect, weapon, mode, target)
                    {
                        var target = Pop(stack, program, procedure, offset);
                        var mode = Pop(stack, program, procedure, offset);
                        var weapon = Pop(stack, program, procedure, offset);
                        var effect = Pop(stack, program, procedure, offset);
                        var build = game.WeaponSound ?? throw Failure(program, procedure, offset, "missing-weapon-sound-owner");
                        stack.Add(Compose(build(effect, WorldObject(weapon).Pid ?? -1, mode, target == 0 ? null : WorldObject(target).Pid)));
                        break;
                    }
                case 0x814a: // art_anim(art id)
                    stack.Add(Pop(stack, program, procedure, offset) >> 16 & 0xff);
                    break;
                case 0x80a2: // script_returns(value): retained by the caller, which reads the override flag instead
                case 0x806b: // Writes its value to the original debug window.
                    _ = Pop(stack, program, procedure, offset);
                    break;
                case 0x80e0: // dialogue_reaction(value): below nothing pleases the speaker, above it offends
                    {
                        var reaction = Pop(stack, program, procedure, offset);
                        if (dialogueStart is { } talk)
                            dialogueStart = talk with { Mood = (int)ClassicMoods.After(ClassicMoods.Read(talk.Mood), ClassicMoods.Indifferent + reaction) };
                        break;
                    }
                case 0x800f: // exit_prog
                    if (initializing) throw Failure(program, procedure, offset, "module-exited-before-startup");
                    stack.Clear();
                    return Result();
                case 0x804e: // say_start: start_gdialog already opened this conversation
                    if (dialogueStart is null) throw Failure(program, procedure, offset, "dialogue-start-owner");
                    break;
                case 0x8052: // say_reply(name, text)
                case 0x8054: // say_message(name, text)
                    {
                        if (dialogueStart is null) throw Failure(program, procedure, offset, "dialogue-reply-before-start");
                        var text = Spoken(Pop(stack, program, procedure, offset));
                        _ = Pop(stack, program, procedure, offset);
                        dialogueReplies.Add(new ClassicIntDialogueReply(0, 0) { Composed = text });
                        if (instruction.Opcode == 0x8052) break;
                        dialogueReady = true;
                        if (yieldDialogue) return Suspend(next);
                        break;
                    }
                case 0x8053: // say_option(text, procedure)
                    {
                        if (dialogueStart is null) throw Failure(program, procedure, offset, "dialogue-option-before-start");
                        var target = Pop(stack, program, procedure, offset);
                        var text = Spoken(Pop(stack, program, procedure, offset));
                        if (target < 0 || target >= program.ProcedureOrder.Count) throw Failure(program, procedure, offset, "dialogue-option-target");
                        dialogueOptions.Add(new ClassicIntDialogueOption(0, 0, 0, target, ClassicMoods.Indifferent) { Composed = text });
                        break;
                    }
                case 0x804d: // say_end
                    if (yieldDialogue && dialogueReady && dialogueStart is not null && dialogueReplies.Count == 0 && dialogueOptions.Count == 0) break;
                    if (dialogueStart is null || dialogueReplies.Count == 0) throw Failure(program, procedure, offset, "dialogue-sequence-end");
                    dialogueReady = true;
                    if (yieldDialogue) return Suspend(next);
                    break;
                case 0x80f5: // obj_can_hear_obj(listener, target)
                    {
                        var target = Pop(stack, program, procedure, offset);
                        var listener = Pop(stack, program, procedure, offset);
                        stack.Add(Bool((game.ActorQueries ?? throw Failure(program, procedure, offset, "missing-actor-queries")).CanHear(listener, target)));
                        break;
                    }
                case 0x80f8: // tile_is_visible(tile)
                    {
                        var tile = Pop(stack, program, procedure, offset);
                        stack.Add(Bool(tile >= 0 && ClassicMapProjection.InPlayfield(WorldObject(game.DudeObject).Tile, tile)));
                        break;
                    }
                case 0x80d7: // drop_obj(item): the carrier leaves it on its own hex
                    {
                        var item = Pop(stack, program, procedure, offset);
                        var carried = EverythingCarriedBy(game.SelfObject).SingleOrDefault(row => row.ObjectHandle == item) ??
                            throw Failure(program, procedure, offset, "dropped-item-not-carried");
                        if (TakeItem(game.SelfObject, item, carried.Quantity) == 0) break;
                        if (IsHeld(item))
                        {
                            var owners = HeldBy(item);
                            owners[ClassicIntScriptEffects.Ground] = owners.GetValueOrDefault(ClassicIntScriptEffects.Ground) + owners[0];
                            owners[0] = 0;
                        }
                        else
                        {
                            var place = WorldObject(game.SelfObject);
                            objects[item] = WorldObject(item) with { Tile = place.Tile, Elevation = place.Elevation, Visible = true };
                        }
                        break;
                    }
                case 0x8144: // destroy_mult_objs(item, quantity)
                    {
                        var quantity = Pop(stack, program, procedure, offset);
                        var item = Pop(stack, program, procedure, offset);
                        if (!IsHeld(item))
                        {
                            DestroyObject(item);
                            stack.Add(1);
                            break;
                        }
                        var owner = HeldBy(item).Where(row => row.Key > 0 && row.Value > 0).Select(row => row.Key).FirstOrDefault();
                        stack.Add(owner == 0 ? 0 : TakeItem(owner, item, quantity));
                        break;
                    }
                case 0x8155: // critter_stop_attacking(critter)
                    {
                        var handle = Pop(stack, program, procedure, offset);
                        if (handle == game.DudeObject) break; // The player's turns are the player's own.
                        if (WorldObject(handle).Pid >> 24 != 1) throw Failure(program, procedure, offset, "unbound-attack-owner");
                        traitAssignments[(handle, 1, ClassicIntScriptEffects.TruceTrait)] = new(handle, 1, ClassicIntScriptEffects.TruceTrait, 1);
                        break;
                    }
                case 0x8109 when game.TownMapCommand: // town_map
                case 0x8108: // world_map
                    effects = effects with { WorldMap = true };
                    break;
                case 0x8109: // inven_cmds(owner, 13, index): the item at one inventory position
                    {
                        var index = Pop(stack, program, procedure, offset);
                        var command = Pop(stack, program, procedure, offset);
                        var owner = Pop(stack, program, procedure, offset);
                        if (command != 13) throw Failure(program, procedure, offset, $"unsupported-inventory-command-{command}");
                        stack.Add(EverythingCarriedBy(owner).Skip(Math.Max(0, index)).Select(row => row.ObjectHandle).FirstOrDefault());
                        break;
                    }
                default:
                    {
                        var command = new ClassicIntCommandFrame(game, stack, globals, objects.Values, WorldObject,
                            reason => Failure(program, procedure, offset, reason),
                            (minimum, maximum) =>
                            {
                                if (random is null || randomContract is null) throw Failure(program, procedure, offset, "campaign-random-owner-missing");
                                var rolled = ClassicRetailRandomLifecycle.Consume(random, randomContract,
                                    $"int-random:{program.Identity}:{procedure}:{offset:x}", $"int-procedure:{program.Identity}:{procedure}", minimum, maximum);
                                random = rolled.State;
                                return rolled.Value;
                            })
                        { Effects = effects, Timers = timers };
                        if (!ClassicIntCampaignCommands.Execute(instruction.Opcode, command))
                            throw Failure(program, procedure, offset, $"unsupported-opcode-{instruction.Opcode:x4}");
                        effects = command.Effects;
                        timers = command.Timers;
                        break;
                    }
            }
            offset = next;
        }

        ClassicIntProcedureResult Suspend(int next)
        {
            if (initializing) throw Failure(program, procedure, offset, "dialogue-before-module-start");
            var result = Result();
            return result with
            {
                State = result.State with { ValueStack = [] },
                DialogueFrame = new(program, procedure, current, next, returnValue, globalBase, stack.ToArray(),
                    addressStack.Reverse().ToArray(), bases.Reverse().ToArray(), strings, calls.Reverse().ToArray()),
            };
        }

        ClassicIntProcedureResult Result() => new(
            new ClassicIntProcedureState(
                programVariables, locals, scriptLocals, mapVariables, globals,
                stack, random),
            executed,
            returnValue,
            messageEffects,
            soundEffects,
            new ClassicIntWorldObjectState(scriptOverrides, doors, lightLevel)
            {
                CombatActive = combatActive,
                AnimationCommands = animationCommands.ToArray(),
                CreatedObjects = createdObjects,
                Inventory = inventory,
                ItemInstances = itemInstances,
                HeldItems = heldItems.ToDictionary(row => row.Key, row => (IReadOnlyDictionary<int, int>)row.Value),
                CurrencyGrants = currencyGrants,
                Destroyed = destroyed,
                MapStartOverride = mapStartOverride,
                AttackRequests = attackRequests,
                Objects = objects,
                Movements = movements,
                TraitAssignments = traitAssignments.Values.ToArray(),
                Timers = timers,
                DialogueSystemEntered = dialogueSystemEntered,
                DialogueStart = dialogueStart,
                DialogueReplies = dialogueReplies,
                DialogueOptions = dialogueOptions,
                DialogueReady = dialogueReady,
                Effects = effects,
            })
        { ExternalVariables = externalVariables, ExternalOwners = externalOwners, ModuleInitializationInstructions = initializerInstructions };

        IEnumerable<ClassicIntInventoryEntry> EverythingCarriedBy(int owner)
        {
            _ = WorldObject(owner);
            var held = createdObjects.ContainsKey(owner) ? [] : (game.Equipment ?? throw Failure(
                program, procedure, offset, "missing-equipment-view")).Everything(owner)
                .Where(row => !heldItems.ContainsKey(row.ObjectHandle)).ToArray();
            return held.Concat(heldItems.Where(row => row.Value.GetValueOrDefault(owner) > 0)
                .Select(row => new ClassicIntInventoryEntry(owner, row.Key, row.Value[owner])))
                .Concat(inventory.Where(row => row.OwnerHandle == owner));
        }

        bool TimeMoved() => timers.CurrentTick != sourceWorldObjects.Timers.CurrentTick;

        bool RequireCombat() => combatActive ?? throw Failure(program, procedure, offset, "missing-combat-owner");

        void TransferItem(int owner, int item, int quantity, bool single = true)
        {
            var transferred = ClassicIntItemTransfer.Add(owner, item, quantity, inventory, objects, itemInstances, single);
            var retired = objects.Keys.Except(transferred.Objects.Keys).ToHashSet();
            if (movements.Any(row => retired.Contains(row.ObjectHandle)) ||
                traitAssignments.Values.Any(row => retired.Contains(row.ObjectHandle)) ||
                timers.Pending.Any(row => retired.Contains(row.TargetHandle)))
                throw Failure(program, procedure, offset, "inventory-retirement-effects-owner");
            inventory = transferred.Inventory.ToList();
            objects = new(transferred.Objects);
            itemInstances = new(transferred.Items);
        }

        int LocalIndex(int index)
        {
            var start = bases.Peek();
            if (index < 0 || index >= stack.Count - start)
                throw Failure(program, procedure, offset, "procedure-local-index");
            return start + index;
        }

        int GlobalIndex(int index)
        {
            if (globalBase is not { } start || index < 0 || index >= stack.Count - start)
                throw Failure(program, procedure, offset, "module-global-index");
            return start + index;
        }

        string ExternalName(string name) => externalVariables.Keys.SingleOrDefault(key => ClassicIntExportNames.Equal(key, name)) ?? name;

        ClassicIntDoorObjectState Door(int objectHandle) =>
            doors.TryGetValue(objectHandle, out var door)
                ? door
                // Anything else on the map has no lid and no lock to report.
                : objects.ContainsKey(objectHandle) ? new(false, false) : throw Failure(program, procedure, offset, "missing-door-object");

        bool Gone(int handle) => handle == 0 || !objects.ContainsKey(handle) && !createdObjects.ContainsKey(handle) && game.Equipment?.Find(handle) is null;

        ClassicIntWorldObject WorldObject(int objectHandle) =>
            objects.TryGetValue(objectHandle, out var worldObject)
                ? worldObject
                : game.Equipment?.Find(objectHandle) ?? throw Failure(program, procedure, offset,
                    $"missing-world-object:{objectHandle}");

        // Items already held in the live world come first; this event's own
        // grants follow in the order they were added.
        IEnumerable<ClassicIntInventoryEntry> CarriedBy(int owner, int pid)
        {
            _ = WorldObject(owner);
            var held = createdObjects.ContainsKey(owner) ? [] : (game.Equipment ?? throw Failure(
                program, procedure, offset, "missing-equipment-view")).Carried(owner, pid)
                .Where(row => !heldItems.ContainsKey(row.ObjectHandle)).ToArray();
            var touched = heldItems.Where(row => row.Value.GetValueOrDefault(owner) > 0 && WorldObject(row.Key).Pid == pid)
                .Select(row => new ClassicIntInventoryEntry(owner, row.Key, row.Value[owner]));
            return held.Concat(touched).Concat(inventory.Where(row => row.OwnerHandle == owner && WorldObject(row.ObjectHandle).Pid == pid));
        }

        // Stacks already in the live world are referenced by their ledger
        // identity. This event's own creations stay in its object table.
        bool IsHeld(int handle) => !objects.ContainsKey(handle) && (heldItems.ContainsKey(handle) || game.Equipment?.Held(handle) is not null);

        Dictionary<int, int> HeldBy(int handle)
        {
            if (heldItems.TryGetValue(handle, out var owners)) return owners;
            var source = game.Equipment?.Held(handle) ?? throw Failure(program, procedure, offset, "missing-world-object");
            heldItems.Add(handle, owners = new() { [source.OwnerHandle] = source.Quantity });
            return owners;
        }

        int TakeItem(int owner, int item, int count)
        {
            _ = WorldObject(owner);
            if (IsHeld(item))
            {
                var owners = HeldBy(item);
                var removed = Math.Min(owners.GetValueOrDefault(owner), count);
                owners[owner] = owners.GetValueOrDefault(owner) - removed;
                owners[0] = owners.GetValueOrDefault(0) + removed;
                return removed;
            }
            _ = WorldObject(item);
            var entry = inventory.SingleOrDefault(row => row.OwnerHandle == owner && row.ObjectHandle == item);
            if (entry is null) return 0;
            inventory.Remove(entry);
            if (entry.Quantity <= count) return entry.Quantity;
            inventory.Add(entry with { Quantity = entry.Quantity - count });
            return count;
        }

        void GiveHeld(int owner, int item, int quantity)
        {
            if (owner == 0) return;
            if (WorldObject(owner).Pid is not { } pid || pid >> 24 is not (0 or 1 or 2))
                throw Failure(program, procedure, offset, "inventory-owner-type");
            var owners = HeldBy(item);
            // An item that somebody still carries is not duplicated.
            if (owners.GetValueOrDefault(0) == 0 || quantity <= 0) return;
            // Nor can anyone be handed more of it than was taken away.
            quantity = Math.Min(quantity, owners[0]);
            owners[0] -= quantity;
            owners[owner] = owners.GetValueOrDefault(owner) + quantity;
        }

        void DestroyObject(int handle)
        {
            if (IsHeld(handle))
            {
                var owners = HeldBy(handle);
                // Items just removed are the referenced object; otherwise the
                // carrier loses the whole stack.
                if (owners.GetValueOrDefault(0) == 0)
                    foreach (var owner in owners.Keys.ToArray())
                    {
                        owners[0] = owners.GetValueOrDefault(0) + owners[owner];
                        owners[owner] = 0;
                    }
                return;
            }
            var target = WorldObject(handle);
            movements.RemoveAll(row => row.ObjectHandle == handle);
            if (handle == game.DudeObject)
                throw Failure(program, procedure, offset, "destroyed-object-effects-owner");
            timers = ClassicIntTimerOwner.RemoveForObject(timers, handle);
            if (createdObjects.ContainsKey(handle))
            {
                if (target.Pid >> 24 != 0 || itemInstances.GetValueOrDefault(handle) is { } parent && parent.Data[0] != 0)
                    throw Failure(program, procedure, offset, "destroyed-creation-owner");
                inventory.RemoveAll(row => row.ObjectHandle == handle);
                createdObjects.Remove(handle);
                itemInstances.Remove(handle);
                objects.Remove(handle);
                return;
            }
            objects[handle] = target with { Visible = false };
            if (!destroyed.Contains(handle)) destroyed.Add(handle);
        }

        bool AdjustHeldCurrency(int owner, int amount)
        {
            if (amount >= 0)
            {
                if (amount != 0) currencyGrants[owner] = checked(currencyGrants.GetValueOrDefault(owner) + amount);
                return true;
            }
            var remaining = checked(-amount);
            if (CurrencyTotal(owner) < remaining) return false;
            var granted = Math.Min(remaining, currencyGrants.GetValueOrDefault(owner));
            if (granted != 0) currencyGrants[owner] -= granted;
            remaining -= granted;
            foreach (var entry in CarriedBy(owner, CurrencyPid).ToArray())
            {
                if (remaining == 0) break;
                var spent = Math.Min(remaining, entry.Quantity);
                remaining -= spent;
                if (IsHeld(entry.ObjectHandle))
                {
                    _ = TakeItem(owner, entry.ObjectHandle, spent);
                    continue;
                }
                var at = inventory.IndexOf(entry);
                if (entry.Quantity == spent) DestroyObject(entry.ObjectHandle);
                else inventory[at] = entry with { Quantity = entry.Quantity - spent };
            }
            return true;
        }

        int CurrencyTotal(int ownerHandle)
        {
            if (game.InventoryContract is null && game.Equipment is not null)
                return checked(CarriedBy(ownerHandle, CurrencyPid).Sum(row => row.Quantity) + currencyGrants.GetValueOrDefault(ownerHandle));
            var contract = game.InventoryContract ?? throw Failure(
                program, procedure, offset, "missing-inventory-contract");
            return inventory.Where(row =>
                    row.OwnerHandle == ownerHandle &&
                    WorldObject(row.ObjectHandle).Pid == contract.CurrencyPid)
                .Sum(row => row.Quantity);
        }

        void AdjustCurrency(int ownerHandle, int amount)
        {
            if (amount == 0)
                return;
            var contract = game.InventoryContract ?? throw Failure(
                program, procedure, offset, "missing-inventory-contract");
            var owned = inventory.Where(row =>
                    row.OwnerHandle == ownerHandle &&
                    WorldObject(row.ObjectHandle).Pid == contract.CurrencyPid)
                .ToArray();
            if (amount < 0)
            {
                var remaining = checked(-amount);
                foreach (var entry in owned)
                {
                    var removed = Math.Min(remaining, entry.Quantity);
                    inventory.Remove(entry);
                    if (entry.Quantity != removed)
                        inventory.Add(entry with { Quantity = entry.Quantity - removed });
                    remaining -= removed;
                    if (remaining == 0)
                        break;
                }
                if (remaining != 0)
                    throw Failure(program, procedure, offset,
                        "insufficient-currency-balance");
                return;
            }
            if (owned.Length > 0)
            {
                var entry = owned[0];
                inventory.Remove(entry);
                inventory.Add(entry with { Quantity = checked(entry.Quantity + amount) });
                return;
            }
            var detached = objects.Values.Where(row =>
                    row.Pid == contract.CurrencyPid &&
                    inventory.All(entry => entry.ObjectHandle != row.Handle))
                .Take(2).ToArray();
            if (detached.Length != 1)
                throw Failure(program, procedure, offset,
                    "detached-currency-stack");
            inventory.Add(new ClassicIntInventoryEntry(
                ownerHandle, detached[0].Handle, amount));
        }

        void SetDoor(int objectHandle, bool? open = null, bool? locked = null)
        {
            var door = Door(objectHandle);
            if (!doors.ContainsKey(objectHandle)) return;
            doors[objectHandle] = door with
            {
                Open = open ?? door.Open,
                Locked = locked ?? door.Locked,
            };
        }

        static int NearestFree(int tile, Func<int, bool> free)
        {
            const int reach = 7;
            if (tile is < 0 or >= ClassicHexGrid.Count) return -1;
            var ring = new HashSet<int> { tile };
            for (var step = 0; step <= reach; step++, ring = [.. ring.SelectMany(ClassicHexGrid.Neighbors)])
                if (ring.Order().FirstOrDefault(free, -1) is >= 0 and var found) return found;
            return -1;
        }

        int DiscardUnobservedResult(int resultConsumerOffset)
        {
            if (!program.Instructions.TryGetValue(
                    resultConsumerOffset, out var consumer) ||
                !current.Contains(resultConsumerOffset) ||
                consumer.Opcode != PopOpcode)
                throw Failure(program, procedure, offset,
                    "opcode-result-is-observed");
            if (++executed > instructionBudget)
                throw Failure(program, procedure, resultConsumerOffset,
                    "instruction-budget");
            return NextOffset(current, resultConsumerOffset);
        }

        string Text(int handle) => Spoken(handle).Words;

        ClassicIntText Spoken(int handle) => KnownText(handle) ??
            (program.StringReferences.GetValueOrDefault(handle) is { } literal ? ClassicIntText.Unsaid(literal) : null) ??
            throw Failure(program, procedure, offset, "string-reference");

        ClassicIntText? KnownText(int handle) => strings.GetValueOrDefault(handle) ??
            (game.MessageSource?.TextForHandle(handle) is { } line ? new ClassicIntText(line, [handle]) : null);

        int Compose(string value) => Keep(ClassicIntText.Unsaid(value));

        int Keep(ClassicIntText text)
        {
            // The zero-list handle range is reserved for transient VM text.
            if (strings.Count >= ushort.MaxValue || text.Words.Length > ushort.MaxValue)
                throw Failure(program, procedure, offset, "dynamic-text-overflow");
            var handle = int.MinValue + strings.Count;
            strings.Add(handle, text);
            return handle;
        }

        int Sum(int left, int right)
        {
            var (a, b) = (KnownText(left), KnownText(right));
            if (a is null && b is null) return unchecked(left + right);
            a ??= ClassicIntText.Unsaid(Written(left));
            b ??= ClassicIntText.Unsaid(Written(right));
            return Keep(new(a.Words + b.Words, [.. a.Lines, .. b.Lines]));
        }

        // The stack holds a text of the program by its place, which looks like any other number.
        // It is the text if this procedure pushed that very place as one.
        string Written(int value) =>
            current.Instructions.Any(row => row.Offset < offset && row.Opcode == PushReference && row.Operand == value) &&
            program.StringReferences.TryGetValue(value, out var literal) ? literal : value.ToString(CultureInfo.InvariantCulture);

        ClassicIntMessageEffect MessageEffect(
            int handle,
            int? objectHandle,
            int? color)
        {
            if (strings.TryGetValue(handle, out var composed))
                return new(0, 0, handle, objectHandle, color) { Text = composed.Words, Lines = composed.Lines };
            if (game.MessageSource is not null && handle < 0)
                return game.MessageSource.Resolve(handle, objectHandle, color);
            var matches = game.MessageHandles
                .Where(row => row.Value == handle).Select(row => row.Key)
                .Take(2).ToArray();
            if (matches.Length == 0 && program.StringReferences.TryGetValue(handle, out var text))
                return new(0, 0, handle, objectHandle, color) { Text = text };
            // A plain number where text belongs shows nothing.
            if (matches.Length == 0) return new(0, 0, handle, objectHandle, color) { Text = "" };
            if (matches.Length != 1)
                throw Failure(program, procedure, offset,
                    "ambiguous-message-handle");
            return new ClassicIntMessageEffect(
                matches[0].MessageList, matches[0].MessageId, handle,
                objectHandle, color);
        }
    }

    private static IReadOnlyDictionary<int, string> ParseReferences(
        JsonElement inventory,
        string property,
        string identity)
    {
        if (!inventory.TryGetProperty(property, out var source))
            return new Dictionary<int, string>();
        var result = new Dictionary<int, string>();
        foreach (var row in source.EnumerateObject())
            if (!int.TryParse(row.Name, NumberStyles.None, CultureInfo.InvariantCulture,
                    out var offset) || string.IsNullOrEmpty(row.Value.GetString()) ||
                !result.TryAdd(offset, row.Value.GetString()!))
                throw new InvalidOperationException(
                    $"Classic INT reference table is invalid: {identity}:{property}.");
        return result;
    }

    private static int ValidateCanonicalEpilogue(
        ClassicIntProgram program,
        string procedure,
        ClassicIntProcedure current,
        int offset)
    {
        // The compiler's procedure ABI returns a typed zero through the data/A
        // stacks, restores both saved bases, and unwinds the return stack twice.
        // Validate the complete source sequence before applying its atomic effect.
        (ushort Opcode, int? Operand)[] expected =
        [
            (PushInteger, 0), (DataToA, null), (SwapReturn, null),
            (PopToBase, null), (PopBase, null), (AToData, null),
            (Return, null), (PopToBase, null), (PopBase, null), (Return, null),
        ];
        var actual = current.Instructions.Where(row => row.Offset >= offset).ToArray();
        if (actual.Length != expected.Length || actual.Where((row, index) =>
                row.Opcode != expected[index].Opcode ||
                row.Operand != expected[index].Operand).Any())
            throw Failure(program, procedure, offset, "canonical-epilogue-abi");
        return actual.Length;
    }

    private static int NextOffset(ClassicIntProcedure procedure, int offset) => procedure.After(offset);

    /// <summary>What each conversation command takes from the stack.</summary>
    private static readonly Dictionary<ushort, int> Unspoken = new()
    {
        [GsayStart] = 0,
        [GsayReply] = 2,
        [GiqOption] = 5,
        [GsayMessage] = 3,
        [GsayEnd] = 0,
        [0x811f] = 4,
        [0x804e] = 0,
        [0x8052] = 2,
        [0x8053] = 2,
        [0x8054] = 2,
    };

    /// <summary>Commands that accept a missing object: how many arguments, which of them (from the last) name objects, and the answer.</summary>
    private static readonly Dictionary<ushort, (int Arguments, int[] Objects, int? Answer)> Objectless = new()
    {
        [HasTrait] = (3, [1], 0),
        [CritterInventoryObject] = (2, [1], 0),
        [ObjectItemSubtype] = (1, [0], -1),
        [0x8127] = (2, [1], null),
        [0x80c8] = (1, [0], -1),
        [0x80e7] = (1, [0], 0),
        [CritterStat] = (2, [1], 5),
        [HasSkill] = (2, [1], 0),
        [0x80da] = (2, [0, 1], null),
        [MoveTo] = (3, [2], -1),
        [UseObject] = (1, [0], null),
        [ObjectArt] = (1, [0], 0),
        [ObjectElevation] = (1, [0], 0),
        [TileNumber] = (1, [0], -1),
        [CritterState] = (1, [0], 1),
        [AddTimerEvent] = (3, [2], null),
        [RemoveTimerEvent] = (1, [0], null),
        [CritterAddTrait] = (4, [3], null),
        [DoorIsOpen] = (1, [0], 0),
        [DoorIsLocked] = (1, [0], 0),
        [DoorOpen] = (1, [0], null),
        [DoorClose] = (1, [0], null),
        [DoorLock] = (1, [0], null),
        [DoorUnlock] = (1, [0], null),
        [TileDistanceObjects] = (2, [0, 1], 9999),
        [AnimateMoveObjectToTile] = (3, [2], null),
        [0x8113] = (3, [2], null),
        [0x810c] = (3, [2], null),
        [0x810f] = (3, [2], null),
        [0x8110] = (3, [2], null),
        [0x8111] = (3, [2], null),
        [0x8112] = (3, [2], null),
        [0x8114] = (3, [2], null),
        [SetObjectVisibility] = (2, [1], null),
        [0x80f4] = (1, [0], null),
        [ItemCapsTotal] = (1, [0], -1),
        [ItemCapsAdjust] = (2, [1], -1),
        [0x8151] = (1, [0], 0),
        [0x8152] = (2, [1], null),
        [0x80cc] = (1, [0], null),
        [0x80cd] = (1, [0], null),
        [0x80d7] = (1, [0], null),
        [0x8144] = (2, [1], 0),
        [0x8155] = (1, [0], null),
        [AddToInventory] = (2, [0, 1], null),
        [0x80d9] = (2, [0, 1], null),
        [AddMultipleToInventory] = (3, [1, 2], null),
        [0x8117] = (3, [1, 2], 0),
        [0x80e8] = (2, [1], null),
        [0x80ff] = (3, [2], -1),
        [0x80ed] = (2, [1], null),
        [0x8147] = (2, [0, 1], null),
        [FloatMessage] = (3, [2], null),
    };

    private static int Pop(
        List<int> stack,
        ClassicIntProgram program,
        string procedure,
        int offset)
    {
        if (stack.Count == 0)
            throw Failure(program, procedure, offset, "stack-underflow");
        var index = stack.Count - 1;
        var value = stack[index];
        stack.RemoveAt(index);
        return value;
    }

    private static void Store(
        Dictionary<int, int> values,
        List<int> stack,
        ClassicIntProgram program,
        string procedure,
        int offset,
        bool indexOnTop)
    {
        var first = Pop(stack, program, procedure, offset);
        var second = Pop(stack, program, procedure, offset);
        values[indexOnTop ? first : second] = indexOnTop ? second : first;
    }

    private static TValue Read<TKey, TValue>(
        IReadOnlyDictionary<TKey, TValue> values,
        TKey key,
        ClassicIntProgram program,
        string procedure,
        int offset,
        string kind) where TKey : notnull =>
        values.TryGetValue(key, out var value)
            ? value
            : throw Failure(program, procedure, offset, $"missing-{kind}:{key}");

    private static int ReadOrInitialize(
        IDictionary<int, int> values,
        int index,
        ClassicIntProgram program,
        string procedure,
        int offset,
        string kind)
    {
        if (index < 0)
            throw Failure(program, procedure, offset, $"invalid-{kind}");
        if (!values.TryGetValue(index, out var value))
            values.Add(index, value);
        return value;
    }

    private static void Binary(
        List<int> stack,
        Func<int, int, int> operation,
        ClassicIntProgram program,
        string procedure,
        int offset)
    {
        var right = Pop(stack, program, procedure, offset);
        var left = Pop(stack, program, procedure, offset);
        stack.Add(operation(left, right));
    }

    private static int Bool(bool value) => value ? 1 : 0;

    private static InvalidOperationException Failure(
        ClassicIntProgram program,
        string procedure,
        int offset,
        string reason) =>
        new($"Classic INT procedure failed: {program.Identity}:{procedure}:" +
            $"0x{offset:x}:{reason}.");
}
