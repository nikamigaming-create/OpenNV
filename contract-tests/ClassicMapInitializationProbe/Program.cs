using System.Text.Json;
using OpenNV.Runtime.Campaigns.Classic;
using OpenNV.Runtime.Campaigns.Classic.Native;

if (args.Length >= 3 && args[0] == "--tactics-terrain")
{
    TacticsTerrainProbe.Owned(args[1], args[2], args[3..]);
    return;
}

if (args.Length == 3 && args[0] == "--tactics-country")
{
    TacticsCountryProbe.Owned(args[1], args[2]);
    return;
}

if (args.Length == 2 && args[0] == "--tactics-shape-view")
{
    TacticsFittingProbe.Inspect(args[1]);
    return;
}

if (args.Length == 3 && args[0] == "--tactics-fittings")
{
    TacticsFittingProbe.Owned(args[1], args[2]);
    return;
}

if (args.Length == 3 && args[0] == "--tactics-power")
{
    TacticsPowerProbe.Owned(args[1], args[2]);
    return;
}

if (args.Length >= 3 && args[0] == "--tactics-craters")
{
    TacticsCraterProbe.Owned(args[1], args[2], args[3..]);
    return;
}

if (args.Length >= 3 && args[0] == "--tactics-walls")
{
    TacticsWallProbe.Owned(args[1], args[2], args[3..]);
    return;
}

if (args.Length > 1 && args[0] == "--lamp-materials")
{
    ClassicSignProbe.CheckMaterials(args[1..]);
    return;
}

if (args.Length == 2 && args[0] == "--ridges")
{
    ClassicRidgeProbe.Run(args[1]);
    return;
}

if (args.Length != 0 && args[0] == "--outline")
{
    ClassicOutlineProbe.Run(args);
    return;
}

if (args.Length != 0 && args[0] == "--passage")
{
    ClassicPassageProbe.Run(args);
    return;
}

if (args.Length != 0 && args[0] == "--approaches")
{
    ClassicApproachProbe.Run(args);
    return;
}

ClassicPaintProbe.Run();
ClassicWallProbe.Run();
ClassicSignProbe.Run();
ClassicCanvasProbe.Run();
ClassicSpatialProbe.Run();
ClassicRoadProbe.Run();
ClassicSupportProbe.Run();
const string cities = """
    [Area 0]
    area_name = West
    start_state = on
    world_pos = 8,12
    entrance_0 = off,1,1,Closed,0,4,1
    entrance_1 = On,4,7,Market,-1,-1,0 ; source default
    [Area 1]
    area_name = East
    start_state = On
    world_pos = 35,42
    entrance_0 = on,2,3,Square,2,108,5
    [Area 2]
    start_state = Off
    """;
static ClassicTravelStop[] ReadStops(string text) =>
    ClassicMapCatalog.ReadCities(System.Text.Encoding.Latin1.GetBytes(text), name => "maps/" + name.ToLowerInvariant() + ".map");
var cityStops = ReadStops(cities);
if (cityStops is not [{ Area: "West", MapPath: "maps/market.map", Elevation: -1, Tile: -1, X: 8, Y: 12 },
    { Area: "East", MapPath: "maps/square.map", Tile: 108, Rotation: 5, Elevation: 2 }])
    throw new InvalidDataException("Wrong overland order, entrance gate, or fallback values.");
foreach (var invalid in new[] { cities.Replace("2,108,5", "2,108,6"), cities + "\n[Area 0]", cities.Replace("start_state = on", "start_state = hidden"),
    cities.Replace("2,108,5", "2,40000,5"), cities.Replace("8,12", "-1,12"), cities.Replace("2,108,5", "2,108") })
{
    try { _ = ReadStops(invalid); }
    catch (InvalidDataException) { continue; }
    throw new InvalidOperationException("Invalid overland table was accepted.");
}
Console.WriteLine("OPENNV_CLASSIC_TRAVEL_TABLE_PASS sourceOrder=true closedExcluded=true malformed=refused");

if (ClassicCombatLight.Ambient(0) != 16384 || ClassicCombatLight.Ambient(50) != 40960 ||
    ClassicCombatLight.Ambient(100) != 65536 ||
    !new[] { 26214, 26215, 39321, 39322, 52428, 52429 }.Select(ClassicCombatLight.Penalty)
        .SequenceEqual([40, 25, 25, 10, 10, 0]) ||
    ClassicCombatLight.Resolve(50, [new(65536, 3, 1)]) != 10 ||
    ClassicCombatLight.Resolve(50, [new(65536, 3, 0)]) != 0 ||
    ClassicCombatLight.Resolve(50, [new(65536, 3, 4)]) != 10 ||
    ClassicCombatLight.Resolve(50, [new(65536, 3, 1), new(65536, 3, 1)]) != 0 ||
    // Two rings into a four ring lamp half its light is gone, whatever the map's own darkness.
    ClassicCombatLight.Resolve(0, [new(65536, 3, 2)]) != 25)
    throw new InvalidOperationException("Classic light threshold or first-ring attenuation changed.");
Console.WriteLine("OPENNV_CLASSIC_COMBAT_LIGHT_PASS boundary=true adjacent=true attenuation=true");

using var document = JsonDocument.Parse("""
    {
      "objects": {
        "totalTopLevelObjects": 2,
        "elevations": [
          {
            "elevation": 0,
            "objects": [
              {
                "sourceOffset": 100,
                "serial": 2,
                "elevation": 0,
                "sid": "04000001",
                "scriptIndex": 750,
                "inventory": [
                  {
                    "object": {
                      "sourceOffset": 160,
                      "serial": 1,
                      "elevation": 0,
                      "sid": "ffffffff",
                      "scriptIndex": -1,
                      "inventory": []
                    }
                  }
                ]
              },
              {
                "sourceOffset": 220,
                "serial": 3,
                "elevation": 0,
                "sid": "ffffffff",
                "scriptIndex": 23,
                "inventory": []
              }
            ]
          }
        ]
      },
      "scriptLists": [
        {
          "type": 4,
          "extentCount": 1,
          "liveCount": 1,
          "extents": [
            {
              "index": 0,
              "length": 1,
              "slots": [
                { "slot": 0, "sid": "04000001" },
                { "slot": 1, "sid": "cccccccc" }
              ]
            }
          ]
        }
      ]
    }
    """);

var initialization = ClassicMapInitializationOwner.Parse(document.RootElement);
if (!initialization.Objects.Select(row => row.SourceOffset).SequenceEqual([100, 160, 220]) ||
    !initialization.Objects.Select(row => row.Serial).SequenceEqual([2, 1, 3]) ||
    initialization.Objects[1].InventoryDepth != 1 ||
    initialization.ScriptSlots.Count != 1 ||
    initialization.ScriptSlots[0].Sid != "04000001" ||
    initialization.ScriptedObjects.Single().Serial != 2)
    throw new InvalidOperationException(
        "Classic MAP source initialization ordering or live-slot join drifted.");

using var intDocument = JsonDocument.Parse("""
    {
      "schema": "opennv-classic-map-int-initialization/v1",
      "engineInterleavingTransported": false,
      "mapHeader": {
        "storedScriptIndex": 0,
        "indexSemantics": "MAP-header-zero-means-no-program",
        "program": null
      },
      "liveScriptSlots": [{
        "order": 0,
        "type": 4,
        "extent": 0,
        "slot": 0,
        "sid": "04000001",
        "scriptIndex": 750,
        "program": {
          "scriptsListIndex": 750,
          "program": "ACKlint.int",
          "logicalPath": "scripts\\acklint.int",
          "sha256": "1111111111111111111111111111111111111111111111111111111111111111",
          "inventory": {
            "schema": "opennv-classic-int-initialization-inventory/v3",
            "randomOpcode": "80b4",
            "procedures": [{
              "name": "map_enter_p_proc",
              "bodyOffset": 200,
              "bodyEndOffset": 260,
              "canonicalEpilogueOffset": null,
              "instructions": [
                { "offset": 200, "opcode": "802b", "operand": null },
                { "offset": 202, "opcode": "c001", "operand": 236 },
                { "offset": 208, "opcode": "c001", "operand": 0 },
                { "offset": 214, "opcode": "802f", "operand": null },
                { "offset": 216, "opcode": "c001", "operand": 99 },
                { "offset": 222, "opcode": "c001", "operand": 3 },
                { "offset": 228, "opcode": "8013", "operand": null },
                { "offset": 236, "opcode": "c001", "operand": 9 },
                { "offset": 242, "opcode": "c001", "operand": 3 },
                { "offset": 248, "opcode": "8013", "operand": null },
                { "offset": 250, "opcode": "801c", "operand": null }
              ]
            }],
            "randomSites": [{
              "procedure": "map_enter_p_proc",
              "offset": 212,
              "operandKind": "literal-inclusive-range",
              "minimum": 1,
              "maximum": 5,
              "expressionStatus": "executable",
              "unsupported": null,
              "minimumExpression": {
                "kind": "literal", "offset": 200, "value": 1, "arguments": []
              },
              "maximumExpression": {
                "kind": "literal", "offset": 206, "value": 5, "arguments": []
              }
            }, {
              "procedure": "map_enter_p_proc",
              "offset": 224,
              "operandKind": "source-stack-expression",
              "minimum": null,
              "maximum": null,
              "expressionStatus": "executable",
              "unsupported": null,
              "minimumExpression": {
                "kind": "literal", "offset": 212, "value": 1, "arguments": []
              },
              "maximumExpression": {
                "kind": "critter-stat", "offset": 220, "value": null,
                "arguments": [
                  { "kind": "dude-object", "offset": 214, "value": null, "arguments": [] },
                  { "kind": "literal", "offset": 216, "value": 6, "arguments": [] }
                ]
              }
            }]
          }
        }
      }],
      "randomSites": [{
        "owner": "live-map-script-slot",
        "sid": "04000001",
        "program": "ACKlint.int",
        "procedure": "map_enter_p_proc",
        "offset": 212,
        "operandKind": "literal-inclusive-range",
        "minimum": 1,
        "maximum": 5,
        "expressionStatus": "executable",
        "unsupported": null,
        "minimumExpression": {
          "kind": "literal", "offset": 200, "value": 1, "arguments": []
        },
        "maximumExpression": {
          "kind": "literal", "offset": 206, "value": 5, "arguments": []
        }
      }, {
        "owner": "live-map-script-slot",
        "sid": "04000001",
        "program": "ACKlint.int",
        "procedure": "map_enter_p_proc",
        "offset": 224,
        "operandKind": "source-stack-expression",
        "minimum": null,
        "maximum": null,
        "expressionStatus": "executable",
        "unsupported": null,
        "minimumExpression": {
          "kind": "literal", "offset": 212, "value": 1, "arguments": []
        },
        "maximumExpression": {
          "kind": "critter-stat", "offset": 220, "value": null,
          "arguments": [
            { "kind": "dude-object", "offset": 214, "value": null, "arguments": [] },
            { "kind": "literal", "offset": 216, "value": 6, "arguments": [] }
          ]
        }
      }]
    }
    """);
var intInitialization = ClassicMapIntInitializationOwner.Parse(
    intDocument.RootElement,
    initialization);
if (intInitialization.EngineInterleavingTransported ||
    intInitialization.HeaderProgram is not null ||
    intInitialization.ScriptSlots.Single().Program.ScriptsListIndex != 750 ||
    intInitialization.RandomSites.Count != 2 ||
    intInitialization.RandomSites[0].Minimum != 1 ||
    intInitialization.RandomSites[0].Maximum != 5 ||
    intInitialization.RandomSites[1].OperandKind != "source-stack-expression" ||
    intInitialization.RandomSites[1].Minimum is not null ||
    intInitialization.RandomSites[1].Maximum is not null)
    throw new InvalidOperationException(
        "Classic MAP INT initialization contract drifted.");

using var randomDocument = JsonDocument.Parse(File.ReadAllBytes(
    Path.Combine("runtime", "config", "classic-retail-random-fo2-1.02-v1.json")));
var randomContract = ClassicRetailRandomContract.Parse(randomDocument.RootElement);
using var firstGamePolicy = JsonDocument.Parse(File.ReadAllBytes(
    Path.Combine("runtime", "config", "classic-retail-random-fo1-v1.json")));
var firstGameRandom = ClassicRetailRandomContract.Parse(firstGamePolicy.RootElement);
foreach (var (policy, campaign, other) in new[]
{
    (firstGameRandom, "fallout-1", "fallout-2"),
    (randomContract, "fallout-2", "fallout-1")
})
{
    policy.RequireCampaign(campaign);
    try
    {
        policy.RequireCampaign(other);
        throw new InvalidOperationException("Classic campaign accepted another game's random contract.");
    }
    catch (NotSupportedException) { }
    var processSeed = ClassicRetailSeedOwner.Initialize(1234567, policy);
    var newGame = ClassicRetailSeedOwner.ResetForNewGame(processSeed.SeedState, policy);
    var loaded = ClassicRetailSeedOwner.ResetForLoad(newGame.SeedState, policy);
    if (processSeed.Seed != 13385745 || processSeed.SeedState.MixerState != 1074874845U ||
        loaded.Seed != 30095676 || loaded.SeedState.MixerState != 3107738659U ||
        newGame.Seed != 1 || newGame.SeedState.MixerState != processSeed.SeedState.MixerState)
        throw new InvalidOperationException("Classic per-process seed, new-game reset or load sequence changed.");
    var stream = newGame.RandomState;
    foreach (var expected in new[] { 11, 50, 100, 17, 27, 70 })
    {
        var roll = ClassicRetailRandom.Next(stream, 1, 100, policy);
        if (roll.Value != expected) throw new InvalidOperationException("Classic shuffle/range changed.");
        stream = roll.State;
    }
    try
    {
        (policy.ExternalSeed with { CombinedMask = 17 }).Validate();
        throw new InvalidOperationException("Classic seed accepted a sparse mask.");
    }
    catch (InvalidOperationException error) when (error.Message.StartsWith("Classic retail external-seed", StringComparison.Ordinal)) { }
}
{
    var walk = new ClassicIntMovement(83, 101, 104, 0) { PriorAnimationCommands = 2 };
    ClassicIntAnimationCommand[] sequence = [new(2, 83), new(1, 1), new(3, 0)];
    if (ClassicActorMotion.ValidateRegistration([], sequence) != 83 ||
        ClassicActorMotion.ValidateRegistration([], sequence[1..]) is not null ||
        ClassicActorMotion.ValidateRegistration([walk], sequence) != 83 ||
        ClassicActorMotion.ValidateRegistration([walk with { PriorAnimationCommands = 1 }], sequence[1..]) is not null ||
        ClassicActorMotion.ValidateRegistration([], [new(2, 83, SuppressedByCombat: true)]) is not null)
        throw new InvalidOperationException("Actor walk clear or registration order changed.");
    void RefuseAnimation(ClassicIntMovement move, ClassicIntAnimationCommand[] commands)
    {
        try { ClassicActorMotion.ValidateRegistration([move], commands); }
        catch (NotSupportedException) { return; }
        throw new InvalidOperationException("Actor walk accepted an invalid animation transaction.");
    }
    RefuseAnimation(walk with { PriorAnimationCommands = 0 }, sequence);
    RefuseAnimation(walk with { PriorAnimationCommands = 3 }, sequence);
    RefuseAnimation(walk with { ObjectHandle = 42 }, sequence);
    RefuseAnimation(walk with { Speed = 1 }, sequence);
    RefuseAnimation(walk, [sequence[0], new(1, 1, SuppressedByCombat: true), sequence[2]]);
    RefuseAnimation(walk, [sequence[0], sequence[1]]);
    Console.WriteLine("OPENNV_ACTOR_WALK_REGISTRATION_PASS ordering=true clear=true mixedSuppressionRejected=true");
}
var randomState = ClassicRetailRandomLifecycle.Initialize(1, randomContract);
using var timerDocument = JsonDocument.Parse(File.ReadAllBytes(
    Path.Combine("runtime", "config", "classic-int-time-v1.json")));
var timerContract = ClassicIntTimerContract.Parse(timerDocument.RootElement);
var timerState = ClassicIntTimerOwner.Schedule(
    ClassicIntTimerState.Initial,
    200,
    ClassicIntTimerOwner.GameTicks(timerContract, 2),
    7);
timerState = ClassicIntTimerOwner.Schedule(
    timerState,
    200,
    ClassicIntTimerOwner.GameTicks(timerContract, 2),
    8);
var timerWorld = new ClassicIntWorldObjectState(
    false,
    new Dictionary<int, ClassicIntDoorObjectState>())
{
    Objects = new Dictionary<int, ClassicIntWorldObject>
    {
        [200] = new(200, 1, 100, 0, true),
    },
    Timers = timerState,
};
var restoredTimerWorld = ClassicIntWorldObjectState.Restore(
    JsonSerializer.SerializeToElement(timerWorld.Save()));
var firstTimer = ClassicIntTimerOwner.TakeNextDue(
    restoredTimerWorld.Timers,
    ClassicIntTimerOwner.GameTicks(timerContract, 2));
var secondTimer = ClassicIntTimerOwner.TakeNextDue(
    firstTimer.State,
    ClassicIntTimerOwner.GameTicks(timerContract, 2));
if (firstTimer.Event.FixedParameter != 7 ||
    secondTimer.Event.FixedParameter != 8 ||
    secondTimer.State.Pending.Count != 0 ||
    secondTimer.State.CurrentTick !=
        ClassicIntTimerOwner.GameTicks(timerContract, 2))
    throw new InvalidOperationException(
        "Classic INT timer ordering or save state drifted.");
var lateTimer = ClassicIntTimerOwner.TakeNextDue(restoredTimerWorld.Timers, 35);
var rescheduled = ClassicIntTimerOwner.Schedule(lateTimer.State, 200, 10, 10);
var lateCold = ClassicIntWorldObjectState.Restore(JsonSerializer.SerializeToElement(
    (timerWorld with { Timers = rescheduled }).Save()));
var lateSecond = ClassicIntTimerOwner.TakeNextDue(lateCold.Timers, 35);
if (lateTimer.State.CurrentTick != 35 || lateTimer.Event.DueTick != 20 ||
    lateSecond.Event.FixedParameter != 8 || lateSecond.State.CurrentTick != 35 ||
    lateSecond.State.Pending is not [{ DueTick: 45, FixedParameter: 10 }] ||
    ClassicIntTimerOwner.GameTicks(timerContract, -1) != 0 ||
    ClassicIntTimerOwner.GameTicks(timerContract, int.MinValue) != 0)
    throw new InvalidOperationException("Late timers lost dispatch time, source ordering or cold continuation.");
try
{
    _ = ClassicIntTimerOwner.AdvanceIdle(lateCold.Timers, 35);
    throw new Exception("Idle clock skipped an overdue timer.");
}
catch (InvalidOperationException) { }
Console.WriteLine("OPENNV_CLASSIC_TIMER_DISPATCH_CLOCK_PASS late=true rescheduleFromNow=true overdueCold=true noSkip=true");
var messageHandles = Enumerable.Range(100, 24).ToDictionary(
    messageId => (MessageList: 344, MessageId: messageId),
    messageId => 9000 + messageId);
var gameContext = new ClassicIntExpressionContext(
        new Dictionary<int, int>(),
        new Dictionary<int, int>(),
        new Dictionary<int, int>(),
        new Dictionary<int, int>(),
        new Dictionary<int, int>(),
        100,
        200,
        1,
        1,
        new Dictionary<(int, int), int> { [(100, 6)] = 3 },
        new Dictionary<(int, int), int>(),
        new Dictionary<int, int>(),
        messageHandles,
        new Dictionary<string, int>(),
        0,
        0,
        0,
        new ClassicIntObjectHandleTable(
            new Dictionary<ClassicIntObjectCreation, int>()));
var expressionResult = ClassicIntExpressionOwner.EvaluateRandomSite(
    intInitialization.RandomSites[1],
    gameContext,
    randomState,
    randomContract);
if (expressionResult.Value is < 1 or > 3 ||
    expressionResult.RandomState.Events.Count != randomState.Events.Count + 1)
    throw new InvalidOperationException(
        "Classic INT source expression evaluation or RANDOM consumption drifted.");

// Object cancellation removes every matching event without advancing time or
// consuming sequence numbers. A failed script cannot cancel the caller's queue.
var cancelTimers = ClassicIntTimerOwner.Schedule(timerState, 201, 10, 9);
var cancelWorld = timerWorld with
{
    Timers = cancelTimers,
    Objects = new Dictionary<int, ClassicIntWorldObject>
    {
        [200] = new(200, 1, 100, 0, true),
        [201] = new(201, 2, 101, 0, true),
    },
};
var cancelState = new ClassicIntProcedureState(new Dictionary<int, int>(), new Dictionary<int, int>(),
    new Dictionary<int, int>(), new Dictionary<int, int>(), new Dictionary<int, int>(), [], null);
ClassicIntProgram CancelProgram(ushort terminal)
{
    ClassicIntInstruction[] code = [new(0, 0x80bc, null), new(2, 0x80f1, null), new(4, terminal, null)];
    var procedure = new ClassicIntProcedure("cancel", 0, null, code);
    return new("synthetic-cancel", [procedure], new Dictionary<string, ClassicIntProcedure> { ["cancel"] = procedure },
        code.ToDictionary(row => row.Offset), new Dictionary<int, string>(), new Dictionary<int, string>());
}
var cancelled = ClassicIntProcedureVm.Execute(CancelProgram(0x801c), "cancel", cancelState, gameContext, cancelWorld, null, 3);
var remaining = cancelled.WorldObjects.Timers;
if (remaining.CurrentTick != cancelTimers.CurrentTick || remaining.NextSequence != cancelTimers.NextSequence ||
    !remaining.Pending.SequenceEqual(cancelTimers.Pending.Where(row => row.TargetHandle == 201)) ||
    cancelled.State.ValueStack.Count != 0 || cancelWorld.Timers.Pending.Count != 3)
    throw new InvalidOperationException("INT timer removal changed another target, clock, sequence, stack or source state.");
var coldCancellation = ClassicIntWorldObjectState.Restore(JsonSerializer.SerializeToElement(cancelled.WorldObjects.Save()));
var repeated = ClassicIntProcedureVm.Execute(CancelProgram(0x801c), "cancel", cancelState, gameContext, coldCancellation, null, 3);
if (JsonSerializer.Serialize(repeated.WorldObjects.Timers) != JsonSerializer.Serialize(remaining))
    throw new InvalidOperationException("Empty/cold timer removal was not idempotent.");
// Whoever is gone has no events left to cancel; everybody else keeps theirs.
foreach (var target in new[] { 0, 999 })
{
    var absent = ClassicIntProcedureVm.Execute(CancelProgram(0x801c), "cancel", cancelState,
        gameContext with { SelfObject = target }, cancelWorld, null, 3);
    if (!absent.WorldObjects.Timers.Pending.SequenceEqual(cancelTimers.Pending))
        throw new InvalidOperationException("Cancelling a missing object's timers touched another object's.");
}
try
{
    _ = ClassicIntProcedureVm.Execute(CancelProgram(0xffff), "cancel", cancelState, gameContext, cancelWorld, null, 3);
    throw new Exception("An unknown command was accepted.");
}
catch (InvalidOperationException) { }
if (cancelWorld.Timers.Pending.Count != 3) throw new InvalidOperationException("Failed script cancelled live timers.");
Console.WriteLine("OPENNV_CLASSIC_TIMER_REMOVAL_PASS allTargetEvents=true unrelatedPreserved=true clockUnchanged=true cold=true atomic=true");
ClassicNestedUseProbe.Run(gameContext);
ClassicModuleInitializerProbe.Run(gameContext);
ClassicScriptLanguageProbe.Run(gameContext);
ClassicEventDispatchProbe.Run(gameContext);
ClassicMapLocalsProbe.Run(gameContext);
ClassicAcmProbe.Run();
ClassicFilmProbe.Run();
ClassicWildlifeProbe.Run();
ClassicLandmarkProbe.Run();
ClassicSiteProbe.Run();
TacticsSceneryProbe.Check();
TacticsTerrainProbe.Check();
TacticsCraterProbe.Check();
TacticsPowerProbe.Check();
TacticsFittingProbe.Check();
ClassicScriptSoundsProbe.Run();
ClassicComparisonProbe.Run(gameContext);
ClassicFo1StartingSkillsProbe.Run(gameContext);
ClassicItemTransferProbe.Run(gameContext);
ClassicFightProbe.Run();
ClassicWalkProbe.Run();

var procedureProgram = ClassicIntProcedureVm.Parse(
    intDocument.RootElement.GetProperty("liveScriptSlots")[0]
        .GetProperty("program").GetProperty("inventory"),
    "ACKlint.int");
var procedureResult = ClassicIntProcedureVm.Execute(
    procedureProgram,
    "map_enter_p_proc",
    new ClassicIntProcedureState(
        new Dictionary<int, int>(),
        new Dictionary<int, int>(),
        new Dictionary<int, int>(),
        new Dictionary<int, int>(),
        new Dictionary<int, int>(),
        [],
        randomState),
    gameContext,
    ClassicIntWorldObjectState.Empty,
    randomContract,
    procedureProgram.Procedures["map_enter_p_proc"].Instructions.Count);
if (procedureResult.State.ProgramVariables[3] != 9 ||
    procedureResult.ExecutedInstructions != 8)
    throw new InvalidOperationException(
        "Classic INT procedure stack/store/return execution drifted.");

using var callDocument = JsonDocument.Parse("""
    { "procedures": [{
      "name": "caller", "bodyOffset": 100, "canonicalEpilogueOffset": 132,
      "instructions": [
        { "offset": 100, "opcode": "802b", "operand": null },
        { "offset": 102, "opcode": "c001", "operand": 124 },
        { "offset": 108, "opcode": "800d", "operand": null },
        { "offset": 110, "opcode": "c001", "operand": 0 },
        { "offset": 116, "opcode": "c001", "operand": 1 },
        { "offset": 122, "opcode": "8005", "operand": null },
        { "offset": 124, "opcode": "c001", "operand": 7 },
        { "offset": 130, "opcode": "8013", "operand": null },
        { "offset": 132, "opcode": "c001", "operand": 0 },
        { "offset": 138, "opcode": "800d", "operand": null },
        { "offset": 140, "opcode": "8019", "operand": null },
        { "offset": 142, "opcode": "802a", "operand": null },
        { "offset": 144, "opcode": "8029", "operand": null },
        { "offset": 146, "opcode": "800c", "operand": null },
        { "offset": 148, "opcode": "801c", "operand": null },
        { "offset": 150, "opcode": "802a", "operand": null },
        { "offset": 152, "opcode": "8029", "operand": null },
        { "offset": 154, "opcode": "801c", "operand": null }
      ]
    }, {
      "name": "callee", "bodyOffset": 200, "canonicalEpilogueOffset": 202,
      "instructions": [
        { "offset": 200, "opcode": "802b", "operand": null },
        { "offset": 202, "opcode": "c001", "operand": 0 },
        { "offset": 208, "opcode": "800d", "operand": null },
        { "offset": 210, "opcode": "8019", "operand": null },
        { "offset": 212, "opcode": "802a", "operand": null },
        { "offset": 214, "opcode": "8029", "operand": null },
        { "offset": 216, "opcode": "800c", "operand": null },
        { "offset": 218, "opcode": "801c", "operand": null },
        { "offset": 220, "opcode": "802a", "operand": null },
        { "offset": 222, "opcode": "8029", "operand": null },
        { "offset": 224, "opcode": "801c", "operand": null }
      ]
    }] }
    """);
var callProgram = ClassicIntProcedureVm.Parse(callDocument.RootElement, "abi.int");
var callResult = ClassicIntProcedureVm.Execute(
    callProgram, "caller",
    new ClassicIntProcedureState(
        new Dictionary<int, int>(), new Dictionary<int, int>(),
        new Dictionary<int, int>(), new Dictionary<int, int>(),
        new Dictionary<int, int>(), [], randomState),
    gameContext, ClassicIntWorldObjectState.Empty, randomContract, 29);
if (callResult.State.ProgramVariables[7] != 0 ||
    callResult.ExecutedInstructions != 29 || callResult.ReturnValue != 0)
    throw new InvalidOperationException(
        "Classic INT call/D-A return ABI execution drifted.");

using var missingScript = JsonDocument.Parse("""
    {
      "objects": {
        "totalTopLevelObjects": 1,
        "elevations": [{
          "elevation": 0,
          "objects": [{
            "sourceOffset": 100,
            "serial": 1,
            "elevation": 0,
            "sid": "04000001",
            "scriptIndex": 750,
            "inventory": []
          }]
        }]
      },
      "scriptLists": []
    }
    """);
try
{
    _ = ClassicMapInitializationOwner.Parse(missingScript.RootElement);
    throw new InvalidOperationException("Missing live script slot was accepted.");
}
catch (InvalidOperationException exception) when (
    exception.Message.StartsWith(
        "Classic MAP scripted objects have no live script slot",
        StringComparison.Ordinal))
{
}

foreach (var path in args)
{
    using var ownedDocument = JsonDocument.Parse(File.ReadAllBytes(path));
    if (ownedDocument.RootElement.TryGetProperty(
            "initializationScripts",
            out var ownedScripts))
    {
        var programs = ownedScripts.GetProperty("liveScriptSlots").EnumerateArray()
            .Select(row => row.GetProperty("program")).ToArray();
        if (ownedDocument.RootElement.TryGetProperty("map", out var ownedMapSource) &&
            ownedMapSource.TryGetProperty("objects", out _))
        {
            var ownedMap = ClassicMapInitializationOwner.Parse(ownedMapSource);
            var parsedInitialization = ClassicMapIntInitializationOwner.Parse(
                ownedScripts, ownedMap);
            if (ownedDocument.RootElement.TryGetProperty(
                    "villageIntRoles", out var villageRoles))
            {
                foreach (var roleSource in villageRoles.EnumerateObject())
                {
                    var actor = roleSource.Value.GetProperty("actor");
                    var scriptIndex = actor.GetProperty("scriptIndex").GetInt32();
                    var program = parsedInitialization.ScriptSlots.Single(row =>
                        row.ScriptIndex == scriptIndex).Program;
                    var globalVariables = roleSource.Value
                        .GetProperty("initialGlobalVariables").EnumerateObject()
                        .ToDictionary(
                            row => int.Parse(row.Name),
                            row => row.Value.GetProperty("initialValue").GetInt32());
                    var metarules = roleSource.Value.GetProperty("mapEnterMetarules")
                        .EnumerateObject().ToDictionary(
                            row => (
                                row.Value.GetProperty("rule").GetInt32(),
                                row.Value.GetProperty("argument").GetInt32()),
                            _ => 0);
                    var state = new ClassicIntProcedureState(
                        new Dictionary<int, int>(), new Dictionary<int, int>(),
                        new Dictionary<int, int>(), new Dictionary<int, int>(),
                        globalVariables, [], randomState);
                    var roleContext = gameContext with
                    {
                        GlobalVariables = globalVariables,
                        MetaruleValues = metarules,
                        CurrentMapIndex = 4,
                    };
                    var budget = program.ExecutableProgram
                        .Procedures["map_enter_p_proc"].Instructions.Count;
                    var roleWorld = new ClassicIntWorldObjectState(
                        false,
                        new Dictionary<int, ClassicIntDoorObjectState>())
                    {
                        Objects = new Dictionary<int, ClassicIntWorldObject>
                        {
                            [gameContext.SelfObject] = new(
                                gameContext.SelfObject,
                                null,
                                actor.GetProperty("tile").GetInt32(),
                                actor.GetProperty("elevation").GetInt32(),
                                true),
                        },
                    };
                    var entered = ClassicIntEventDispatcher.Execute(
                        program, "map_enter_p_proc", state, roleContext,
                        roleWorld, randomContract, budget);
                    if (entered.ExecutedInstructions <= 0 ||
                        entered.ExecutedInstructions > budget ||
                        entered.State.ValueStack.Count != 0 ||
                        entered.WorldObjects.TraitAssignments.Count != 2 ||
                        entered.WorldObjects.TraitAssignments.Any(row =>
                            row.ObjectHandle != gameContext.SelfObject))
                        throw new InvalidOperationException(
                            $"Owned ARVILLAG {roleSource.Name} map-enter drifted: " +
                            $"executed={entered.ExecutedInstructions}/{budget}; " +
                            $"stack={entered.State.ValueStack.Count}; " +
                            $"traits={entered.WorldObjects.TraitAssignments.Count}.");
                    var restored = ClassicIntWorldObjectState.Restore(
                        JsonSerializer.SerializeToElement(
                            entered.WorldObjects.Save()));
                    if (!restored.TraitAssignments.SequenceEqual(
                            entered.WorldObjects.TraitAssignments))
                        throw new InvalidOperationException(
                            $"Owned ARVILLAG {roleSource.Name} save state drifted.");
                    Console.WriteLine(
                        $"{Path.GetFileName(path)}|{program.Program}|" +
                        $"map_enter_p_proc|{entered.ExecutedInstructions}");
                    if (roleSource.Name == "elder")
                    {
                        var critterStats = roleSource.Value.GetProperty("critterStats")
                            .EnumerateArray().Select(row => row.GetInt32()).ToArray();
                        var dialogueMessages = roleSource.Value
                            .GetProperty("messageCatalog");
                        var messageList = dialogueMessages
                            .GetProperty("messageListId").GetInt32();
                        var dialogueStats = critterStats.Select((value, index) =>
                                (Key: (gameContext.SelfObject, index), Value: value))
                            .ToDictionary(row => row.Key, row => row.Value);
                        dialogueStats[(gameContext.DudeObject, 3)] = 5;
                        dialogueStats[(gameContext.DudeObject, 4)] = 5;
                        dialogueStats[(gameContext.DudeObject, 34)] = 0;
                        var talkContext = roleContext with
                        {
                            CritterStats = dialogueStats,
                            Traits = new Dictionary<(int, int, int), int>(),
                            GameTime = ClassicIntTimerOwner.ScriptTime(ClassicIntTimerState.Initial.CurrentTick),
                            MessageHandles = dialogueMessages.GetProperty("messages")
                                .EnumerateObject().ToDictionary(
                                    row => (messageList, int.Parse(row.Name)),
                                    row => int.Parse(row.Name)),
                        };
                        var talkBudget = program.ExecutableProgram.Procedures.Values
                            .Sum(row => row.Instructions.Count);
                        var looked = ClassicIntEventDispatcher.Execute(
                            program, "look_at_p_proc", entered.State, talkContext,
                            entered.WorldObjects, randomContract, talkBudget);
                        if (!looked.WorldObjects.ScriptOverrides ||
                            looked.MessageEffects is not [
                                {
                                    MessageList: var lookList,
                                    MessageId: var lookMessage
                                }] ||
                            lookList != messageList ||
                            !dialogueMessages.GetProperty("messages")
                                .TryGetProperty(lookMessage.ToString(), out _))
                            throw new InvalidOperationException(
                                "Owned ARVILLAG Elder look dispatch drifted.");
                        var talked = ClassicIntEventDispatcher.Execute(
                            program, "talk_p_proc", entered.State, talkContext,
                            entered.WorldObjects, randomContract, talkBudget);
                        var optionSummary = string.Join(",", talked.WorldObjects
                            .DialogueOptions.Select(row =>
                                $"{row.MessageId}:{row.TargetProcedureIndex}"));
                        var globalDelta = string.Join(",", talked.State.GlobalVariables
                            .Where(row => !entered.State.GlobalVariables.TryGetValue(
                                row.Key, out var before) || before != row.Value)
                            .Select(row => $"{row.Key}:{row.Value}"));
                        var localDelta = string.Join(",", talked.State.LocalVariables
                            .Where(row => !entered.State.LocalVariables.TryGetValue(
                                row.Key, out var before) || before != row.Value)
                            .Select(row => $"{row.Key}:{row.Value}"));
                        var programDelta = string.Join(",", talked.State.ProgramVariables
                            .Where(row => !entered.State.ProgramVariables.TryGetValue(
                                row.Key, out var before) || before != row.Value)
                            .Select(row => $"{row.Key}:{row.Value}"));
                        if (!talked.WorldObjects.DialogueReady ||
                            talked.WorldObjects.DialogueStart is null ||
                            talked.WorldObjects.DialogueReplies.Count != 1 ||
                            talked.WorldObjects.DialogueReplies[0].MessageId != 103 ||
                            !talked.WorldObjects.DialogueOptions.Select(row =>
                                    (row.MessageId, row.TargetProcedureIndex))
                                .SequenceEqual([(104, 21), (105, 31), (106, 24)]) ||
                            talked.State.GlobalVariables[41] != 1 ||
                            talked.State.GlobalVariables[531] != 1 ||
                            talked.State.ProgramVariables[21] != 1)
                            throw new InvalidOperationException(
                                "Owned ARVILLAG Elder normal-arrival dialogue drifted: " +
                                $"reply={string.Join(',', talked.WorldObjects.DialogueReplies.Select(row => row.MessageId))}; " +
                                $"options={optionSummary}; " +
                                $"globals={globalDelta}; locals={localDelta}; " +
                                $"program={programDelta}.");
                        var restoredTalkState = ClassicIntProcedureState.Restore(
                            JsonSerializer.SerializeToElement(talked.State.Save()),
                            randomContract);
                        var restoredTalkWorld = ClassicIntWorldObjectState.Restore(
                            JsonSerializer.SerializeToElement(
                                talked.WorldObjects.Save()));
                        if (!restoredTalkState.GlobalVariables.SequenceEqual(
                                talked.State.GlobalVariables) ||
                            !restoredTalkState.LocalVariables.SequenceEqual(
                                talked.State.LocalVariables) ||
                            !restoredTalkWorld.DialogueOptions.SequenceEqual(
                                talked.WorldObjects.DialogueOptions))
                            throw new InvalidOperationException(
                                "Owned ARVILLAG Elder dialogue save state drifted.");
                        var selectedWorld = talked.WorldObjects with
                        {
                            DialogueReplies = [],
                            DialogueOptions = [],
                            DialogueReady = true,
                        };
                        var selected = ClassicIntEventDispatcher.Execute(
                            program,
                            program.ExecutableProgram.ProcedureOrder[21].Name,
                            talked.State,
                            talkContext,
                            selectedWorld,
                            randomContract,
                            talkBudget);
                        if (!selected.WorldObjects.DialogueReady ||
                            selected.WorldObjects.DialogueStart is null ||
                            selected.WorldObjects.DialogueReplies.Count == 0 ||
                            selected.WorldObjects.DialogueOptions.Count == 0)
                            throw new InvalidOperationException(
                                "Owned ARVILLAG Elder option result drifted.");
                        Console.WriteLine(
                            $"{Path.GetFileName(path)}|{program.Program}|" +
                            $"talk_p_proc|{talked.ExecutedInstructions}|" +
                            $"globals={globalDelta}|program={programDelta}");
                    }
                }
            }
            if (parsedInitialization.HeaderProgram is { } header &&
                string.Equals(header.Program, "ArCaves.int",
                    StringComparison.OrdinalIgnoreCase) &&
                header.ExecutableProgram.Procedures.ContainsKey("map_enter_p_proc"))
            {
                var arcavesContext = gameContext with
                {
                    MetaruleValues = new Dictionary<(int, int), int>
                    {
                        [(14, 0)] = 1,
                    },
                    MessageHandles = new Dictionary<(int, int), int>
                    {
                        [(25, 100)] = 25100,
                    },
                };
                var arcavesState = new ClassicIntProcedureState(
                    new Dictionary<int, int>(), new Dictionary<int, int>(),
                    new Dictionary<int, int>(), new Dictionary<int, int>(),
                    new Dictionary<int, int> { [27] = 99 }, [], randomState);
                var instructionBudget = header.ExecutableProgram
                    .Procedures["map_enter_p_proc"].Instructions.Count;
                var entered = ClassicIntEventDispatcher.Execute(
                    header, "map_enter_p_proc", arcavesState, arcavesContext,
                    ClassicIntWorldObjectState.Empty, randomContract,
                    instructionBudget);
                if (entered.ExecutedInstructions != instructionBudget ||
                    entered.State.GlobalVariables[27] != 0 ||
                    entered.WorldObjects.LightLevel != 50 ||
                    entered.MessageEffects is not
                        [{ MessageList: 25, MessageId: 100 }])
                    throw new InvalidOperationException(
                        "Owned classic header map-enter effects drifted.");
                var restoredWorld = ClassicIntWorldObjectState.Restore(
                    JsonSerializer.SerializeToElement(entered.WorldObjects.Save()));
                if (restoredWorld.LightLevel != 50)
                    throw new InvalidOperationException(
                        "Owned classic map light save state drifted.");
                var hiddenMessage = ClassicIntEventDispatcher.Execute(
                    header, "map_enter_p_proc", arcavesState,
                    arcavesContext with
                    {
                        MetaruleValues = new Dictionary<(int, int), int>
                        {
                            [(14, 0)] = 0,
                        },
                    },
                    ClassicIntWorldObjectState.Empty, randomContract,
                    instructionBudget);
                if (hiddenMessage.MessageEffects.Count != 0 ||
                    hiddenMessage.WorldObjects.LightLevel != 50)
                    throw new InvalidOperationException(
                        "Owned classic conditional map-enter effects drifted.");
                Console.WriteLine(
                    $"{Path.GetFileName(path)}|{header.Program}|map_enter_p_proc|" +
                    $"{entered.ExecutedInstructions}");
            }
            if (parsedInitialization.HeaderProgram is { } templeHeader &&
                string.Equals(templeHeader.Program, "ARTemple.int",
                    StringComparison.OrdinalIgnoreCase))
            {
                var creation = new ClassicIntObjectCreation(7, 0, 0, -1);
                const int createdObjectHandle = 7000;
                var initialInventoryContext = gameContext with
                {
                    ObjectFactory = new ClassicIntObjectHandleTable(
                        new Dictionary<ClassicIntObjectCreation, int>
                        {
                            [creation] = createdObjectHandle,
                        }),
                };
                var initialInventoryState = new ClassicIntProcedureState(
                    new Dictionary<int, int>(), new Dictionary<int, int>(),
                    new Dictionary<int, int>(), new Dictionary<int, int>(),
                    new Dictionary<int, int>(), [], randomState);
                var instructionBudget = templeHeader.ExecutableProgram
                    .Procedures["Initial_Inven"].Instructions.Count;
                var inventoryResult = ClassicIntEventDispatcher.Execute(
                    templeHeader, "Initial_Inven", initialInventoryState,
                    initialInventoryContext, ClassicIntWorldObjectState.Empty,
                    randomContract, instructionBudget);
                if (inventoryResult.ExecutedInstructions != instructionBudget ||
                    inventoryResult.State.LocalVariables[0] != createdObjectHandle ||
                    inventoryResult.WorldObjects.CreatedObjects[createdObjectHandle]
                        .Source != creation ||
                    inventoryResult.WorldObjects.Inventory is not
                        [{ OwnerHandle: 100, ObjectHandle: createdObjectHandle, Quantity: 1 }])
                    throw new InvalidOperationException(
                        "Owned Temple initial inventory effects drifted.");
                var restoredInventory = ClassicIntWorldObjectState.Restore(
                    JsonSerializer.SerializeToElement(
                        inventoryResult.WorldObjects.Save()));
                if (restoredInventory.CreatedObjects[createdObjectHandle]
                        .Source != creation ||
                    restoredInventory.Inventory is not
                        [{ OwnerHandle: 100, ObjectHandle: createdObjectHandle, Quantity: 1 }])
                    throw new InvalidOperationException(
                        "Owned Temple initial inventory save state drifted.");
                Console.WriteLine(
                    $"{Path.GetFileName(path)}|{templeHeader.Program}|Initial_Inven|" +
                    $"{inventoryResult.ExecutedInstructions}");

                var mapEnterContext = initialInventoryContext with
                {
                    MetaruleValues = new Dictionary<(int, int), int>
                    {
                        [(14, 0)] = 1,
                    },
                    GameTimeHour = 1200,
                    Month = 1,
                };
                var mapEnterState = initialInventoryState with
                {
                    GlobalVariables = new Dictionary<int, int> { [27] = 99 },
                };
                var mapEnterBudget = templeHeader.ExecutableProgram
                    .Procedures["map_enter_p_proc"].Instructions.Count +
                    instructionBudget;
                var mapEntered = ClassicIntEventDispatcher.Execute(
                    templeHeader, "map_enter_p_proc", mapEnterState,
                    mapEnterContext, ClassicIntWorldObjectState.Empty,
                    randomContract, mapEnterBudget);
                if (mapEntered.State.GlobalVariables[27] != 0 ||
                    mapEntered.WorldObjects.LightLevel != 100 ||
                    mapEntered.WorldObjects.MapStartOverride is not
                    { TileX: 88, TileY: 87, Elevation: 0, Rotation: 5 } ||
                    mapEntered.WorldObjects.Inventory is not
                        [{ OwnerHandle: 100, ObjectHandle: createdObjectHandle, Quantity: 1 }])
                    throw new InvalidOperationException(
                        "Owned Temple map-enter procedure chain drifted: " +
                        JsonSerializer.Serialize(mapEntered.WorldObjects.Save()));
                Console.WriteLine(
                    $"{Path.GetFileName(path)}|{templeHeader.Program}|map_enter_p_proc|" +
                    $"{mapEntered.ExecutedInstructions}");

                var updateBudget = templeHeader.ExecutableProgram
                    .Procedures["map_update_p_proc"].Instructions.Count;
                var mapUpdated = ClassicIntEventDispatcher.Execute(
                    templeHeader, "map_update_p_proc", mapEntered.State,
                    mapEnterContext, mapEntered.WorldObjects,
                    randomContract, updateBudget);
                if (mapUpdated.WorldObjects.LightLevel != 100 ||
                    !mapUpdated.WorldObjects.Inventory.SequenceEqual(
                        mapEntered.WorldObjects.Inventory) ||
                    mapUpdated.WorldObjects.MapStartOverride !=
                        mapEntered.WorldObjects.MapStartOverride)
                    throw new InvalidOperationException(
                        "Owned Temple map-update procedure drifted.");
                Console.WriteLine(
                    $"{Path.GetFileName(path)}|{templeHeader.Program}|map_update_p_proc|" +
                    $"{mapUpdated.ExecutedInstructions}");
            }
            var lintGuardian = parsedInitialization.ScriptSlots.SingleOrDefault(row =>
                string.Equals(row.Program.Program, "ACKlint.int",
                    StringComparison.OrdinalIgnoreCase));
            if (lintGuardian is not null)
            {
                var playerActor = new object();
                var guardianActor = new object();
                var actorHandles = new ClassicIntActorHandleTable();
                var playerHandle = actorHandles.Register(playerActor);
                var guardianHandle = actorHandles.Register(guardianActor);
                if (playerHandle == guardianHandle ||
                    actorHandles.Register(playerActor) != playerHandle ||
                    actorHandles.Require(guardianActor) != guardianHandle)
                    throw new InvalidOperationException(
                        "Classic live actor handle registration drifted.");
                var gateHandle = actorHandles.Register(new object());
                var guardianContext = gameContext with
                {
                    DudeObject = playerHandle,
                    SelfObject = guardianHandle,
                };
                var mapEnterState = new ClassicIntProcedureState(
                    new Dictionary<int, int>(), new Dictionary<int, int>(),
                    new Dictionary<int, int>(), new Dictionary<int, int>(),
                    new Dictionary<int, int> { [10] = 2 }, [], randomState);
                var mapEnterWorld = new ClassicIntWorldObjectState(
                    false, new Dictionary<int, ClassicIntDoorObjectState>())
                {
                    Objects = new Dictionary<int, ClassicIntWorldObject>
                    {
                        [playerHandle] = new(playerHandle, null, 20118, 0, true),
                        [guardianHandle] = new(
                            guardianHandle, 0x01000003, 21101, 0, true),
                        [gateHandle] = new(
                            gateHandle, 0x020003ae, 21303, 0, true),
                    },
                };
                var mapEnterBudget = lintGuardian.Program.ExecutableProgram
                    .Procedures["map_enter_p_proc"].Instructions.Count;
                var gateMoved = ClassicIntEventDispatcher.Execute(
                    lintGuardian.Program, "map_enter_p_proc", mapEnterState,
                    guardianContext, mapEnterWorld, randomContract,
                    mapEnterBudget);
                if (gateMoved.WorldObjects.Objects[gateHandle] is not
                    { Tile: 19698, Elevation: 0 } ||
                    gateMoved.WorldObjects.Movements is not
                        [
                        {
                            ObjectHandle: var movedHandle, SourceTile: 21303,
                            DestinationTile: 19698, DestinationElevation: 0
                        }] ||
                    movedHandle != gateHandle ||
                    !gateMoved.WorldObjects.TraitAssignments.SequenceEqual(
                        new[]
                        {
                            new ClassicIntTraitAssignment(guardianHandle, 1, 6, 1),
                            new ClassicIntTraitAssignment(guardianHandle, 1, 5, 1),
                        }) ||
                    gateMoved.State.ValueStack.Count != 0 ||
                    gateMoved.State.RandomState != randomState)
                    throw new InvalidOperationException(
                        "Owned ACKlint map-enter gate result drifted.");
                var restoredMapEnter = ClassicIntWorldObjectState.Restore(
                    JsonSerializer.SerializeToElement(
                        gateMoved.WorldObjects.Save()));
                if (restoredMapEnter.Objects[gateHandle].Tile != 19698 ||
                    !restoredMapEnter.TraitAssignments.SequenceEqual(
                        gateMoved.WorldObjects.TraitAssignments))
                    throw new InvalidOperationException(
                        "Owned ACKlint map-enter save state drifted.");
                var closedGate = ClassicIntEventDispatcher.Execute(
                    lintGuardian.Program, "map_enter_p_proc",
                    mapEnterState with
                    {
                        GlobalVariables = new Dictionary<int, int> { [10] = 0 },
                    },
                    guardianContext, mapEnterWorld, randomContract,
                    mapEnterBudget);
                if (closedGate.WorldObjects.Objects[gateHandle].Tile != 21303 ||
                    closedGate.WorldObjects.Movements.Count != 0 ||
                    !closedGate.WorldObjects.TraitAssignments.SequenceEqual(
                        gateMoved.WorldObjects.TraitAssignments))
                    throw new InvalidOperationException(
                        "Owned ACKlint closed-gate map-enter branch drifted.");
                var guardianState = new ClassicIntProcedureState(
                    new Dictionary<int, int>(), new Dictionary<int, int>(),
                    new Dictionary<int, int> { [5] = 0 },
                    new Dictionary<int, int>(), new Dictionary<int, int>(), [],
                    randomState);
                var pickupBudget = lintGuardian.Program.ExecutableProgram
                    .Procedures["pickup_p_proc"].Instructions.Count;
                var ignoredPickup = ClassicIntEventDispatcher.Execute(
                    lintGuardian.Program, "pickup_p_proc", guardianState,
                    guardianContext with { SourceObject = guardianHandle },
                    ClassicIntWorldObjectState.Empty, randomContract, pickupBudget);
                if (ignoredPickup.State.ScriptLocalVariables[5] != 0 ||
                    ignoredPickup.WorldObjects.AttackRequests.Count != 0)
                    throw new InvalidOperationException(
                        "Owned Temple guardian non-player pickup branch drifted.");

                var playerPickup = ClassicIntEventDispatcher.Execute(
                    lintGuardian.Program, "pickup_p_proc", guardianState,
                    guardianContext with { SourceObject = playerHandle },
                    ClassicIntWorldObjectState.Empty, randomContract, pickupBudget);
                if (playerPickup.State.ScriptLocalVariables[5] != 2 ||
                    playerPickup.WorldObjects.AttackRequests.Count != 0)
                    throw new InvalidOperationException(
                        "Owned Temple guardian player pickup branch drifted.");
                var restoredGuardianState = ClassicIntProcedureState.Restore(
                    JsonSerializer.SerializeToElement(playerPickup.State.Save()),
                    randomContract);
                var critterBudget = lintGuardian.Program.ExecutableProgram
                    .Procedures["critter_p_proc"].Instructions.Count;
                var hiddenPlayer = ClassicIntEventDispatcher.Execute(
                    lintGuardian.Program, "critter_p_proc", restoredGuardianState,
                    guardianContext with
                    {
                        SelfObject = guardianHandle,
                        ActorQueries = new ClassicIntActorQueryTable(
                            new Dictionary<(int, int), bool>
                            {
                                [(guardianHandle, playerHandle)] = false,
                            }),
                    },
                    playerPickup.WorldObjects, randomContract, critterBudget);
                if (hiddenPlayer.State.ScriptLocalVariables[5] != 2 ||
                    hiddenPlayer.WorldObjects.AttackRequests.Count != 0)
                    throw new InvalidOperationException(
                        "Owned Temple guardian hidden-player branch drifted.");

                var attackStarted = ClassicIntEventDispatcher.Execute(
                    lintGuardian.Program, "critter_p_proc", restoredGuardianState,
                    guardianContext with
                    {
                        SelfObject = guardianHandle,
                        ActorQueries = new ClassicIntActorQueryTable(
                            new Dictionary<(int, int), bool>
                            {
                                [(guardianHandle, playerHandle)] = true,
                            }),
                    },
                    playerPickup.WorldObjects, randomContract, critterBudget);
                if (attackStarted.State.ScriptLocalVariables[5] != 1 ||
                    attackStarted.WorldObjects.AttackRequests is not
                    [{ } attack] ||
                    attack.ActorHandle != guardianHandle ||
                    attack.TargetHandle != playerHandle ||
                    !attack.SourceArguments.SequenceEqual(
                        new[] { 0, 1, 0, 0, 30000, 0, 0 }))
                    throw new InvalidOperationException(
                        "Owned Temple guardian attack request drifted.");
                var restoredCombat = ClassicIntWorldObjectState.Restore(
                    JsonSerializer.SerializeToElement(
                        attackStarted.WorldObjects.Save()));
                if (restoredCombat.AttackRequests is not
                    [{ } restoredAttack] ||
                    restoredAttack.ActorHandle != guardianHandle ||
                    restoredAttack.TargetHandle != playerHandle ||
                    !restoredAttack.SourceArguments.SequenceEqual(
                        attack.SourceArguments))
                    throw new InvalidOperationException(
                        "Owned Temple guardian combat save state drifted.");
                Console.WriteLine(
                    $"{Path.GetFileName(path)}|{lintGuardian.Program.Program}|" +
                    $"pickup_p_proc+critter_p_proc|" +
                    $"{playerPickup.ExecutedInstructions + attackStarted.ExecutedInstructions}");
            }
            var elder = parsedInitialization.ScriptSlots.SingleOrDefault(row =>
                string.Equals(row.Program.Program, "AHElder.int",
                    StringComparison.OrdinalIgnoreCase));
            if (elder is not null && ownedDocument.RootElement.TryGetProperty(
                    "villageIntRoles", out var elderRoles))
            {
                var sourceRole = elderRoles.GetProperty("elder");
                var sourceActor = sourceRole.GetProperty("actor");
                const int playerHandle = 1;
                var actorHandle = sourceActor.GetProperty("serial").GetInt32();
                var objects = new Dictionary<int, ClassicIntWorldObject>
                {
                    [playerHandle] = new(playerHandle, null, 0, 0, true),
                    [actorHandle] = new(
                        actorHandle,
                        Convert.ToInt32(sourceActor.GetProperty("pid").GetString(), 16),
                        sourceActor.GetProperty("tile").GetInt32(),
                        sourceActor.GetProperty("elevation").GetInt32(),
                        true),
                };
                var inventory = new List<ClassicIntInventoryEntry>();
                foreach (var item in sourceRole.GetProperty("initialInventory")
                             .EnumerateArray())
                {
                    var handle = item.GetProperty("serial").GetInt32();
                    objects.Add(handle, new ClassicIntWorldObject(
                        handle,
                        item.GetProperty("pid").GetInt32(),
                        item.GetProperty("tile").GetInt32(),
                        item.GetProperty("elevation").GetInt32(),
                        false));
                    inventory.Add(new ClassicIntInventoryEntry(
                        actorHandle, handle,
                        item.GetProperty("quantity").GetInt32()));
                }
                var creation = sourceRole.GetProperty("objectCreations")
                    .EnumerateArray().Single(row =>
                        row.GetProperty("procedure").GetString() == "Node015");
                var creationSource = new ClassicIntObjectCreation(
                    creation.GetProperty("pid").GetInt32(),
                    creation.GetProperty("tile").GetInt32(),
                    creation.GetProperty("elevation").GetInt32(),
                    creation.GetProperty("scriptId").GetInt32());
                var createdHandle = objects.Keys.Max() + 1;
                var creationRequest = new ClassicIntObjectCreationRequest(
                    elder.Program.Program,
                    "Node015",
                    creation.GetProperty("offset").GetInt32(),
                    creationSource);
                var contractSource = ownedDocument.RootElement.GetProperty(
                    "classicInventoryContract");
                var inventoryContract = new ClassicIntInventoryContract(
                    contractSource.GetProperty("id").GetString()!,
                    contractSource.GetProperty("currency").GetProperty("pid")
                        .GetInt32());
                var sourceInventoryCount = inventory.Count;
                var expectedCaps = inventory.Where(row =>
                        objects[row.ObjectHandle].Pid == inventoryContract.CurrencyPid)
                    .Sum(row => row.Quantity);
                var globals = sourceRole.GetProperty("initialGlobalVariables")
                    .EnumerateObject().ToDictionary(
                        row => int.Parse(row.Name),
                        row => row.Value.GetProperty("initialValue").GetInt32());
                var sourceState = new ClassicIntProcedureState(
                    new Dictionary<int, int>(), new Dictionary<int, int>(),
                    new Dictionary<int, int>(), new Dictionary<int, int>(),
                    globals, [], randomState);
                var dialogueWorld = new ClassicIntWorldObjectState(
                    false, new Dictionary<int, ClassicIntDoorObjectState>())
                {
                    Objects = objects,
                    Inventory = inventory,
                    DialogueSystemEntered = true,
                    DialogueStart = new ClassicIntDialogueStart(
                        sourceRole.GetProperty("messageCatalog")
                            .GetProperty("messageListId").GetInt32(),
                        actorHandle, 0, -1, -1),
                };
                var context = gameContext with
                {
                    DudeObject = playerHandle,
                    SelfObject = actorHandle,
                    ObjectFactory = new ClassicIntObjectHandleTable(
                        new Dictionary<ClassicIntObjectCreation, int>())
                    {
                        Requests = new Dictionary<ClassicIntObjectCreationRequest, int>
                        {
                            [creationRequest] = createdHandle,
                        },
                    },
                    InventoryContract = inventoryContract,
                };
                var budget = elder.Program.ExecutableProgram.Procedures["Node015"]
                    .Instructions.Count;
                var completed = ClassicIntEventDispatcher.Execute(
                    elder.Program, "Node015", sourceState, context, dialogueWorld,
                    randomContract, budget);
                var playerCaps = completed.WorldObjects.Inventory.Where(row =>
                        row.OwnerHandle == playerHandle &&
                        completed.WorldObjects.Objects[row.ObjectHandle].Pid ==
                            inventoryContract.CurrencyPid)
                    .Sum(row => row.Quantity);
                if (playerCaps != expectedCaps ||
                    completed.WorldObjects.Inventory.Any(row =>
                        row.OwnerHandle == actorHandle &&
                        completed.WorldObjects.Objects[row.ObjectHandle].Pid ==
                            inventoryContract.CurrencyPid) ||
                    completed.WorldObjects.Inventory.Count != sourceInventoryCount + 1 ||
                    completed.WorldObjects.Inventory.Single(row =>
                        row.ObjectHandle == createdHandle) is not
                        { OwnerHandle: playerHandle, Quantity: 1 } ||
                    completed.WorldObjects.Objects[createdHandle].Pid !=
                        creationSource.Pid ||
                    completed.WorldObjects.DialogueReplies is not
                        [{ MessageId: 159 }] ||
                    !completed.WorldObjects.DialogueOptions.Select(row => row.MessageId)
                        .SequenceEqual([160, 161, 162]))
                    throw new InvalidOperationException(
                        "Owned Elder Node015 inventory transfer drifted.");
                var restored = ClassicIntWorldObjectState.Restore(
                    JsonSerializer.SerializeToElement(completed.WorldObjects.Save()));
                if (!restored.Inventory.OrderBy(row => row.OwnerHandle)
                        .ThenBy(row => row.ObjectHandle).SequenceEqual(
                            completed.WorldObjects.Inventory
                                .OrderBy(row => row.OwnerHandle)
                                .ThenBy(row => row.ObjectHandle)) ||
                    restored.Objects[createdHandle].Pid != creationSource.Pid)
                    throw new InvalidOperationException(
                        "Owned Elder Node015 inventory save state drifted.");
                Console.WriteLine(
                    $"{Path.GetFileName(path)}|{elder.Program.Program}|Node015|" +
                    $"caps={playerCaps}|created={creationSource.Pid}");
            }
            var cameron = parsedInitialization.ScriptSlots.SingleOrDefault(row =>
                string.Equals(row.Program.Program, "ACTemVil.int",
                    StringComparison.OrdinalIgnoreCase));
            if (cameron is not null)
            {
                const string terminalTaggedSpeechProcedure = "Node015a";
                var sourceState = new ClassicIntProcedureState(
                    new Dictionary<int, int>(), new Dictionary<int, int>(),
                    new Dictionary<int, int>(), new Dictionary<int, int>(),
                    new Dictionary<int, int>(), [], randomState);
                var instructionBudget = cameron.Program.ExecutableProgram
                    .Procedures[terminalTaggedSpeechProcedure].Instructions.Count;
                var completed = ClassicIntEventDispatcher.Execute(
                    cameron.Program,
                    terminalTaggedSpeechProcedure,
                    sourceState,
                    gameContext,
                    ClassicIntWorldObjectState.Empty,
                    randomContract,
                    instructionBudget);
                if (completed.ExecutedInstructions != instructionBudget ||
                    completed.State.ScriptLocalVariables.Count != 2 ||
                    completed.State.ScriptLocalVariables[12] != 1 ||
                    completed.State.ScriptLocalVariables[13] != 2 ||
                    completed.State.MapVariables is not { Count: 1 } ||
                    completed.State.MapVariables[20] != 2 ||
                    completed.State.GlobalVariables is not { Count: 1 } ||
                    completed.State.GlobalVariables[10] != 2 ||
                    completed.State.ValueStack.Count != 0 ||
                    completed.State.RandomState != randomState)
                    throw new InvalidOperationException(
                        "Owned Cameron tagged-Speech result drifted.");
                var restored = ClassicIntProcedureState.Restore(
                    JsonSerializer.SerializeToElement(completed.State.Save()),
                    randomContract);
                if (restored.ScriptLocalVariables[12] != 1 ||
                    restored.ScriptLocalVariables[13] != 2 ||
                    restored.MapVariables[20] != 2 ||
                    restored.GlobalVariables[10] != 2 ||
                    restored.ValueStack.Count != 0 ||
                    restored.RandomState is null ||
                    restored.RandomState.SeedState !=
                        completed.State.RandomState.SeedState ||
                    restored.RandomState.RandomState.Seed !=
                        completed.State.RandomState.RandomState.Seed ||
                    restored.RandomState.RandomState.Selector !=
                        completed.State.RandomState.RandomState.Selector ||
                    !restored.RandomState.RandomState.Shuffle.SequenceEqual(
                        completed.State.RandomState.RandomState.Shuffle) ||
                    restored.RandomState.Events.Count !=
                        completed.State.RandomState.Events.Count)
                    throw new InvalidOperationException(
                        "Owned Cameron dialogue result save state drifted.");
                const int playerHandle = 1;
                const int cameronHandle = 2;
                const int doorHandle = 3;
                var releaseContext = gameContext with
                {
                    DudeObject = playerHandle,
                    SelfObject = cameronHandle,
                    ActorQueries = new ClassicIntActorQueryTable(
                        new Dictionary<(int, int), bool>
                        {
                            [(cameronHandle, playerHandle)] = true,
                        }),
                    TimerContract = timerContract,
                    CurrentMapIndex = 3,
                };
                var releaseWorld = new ClassicIntWorldObjectState(
                    false,
                    new Dictionary<int, ClassicIntDoorObjectState>
                    {
                        [doorHandle] = new(false, true),
                    })
                {
                    Objects = new Dictionary<int, ClassicIntWorldObject>
                    {
                        [playerHandle] = new(playerHandle, null, 13729, 2, true),
                        [cameronHandle] = new(
                            cameronHandle, 0x01000112, 13728, 2, true),
                        [doorHandle] = new(
                            doorHandle, 0x020003A6, 19928, 2, true),
                    },
                };
                ClassicIntProcedureResult RunCameron(
                    string procedure,
                    ClassicIntProcedureState state,
                    ClassicIntExpressionContext context,
                    ClassicIntWorldObjectState world) =>
                    ClassicIntEventDispatcher.Execute(
                        cameron.Program,
                        procedure,
                        state,
                        context with
                        {
                            ProgramVariables = state.ProgramVariables,
                            LocalVariables = state.LocalVariables,
                            ScriptLocalVariables = state.ScriptLocalVariables,
                            MapVariables = state.MapVariables,
                            GlobalVariables = state.GlobalVariables,
                        },
                        world,
                        randomContract,
                        cameron.Program.ExecutableProgram.Procedures[procedure]
                            .Instructions.Count);
                var released = RunCameron(
                    "critter_p_proc", completed.State, releaseContext, releaseWorld);
                released = RunCameron(
                    "critter_p_proc", released.State, releaseContext,
                    released.WorldObjects);
                if (released.WorldObjects.Timers.Pending is not [{ } sourceTimer])
                    throw new InvalidOperationException(
                        "Owned Cameron release timer was not scheduled.");
                var sourceDelivery = ClassicIntTimerOwner.TakeNextDue(
                    released.WorldObjects.Timers, sourceTimer.DueTick);
                released = RunCameron(
                    "timed_event_p_proc",
                    released.State,
                    releaseContext with
                    {
                        FixedParameter = sourceDelivery.Event.FixedParameter,
                    },
                    released.WorldObjects with { Timers = sourceDelivery.State });
                var releaseBudget = cameron.Program.ExecutableProgram
                    .Procedures["critter_p_proc"].Instructions.Count;
                while (released.WorldObjects.Objects[cameronHandle].Visible &&
                    releaseBudget-- > 0)
                    released = RunCameron(
                        "critter_p_proc", released.State, releaseContext,
                        released.WorldObjects);
                if (!released.WorldObjects.Movements.Select(row => row.DestinationTile)
                        .SequenceEqual([19728, 22712, 28715]) ||
                    released.WorldObjects.Objects[cameronHandle] is not
                    { Tile: 28715, Visible: false } ||
                    released.WorldObjects.Doors[doorHandle] is not
                    { Open: true, Locked: false } ||
                    released.WorldObjects.Timers.Pending.Count != 0 ||
                    released.WorldObjects.Timers.CurrentTick !=
                        ClassicIntTimerOwner.GameTicks(timerContract, 2) ||
                    released.State.ScriptLocalVariables[14] != 4)
                    throw new InvalidOperationException(
                        "Owned Cameron critter/timer release chain drifted.");
                var restoredRelease = ClassicIntWorldObjectState.Restore(
                    JsonSerializer.SerializeToElement(
                        released.WorldObjects.Save()));
                if (restoredRelease.Objects[cameronHandle] is not
                    { Tile: 28715, Visible: false } ||
                    restoredRelease.Doors[doorHandle] is not
                    { Open: true, Locked: false } ||
                    restoredRelease.Timers.CurrentTick !=
                        released.WorldObjects.Timers.CurrentTick)
                    throw new InvalidOperationException(
                        "Owned Cameron release world save state drifted.");
                Console.WriteLine(
                    $"{Path.GetFileName(path)}|{cameron.Program.Program}|" +
                    $"{terminalTaggedSpeechProcedure}+critter/timer-release|" +
                    $"{completed.ExecutedInstructions + released.ExecutedInstructions}");
            }
        }
        var jasmine = programs.FirstOrDefault(row => string.Equals(
            row.GetProperty("program").GetString(), "jasmine.int",
            StringComparison.OrdinalIgnoreCase));
        if (jasmine.ValueKind != JsonValueKind.Undefined)
        {
            var ownedProgram = ClassicIntProcedureVm.Parse(
                jasmine.GetProperty("inventory"), "jasmine.int");
            var ownedResult = ExecuteOwned(ownedProgram, "map_enter_p_proc");
            if (ownedResult.State.ProgramVariables[4] != 0)
                throw new InvalidOperationException(
                    "Owned classic INT procedure mutation drifted.");
            Console.WriteLine(
                $"{Path.GetFileName(path)}|jasmine.int|map_enter_p_proc|" +
                $"{ownedResult.ExecutedInstructions}");
        }
        var v13Computer = programs.FirstOrDefault(row => string.Equals(
            row.GetProperty("program").GetString(), "V13Comp.int",
            StringComparison.OrdinalIgnoreCase));
        if (v13Computer.ValueKind != JsonValueKind.Undefined)
        {
            var ownedProgram = ClassicIntProcedureVm.Parse(
                v13Computer.GetProperty("inventory"), "V13Comp.int");
            var ownedResult = ExecuteOwned(ownedProgram, "description_p_proc");
            if (ownedResult.ExecutedInstructions != 15 ||
                ownedResult.ReturnValue != 0 ||
                ownedResult.MessageEffects is not
                    [{ MessageList: 344, MessageId: 103, MessageHandle: 9103 }])
                throw new InvalidOperationException(
                    "Owned V13 computer description effect drifted.");
            Console.WriteLine(
                $"{Path.GetFileName(path)}|V13Comp.int|description_p_proc|" +
                $"{ownedResult.ExecutedInstructions}");

            const int v13DoorHandle = 42;
            var useContext = gameContext with
            {
                ExternalVariables = new Dictionary<string, int>
                {
                    ["vault_door_ptr"] = v13DoorHandle,
                },
                GameTime = 864000,
            };
            var useState = new ClassicIntProcedureState(
                new Dictionary<int, int>(),
                new Dictionary<int, int>(),
                new Dictionary<int, int> { [0] = 0, [1] = 0 },
                new Dictionary<int, int>(),
                new Dictionary<int, int> { [1409] = 0, [1618] = 0 },
                [],
                randomState);
            var closed = new ClassicIntWorldObjectState(
                false,
                new Dictionary<int, ClassicIntDoorObjectState>
                {
                    [v13DoorHandle] = new(false, true),
                });
            var overridden = ClassicIntProcedureVm.Execute(
                ownedProgram, "use_p_proc",
                useState with
                {
                    ScriptLocalVariables = new Dictionary<int, int>
                    {
                        [0] = 0,
                        [1] = 1,
                    },
                },
                useContext, closed, randomContract,
                ownedProgram.Procedures["use_p_proc"].Instructions.Count);
            if (!overridden.WorldObjects.ScriptOverrides ||
                overridden.MessageEffects is not [{ MessageId: 123 }] ||
                overridden.SoundEffects.Count != 0)
                throw new InvalidOperationException(
                    "Owned V13 computer override-message branch drifted.");

            var recentContext = useContext with { GameTime = 0 };
            var firstRecent = ClassicIntProcedureVm.Execute(
                ownedProgram, "use_p_proc", useState, recentContext, closed,
                randomContract,
                ownedProgram.Procedures["use_p_proc"].Instructions.Count);
            if (firstRecent.State.ScriptLocalVariables[0] != 1 ||
                firstRecent.MessageEffects is not [{ MessageId: 100 }])
                throw new InvalidOperationException(
                    "Owned V13 computer first-use message branch drifted.");
            var secondRecent = ClassicIntProcedureVm.Execute(
                ownedProgram, "use_p_proc", firstRecent.State, recentContext,
                firstRecent.WorldObjects, randomContract,
                ownedProgram.Procedures["use_p_proc"].Instructions.Count);
            if (secondRecent.MessageEffects is not
                [{ MessageId: 101 }, { MessageId: 102, ObjectHandle: 200, Color: 0 }])
                throw new InvalidOperationException(
                    "Owned V13 computer repeated-use message branch drifted.");

            var opened = ClassicIntProcedureVm.Execute(
                ownedProgram, "use_p_proc", useState, useContext, closed,
                randomContract,
                ownedProgram.Procedures["use_p_proc"].Instructions.Count);
            if (!opened.WorldObjects.ScriptOverrides ||
                opened.WorldObjects.Doors[v13DoorHandle] is not
                { Open: true, Locked: false } ||
                opened.SoundEffects is not ["SLDOORSO"])
                throw new InvalidOperationException(
                    "Owned V13 computer door-open effect drifted.");
            var restoredWorld = ClassicIntWorldObjectState.Restore(
                JsonSerializer.SerializeToElement(opened.WorldObjects.Save()));
            var closedAgain = ClassicIntProcedureVm.Execute(
                ownedProgram, "use_p_proc", opened.State, useContext,
                restoredWorld, randomContract,
                ownedProgram.Procedures["use_p_proc"].Instructions.Count);
            if (closedAgain.WorldObjects.Doors[v13DoorHandle] is not
                { Open: false, Locked: true } ||
                closedAgain.SoundEffects is not ["SLDOORSO"])
                throw new InvalidOperationException(
                    "Owned V13 computer door-close effect drifted.");

            var banished = ClassicIntProcedureVm.Execute(
                ownedProgram, "use_p_proc",
                useState with
                {
                    GlobalVariables = new Dictionary<int, int>
                    {
                        [1409] = 0,
                        [1618] = 1,
                        [1619] = 0,
                    },
                },
                useContext, closed, randomContract,
                ownedProgram.Procedures["use_p_proc"].Instructions.Count +
                ownedProgram.Procedures["Banished"].Instructions.Count);
            if (banished.MessageEffects is not
                [
                { MessageId: 101 },
                { MessageId: >= 104 and <= 108, ObjectHandle: 200, Color: 8 },
                ])
                throw new InvalidOperationException(
                    "Owned V13 computer procedure-call message branch drifted: " +
                    JsonSerializer.Serialize(banished.MessageEffects));
            Console.WriteLine(
                $"{Path.GetFileName(path)}|V13Comp.int|use_p_proc|" +
                $"{opened.ExecutedInstructions}|{closedAgain.ExecutedInstructions}");
        }
        continue;
    }
    var owned = ClassicMapInitializationOwner.Parse(
        ownedDocument.RootElement.GetProperty("map"));
    Console.WriteLine(
        $"{Path.GetFileName(path)}|{owned.Objects.Count}|" +
        $"{owned.ScriptedObjects.Count}|{owned.ScriptSlots.Count}");
}

ClassicIntProcedureResult ExecuteOwned(
    ClassicIntProgram ownedProgram,
    string procedure) => ClassicIntProcedureVm.Execute(
    ownedProgram,
    procedure,
    new ClassicIntProcedureState(
        new Dictionary<int, int>(),
        new Dictionary<int, int>(),
        new Dictionary<int, int>(),
        new Dictionary<int, int>(),
        new Dictionary<int, int>(),
        [],
        randomState),
    gameContext,
    ClassicIntWorldObjectState.Empty,
    randomContract,
    ownedProgram.Procedures[procedure].Instructions.Count);
