using System.Buffers.Binary;
using System.Text;
using System.Text.Json;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.World.Cells;

internal static class DoorMotionContracts
{
    internal static void Run()
    {
        var directory = Path.Combine(Path.GetTempPath(), "opennv-door-state-" + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(directory);
        try
        {
            ExerciseInitialActionState(directory);
            var local = new byte[24];
            UInt(local, 0, 1);
            var placed = Record("REFR", 0x90, Field("EDID", Text("DoorRef")), Field("NAME", BitConverter.GetBytes(1u)), Field("DATA", new byte[24]));
            var group = new byte[24 + placed.Length];
            Encoding.ASCII.GetBytes("GRUP").CopyTo(group, 0);
            UInt(group, 4, (uint)group.Length);
            UInt(group, 8, 0x80);
            UInt(group, 12, 6);
            placed.CopyTo(group, 24);
            File.WriteAllBytes(Path.Combine(directory, "Doors.esm"), Join(Record("TES4", 0, Field("HEDR", new byte[12])),
                Record("DOOR", 1), Record("CELL", 0x80, Field("DATA", [1])), group,
                Record("SCPT", 0x50, Field("SLSD", local), Field("SCVR", Text("sample")),
                    Field("SCRO", BitConverter.GetBytes(0x90u)), Field("SCTX", Text("short sample\nbegin GameMode\nend"))),
                Record("QUST", 0x60, Field("SCRI", BitConverter.GetBytes(0x50u)))));
            using var records = FalloutPluginStack.Load(directory, ["Doors.esm"]);
            var cell = FalloutCellSceneReader.Read(records, Key(0x80));
            using var world = new FalloutReferenceWorld(records);
            world.LoadCell(cell);
            var instance = world.Get(Key(0x90));
            var hash = new string('a', 64);
            instance.DoorMotion = new(3, hash, false, false);
            var quests = new FalloutQuestState(records);
            var requests = 0;
            var scripts = new FalloutReferenceScripts(records, world, quests, new((_, _) => false, effect =>
            {
                Require(effect.Kind == FalloutReferenceEffectKind.DoorOpenState && effect.Target == Key(0x90),
                    "Script door command dispatched activation or changed another target.");
                var requested = instance.DoorMotion!.Request(effect.Enable);
                if (requested == instance.DoorMotion) return;
                instance.DoorOpen = effect.Enable;
                instance.DoorMotion = requested;
                requests++;
            }));
            void Run(string source) => scripts.ExecuteProgram(records.GetEffective(Key(0x60)), records.GetEffective(Key(0x50)),
                FalloutGameModeProgram.Read("begin GameMode\n" + source + "\nend"), 0);
            Run("set sample to DoorRef.GetOpenState");
            Require(quests.Variable(Key(0x60), 1) == 3, "Closed state is not 3.");
            Run("DoorRef.SetOpenState 1\nset sample to DoorRef.GetOpenState");
            Require(requests == 1 && instance.DoorOpen && quests.Variable(Key(0x60), 1) == 2, "Opening target/query lost shared state.");
            Run("DoorRef.SetOpenState 1");
            Require(requests == 1, "Duplicate target restarted an unfinished door.");
            Reject(() => Run("set sample to 7\nDoorRef.SetOpenState 0\nset sample to 99"));
            Require(requests == 1 && quests.Variable(Key(0x60), 1) == 7 && instance.DoorOpen,
                "Unbound moving reversal discarded its prefix or executed the suffix.");
            instance.DoorMotion = instance.DoorMotion! with { Moving = false };
            Run("set sample to DoorRef.GetOpenState");
            Require(quests.Variable(Key(0x60), 1) == 1, "Open state is not 1.");
            foreach (var argument in new[] { "0.5" }) Reject(() => Run("DoorRef.SetOpenState " + argument));
            Require(requests == 1 && instance.DoorOpen, "Invalid Boolean/arity changed door state.");
            Run("DoorRef.SetOpenState 0\nset sample to DoorRef.GetOpenState");
            Require(requests == 2 && !instance.DoorOpen && quests.Variable(Key(0x60), 1) == 4, "Closing state is not 4.");
            instance.ObjectAnimations = [new(3, hash, "Close", .2, false)];
            var snapshots = JsonSerializer.Deserialize<FalloutReferenceSnapshot[]>(JsonSerializer.Serialize(world.Capture()))!;
            using var cold = new FalloutReferenceWorld(records);
            cold.Restore(snapshots);
            cold.LoadCell(cell);
            Require(cold.Get(Key(0x90)).DoorMotion == instance.DoorMotion &&
                cold.Get(Key(0x90)).ObjectAnimations!.Single().ElapsedSeconds == .2, "Cold door target/phase did not retain.");
            foreach (var invalid in new[]
            {
                snapshots.Single() with { DoorOpen = true }, snapshots.Single() with { ObjectAnimations = null },
                snapshots.Single() with { DoorMotion = instance.DoorMotion! with { Controller = 9 } },
                snapshots.Single() with { ObjectAnimations = [new(3, hash, "Open", .2, false)] },
            })
            {
                using var rejected = new FalloutReferenceWorld(records);
                Reject(() => rejected.Restore([invalid]));
                Require(rejected.InstanceCount == 0, "Corrupt door restoration partially committed.");
            }
            var scripted = snapshots.Single() with
            {
                DoorMotion = instance.DoorMotion! with { Moving = false, ScriptSequence = "Forward" },
                ObjectAnimations = [new(3, hash, "Forward", .73, false, "Close")],
            };
            using var scriptedCold = new FalloutReferenceWorld(records);
            scriptedCold.Restore(JsonSerializer.Deserialize<FalloutReferenceSnapshot[]>(JsonSerializer.Serialize(new[] { scripted }))!);
            scriptedCold.LoadCell(cell);
            Require(scriptedCold.Get(Key(0x90)).DoorMotion!.OpenState == 3 &&
                scriptedCold.Get(Key(0x90)).ObjectAnimations!.Single() == scripted.ObjectAnimations.Single(),
                "A source PlayGroup lost its separate gameplay target or queued cold animation clock.");
            Require(scripted.DoorMotion!.Request(true).ScriptSequence is null, "New Open/Close kept an obsolete script selection.");
            using (var elsewhere = new FalloutReferenceWorld(records))
            {
                // A gate a switch opened while nobody was there to see it stands open, kept in the save, without half a movement.
                elsewhere.Restore(snapshots);
                elsewhere.LoadCell(cell);
                var gate = elsewhere.Get(Key(0x90));
                Require(elsewhere.SwingUnseen(Key(0x90), true) && gate is { DoorOpen: true, DoorMotion: null, ObjectAnimations: null }, "An unseen gate stayed half shut.");
                var kept = elsewhere.Capture().Single();
                using var later = new FalloutReferenceWorld(records);
                later.Restore([kept]);
                Require(later.Get(Key(0x90)).DoorOpen && later.SwingUnseen(Key(0x90), false) && !later.Get(Key(0x90)).DoorOpen, "An unseen gate forgot how it was left.");
                IReadOnlyList<FalloutObjectAnimationSnapshot> Drawn() => [new(3, hash, "Close", .2, false)];
                later.Get(Key(0x90)).BindObjectAnimationCapture(Drawn);
                Require(!later.SwingUnseen(Key(0x90), true) && !later.Get(Key(0x90)).DoorOpen, "A gate being drawn jumped open.");
            }
            using var wrongScript = new FalloutReferenceWorld(records);
            Reject(() => wrongScript.Restore([scripted with { ObjectAnimations = [new(3, hash, "Other", .73, false)] }]));
            Console.WriteLine("OPENNV_DOOR_MOTION_STATE_PASS typedTarget=true states=1,2,3,4 duplicateNoRestart=true noActivation=true prefix=true coldPhase=true corruptAtomic=true reversal=unbound sourcePose=unverified");
        }
        finally
        {
            foreach (var file in Directory.EnumerateFiles(directory)) File.Delete(file);
            Directory.Delete(directory);
        }
    }

    private static void ExerciseInitialActionState(string directory)
    {
        static byte[] Placed(uint id, params byte[][] flags) => Record("REFR", id,
            Field("NAME", BitConverter.GetBytes(1u)), Field("DATA", new byte[24]), Join(flags));
        static byte[] Source(params byte[][] placed)
        {
            var children = Join(placed);
            var group = new byte[24 + children.Length];
            Encoding.ASCII.GetBytes("GRUP").CopyTo(group, 0);
            UInt(group, 4, (uint)group.Length);
            UInt(group, 8, 0x80);
            UInt(group, 12, 6);
            children.CopyTo(group, 24);
            return Join(Record("TES4", 0, Field("HEDR", new byte[12])), Record("DOOR", 1),
                Record("CELL", 0x80, Field("DATA", [1])), group);
        }
        static byte[] Action(uint value) => Field("XACT", BitConverter.GetBytes(value));
        static FalloutFormKey ActionKey(uint id) => new("ActionFlags.esm", id);
        var path = Path.Combine(directory, "ActionFlags.esm");
        File.WriteAllBytes(path, Source(Placed(0x90), Placed(0x91, Action(13)),
            Placed(0x92, Action(0x1000004)), Placed(0x93, Action(4), Action(1))));
        using (var records = FalloutPluginStack.Load(directory, ["ActionFlags.esm"]))
        using (var world = new FalloutReferenceWorld(records))
        {
            world.LoadCell(FalloutCellSceneReader.Read(records, ActionKey(0x80)));
            Require(!world.Get(ActionKey(0x90)).DoorOpen && world.Get(ActionKey(0x91)).DoorOpen &&
                world.Get(ActionKey(0x92)).DoorOpen && !world.Get(ActionKey(0x93)).DoorOpen,
                "Source action state lost absent/default, bit-four open, low-byte conversion or last declaration semantics.");
            Require(world.Get(ActionKey(0x91)).DoorMotion is null,
                "Source initial open fabricated an active animation or motion receipt.");
            world.Get(ActionKey(0x91)).DoorOpen = false;
            var saved = JsonSerializer.Deserialize<FalloutReferenceSnapshot[]>(JsonSerializer.Serialize(world.Capture()))!;
            using var cold = new FalloutReferenceWorld(records);
            cold.Restore(saved);
            Require(!cold.Get(ActionKey(0x91)).DoorOpen && cold.Get(ActionKey(0x92)).DoorOpen &&
                cold.Get(ActionKey(0x91)).DoorMotion is null,
                "Cold restore reapplied initial source open over the player's saved closed state or replayed motion.");
        }
        File.WriteAllBytes(path, Source(Placed(0x90, Field("XACT", [4]))));
        using var malformed = FalloutPluginStack.Load(directory, ["ActionFlags.esm"]);
        using var rejected = new FalloutReferenceWorld(malformed);
        Reject(() => rejected.Get(ActionKey(0x90)));
        Require(rejected.InstanceCount == 0, "Malformed source XACT published a partially initialized reference.");
    }

    private static FalloutFormKey Key(uint id) => new("Doors.esm", id);
    private static byte[] Record(string name, uint id, params byte[][] fields)
    {
        var data = Join(fields);
        var bytes = new byte[24 + data.Length];
        Encoding.ASCII.GetBytes(name).CopyTo(bytes, 0);
        UInt(bytes, 4, (uint)data.Length);
        UInt(bytes, 12, id);
        data.CopyTo(bytes, 24);
        return bytes;
    }
    private static byte[] Field(string name, byte[] data)
    {
        var bytes = new byte[6 + data.Length];
        Encoding.ASCII.GetBytes(name).CopyTo(bytes, 0);
        BinaryPrimitives.WriteUInt16LittleEndian(bytes.AsSpan(4), checked((ushort)data.Length));
        data.CopyTo(bytes, 6);
        return bytes;
    }
    private static byte[] Text(string value) => Encoding.ASCII.GetBytes(value + '\0');
    private static byte[] Join(params byte[][] fields) => fields.SelectMany(value => value).ToArray();
    private static void UInt(byte[] data, int offset, uint value) => BinaryPrimitives.WriteUInt32LittleEndian(data.AsSpan(offset), value);
    private static void Require(bool value, string message)
    {
        if (!value) throw new InvalidOperationException(message);
    }
    private static void Reject(Action action)
    {
        try { action(); } catch (Exception error) when (error is InvalidDataException or NotSupportedException) { return; }
        throw new InvalidOperationException("Unbound or invalid door state was accepted.");
    }
}
