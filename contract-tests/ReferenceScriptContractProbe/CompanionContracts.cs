using System.Buffers.Binary;
using System.Text;
using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.World.Actors;
using OpenNV.Runtime.World.Cells;

/// <summary>Those who come along with the player: how they keep up, what they can be asked, and which locked doors let people through.</summary>
internal static class CompanionContracts
{
    internal static void Run()
    {
        Following();
        Movements();
        Wheel();
        Doors();
        var idle = new FalloutAmbientIdleState();
        idle.Hurry();
        Require(!idle.Advance(0, 5, false) && idle.Advance(0, 5, true) && !idle.Advance(1, 5, true), "A gesture asked for at once waited, or came twice.");
        Require(FalloutLookCommands.Read("a.Look b 1").Single() is { Body: true } && FalloutLookCommands.Read("a.Look b 0").Single() is { Body: false } &&
            FalloutLookCommands.Read("a.Look b").Single() is { Body: false }, "Turning the whole body and turning the head are not told apart.");
        Console.WriteLine("OPENNV_COMPANION_CONTRACT_PASS follow-gap step-back arrival movement-names wheel-orders wheel-slices door-key door-faction door-script parent-only-bit broken-lock");
    }

    private static void Following()
    {
        var gap = new NativeFollowGap();
        Require(gap.Reach(3, 4) == 4, "Somebody near enough set off.");
        Require(gap.Reach(4.1f, 4) == 2 && gap.Reach(3, 4) == 2 && gap.Reach(2.1f, 4) == 2, "Somebody who set off stopped before they caught up.");
        Require(gap.Reach(2, 4) == 4 && gap.Reach(3.9f, 4) == 4, "Somebody who caught up shuffles after every step.");
        Require(new NativeFollowGap().Reach(5, 1) == .9f && new NativeFollowGap().Reach(5, .5f) == .5f, "A short distance pushes people into each other or grew.");
        gap.StepBack(new(2, 0, 0));
        Require(gap.Aside(default, .1) == new Vector3(2, 0, 0) && gap.Aside(new(1.9f, 0, 0), .1) is null && gap.Aside(default, .1) is null, "Stepping back did not end at its spot.");
        gap.StepBack(new(2, 0, 0));
        Require(gap.Aside(default, 3) is not null && gap.Aside(default, 3) is null, "Somebody who cannot get out of the way never gives up.");

        var ahead = new Vector3(0, 0, -1);
        var spots = NativeFollowerArrival.Around(ahead).ToArray();
        Require(spots[0].Length() is >= NativeFollowerArrival.Nearest and <= NativeFollowerArrival.Farthest && spots[0].Dot(ahead) <= .001f, "The first spot looked at is in the player's way or too far.");
        Require(NativeFollowerArrival.Rank(new(0, 0, 2.25f), ahead) < NativeFollowerArrival.Rank(new(0, 0, -2.25f), ahead) &&
            NativeFollowerArrival.Rank(new(2.25f, 0, 0), ahead) < NativeFollowerArrival.Rank(new(5, 0, 0), ahead) &&
            NativeFollowerArrival.Rank(new(2.25f, 0, 0), ahead) < NativeFollowerArrival.Rank(new(2.25f, 2, 0), ahead), "Spots are ranked the wrong way round.");
    }

    private static void Movements()
    {
        foreach (var (file, group, fits) in new[] { ("meshes/x/2hrattackright.kf", "AttackRight", true), ("meshes\\x\\sneakmtforward.kf", "Forward", true), ("mtidle.kf", "Idle", true),
            ("h2hblockhit.kf", "BlockIdle", false), ("meshes/x/2hrattackright.kf", "Right", false), ("death.kf", "Death", true) })
            Require(NativeActorAnimationGroups.Belongs(file, group) == fits, $"{file} was taken wrongly for {group}.");
        Require(!NativeActorAnimationGroups.Belongs(null, "Idle") && NativeActorAnimationGroups.Answers(null, true, []) && !NativeActorAnimationGroups.Answers(null, false, ["mtidle.kf"]) &&
            NativeActorAnimationGroups.Answers("SpecialIdle", true, []) && NativeActorAnimationGroups.Answers("forward", false, [null, "mtforward.kf"]), "Standing still counts as a gesture, or a gesture does not.");
    }

    private static void Wheel()
    {
        var variables = new Dictionary<string, double> { ["Waiting"] = 1, ["CombatStyleMelee"] = 0 };
        var standing = FalloutCompanionStanding.Read(name => variables.TryGetValue(name, out var value) ? value : null);
        Require(standing == new FalloutCompanionStanding(true, false, false, false), "Orders were not read from the companion's own variables.");
        Require(FalloutCompanionWheel.Topic(FalloutCompanionOrder.Stay, standing) == "FollowersLetsGo" && FalloutCompanionWheel.Topic(FalloutCompanionOrder.Stay, standing with { Waiting = false }) == "FollowersWait" &&
            FalloutCompanionWheel.Topic(FalloutCompanionOrder.Distance, standing with { Far = true }) == "FollowersTacticsDistanceDefault" &&
            FalloutCompanionWheel.Topic(FalloutCompanionOrder.Weapon, standing) == "FollowersTacticsCombatMelee" &&
            FalloutCompanionWheel.Topic(FalloutCompanionOrder.Temper, standing with { Aggressive = true }) == "FollowersTacticsCombatPassive", "The wheel offers what the companion does already.");
        Require(new[] { FalloutCompanionOrder.Talk, FalloutCompanionOrder.BackUp, FalloutCompanionOrder.Stimpak, FalloutCompanionOrder.Inventory }.All(order => FalloutCompanionWheel.Topic(order, standing) is null), "Something that is done, not said, has a line of talk.");
        var eighth = MathF.Tau / 8;
        FalloutWheelSlice[] slices = [.. Enum.GetValues<FalloutCompanionOrder>().Select((order, index) => new FalloutWheelSlice(order, index * eighth, (index + 1) * eighth, 50, 200))];
        Require(FalloutWheelSlice.At(slices, 30, -100)?.Order == slices[0].Order && FalloutWheelSlice.At(slices, 100, 30)?.Order == slices[2].Order && FalloutWheelSlice.At(slices, -30, -100)?.Order == slices[7].Order, "The mouse points to another slice than it is over.");
        Require(FalloutWheelSlice.At(slices, 0, -20) is null && FalloutWheelSlice.At(slices, 0, -300) is null, "The hub or the outside counts as a slice.");
        Require(FalloutWheelSlice.Towards(slices, -.1f, -1).Order == slices[7].Order && FalloutWheelSlice.Towards(slices[1..], .1f, -1) is var near && (near.Order == slices[1].Order || near.Order == slices[7].Order), "A stick does not find the nearest slice.");
        Require(FalloutWheelSlice.Beside(slices, null, 1).Order == slices[0].Order && FalloutWheelSlice.Beside(slices, slices[7].Order, 1).Order == slices[0].Order && FalloutWheelSlice.Beside(slices, slices[0].Order, -1).Order == slices[7].Order, "Going round the wheel ends somewhere.");
    }

    private static void Doors()
    {
        var directory = Path.Combine(Path.GetTempPath(), "opennv-companions-" + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(directory);
        try
        {
            byte[] Id(uint id) => BitConverter.GetBytes(id);
            byte[] Ref(string kind, uint id, uint basis, params byte[][] more) => Record(kind, id, [Field("NAME", Id(basis)), Field("DATA", new byte[24]), .. more]);
            byte[] Lock(uint key) => Field("XLOC", [50, 0, 0, 0, .. Id(key), 0, 0, 0, 0]);
            byte[] Person(uint id, string name, params byte[][] more) => Record("NPC_", id, [Field("EDID", Text(name)), Field("ACBS", new byte[24]), .. more]);
            byte[] Door(uint id, uint script) => Record("DOOR", id, script == 0 ? [] : [Field("SCRI", Id(script))]);
            byte[] Script(uint id, string source) => Record("SCPT", id, Field("SCTX", Text(source)));
            var cell = (byte[][])[Ref("REFR", 0x901, 0x810, Lock(0x820)), Ref("REFR", 0x902, 0x810, Lock(0), Field("XOWN", Id(0x830))), Ref("REFR", 0x903, 0x810, Lock(0), Field("XOWN", Id(0x830)), Field("XRNK", Id(2))),
                Ref("REFR", 0x904, 0x811, Lock(0)), Ref("REFR", 0x905, 0x812, Lock(0)), Ref("REFR", 0x906, 0x810, Lock(0)),
                Ref("REFR", 0x907, 0x810, Field("XAPD", [1])), Ref("REFR", 0x908, 0x810, Field("XAPD", [0xCC])), Ref("REFR", 0x909, 0x810, Field("XAPD", [0xCD])),
                Ref("ACHR", 0xa01, 0xb01), Ref("ACHR", 0xa02, 0xb02), Ref("ACHR", 0xa03, 0xb03)];
            var inside = Join(cell);
            var group = new byte[24 + inside.Length];
            Encoding.ASCII.GetBytes("GRUP", group);
            BinaryPrimitives.WriteInt32LittleEndian(group.AsSpan(4), group.Length);
            BinaryPrimitives.WriteUInt32LittleEndian(group.AsSpan(8), 0x900);
            BinaryPrimitives.WriteUInt32LittleEndian(group.AsSpan(12), 6);
            inside.CopyTo(group, 24);
            File.WriteAllBytes(Path.Combine(directory, "Doors.esm"), Join(Record("TES4", 0, Field("HEDR", [.. BitConverter.GetBytes(1.34f), .. new byte[8]])),
                Script(0x801, "begin OnActivate\nend"), Script(0x802, "begin OnActivate Keeper\nend"), Door(0x810, 0), Door(0x811, 0x801), Door(0x812, 0x802),
                Record("KEYM", 0x820, Field("DATA", new byte[8])), Record("FACT", 0x830),
                Person(0xb01, "Keeper", Field("CNTO", [.. Id(0x820), .. Id(1)])), Person(0xb02, "Member", Field("SNAM", [.. Id(0x830), 1, 0, 0, 0])), Person(0xb03, "Stranger"),
                Record("CELL", 0x900, Field("DATA", [1])), group));
            using var records = FalloutPluginStack.Load(directory, ["Doors.esm"]);
            FalloutFormKey Key(uint id) => new("Doors.esm", id);
            using var world = new FalloutReferenceWorld(records);
            world.LoadCell(FalloutCellSceneReader.Read(records, Key(0x900)));
            foreach (var (door, keeper, member, stranger) in new[] { (0x901u, true, false, false), (0x902u, false, true, false), (0x903u, false, false, false), (0x904u, true, true, true), (0x905u, true, false, false), (0x906u, false, false, false) })
                foreach (var (who, may) in new[] { (0xa01u, keeper), (0xa02u, member), (0xa03u, stranger) })
                    Require(world.CanNpcOpenDoor(Key(door), Key(who)) == may && world.GetLocked(Key(door)) == 1, $"Door {door:x} answered {who:x} wrongly or was unlocked by asking.");
            Require(world.Get(Key(0xa01)).Inventory is null, "Asking for a key filled somebody's pockets.");
            Require(FalloutActivationParents.ParentOnly(records.GetEffective(Key(0x907))) && !FalloutActivationParents.ParentOnly(records.GetEffective(Key(0x908))) &&
                FalloutActivationParents.ParentOnly(records.GetEffective(Key(0x909))), "More than the first bit says that only the parent may activate.");
            Require(!world.LockBroken(Key(0x906)), "An untouched lock is broken.");
            world.LockReference(Key(0x906), 50);
            world.FailForceLock(Key(0x906), world.RequirePickLock(Key(0x906)));
            Require(world.LockBroken(Key(0x906)), "A lock broken by force does not say so.");
            world.UnlockReference(Key(0x906));
            Require(!world.LockBroken(Key(0x906)), "An opened lock is still broken.");
        }
        finally { Directory.Delete(directory, recursive: true); }
    }

    private static byte[] Text(string text) => Encoding.ASCII.GetBytes(text + '\0');
    private static byte[] Join(params byte[][] parts) => [.. parts.SelectMany(part => part)];

    private static byte[] Field(string signature, byte[] data)
    {
        var result = new byte[6 + data.Length];
        Encoding.ASCII.GetBytes(signature, result);
        BinaryPrimitives.WriteUInt16LittleEndian(result.AsSpan(4), checked((ushort)data.Length));
        data.CopyTo(result, 6);
        return result;
    }

    private static byte[] Record(string signature, uint id, params byte[][] fields)
    {
        var data = Join(fields);
        var result = new byte[24 + data.Length];
        Encoding.ASCII.GetBytes(signature, result);
        BinaryPrimitives.WriteInt32LittleEndian(result.AsSpan(4), data.Length);
        BinaryPrimitives.WriteUInt32LittleEndian(result.AsSpan(12), id);
        data.CopyTo(result, 24);
        return result;
    }

    private static void Require(bool condition, string message)
    {
        if (!condition) throw new InvalidDataException(message);
    }
}
