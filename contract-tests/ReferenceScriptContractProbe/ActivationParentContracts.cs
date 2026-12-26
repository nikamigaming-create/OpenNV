using System.Buffers.Binary;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.World.Cells;

internal static class ActivationParentContracts
{
    internal static void Run()
    {
        var directory = Path.Combine(Path.GetTempPath(), "opennv-activation-parent-" + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(directory);
        try
        {
            var path = Path.Combine(directory, "Parents.esm");
            File.WriteAllBytes(path, Fixture());
            var hash = SHA256.HashData(File.ReadAllBytes(path));
            SourceIndexContracts.Verify(directory, "Parents.esm", (owner, token) => owner.ReadActivationParentIndex(token),
                index => JsonSerializer.Serialize(new
                {
                    children = index.Children.Select(pair => new { parent = pair.Key, children = pair.Value.Select(value => new { value.Child, value.Delay }) }),
                    index.Issues
                }));
            SourceIndexContracts.VerifyFailure(directory, Join(Fixture(), Record("REFR", 0xfff, Field("XAPR", [1]))),
                owner => owner.ReadActivationParentIndex());
            using var records = FalloutPluginStack.Load(directory, ["Parents.esm"]);
            var cell = FalloutCellSceneReader.Read(records, Key(0x800));
            using var world = new FalloutReferenceWorld(records);
            world.LoadCell(cell);
            var player = records.RuntimeFormKey(0x14);
            var parent = Key(0x900);
            var child = Key(0x901);
            var changes = 0;
            world.PresentationChanged += _ => ++changes;
            for (var frame = 0; frame < 120; ++frame)
                Require(world.AdvanceActivationRelays(1f / 144).Count == 0, "Idle world invented an activation delivery.");
            Require(world.PendingActivationWorkCount == 0 && changes == 0,
                "Idle activation work changed visibility or retained a pending parent.");
            Require(records.ReadActivationParentIndex().Children[Key(0x920)].Select(value => value.Child)
                .SequenceEqual(new uint[] { 0x921, 0x922, 0x923, 0x924 }.Select(Key)),
                "Source indexing omitted placed actor/projectile reference families.");
            Require(world.ActivationParentIssues.Count == 3 && world.ActivationParentIssues.Any(issue => issue.Error == "missing parent") &&
                world.ActivationParentIssues.Any(issue => issue.Error == "deleted winning parent") &&
                world.ActivationParentIssues.Any(issue => issue.Error == "parent has non-reference type ACTI"),
                "Broken winning XAPR endpoints disappeared from the source graph.");
            Require(world.LogicalActivatorOpenState(parent) == 3, "Plain ACTI did not begin logically closed.");
            world.DefaultActivateUnanimatedActivator(parent);
            Require(world.Get(parent).DoorOpen && world.Get(parent).DoorMotion is null && world.LogicalActivatorOpenState(parent) == 1,
                "Animationless ACTI did not open its real logical state, or fabricated a motion continuation.");
            var logicalSave = JsonSerializer.Deserialize<FalloutReferenceSnapshot[]>(JsonSerializer.Serialize(world.Capture()))!;
            using (var logicalCold = new FalloutReferenceWorld(records))
            {
                logicalCold.Restore(logicalSave);
                logicalCold.LoadCell(cell);
                Require(logicalCold.LogicalActivatorOpenState(parent) == 1 && logicalCold.Get(parent).DoorMotion is null,
                    "Cold restore lost an animationless ACTI's logical open bit or invented animation replay.");
                logicalCold.DefaultActivateUnanimatedActivator(parent);
                Require(logicalCold.LogicalActivatorOpenState(parent) == 3 && world.LogicalActivatorOpenState(parent) == 1,
                    "Logical ACTI close did not preserve independent world ownership.");
            }
            world.DefaultActivateUnanimatedActivator(parent);
            foreach (var switched in new uint[] { 0x925, 0x926, 0x928 })
            {
                // Its sound, its kind of water and its kind of radio change nothing about being switched.
                world.DefaultActivateUnanimatedActivator(Key(switched));
                Require(world.LogicalActivatorOpenState(Key(switched)) == 1, "A thing with a sound of its own was not switched on.");
                world.DefaultActivateUnanimatedActivator(Key(switched));
            }
            var unchanged = JsonSerializer.Serialize(world.Capture());
            foreach (var root in new uint[] { 0x912, 0x913, 0x916, 0x917, 0xa00, 1 })
            {
                Reject(() => world.ArmActivationChildren(Key(root), player));
                Require(JsonSerializer.Serialize(world.Capture()) == unchanged,
                    "Invalid or recursive activation component mutated gameplay before refusing.");
            }
            world.ArmActivationChildren(Key(0x902), player);
            Require(JsonSerializer.Serialize(world.Capture()) == unchanged,
                "An unrelated door acquired state from another component's broken XAPR.");
            var effects = new List<FalloutReferenceScriptEffect>();
            FalloutReferenceScripts Scripts(FalloutReferenceWorld owner) => new(records, owner, new(records),
                new((_, _) => false, effects.Add));
            var scripts = Scripts(world);
            Require(scripts.Activate(child, player).Error is null && effects.Count == 0 && world.Get(child).Read(1) == 0,
                "Authored player suppression did not retain the closed child.");
            Require(!world.AllowsActivation(child, player) && world.AllowsActivation(child, parent) &&
                !world.IsActivationParent(child, Key(0x902)), "XAPD admission did not use the actual source XAPR relation.");
            world.ArmActivationChildren(parent, player);
            Require(world.AdvanceActivationRelays(.25f).Count == 0, "Positive source delay delivered too early.");
            world.ArmActivationChildren(parent, player);
            var ready = world.AdvanceActivationRelays(.25f);
            using (var independent = new FalloutReferenceWorld(records))
            {
                independent.LoadCell(cell);
                Require(independent.ActivationParentIssues.Count == 3 && independent.AdvanceActivationRelays(100).Count == 0 &&
                    independent.Get(parent).ActivationRelay is null,
                    "Shared source declarations acquired another world's activation clock.");
            }
            Require(ready.Count == 1 && ready[0].Child.Reference == child && ready[0].Child.ActionReference == parent &&
                ready[0].Child.DelaySeconds == .5f, "Repeated activation duplicated or restarted the parent's shared elapsed cycle.");
            Require(scripts.Activate(child, ready[0].Child.ActionReference).Error is null && effects.Single().Argument == parent &&
                effects[0].Target == child && world.Get(child).Read(1) == 1, "Relay lost the parent action reference or authored default branch.");
            world.ConsumeActivationRelay(ready[0]);
            Require(world.AdvanceActivationRelays(0).Count == 0, "Consumed delivery replayed before the next threshold.");
            var second = world.AdvanceActivationRelays(.25f).Single();
            Require(second.Child.Reference == Key(0x903), "Independent child threshold changed.");
            world.ConsumeActivationRelay(second);
            Require(world.PendingActivationWorkCount == 0 && world.Get(parent).ActivationRelay is { ElapsedSeconds: 0, Children.Count: 0 } &&
                world.AdvanceActivationRelays(10).Count == 0, "Settled parent clock did not reset or replayed a source activation.");

            world.ArmActivationChildren(parent, player);
            world.AdvanceActivationRelays(.25f);
            var saved = JsonSerializer.Deserialize<FalloutReferenceSnapshot[]>(JsonSerializer.Serialize(world.Capture()))!;
            using var cold = new FalloutReferenceWorld(records);
            cold.Restore(saved);
            cold.LoadCell(cell);
            Require(JsonSerializer.Serialize(cold.ActivationParentIssues) == JsonSerializer.Serialize(world.ActivationParentIssues),
                "Cold loading lost the explicit source graph issues.");
            Require(JsonSerializer.Serialize(cold.Get(parent).ActivationRelay) == JsonSerializer.Serialize(world.Get(parent).ActivationRelay),
                "Cold loading changed the authored thresholds, generation or elapsed clock.");
            Require(cold.PendingActivationWorkCount == 1, "Cold activation work was not rebuilt after validated state transfer.");
            var coldReady = cold.AdvanceActivationRelays(.25f).Single();
            Require(coldReady.Child.ActionReference == parent && Scripts(cold).Activate(child, parent).Error is null &&
                cold.Get(child).Read(1) == 2, "Cold delivery lost its single remaining source action.");
            cold.ConsumeActivationRelay(coldReady);
            Require(cold.AdvanceActivationRelays(0).Count == 0, "Cold receipt replayed.");
            var stale = world.AdvanceActivationRelays(.25f).Single();
            world.ArmActivationChildren(parent, player);
            world.ConsumeActivationRelay(stale);
            Require(world.Get(parent).ActivationRelay!.Children.Single(value => value.Reference == child).Revision > stale.Child.Revision,
                "Consuming an old admission erased a newer source rearm.");
            world.UnloadCell(cell.Cell.FormKey);
            var suspended = JsonSerializer.Serialize(world.Get(parent).ActivationRelay);
            Require(world.AdvanceActivationRelays(5).Count == 0 && JsonSerializer.Serialize(world.Get(parent).ActivationRelay) == suspended,
                "Unloaded parent advanced a nonexistent native update owner.");
            world.LoadCell(cell);
            world.AdvanceActivationRelays(.25f);
            var due = world.Get(parent).ActivationRelay!.Children.Single();
            Require(due.Due && due.Reference == Key(0x903), "Warm reuse lost the next crossing or replayed an already crossed rearm threshold.");
            world.Get(due.Reference).ScriptError = "GameMode: retained source failure.";
            var calls = world.Get(due.Reference).Read(1);
            var priorEffects = effects.Count;
            Require(scripts.Activate(due.Reference, parent).Error == world.Get(due.Reference).ScriptError && world.Get(due.Reference).Read(1) == calls &&
                effects.Count == priorEffects, "Activation parent cleared or replayed a stopped invocation.");
            world.ConsumeActivationRelay(new(parent, due));
            var corrupted = saved.Select(value => value.Reference == parent ? value with
            {
                ActivationRelay = value.ActivationRelay! with { SourceSha256 = new string('0', 64) }
            } : value).ToArray();
            using var rejected = new FalloutReferenceWorld(records);
            Reject(() => rejected.Restore(corrupted));
            Require(rejected.InstanceCount == 0 && hash.SequenceEqual(SHA256.HashData(File.ReadAllBytes(path))),
                "Source-drift refusal mutated the world or owned bytes.");
            var patchHeader = new byte[12];
            BinaryPrimitives.WriteSingleLittleEndian(patchHeader, 1.34f);
            File.WriteAllBytes(Path.Combine(directory, "Patch.esp"), Join(
                Record("TES4", 0, Field("HEDR", patchHeader), Field("MAST", Text("Parents.esm")), Field("DATA", new byte[8])),
                Record("REFR", 0x901, Field("XAPR", Join(BitConverter.GetBytes(0x900u), BitConverter.GetBytes(.25f)))), Deleted(0x903)));
            using (var patched = FalloutPluginStack.Load(directory, ["Parents.esm", "Patch.esp"]))
                Require(patched.ReadActivationParentIndex().Children[parent] is { Count: 1 } edges && edges[0] == (child, .25f),
                    "Source indexing lost winning delays or retained a deleted child.");
            Console.WriteLine("OPENNV_ACTIVATION_PARENT_CONTRACT_PASS sourceDelay=true parentAction=true sameCycleRearm=true " +
                "noReplay=true newerMarkPreserved=true cold=true unloadedClockSuspended=true faultRetained=true sourceDriftRefused=true " +
                "independentComponents=true brokenEndpointsVisible=true invalidComponentAtomic=true workerIndex=true cancelledRetry=true immutableReuse=true independentWorlds=true");
        }
        finally { Directory.Delete(directory, true); }
    }
    private static byte[] Fixture()
    {
        var header = new byte[12];
        BinaryPrimitives.WriteSingleLittleEndian(header, 1.34f);
        byte[] Parent(uint id, float delay) => Join(Field("NAME", BitConverter.GetBytes(2u)), Field("DATA", new byte[24]),
            Field("XAPR", Join(BitConverter.GetBytes(id), BitConverter.GetBytes(delay))), Field("XAPD", [1]));
        var children = Join(Record("REFR", 0x900, Field("NAME", BitConverter.GetBytes(1u)), Field("DATA", new byte[24])),
            Record("REFR", 0x901, Parent(0x900, .5f)),
            Record("REFR", 0x902, Field("NAME", BitConverter.GetBytes(1u)), Field("DATA", new byte[24])),
            Record("REFR", 0x903, Parent(0x900, .75f)),
            Record("REFR", 0x910, Parent(0xa00, 0), Field("XAPR", Join(BitConverter.GetBytes(0x912u), BitConverter.GetBytes(0f)))),
            Record("REFR", 0x911, Parent(1, 0), Field("XAPR", Join(BitConverter.GetBytes(0x913u), BitConverter.GetBytes(0f)))),
            Record("REFR", 0x912, Field("NAME", BitConverter.GetBytes(1u)), Field("DATA", new byte[24])),
            Record("REFR", 0x913, Field("NAME", BitConverter.GetBytes(1u)), Field("DATA", new byte[24])),
            Record("REFR", 0x914, Parent(0x915, 0), Field("XAPR", Join(BitConverter.GetBytes(0x916u), BitConverter.GetBytes(0f)))),
            Deleted(0x915),
            Record("REFR", 0x916, Field("NAME", BitConverter.GetBytes(1u)), Field("DATA", new byte[24])),
            Record("REFR", 0x917, Field("NAME", BitConverter.GetBytes(1u)), Field("DATA", new byte[24])),
            Record("REFR", 0x918, Parent(0x919, 0), Field("XAPR", Join(BitConverter.GetBytes(0x917u), BitConverter.GetBytes(0f)))),
            Record("REFR", 0x919, Parent(0x918, 0)),
            Record("REFR", 0x925, Field("NAME", BitConverter.GetBytes(3u)), Field("DATA", new byte[24])),
            Record("REFR", 0x926, Field("NAME", BitConverter.GetBytes(4u)), Field("DATA", new byte[24])),
            Record("REFR", 0x927, Field("NAME", BitConverter.GetBytes(5u)), Field("DATA", new byte[24])),
            Record("REFR", 0x928, Field("NAME", BitConverter.GetBytes(6u)), Field("DATA", new byte[24])));
        var group = new byte[24 + children.Length];
        Encoding.ASCII.GetBytes("GRUP").CopyTo(group, 0);
        UInt(group, 4, (uint)group.Length);
        UInt(group, 8, 0x800);
        UInt(group, 12, 6);
        children.CopyTo(group, 24);
        var scriptHeader = new byte[20];
        UInt(scriptHeader, 12, 1);
        var local = new byte[24];
        UInt(local, 0, 1);
        return Join(Record("TES4", 0, Field("HEDR", header)), Record("ACTI", 1),
            Record("ACTI", 3, Field("VNAM", BitConverter.GetBytes(1u))),
            Record("ACTI", 4, Field("WNAM", BitConverter.GetBytes(1u))),
            Record("ACTI", 5, Field("RNAM", BitConverter.GetBytes(1u))),
            Record("ACTI", 6, Field("INAM", [1])),
            Record("DOOR", 2, Field("SCRI", BitConverter.GetBytes(0x50u))),
            Record("SCPT", 0x50, Field("SCHR", scriptHeader), Field("SLSD", local), Field("SCVR", Text("calls")),
                Field("SCRO", BitConverter.GetBytes(0x14u)), Field("SCTX", Text("begin OnActivate\nif IsActionRef player == 1\nelse\nset calls to calls + 1\nActivate\nendif\nend"))),
            Record("CELL", 0x800, Field("DATA", [1])), group,
            Record("REFR", 0x920), Record("ACHR", 0x921, Parent(0x920, 1)), Record("ACRE", 0x922, Parent(0x920, 1)),
            Record("PGRE", 0x923, Parent(0x920, 1)), Record("PMIS", 0x924, Parent(0x920, 1)));
    }
    private static FalloutFormKey Key(uint id) => new("Parents.esm", id);
    private static byte[] Deleted(uint id)
    {
        var bytes = Record("REFR", id);
        UInt(bytes, 8, 0x20);
        return bytes;
    }
    private static void Require(bool value, string error)
    {
        if (!value) throw new InvalidDataException(error);
    }
    private static void Reject(Action action)
    {
        try
        {
            action();
        }
        catch (Exception error) when (error is InvalidDataException or InvalidOperationException or NotSupportedException)
        {
            return;
        }
        throw new InvalidDataException("Invalid source activation receipt was accepted.");
    }
    private static byte[] Text(string text) => Encoding.ASCII.GetBytes(text + '\0');
    private static byte[] Join(params byte[][] fields) => fields.SelectMany(value => value).ToArray();
    private static void UInt(byte[] bytes, int offset, uint value) => BinaryPrimitives.WriteUInt32LittleEndian(bytes.AsSpan(offset), value);
    private static byte[] Field(string signature, byte[] payload)
    {
        var bytes = new byte[6 + payload.Length];
        Encoding.ASCII.GetBytes(signature).CopyTo(bytes, 0);
        BinaryPrimitives.WriteUInt16LittleEndian(bytes.AsSpan(4), checked((ushort)payload.Length));
        payload.CopyTo(bytes, 6);
        return bytes;
    }
    private static byte[] Record(string signature, uint id, params byte[][] fields)
    {
        var payload = Join(fields);
        var bytes = new byte[24 + payload.Length];
        Encoding.ASCII.GetBytes(signature).CopyTo(bytes, 0);
        UInt(bytes, 4, (uint)payload.Length);
        UInt(bytes, 12, id);
        payload.CopyTo(bytes, 24);
        return bytes;
    }
}
