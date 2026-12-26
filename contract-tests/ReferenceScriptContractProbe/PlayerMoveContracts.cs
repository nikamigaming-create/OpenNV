using System.Buffers.Binary;
using System.Text;
using System.Text.Json;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.World.Cells;

internal static class PlayerMoveContracts
{
    internal static void Run()
    {
        var directory = Path.Combine(Path.GetTempPath(), "opennv-player-moves-" + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(directory);
        try
        {
            var header = new byte[20];
            header[16] = 1;
            BinaryPrimitives.WriteUInt32LittleEndian(header.AsSpan(12), 2);
            var source = "ref target\nshort prefix\nbegin GameMode\nset target to ArrivalREF\n" +
                "Player.MoveTo target (2) (-3) (4)\nset prefix to prefix + 1\nend";
            File.WriteAllBytes(Path.Combine(directory, "Moves.esm"), Join(
                Record("TES4", 0, Field("HEDR", new byte[12])),
                Record("ACTI", 0x700),
                Record("QUST", 0x610, Field("EDID", Text("ConfiguredStartup")), Field("DATA", new byte[8]), Field("SCRI", BitConverter.GetBytes(0x510u))),
                Record("SCPT", 0x510, Field("SCHR", LocalHeader(1)), Local(1, "prefix"),
                    Field("SCRO", BitConverter.GetBytes(0x14u)), Field("SCRO", BitConverter.GetBytes(0x901u)),
                    Field("SCTX", Text("short prefix\nbegin MenuMode\nif prefix == 0\nDisablePlayerControls 1 0 0 0 0\nPlayer.MoveTo ArrivalREF\nset prefix to 1\nendif\nend"))),
                Record("QUST", 0x620, Field("EDID", Text("StageStartup")), Field("DATA", new byte[8]),
                    Field("INDX", new byte[2]), Field("QSDT", [0]), Field("SCRO", BitConverter.GetBytes(0x14u)),
                    Field("SCRO", BitConverter.GetBytes(0x901u)), Field("SCTX", Text("BlockingPresentation\nPlayer.MoveTo ArrivalREF"))),
                Record("QUST", 0x630, Field("EDID", Text("FailedStartup")), Field("DATA", new byte[8]), Field("SCRI", BitConverter.GetBytes(0x530u))),
                Record("SCPT", 0x530, Field("SCHR", LocalHeader(1)), Local(1, "prefix"),
                    Field("SCTX", Text("short prefix\nbegin MenuMode\nset prefix to prefix + 1\nUnboundOperation\nend"))),
                Record("QUST", 0x640, Field("EDID", Text("PackageStartup")), Field("DATA", new byte[8]),
                    Field("INDX", new byte[2]), Field("QSDT", [0]), Field("SCRO", BitConverter.GetBytes(0x14u)),
                    Field("SCRO", BitConverter.GetBytes(0x710u)), Field("SCRO", BitConverter.GetBytes(0x901u)),
                    Field("SCRO", BitConverter.GetBytes(0x640u)),
                    Field("SCTX", Text("Player.AddScriptPackage BootstrapPose\nSetStage PackageStartup 5\nPlayer.MoveTo ArrivalREF")),
                    Field("INDX", BitConverter.GetBytes((short)5)), Field("QSDT", [0]),
                    Field("SCRO", BitConverter.GetBytes(0x14u)), Field("SCTX", Text("Player.RemoveScriptPackage"))),
                Record("PACK", 0x710, Field("EDID", Text("BootstrapPose")), Field("PKDT", [0, 0, 0, 0, 6, 0, 0, 0, 0, 0, 0, 0])),
                Record("QUST", 0x600, Field("EDID", Text("MoveQuest")), Field("DATA", [1, 0, 0, 0, 0, 0, 0, 0]),
                    Field("SCRI", BitConverter.GetBytes(0x500u))),
                Record("SCPT", 0x500, Field("SCHR", header), Local(1, "target"), Local(2, "prefix"),
                    Field("SCRO", BitConverter.GetBytes(0x14u)), Field("SCRO", BitConverter.GetBytes(0x901u)),
                    Field("SCRO", BitConverter.GetBytes(0x900u)),
                    Field("SCTX", Text(source))), Cell(0x800, 0x900, "OriginREF", [1, 2, 3, 0, 0, 0]),
                Cell(0x801, 0x901, "ArrivalREF", [10, 20, 30, .1f, .2f, .3f])));
            using var records = FalloutPluginStack.Load(directory, ["Moves.esm"]);
            BootstrapContracts(records, directory);
            using var world = new FalloutReferenceWorld(records);
            var quests = new FalloutQuestState(records);
            var executor = new FalloutReferenceScripts(records, world, quests,
                new((_, _) => false, _ => throw new InvalidOperationException("Player movement invented a presentation effect.")));
            var quest = records.GetEffective(Key(0x600));
            var script = records.GetEffective(Key(0x500));
            void Run(string body) => executor.ExecuteProgram(quest, script,
                FalloutGameModeProgram.Read("begin GameMode\n" + body + "\nend"), 0);
            executor.ExecuteProgram(quest, script, FalloutGameModeProgram.Read(source), .1);
            var move = world.PlayerMoves.Next!;
            Require(move is { Source.ObjectId: 0x600, Destination.ObjectId: 0x901, X: 2, Y: -3, Z: 4 } &&
                quests.Variable(Key(0x600), 2) == 1 && world.Placement(Key(0x900)).Cell == Key(0x800),
                "Player MoveTo lost its compiled variable, source prefix, offsets or deferred disposition.");
            var placement = world.ResolvePlayerMove(move, new(Key(0x800), [1, 2, 3], [0, 0, 0]), 1);
            Require(placement.Cell == Key(0x801) && placement.Position.SequenceEqual([12f, 17f, 34f]) &&
                placement.RotationRadians.SequenceEqual([.1f, .2f, .3f]), "Player MoveTo did not resolve source placement.");
            Reject(() => world.Capture());
            Reject(() => Run("Player.MoveTo ArrivalREF 1e40\nset prefix to 99"));
            Require(ReferenceEquals(move, world.PlayerMoves.Next) && quests.Variable(Key(0x600), 2) == 1,
                "Rejected movement changed the pending request or executed its suffix.");
            world.PlayerMoves.Complete(move);

            var fallback = new FalloutQuestScripts(records, quests, new HashSet<FalloutFormKey>(), new FalloutPlayerInventory(),
                defaultProcessingDelay: .01f, references: world)
            { Host = new((_, _) => throw new InvalidOperationException("Unexpected stage."), _ => 0, executor.ExecuteProgram) };
            fallback.Advance(1);
            Require(fallback.Capture().Instances.Single(instance => instance.Quest == Key(0x600)).Error is null && quests.Variable(Key(0x600), 2) == 2 &&
                world.PlayerMoves.Next?.Destination == Key(0x901), "Quest execution did not use the shared player movement owner.");
            world.PlayerMoves.Complete(world.PlayerMoves.Next!);
            var saved = JsonSerializer.Deserialize<FalloutReferenceSnapshot[]>(JsonSerializer.Serialize(world.Capture()))!;
            using var cold = new FalloutReferenceWorld(records);
            cold.Restore(saved);
            Require(!cold.PlayerMoves.Pending && cold.PlayerMoves.Error is null, "Cold world inherited a retired movement request.");

            Run("Player.MoveTo ArrivalREF 8\nPlayer.MoveTo OriginREF");
            var first = world.PlayerMoves.Next!;
            world.SetPlacement(Key(0x901), new(Key(0x801), [100, 200, 300], [0, 0, .5f]));
            Require(world.ResolvePlayerMove(first, placement, 1).Position.SequenceEqual([108f, 200f, 300f]),
                "Queued movement used stale target placement.");
            world.PlayerMoves.Complete(first);
            var second = world.PlayerMoves.Next!;
            Require(second.Destination == Key(0x900), "Independent movement requests lost their order.");
            world.PlayerMoves.Fail(second, new InvalidDataException("Unavailable destination presentation."));
            Require(world.PlayerMoves.Next is null && world.PlayerMoves.Pending && world.PlayerMoves.Error is not null,
                "Failed movement lost its request or became eligible for automatic retry.");
            Reject(() => world.Capture());
            Reject(() => Run("Player.MoveTo ArrivalREF"));
            world.Dispose();
            Require(!world.PlayerMoves.Pending && world.PlayerMoves.Error is null, "World retirement retained movement state.");
            Console.WriteLine("OPENNV_PLAYER_MOVE_CONTRACT_PASS source=true typedTarget=true offsets=true queued=true suffix=true sharedQuest=true invalidAtomic=true failureRetained=true cold=true retirement=true parity=unverified");
        }
        finally
        {
            foreach (var file in Directory.EnumerateFiles(directory)) File.Delete(file);
            Directory.Delete(directory);
        }
    }

    private static FalloutFormKey Key(uint id) => new("Moves.esm", id);
    private static byte[] LocalHeader(uint count)
    {
        var header = new byte[20];
        header[16] = 1;
        BinaryPrimitives.WriteUInt32LittleEndian(header.AsSpan(12), count);
        return header;
    }

    private static void BootstrapContracts(FalloutPluginStack records, string directory)
    {
        var ini = Path.Combine(directory, "owned.ini");
        const string owned = "[General]\nSCharGenQuest=00000620\nSIntroMovie=owned-intro.bik\n";
        File.WriteAllText(ini, owned);
        var settings = FalloutInstallationSettings.ReadLayers([ini], [new("General", "SCharGenQuest", "00000610")]);
        Require(FalloutNewGameBootstrap.StartingQuest(records, settings).FormKey == Key(0x610) &&
            FalloutNewGameBootstrap.StartingQuest(records, FalloutInstallationSettings.ReadLayers([ini])).FormKey == Key(0x620) &&
            settings.Require("General", "SIntroMovie") == "owned-intro.bik" && File.ReadAllText(ini) == owned,
            "Selected startup settings changed another profile or the owned INI.");
        Reject(() => FalloutNewGameBootstrap.StartingQuest(records, FalloutInstallationSettings.ReadLayers([], [new("General", "SCharGenQuest", "00000700")])));
        Reject(() => FalloutNewGameBootstrap.StartingQuest(records, FalloutInstallationSettings.ReadLayers([], [new("General", "SCharGenQuest", "bad form")])));
        using var world = new FalloutReferenceWorld(records);
        var quests = new FalloutQuestState(records);
        var scripts = new FalloutQuestScripts(records, quests, new HashSet<FalloutFormKey>(), new FalloutPlayerInventory(), defaultProcessingDelay: 0, references: world);
        var bootstrap = new FalloutNewGameBootstrap(records, settings, quests, scripts, world,
            (_, _, _, _) => throw new NotSupportedException("Unexpected startup command."),
            _ => throw new NotSupportedException("Unexpected startup effect."), () => true);
        Require(!quests.IsRunning(Key(0x610)), "Synthetic startup was already running.");
        bootstrap.Start();
        Require(quests.IsRunning(Key(0x610)) && bootstrap.Placement() is null, "Startup did not activate its configured source quest.");
        bootstrap.Advance(0, [4]);
        var move = world.PlayerMoves.Next!;
        Require(bootstrap.Placement()?.Cell == Key(0x801) && quests.Variable(Key(0x610), 1) == 1 &&
            !bootstrap.Controls.Movement && bootstrap.Controls.Looking, "Startup lost source destination, following prefix or player controls.");
        bootstrap.Advance(1, [4]);
        Require(ReferenceEquals(move, world.PlayerMoves.Next), "Startup repeated an entered source prefix.");
        world.PlayerMoves.Complete(move);
        using var stageWorld = new FalloutReferenceWorld(records);
        var stageQuests = new FalloutQuestState(records);
        var stageScripts = new FalloutQuestScripts(records, stageQuests, new HashSet<FalloutFormKey>(), new FalloutPlayerInventory(), defaultProcessingDelay: 0, references: stageWorld);
        var blocked = false;
        var calls = 0;
        var stage = new FalloutNewGameBootstrap(records, FalloutInstallationSettings.ReadLayers([ini]), stageQuests, stageScripts, stageWorld,
            (_, _, command, _) =>
            {
                if (command != "BlockingPresentation") throw new NotSupportedException(command);
                blocked = true;
                ++calls;
            },
            _ => throw new NotSupportedException("Unexpected startup effect."), () => !blocked);
        stage.Start();
        Require(blocked && calls == 1 && stage.Placement() is null && stageQuests.StageDone(Key(0x620), 0), "Stage zero skipped its blocking source presentation.");
        stage.Advance(0, [4]);
        Require(calls == 1 && stage.Placement() is null, "Blocked stage replayed or advanced its prefix.");
        blocked = false;
        stage.Advance(0, [4]);
        Require(calls == 1 && stage.Placement()?.Cell == Key(0x801), "Stage zero did not resume its source continuation.");
        stageWorld.PlayerMoves.Complete(stageWorld.PlayerMoves.Next!);
        var packages = new FalloutNewGameBootstrap(records, FalloutInstallationSettings.ReadLayers([], [new("General", "SCharGenQuest", "00000640")]),
            stageQuests, stageScripts, stageWorld, (_, _, _, _) => throw new NotSupportedException("Unexpected startup command."),
            _ => throw new NotSupportedException("Player package escaped its ordered startup handoff."), () => true);
        packages.Start();
        Require(packages.Placement()?.Cell == Key(0x801) && stageQuests.StageDone(Key(0x640), 0) && stageQuests.StageDone(Key(0x640), 5),
            "Player package blocked the authored nested startup stages or placement.");
        var handed = new List<FalloutReferenceScriptEffect>();
        Reject(() => packages.AttachPlayerPackages(_ => throw new NotSupportedException("Native owner rejected assignment.")));
        packages.AttachPlayerPackages(handed.Add);
        packages.AttachPlayerPackages(_ => throw new InvalidOperationException("Startup assignment replayed."));
        Require(handed.Count == 2 && handed[0].Argument == Key(0x710) && handed[1].Argument is null &&
            handed.All(effect => effect.Kind == FalloutReferenceEffectKind.ScriptPackage && effect.Target == Key(0x14)) &&
            packages.CaptureStageResults().Count == 2,
            "Startup package order, rejected prefix or stage-result handoff was lost.");
        stageWorld.PlayerMoves.Complete(stageWorld.PlayerMoves.Next!);
        var failed = new FalloutNewGameBootstrap(records, FalloutInstallationSettings.ReadLayers([], [new("General", "SCharGenQuest", "00000630")]),
            stageQuests, stageScripts, stageWorld, (_, _, _, _) => throw new NotSupportedException("Reached startup command."), _ => { }, () => true);
        failed.Start();
        Reject(() => failed.Advance(0, [4]));
        Reject(() => failed.Advance(1, [4]));
        Require(stageQuests.Variable(Key(0x630), 1) == 1 && !stageWorld.PlayerMoves.Pending, "Failed startup replayed its mutation or invented a destination.");
        var controlGraph = new FalloutOpeningControlGraph(new Dictionary<string, IReadOnlyDictionary<short, FalloutOpeningControlStage>>
        {
            ["FailedStartup"] = new Dictionary<short, FalloutOpeningControlStage>
            {
                [0] = new(Key(0x630), "FailedStartup", 0, "if 1\nSetStage FailedStartup 1\nelse\nSetStage FailedStartup 2\nendif", [])
            }
        });
        Require(FalloutOpeningStageTransitionResolver.Resolve(records, controlGraph, executeGameMode: true).Transitions.Count == 0,
            "Executed source stages were rejected or predicted from competing conditional destinations.");
        Console.WriteLine("OPENNV_NEW_GAME_BOOTSTRAP_CONTRACT_PASS configuredQuest=true profileIsolation=true ownedIniReadOnly=true sourcePlacement=true controls=true stageZeroContinuation=true failurePrefix=true parity=unverified");
    }
    private static byte[] Cell(uint id, uint reference, string name, float[] transform)
    {
        var body = Record("REFR", reference, Field("EDID", Text(name)), Field("NAME", BitConverter.GetBytes(0x700u)),
            Field("DATA", transform.SelectMany(BitConverter.GetBytes).ToArray()));
        var group = new byte[24 + body.Length];
        Encoding.ASCII.GetBytes("GRUP").CopyTo(group, 0);
        BinaryPrimitives.WriteUInt32LittleEndian(group.AsSpan(4), (uint)group.Length);
        BinaryPrimitives.WriteUInt32LittleEndian(group.AsSpan(8), id);
        BinaryPrimitives.WriteInt32LittleEndian(group.AsSpan(12), 6);
        body.CopyTo(group, 24);
        return Join(Record("CELL", id, Field("DATA", [1])), group);
    }
    private static byte[] Local(uint index, string name)
    {
        var data = new byte[24];
        BinaryPrimitives.WriteUInt32LittleEndian(data, index);
        return Join(Field("SLSD", data), Field("SCVR", Text(name)));
    }
    private static byte[] Text(string value) => Encoding.ASCII.GetBytes(value + '\0');
    private static byte[] Join(params byte[][] values) => values.SelectMany(value => value).ToArray();
    private static byte[] Field(string name, byte[] data)
    {
        var bytes = new byte[6 + data.Length];
        Encoding.ASCII.GetBytes(name).CopyTo(bytes, 0);
        BinaryPrimitives.WriteUInt16LittleEndian(bytes.AsSpan(4), checked((ushort)data.Length));
        data.CopyTo(bytes, 6);
        return bytes;
    }
    private static byte[] Record(string name, uint id, params byte[][] fields)
    {
        var data = Join(fields);
        var bytes = new byte[24 + data.Length];
        Encoding.ASCII.GetBytes(name).CopyTo(bytes, 0);
        BinaryPrimitives.WriteUInt32LittleEndian(bytes.AsSpan(4), (uint)data.Length);
        BinaryPrimitives.WriteUInt32LittleEndian(bytes.AsSpan(12), id);
        data.CopyTo(bytes, 24);
        return bytes;
    }
    private static void Require(bool condition, string message)
    {
        if (!condition) throw new InvalidOperationException(message);
    }
    private static void Reject(Action action)
    {
        try { action(); } catch (Exception error) when (error is InvalidDataException or NotSupportedException) { return; }
        throw new InvalidOperationException("Unsupported player movement was accepted.");
    }
}
