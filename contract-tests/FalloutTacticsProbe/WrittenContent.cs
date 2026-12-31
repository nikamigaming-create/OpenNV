using OpenNV.Runtime.Campaigns.Tactics.Content;
using OpenNV.Runtime.Formats.Tactics;
using static SmallFiles;

/// <summary>Reads small texts, tables, people and a campaign made here, so that all of it is also tried without the game.</summary>
internal static class WrittenContent
{
    // The numbers of the kinds of values in a form.
    private const int Switch = 1, Whole = 3, Text = 4, Table = 11, Link = 12, MissionFile = 25;

    internal static void Check()
    {
        CheckTexts();
        CheckTables();
        CheckSkills();
        CheckPackedAttributes();
        CheckPerson();
        CheckSteps();
        CheckCampaign();
    }

    private static void CheckTexts()
    {
        var texts = TacticsTexts.Read("// a remark = {no}\r\na = {One\r\ntwo\\nthree}\nA = {Again}\n{b} = {Four} }\nc = \"Five\"\nleft over\n"u8.ToArray(), "written texts");
        Expect(texts["a"] == "One two\nthree" && texts.All("a") is [_, "Again"], "a key with two texts");
        Expect(texts["b"] == "Four" && texts["c"] == "Five", "a key in braces and a text between quotation marks");
        Expect(texts.NotUnderstood is ["}", "left over"], "what is no text is named");
        Expect(TacticsTexts.Read([.. "a = {it"u8, 0x92, .. "s}"u8], "a written text")["a"] == "it\u2019s", "the quotation marks of Windows");
        Refused(() => TacticsTexts.Read("a = {no end"u8.ToArray(), "a text without an end"));
    }

    private static void CheckTables()
    {
        var tables = TacticsTable.ReadAll("one = { {a}, {\"b c\"} } // a remark\ntwo = { { 1 2, 3 } }"u8.ToArray(), "written tables");
        Expect(tables["one"].Words.SequenceEqual(["a", "b c"]), "words in braces of their own");
        Expect(tables["two"].Cells is [{ Cells: [{ Whole: 1 }, { Whole: 2 }, { Whole: 3 }] }], "numbers without a comma between them");
        Refused(() => TacticsTable.ReadAll("one = { 1"u8.ToArray(), "a table without an end"));
    }

    private static void CheckSkills()
    {
        var named = new TacticsNamed("aSkill", "A skill", null, null);
        var somebody = Attributes(("strength", Whole, BitConverter.GetBytes(5)), ("agility", Whole, BitConverter.GetBytes(6)));
        Expect(TacticsSkill.Read(named, "30% + (2 x (AG + ST))").BaseFor(somebody) == 52, "a formula with two abilities and a factor");
        Expect(TacticsSkill.Read(named, "5% + (AG)").BaseFor(somebody) == 11, "a formula with one ability");
        Refused(() => TacticsSkill.Read(named, "a lot"));
    }

    private static TacticsAttributes Attributes(params (string Name, int Kind, byte[] Value)[] fields) => TacticsAttributes.Read(TacticsFields.Read(new(Bytes(file => WriteForm(file, fields)), "written attributes")));

    private static void CheckPackedAttributes()
    {
        const int RowLength = 800, StrengthAt = 12, SmallGunsAt = 188, SmallGunsMarkAt = 260, UnknownAt = 168;
        var row = new byte[RowLength];
        "<attribs>\03\0"u8.CopyTo(row);
        row[StrengthAt] = 7;
        row[SmallGunsAt] = 40;
        row[SmallGunsMarkAt] = 1;
        row[UnknownAt] = 9;
        var somebody = Attributes(("Binary", Switch, [1]), ("esbin", Table, WithLength(row)));
        Expect(somebody["strength"] == 7 && somebody["smallGuns"] == 40 && somebody.IsTagged("smallGuns") && !somebody.IsTagged("pilot"), "packed attributes");
        Expect(somebody.NotUnderstood is [var only] && only.Contains("168"), "a packed number that nobody understands is named");
    }

    private static void CheckPerson()
    {
        const byte GunSlot = 5, OldSlot = 6;
        var gun = Entity(GunSlot, "Weapon", ("Minimum Damage", Whole, BitConverter.GetBytes(4)), ("A riddle", Whole, BitConverter.GetBytes(1)));
        var others = new TacticsEntityReader(new Dictionary<int, TacticsEntity> { [GunSlot] = gun });
        var person = TacticsActor.Read(Entity(1, "Actor", ("Hand1", Link, [GunSlot, 0, 0, 0]), ("Tag Name", Text, TextValue("Guard")), ("Is Bored", Switch, [1])), others);
        Expect(person.Placed is { Slot: 1, Tag: "Guard", NotUnderstood: [var bored] } && bored.StartsWith("Is Bored", StringComparison.Ordinal), "a person, and a value that nobody understands");
        Expect(person.Hands.First is { Use: TacticsWeapon { LeastDamage: 4 }, Placed.NotUnderstood.Count: 1 } && others.IsSomebodys(gun), "the gun in their hand");
        var robbed = TacticsActor.Read(Entity(1, "Actor", ("Hand1_", Link, [OldSlot, 0, 0, 0]), ("Hand1_override", Switch, [1])), others);
        Expect(robbed.Hands is { First: null, Instead: ["Hand1"] } && robbed.Placed.NotUnderstood.Count == 0, "a mission that takes a weapon away");
        var doubtful = TacticsActor.Read(Entity(1, "Actor", ("Hand1_", Link, [OldSlot, 0, 0, 0])), others);
        Expect(doubtful.Placed.NotUnderstood.Count == 1, "a weapon of which nobody says whether it is still there");
    }

    private static TacticsEntity Entity(int slot, string kind, params (string Name, int Kind, byte[] Value)[] fields) =>
        new(slot, kind, TacticsFields.Read(new(Bytes(file => WriteForm(file, fields)), "written entity")));

    private static void CheckSteps()
    {
        var film = TacticsAction.Read(Step("Play Bink Movie", ("Bink File", Text, TextValue("movie\\one.bik;movie\\two.bik"))));
        Expect(film is TacticsAction.PlayFilm { Files: ["movie/one.bik", "movie/two.bik"] }, "two films one after another");
        Expect(TacticsAction.Read(Step("Dance")) is TacticsAction.Unknown { Name: "Dance" }, "an action that nobody knows is named");
        Expect(TacticsCondition.Read(Step("Always", ("Why", Whole, [1, 0, 0, 0]))) is TacticsCondition.Always { NotUnderstood.Count: 1 }, "a value of a condition that nobody understands");
    }

    private static TacticsStep Step(string name, params (string Name, int Kind, byte[] Value)[] fields) => new(name, TacticsFields.Read(new(Bytes(file => WriteForm(file, fields)), name)));

    private static void CheckCampaign()
    {
        var campaign = TacticsCampaign.Read(new(CampaignFile(), "written campaign"));
        Expect(campaign is { Columns: 2, Rows: 3, SquareSide: 75, First: "first.mis", Squares: [{ Forces: [0], Specials: [], Landscapes: [] }, ..] }, "a world map of six squares");
        Expect(campaign.Squares.Select(square => square.Forces[0]).SequenceEqual([0, 3, 1, 4, 2, 5]), "a file that goes down the columns, read into rows");
        Expect(campaign.Ground is { Width: 3, Height: 2, Indices: [1, 1, 0, 0, 1, 0] } picture && picture.At(0, 0) > .99 && picture.At(0, 1) == 0,
            "bottom-up rows and pad bytes of the campaign's indexed mask");
        Expect(campaign.Start is { View.X: 1, Squad.Y: 4 }, "where the squad begins");
        Expect(TacticsNode.Read(campaign.Missions[0]) is { Name: "a_place", File: "first.mis", Place: { X: 20, Y: 30 }, Radius: 0, NotUnderstood.Count: 0 }, "a mission on the map");
        Expect(campaign.Forces is [{ Name: "Rats", Least: 2, Most: 4, Members: [{ Entity: "rat.ent", Level: 1, Chance: 10 }], Stage: "A" }], "a force to meet");
        Expect(campaign.Supplies is [{ Tag: "start", Count: -1 }] && campaign.Offers is [{ Entity: "friend.ent", Operation: "add" }], "what joins the squad on the way");
        Refused(() => TacticsCampaign.Read(new([.. CampaignFile(), 0], "a campaign with something behind it")));
    }

    private static byte[] CampaignFile() => Bytes(file =>
    {
        file.Write("<campaign>\019\0"u8);
        file.Write((byte)0);
        foreach (var number in new[] { 2, 3, 75 }) file.Write(number);
        for (var number = 0; number < 2 * 3; number++) WriteSquare(file, number);
        WriteGround(file);
        foreach (var number in new[] { 2, 3 }) file.Write(number);
        file.Write(new byte[2 * 3 * sizeof(int)]);
        WriteText(file, "first.mis");
        file.Write(new byte[16]);
        file.Write("varTableHeader\01\0"u8);
        file.Write(new byte[8]);
        foreach (var number in new[] { 1f, 2f, 3f, 4f }) file.Write(number);
        file.Write(1);
        WriteForm(file, ("Name", Text, TextValue("a_place")), ("Loc x", Whole, BitConverter.GetBytes(20)), ("Loc y", Whole, BitConverter.GetBytes(30)), ("MissionFile", MissionFile, TextValue("first.mis")));
        file.Write(0);
        file.Write(1);
        WriteForce(file);
        // No landscapes, and nobody to begin with.
        file.Write(0);
        file.Write(0);
        file.Write(1);
        WriteText(file, "start");
        WriteText(file, "gun.ent");
        file.Write(-1);
        file.Write(new byte[8]);
        file.Write(1);
        foreach (var text in new[] { "start", "friend.ent", "add" }) WriteText(file, text);
        file.Write(new byte[132]);
    });

    private static void WriteSquare(BinaryWriter file, int force)
    {
        file.Write("<campaign_tile>\02\0"u8);
        foreach (var number in new[] { 1, force, 0, 0 }) file.Write(number);
        file.Write((byte)1);
        file.Write("<zar>\04\0"u8);
        foreach (var side in new[] { 1, 1 }) file.Write(side);
        file.Write((byte)1);
        file.Write(1);
        file.Write([10, 20, 30, 0]);
        file.Write((byte)0);
        file.Write(2);
        file.Write([1 << 2 | 1, 0]);
    }

    /// <summary>A picture of a single grey dot.</summary>
    private static void WriteGround(BinaryWriter file)
    {
        const int HeaderLength = 54, PaletteBytes = 8, Pixels = 8;
        file.Write((byte)1);
        var header = new byte[HeaderLength];
        "BM"u8.CopyTo(header);
        header[2] = HeaderLength + PaletteBytes + Pixels;
        header[10] = HeaderLength + PaletteBytes;
        header[14] = 40;
        (header[18], header[22], header[26], header[28]) = (3, 2, 1, 8);
        (header[34], header[46]) = (Pixels, 2);
        file.Write(header);
        file.Write(new byte[] { 0, 0, 0, 0, 255, 255, 255, 0 });
        file.Write(new byte[] { 0, 1, 0, 255, 1, 1, 0, 255 });
    }

    private static void WriteForce(BinaryWriter file)
    {
        file.Write("<random_force>\02\0"u8);
        WriteText(file, "Rats");
        WriteText(file, "critter");
        foreach (var number in new[] { 2, 4 }) file.Write(number);
        file.Write((byte)1);
        file.Write(1);
        WriteText(file, "rat.ent");
        foreach (var number in new[] { 1, 1, 1, 10 }) file.Write(number);
        WriteText(file, "A");
    }
}
