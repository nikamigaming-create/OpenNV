using System.Buffers.Binary;
using System.Text;
using System.Text.Json;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.World.Cells;

internal static class ChallengeContracts
{
    internal static void Run()
    {
        var directory = Directory.CreateTempSubdirectory("opennv-challenge-");
        try
        {
            var header = new byte[12];
            BinaryPrimitives.WriteSingleLittleEndian(header, 1.34f);
            File.WriteAllBytes(Path.Combine(directory.FullName, "Challenge.esm"), Join(Record("TES4", 0, Field("HEDR", header)),
                Challenge(0x100, 13, 2, 1), Challenge(0x101, 13, 2, 2), Challenge(0x102, 11, 2, 2, 27),
                Challenge(0x103, 0, 1, 0), Challenge(0x104, 13, 1, 0, script: 0x500),
                Record("SCPT", 0x500), Record("QUST", 0x600, Field("SCRO", BitConverter.GetBytes(0x100u)))));
            using var records = FalloutPluginStack.Load(directory.FullName, ["Challenge.esm"]);
            var queue = new FalloutHudNotifications();
            var owner = new FalloutChallenges(records, queue);
            owner.IncrementScripted(Key(0x100));
            Require(owner.Locked(Key(0x100)) && owner.State(Key(0x100)).Progress == 0 && queue.Capture().Pending.Count == 0, "Locked challenge progressed.");
            using var world = new FalloutReferenceWorld(records);
            var executor = new FalloutReferenceScripts(records, world, new(records), new((_, _) => false,
                _ => throw new InvalidDataException("Challenge used an unrelated host effect."), Challenges: owner));
            var quest = records.GetEffective(Key(0x600));
            executor.ExecuteStage(quest, quest.ReadSubrecords().ToArray(), "UnlockChallenge Test100\nIncrementScriptedChallenge Test100");
            Require(!owner.Locked(Key(0x100)) && owner.State(Key(0x100)).Progress == 1 && owner.ChallengesCompleted == 0,
                "Bound source command missed unlock or partial progress.");
            var coldQueue = new FalloutHudNotifications();
            coldQueue.Restore(queue.Capture());
            var cold = new FalloutChallenges(records, coldQueue);
            cold.Restore(JsonSerializer.Deserialize<FalloutChallengesSnapshot>(JsonSerializer.Serialize(owner.Capture()))!);
            cold.IncrementScripted(Key(0x100));
            cold.IncrementScripted(Key(0x100));
            cold.Unlock(Key(0x100));
            cold.IncrementScripted(Key(0x100));
            Require(cold.State(Key(0x100)) is { Completed: true, EverCompleted: true, Progress: 2 } && cold.ChallengesCompleted == 1 &&
                cold.State(Key(0x102)).Progress == 1, "Cold completion replayed or dropped its statistic challenge.");
            cold.IncrementScripted(Key(0x101));
            cold.IncrementScripted(Key(0x101));
            Require(cold.ChallengesCompleted == 2 && cold.State(Key(0x101)) is { Completed: false, EverCompleted: true, Progress: 0 } &&
                cold.State(Key(0x102)) is { Completed: false, EverCompleted: true, Progress: 0 }, "Recurring challenge did not reset, or statistic recursively counted itself.");
            var notices = coldQueue.Capture().Pending.Select(notice => notice.Event).ToArray();
            Require(notices.Count(value => value.Kind == FalloutHudEventKind.ChallengeCompleted) == 3 &&
                notices[^2].Source == Key(0x102) && notices[^1].Source == Key(0x101), "Challenge completion notices lost source order.");
            cold.IncrementScripted(Key(0x103));
            Require(cold.State(Key(0x103)).Progress == 0, "Scripted command incremented a non-scripted challenge.");
            Reject(() => cold.IncrementScripted(Key(0x104)));
            var failed = cold.Capture();
            var restore = new FalloutChallenges(records, new());
            restore.Restore(failed);
            Reject(() => restore.IncrementScripted(Key(0x104)));
            Require(restore.State(Key(0x104)).Progress == 1 && restore.State(Key(0x104)).Error is not null,
                "Unsupported completion script lost its prefix or replayed cold.");
            var invalid = failed with { Entries = failed.Entries.Select(value => value.Form == Key(0x100) ? value with { SourceSha256 = new string('0', 64) } : value).ToArray() };
            var fresh = new FalloutChallenges(records, new());
            Reject(() => fresh.Restore(invalid));
            Require(fresh.Capture().Entries.Count == 0 && fresh.ChallengesCompleted == 0, "Invalid restore partially mutated challenge state.");
            Deeds();
            var bytes = new byte[64];
            bytes[0] = 0x68;
            BitConverter.GetBytes(1u).CopyTo(bytes, 1);
            bytes[5] = 0x68;
            BitConverter.GetBytes(512u).CopyTo(bytes, 6);
            bytes[24] = 0xd9;
            bytes[25] = 5;
            BitConverter.GetBytes(2u).CopyTo(bytes, 26);
            Require(FalloutExecutableStringTable.ReadChallengeHudDeclaration(bytes, id => id == 1 ? "%s %d/%d %s" : null,
                id => id == 2 ? 4.5f : throw new InvalidDataException()) == new FalloutChallengeHudDeclaration("%s %d/%d %s", 4.5f),
                "Challenge HUD declaration lost owned literals or timing.");
            Reject(() => FalloutExecutableStringTable.ReadChallengeHudDeclaration(bytes, _ => "%s %f", _ => 4.5f));
            Console.WriteLine("OPENNV_CHALLENGE_CONTRACT_PASS locked source-dispatch cold-progress once-only recurring statistic-cascade hud-order retained-fault source-validation deeds amounts rewards");
        }
        finally { directory.Delete(true); }
    }
    // What is counted, by whom it was done to, with what, where and how; what is finished runs its reward, and a great deed can finish more than one round.
    private static void Deeds()
    {
        var directory = Directory.CreateTempSubdirectory("opennv-deeds-");
        try
        {
            var header = new byte[12];
            BinaryPrimitives.WriteSingleLittleEndian(header, 1.34f);
            byte[] Link(string name, uint id) => Field(name, BitConverter.GetBytes(id));
            File.WriteAllBytes(Path.Combine(directory.FullName, "Challenge.esm"), Join(Record("TES4", 0, Field("HEDR", header)),
                Record("FLST", 0x200, Link("LNAM", 0x300), Link("LNAM", 0x201)), Record("FLST", 0x201, Link("LNAM", 0x301), Link("LNAM", 0x200)),
                Challenge(0x110, 0, 2, 0, value2: 41, value3: 4, more: Link("XNAM", 0x200)), Challenge(0x111, 3, 1, 0, value1: 1, value2: 1),
                Challenge(0x112, 8, 100, 2), Challenge(0x113, 5, 0, 0, script: 0x500, more: Link("SNAM", 0x300)),
                Challenge(0x114, 2, 1, 0, value2: 5), Challenge(0x115, 11, 1, 0, value1: 27), Record("SCPT", 0x500)));
            using var records = FalloutPluginStack.Load(directory.FullName, ["Challenge.esm"]);
            var rewards = new List<FalloutFormKey>();
            var counted = 0;
            var owner = new FalloutChallenges(records, new())
            {
                Reward = (challenge, script) => rewards.Add(script),
                CountCompleted = () =>
            {
                counted++;
                return true;
            }
            };
            var kill = new FalloutDeed(FalloutDeedKind.Kill, 1, Key(0x400), Key(0x301)) { Skill = 41, WeaponKind = 4 };
            owner.Report(kill with { Skill = 34 });
            owner.Report(kill with { WeaponKind = 6 });
            owner.Report(kill with { Weapon = Key(0x302) });
            owner.Report(kill with { Weapon = null });
            Require(owner.State(Key(0x110)).Progress == 0, "A kill with the wrong skill, kind of weapon or weapon was counted.");
            owner.Report(kill);
            owner.Report(kill with { Weapon = Key(0x300) });
            Require(owner.Completed(Key(0x110)) && counted == 1, "A kill with a weapon from a list on a list was not counted.");
            owner.Report(new(FalloutDeedKind.Hit) { Part = 1 });
            owner.Report(new(FalloutDeedKind.Hit) { Part = 2, Critical = true });
            Require(!owner.Completed(Key(0x111)), "A plain blow, or one to another part, was counted.");
            owner.Report(new(FalloutDeedKind.Hit) { Part = 1, Critical = true });
            Require(owner.Completed(Key(0x111)) && counted == 2, "A bad blow to the head was not counted.");
            owner.Report(new(FalloutDeedKind.Damage, 250));
            Require(owner.State(Key(0x112)) is { Completed: false, EverCompleted: true, Progress: 50 } && counted == 4, "Two and a half rounds of damage did not finish two.");
            owner.Report(new(FalloutDeedKind.Use, What: Key(0x301)));
            Require(rewards.Count == 0, "Using something else was rewarded.");
            owner.Report(new(FalloutDeedKind.Use, What: Key(0x300)));
            Require(owner.Completed(Key(0x113)) && rewards.SequenceEqual([Key(0x500)]), "The first use did not finish and reward a challenge that asks for no number.");
            owner.Report(new(FalloutDeedKind.KillKind) { Creature = 4 });
            Require(!owner.Completed(Key(0x114)), "Another kind of creature was counted.");
            owner.Report(new(FalloutDeedKind.KillKind) { Creature = 5 });
            Require(owner.Completed(Key(0x114)), "The right kind of creature was not counted.");
            var before = counted;
            owner.IncrementStatistic(27, 1);
            Require(owner.Completed(Key(0x115)) && counted == before, "Finishing challenges counted itself.");
        }
        finally { directory.Delete(true); }
    }

    private static FalloutFormKey Key(uint id) => new("Challenge.esm", id);
    private static void Require(bool value, string error)
    {
        if (!value) throw new InvalidDataException(error);
    }
    private static void Reject(Action action)
    {
        try { action(); }
        catch (Exception error) when (error is InvalidDataException or NotSupportedException) { return; }
        throw new InvalidDataException("Invalid challenge state was accepted.");
    }
    private static byte[] Challenge(uint id, uint type, int threshold, uint flags, ushort value1 = 0, uint? script = null, ushort value2 = 0, uint value3 = 0, byte[]? more = null)
    {
        var data = new byte[24];
        BinaryPrimitives.WriteUInt32LittleEndian(data, type);
        BinaryPrimitives.WriteInt32LittleEndian(data.AsSpan(4), threshold);
        BinaryPrimitives.WriteUInt32LittleEndian(data.AsSpan(8), flags);
        BinaryPrimitives.WriteUInt32LittleEndian(data.AsSpan(12), 1);
        BinaryPrimitives.WriteUInt16LittleEndian(data.AsSpan(16), value1);
        BinaryPrimitives.WriteUInt16LittleEndian(data.AsSpan(18), value2);
        BinaryPrimitives.WriteUInt32LittleEndian(data.AsSpan(20), value3);
        return Record("CHAL", id, Field("EDID", Encoding.UTF8.GetBytes($"Test{id:x}\0")), Field("FULL", Encoding.UTF8.GetBytes("Test\0")),
            Field("DESC", Encoding.UTF8.GetBytes("Progress\0")), Field("DATA", data), script is { } key ? Field("SCRI", BitConverter.GetBytes(key)) : [], more ?? []);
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
    private static byte[] Field(string name, byte[] data)
    {
        var bytes = new byte[6 + data.Length];
        Encoding.ASCII.GetBytes(name).CopyTo(bytes, 0);
        BinaryPrimitives.WriteUInt16LittleEndian(bytes.AsSpan(4), (ushort)data.Length);
        data.CopyTo(bytes, 6);
        return bytes;
    }
    private static byte[] Join(params byte[][] fields) => fields.SelectMany(field => field).ToArray();
}
