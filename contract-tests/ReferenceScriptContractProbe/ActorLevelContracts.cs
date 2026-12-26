using System.Buffers.Binary;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.World.Actors;
using OpenNV.Runtime.World.Cells;
using Made = ReferenceHitContracts;

/// <summary>People whose level goes with the player's: their level, health and skills at two player levels, as the original answered.</summary>
internal static class ActorLevelContracts
{
    private const uint Kind = 0x10, Own = 0x11, Trade = 0x20, Room = 0x80, Follower = 0x91, Steady = 0x92, Scripted = 0x93;

    internal static void Run()
    {
        var directory = Directory.CreateTempSubdirectory("opennv-actor-level-");
        try
        {
            File.WriteAllBytes(Path.Combine(directory.FullName, "Level.esm"), Fixture());
            using var records = FalloutPluginStack.Load(directory.FullName, ["Level.esm"]);
            FalloutFormKey Key(uint id) => new("Level.esm", id);
            using var world = new FalloutReferenceWorld(records);
            world.LoadCell(FalloutCellSceneReader.Read(records, Key(Room)));
            var level = 1;
            world.Selecting = (() => level, null);
            world.FollowPlayerLevel();
            void Stands(uint who, int at, float health, float guns, float speech, string when)
            {
                var is_ = (world.ActorLevel(Key(who)), world.Health(Key(who)).Current, world.ActorValue(Key(who), "Guns"), world.ActorValue(Key(who), "Speech"));
                if (is_ != (at, health, guns, speech)) throw new InvalidOperationException($"{when}: somebody at {who:x} stood at {is_}.");
            }
            Stands(Follower, 10, 145, 62, 10, "At the player's first level");
            Stands(Steady, 10, 145, 62, 10, "At the player's first level");
            world.ChangeActorValue(Key(Follower), "Health", "damageav", 30);
            world.ChangeActorValue(Key(Follower), "Guns", "modav", -10);
            world.ChangeActorValue(Key(Scripted), "Guns", "setav", 5);
            level = 30;
            world.FollowPlayerLevel();
            Stands(Follower, 20, 165, 88, 10, "When the player had come further");
            Stands(Steady, 10, 145, 62, 10, "When the player had come further");
            Stands(Scripted, 20, 195, 5, 10, "What a script had set");
            // Wounded nearly to death, and then the player is set back: they live on.
            world.ChangeActorValue(Key(Follower), "Health", "damageav", 160);
            level = 1;
            world.FollowPlayerLevel();
            Stands(Follower, 10, 1, 52, 10, "When the player was set back");
            if (world.IsDead(Key(Follower))) throw new InvalidOperationException("Somebody died of the player's level.");
        }
        finally { directory.Delete(true); }
    }

    private static byte[] Fixture()
    {
        static byte[] Setting(uint id, string name, float value) => Made.Record("GMST", id, Made.Field("EDID", Made.Text(name)), Made.Field("DATA", BitConverter.GetBytes(value)));
        static byte[] Person(uint id, uint flags, ushort level, ushort least, ushort most)
        {
            var acbs = new byte[24];
            BinaryPrimitives.WriteUInt32LittleEndian(acbs, flags);
            BinaryPrimitives.WriteUInt16LittleEndian(acbs.AsSpan(8), level);
            BinaryPrimitives.WriteUInt16LittleEndian(acbs.AsSpan(10), least);
            BinaryPrimitives.WriteUInt16LittleEndian(acbs.AsSpan(12), most);
            var data = new byte[11];
            BinaryPrimitives.WriteInt32LittleEndian(data, 90);
            new byte[] { 5, 6, 5, 3, 3, 5, 4 }.CopyTo(data, 4);
            var skills = new byte[28];
            skills[41 - 32] = 62;
            skills[43 - 32] = 10;
            return Made.Record("NPC_", id, Made.Field("ACBS", acbs), Made.Field("CNAM", Made.U32(Trade)), Made.Field("DATA", data), Made.Field("DNAM", skills), Made.Field("NAM4", Made.U32(6)));
        }
        var trade = new byte[28];
        foreach (var (index, skill) in new[] { 41, 38, -1, -1 }.Index()) BinaryPrimitives.WriteInt32LittleEndian(trade.AsSpan(index * 4), skill);
        var part = new byte[84];
        part[4] = 1;
        part[6] = 25;
        part[7] = 255;
        return Made.Join(Made.Header(),
            Setting(0x61, "fAVDNPCHealthEnduranceOffset", -3), Setting(0x62, "fAVDNPCHealthEnduranceMult", 5), Setting(0x63, "fAVDNPCHealthLevelMult", 5),
            Setting(0x64, "fAVDSkillSmallGunsBase", 2), Setting(0x65, "fAVDSkillSpeechBase", 2), Setting(0x66, "fAVDSkillPrimaryBonusMult", 2),
            Setting(0x67, "fAVDSkillLuckBonusMult", .5f), Setting(0x68, "fAVDTagSkillBonus", 15),
            Made.Record("CLAS", Trade, Made.Field("DATA", trade)), Made.Record("BPTD", 0x1d, Made.Field("BPNN", Made.Text("Root")), Made.Field("BPNT", Made.Text("Root")), Made.Field("BPND", part), Made.Field("NAM1", Made.Text("")), Made.Field("NAM4", Made.Text("Root"))),
            Person(Kind, 0x90, 1200, 10, 20), Person(Own, 0x10, 10, 0, 0), Made.Record("CELL", Room, Made.Field("DATA", [1])),
            Made.Group(Room, Made.Reference("ACHR", Follower, Kind), Made.Reference("ACHR", Steady, Own), Made.Reference("ACHR", Scripted, Kind)));
    }
}
