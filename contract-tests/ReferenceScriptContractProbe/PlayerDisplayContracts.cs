using System.Buffers.Binary;
using System.Text;
using OpenNV.Runtime.Content;

/// <summary>What the player reads: choices in a talk, the display, the Pip-Boy and the lists for a new level.</summary>
internal static partial class PlayerDisplayContracts
{
    private const string File = "Reading.esm";

    internal static void Run()
    {
        Talk();
        Experience();
        Condition();
        Standing();
        Challenges();
        OwnMarker();
        Perks();
        Console.WriteLine("OPENNV_PLAYER_DISPLAY_PASS talk=true experience=true condition=true standing=true challenges=true ownMarker=true perks=true");
    }

    private static void Talk()
    {
        Require(FalloutDialogueTopic.Spoken("{Angry}No. {to himself}{low} Never {again} here.") == "No. Never here.", "Notes to the actor were shown, or blanks were left where they stood.");
        Require(FalloutDialogueTopic.Spoken("[FAILED] {cold}Go.") == "[FAILED] Go." && FalloutDialogueTopic.Spoken("a { b") == "a { b" && FalloutDialogueTopic.Spoken("{all}") == "" &&
            FalloutDialogueTopic.Spoken("altruistic{alter-istic} of you") == "altruistic of you", "Words outside the braces were lost.");
        WithRecords(records =>
        {
            FalloutDialogueCheck? Check(uint info, int? value = 42) => FalloutDialogueCheck.Read(FalloutDialogueTopic.Decode(records.GetEffective(Key(info))), about => about == Key(0x4ba) ? value : null);
            Require(Check(0x900)!.Tag("Sneak", 30) == "[Sneak 25]" && Check(0x901)!.Tag("Sneak", 17.9f) == "[Sneak 17/25]", "A skill that is enough, or one that is not, was written wrongly.");
            Require(Check(0x902)!.Tag("Sneak", 40) == "[Sneak 25]" && Check(0x903)!.Tag("Sneak", 24) == "[Sneak 24/25]", "More than and at most are one off from at least and less than.");
            Require(Check(0x904)!.Tag("Lady Killer", 0) == "[Lady Killer]" && Check(0x905)!.Tag("Sneak", 9) == "[Sneak]" && Check(0x906) is null,
                "A perk or a skill without a number got one, or a plain line was marked.");
            var said = new List<uint>();
            var quests = new FalloutQuestState(records);
            var heard = new HashSet<FalloutFormKey>();
            FalloutConversation Talk() => new(records, quests, _ => 0, (info, begin) =>
            {
                if (begin) said.Add(info.Record.FormKey.ObjectId);
            })
            { Heard = heard };
            var talk = Talk();
            talk.Start(Key(0x920), Key(0x800));
            talk.CompleteResponse();
            Require(talk.Choices.Count == 2 && talk.Choices.All(choice => !choice.Used), "A choice was dimmed before it was ever used.");
            talk.Choose(Key(0x801));
            talk.CompleteResponse();
            talk = Talk();
            talk.Start(Key(0x920), Key(0x800));
            talk.CompleteResponse();
            Require(talk.Choices.Single(choice => choice.Topic == Key(0x801)).Used && !talk.Choices.Single(choice => choice.Topic == Key(0x802)).Used, "The next talk forgot what was asked before.");
            var scripts = new FalloutQuestScripts(records, new FalloutQuestState(records), new HashSet<FalloutFormKey>(), new(), defaultProcessingDelay: 0);
            scripts.HeardInfos.UnionWith(heard);
            var saved = scripts.Capture();
            var cold = new FalloutQuestScripts(records, new FalloutQuestState(records), new HashSet<FalloutFormKey>(), new(), defaultProcessingDelay: 0);
            cold.Restore(saved);
            Require(cold.HeardInfos.SetEquals(heard) && heard.Count == 1, "Used choices were not saved.");
            var older = new FalloutQuestScripts(records, new FalloutQuestState(records), new HashSet<FalloutFormKey>(), new(), defaultProcessingDelay: 0);
            older.Restore(saved with { HeardInfos = null });
            Require(older.HeardInfos.Count == 0, "A save from before used choices were kept did not load.");
        }, Record("QUST", 0x700, Field("DATA", [1, 10])), Record("AVIF", 0x4ba, Field("EDID", Text("AVSneak"))), Record("PERK", 0x850),
            Topic(0x800, "GREETING", Info(0x910, Field("TCLT", U32(0x801)), Field("TCLT", U32(0x802)))),
            Topic(0x801, "First", Info(0x911, Field("TCLT", U32(0x802)))), Topic(0x802, "Second", Info(0x912)),
            Topic(0x803, "Checks", Info(0x900, Field("KNAM", U32(0x4ba)), Skill(3, 25)), Info(0x901, Field("KNAM", U32(0x4ba)), Skill(4, 25)),
                Info(0x902, Field("KNAM", U32(0x4ba)), Skill(2, 24)), Info(0x903, Field("KNAM", U32(0x4ba)), Skill(5, 24)),
                Info(0x904, Field("KNAM", U32(0x850)), Skill(3, 25)), Info(0x905, Field("KNAM", U32(0x4ba))), Info(0x906, Skill(3, 25))));
    }

    private static void WithRecords(Action<FalloutPluginStack> check, params byte[][] records)
    {
        var directory = Path.Combine(Path.GetTempPath(), "opennv-reading-" + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(directory);
        try
        {
            System.IO.File.WriteAllBytes(Path.Combine(directory, File), Join([Record("TES4", 0, Field("HEDR", Join(BitConverter.GetBytes(1.34f), new byte[8]))), .. records]));
            using var stack = FalloutPluginStack.Load(directory, [File]);
            check(stack);
        }
        finally { Directory.Delete(directory, true); }
    }

    private static byte[] Skill(int operation, float wanted)
    {
        var data = new byte[28];
        data[0] = (byte)(operation << 5);
        BitConverter.GetBytes(wanted).CopyTo(data, 4);
        data[8] = 14;
        data[12] = 42;
        data[20] = 1;
        return Field("CTDA", data);
    }
    private static byte[] Info(uint id, params byte[][] extra) => Record("INFO", id,
        [Field("DATA", [0, 0, 0, 0]), Field("QSTI", U32(0x700)), Field("TRDT", new byte[24]), Field("NAM1", Text("Words")), .. extra]);
    private static byte[] Topic(uint id, string name, params byte[][] infos)
    {
        var body = Join(infos);
        var group = new byte[24 + body.Length];
        Encoding.ASCII.GetBytes("GRUP").CopyTo(group, 0);
        BinaryPrimitives.WriteUInt32LittleEndian(group.AsSpan(4), (uint)group.Length);
        BinaryPrimitives.WriteUInt32LittleEndian(group.AsSpan(8), id);
        BinaryPrimitives.WriteUInt32LittleEndian(group.AsSpan(12), 7);
        body.CopyTo(group, 24);
        return Join(Record("DIAL", id, Field("EDID", Text(name)), Field("FULL", Text(name)), Field("DATA", [0, 0]), Field("PNAM", BitConverter.GetBytes(50f))), group);
    }
    private static FalloutFormKey Key(uint id) => new(File, id);
    private static void Require(bool pass, string error)
    {
        if (!pass) throw new InvalidDataException(error);
    }
    private static byte[] U32(uint value) => BitConverter.GetBytes(value);
    private static byte[] Text(string value) => Encoding.ASCII.GetBytes(value + '\0');
    private static byte[] Join(params byte[][] data) => data.SelectMany(value => value).ToArray();
    private static byte[] Field(string signature, byte[] data)
    {
        var result = new byte[6 + data.Length];
        Encoding.ASCII.GetBytes(signature).CopyTo(result, 0);
        BinaryPrimitives.WriteUInt16LittleEndian(result.AsSpan(4), checked((ushort)data.Length));
        data.CopyTo(result, 6);
        return result;
    }
    private static byte[] Record(string signature, uint id, params byte[][] fields)
    {
        var data = Join(fields);
        var result = new byte[24 + data.Length];
        Encoding.ASCII.GetBytes(signature).CopyTo(result, 0);
        BinaryPrimitives.WriteUInt32LittleEndian(result.AsSpan(4), (uint)data.Length);
        BinaryPrimitives.WriteUInt32LittleEndian(result.AsSpan(12), id);
        data.CopyTo(result, 24);
        return result;
    }
}
