using System.Text.Json;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.World.Cells;

internal static partial class PlayerDisplayContracts
{
    private static void Experience()
    {
        var meter = new FalloutExperienceMeter(level => (level - 1) * 100, () => 4);
        meter.Earned(50, 50);
        Require(!meter.Busy && meter.Shown is null, "Nothing earned brought up the meter.");
        meter.Earned(50, 75);
        Require(meter.Shown is { In: 0, Along: .5f, Amount: 25, LastLevel: 1, NextLevel: 2, LevelUp: false }, "The meter did not start from what the player had.");
        meter.Advance(1);
        Require(meter.Shown is { In: .5f, Along: .5f }, "The meter did not slide in over two seconds.");
        meter.Advance(1);
        meter.Advance(.5f);
        Near(meter.Shown!.Value.Along, .625f, "The pointer did not glide.");
        meter.Advance(.5f);
        Require(meter.Shown is { In: 1, Along: .75f, LevelUp: false }, "The pointer did not arrive.");
        meter.Earned(75, 120);
        Require(meter.Shown is { In: 1, Along: .75f, Amount: 70, LevelUp: false }, "What was earned meanwhile started the meter anew.");
        meter.Advance(.5f);
        Require(meter.Shown is { LevelUp: false }, "A new level was announced before the pointer reached it.");
        meter.Advance(.5f);
        Require(meter.Shown is { Along: 1, LevelUp: true }, "A new level was not announced.");
        meter.Advance(1);
        meter.Advance(1);
        Near(meter.Shown!.Value.In, .5f, "The meter did not slide out.");
        meter.Advance(1);
        Require(!meter.Busy, "The meter stayed.");
        meter.Earned(310, 900);
        for (var step = 0; step < 6; step++) meter.Advance(.5f);
        Require(meter.Shown is { LevelUp: false }, "A level beyond the last was announced.");
        meter.Clear();
        Require(!meter.Busy, "The meter was not cleared.");
    }

    private static void Condition()
    {
        var figure = new FalloutLimbFigure();
        Require(!figure.Look(new HashSet<int> { 25 }, .1f), "A limb broken before the first look brought up the figure.");
        Require(figure.Look(new HashSet<int> { 25, 26 }, .1f) && figure.Look(new HashSet<int> { 25, 26 }, 4.9f) && !figure.Look(new HashSet<int> { 25, 26 }, .2f) && figure.Look(new HashSet<int>(), .1f),
            "The figure did not come for five seconds at each change.");
        Require(FalloutDisplayRules.Hurt(100, 100) is null && FalloutDisplayRules.Hurt(25, 100) == .25f && FalloutDisplayRules.Hurt(-5, 100) == 0 && FalloutDisplayRules.Hurt(0, 0) is null, "Health was shown for somebody unhurt, or wrongly.");
        byte[] Stage(uint id, uint from, uint spell) => Record("RADS", id, Field("DATA", Join(U32(from), U32(spell))));
        WithRecords(records =>
        {
            float? At(float level) => FalloutDisplayRules.Severity(records, "RADS", level);
            Require(At(100) is null && At(200) == 0 && At(450) == .5f && At(5000) == 1, "The stage was not told by how bad it is.");
            Require(FalloutEffectWords.Value(records, 5) == "STR" && FalloutEffectWords.Value(records, 6) == "Perception" && FalloutEffectWords.Value(records, 7) is null, "A value lost its short name, or got one the data does not have.");
            Require(FalloutEffectWords.Line([(5, 1, false), (5, 2, false), (6, -1.5f, true), (7, 9, false), (6, 0, false)], value => FalloutEffectWords.Value(records, value)) == "STR +3, Perception -1.5/s", "What works on the player was written wrongly.");
        }, Stage(0x100, 0, 0), Stage(0x101, 200, 0x200), Stage(0x102, 400, 0x200), Stage(0x103, 600, 0x200), Record("SPEL", 0x200),
            Record("AVIF", 0x300, Field("EDID", Text("AVStrength")), Field("FULL", Text("Strength")), Field("ANAM", Text("STR"))), Record("AVIF", 0x301, Field("EDID", Text("AVPerception")), Field("FULL", Text("Perception"))));
    }

    private static void Standing()
    {
        uint next = 0x400;
        byte[] Words(string name, string value) => Record("GMST", next++, Field("EDID", Text(name)), Field("DATA", Text(value)));
        byte[] Number(string name, float value) => Record("GMST", next++, Field("EDID", Text(name)), Field("DATA", BitConverter.GetBytes(value)));
        WithRecords(records =>
        {
            Require(FalloutKarmaTitle.Read(records, 0, 2) is { Alignment: "Neutral", Title: "Drifter" } && FalloutKarmaTitle.Read(records, 900, 50) is { Alignment: "Very Good", Title: "Saint" } best && best.Picture.EndsWith("karma_saintly.dds", StringComparison.Ordinal) &&
                FalloutKarmaTitle.Read(records, -300, 1) is { Alignment: "Evil", Title: "Thief" }, "The title does not follow karma and level.");
            Require(FalloutStanding.Read(records, Key(0x500), 0, 2) is { Name: "Folk", Picture: "folk.dds", Title: "Hated", Description: "They hate you." }, "The standing with a people was read wrongly.");
        }, Number("fAlignEvilMaxKarma", -250), Number("fAlignVeryEvilMaxKarma", -750), Number("fAlignGoodMinKarma", 250), Number("fAlignVeryGoodMinKarma", 750),
            Words("sKarmicTitleNeutral02", "Drifter"), Words("sKarmicTitleGood30", "Saint"), Words("sKarmicTitleEvil01", "Thief"),
            Words("sRepTitlePosNoneNegTwo", "Hated"), Words("sRepTitlePosNoneNegTwoDesc", "They hate you."),
            Record("REPU", 0x500, Field("EDID", Text("Folk")), Field("FULL", Text("Folk")), Field("ICON", Text("folk.dds")), Field("DATA", BitConverter.GetBytes(100f))));
    }

    private static void Challenges()
    {
        byte[] Challenge(uint id, uint kind, string name, uint flags) => Record("CHAL", id, Field("EDID", Text("Test" + id)), Field("FULL", Text(name)), Field("DESC", Text("Do it")),
            Field("DATA", Join(U32(kind), U32(3), U32(flags), U32(1), new byte[8])));
        WithRecords(records =>
        {
            var owner = new FalloutChallenges(records, new());
            owner.IncrementScripted(Key(0x100));
            var rows = owner.Rows();
            Require(rows.Select(row => row.Name).SequenceEqual(["Alpha", "Beta"]) && rows[0] is { Along: "0/3", Done: false } && rows[1] is { Along: "1/3", Description: "Do it", Kind: FalloutChallengeKind.Other },
                "The list of challenges shows a locked one, or the wrong progress.");
            owner.IncrementScripted(Key(0x100));
            owner.IncrementScripted(Key(0x100));
            Require(owner.Rows()[1] is { Along: "3/3", Done: true }, "A challenge that was done does not say so.");
        }, Challenge(0x100, 13, "Beta", 0), Challenge(0x101, 0, "Alpha", 0), Challenge(0x102, 13, "Locked", 1));
    }

    private static void OwnMarker()
    {
        byte[] Bounds() => Join(U32(1000), U32(500), BitConverter.GetBytes((short)-10), BitConverter.GetBytes((short)10), BitConverter.GetBytes((short)10), BitConverter.GetBytes((short)-10));
        WithRecords(records =>
        {
            var map = FalloutWorldMap.Read(records, Key(0x600));
            var spot = map.Unproject(.75f, .25f);
            var back = map.Project(spot.X, spot.Y);
            Near(back.X, .75f, "A point of the map did not come back.");
            Near(back.Y, .25f, "A point of the map did not come back.");
            using var world = new FalloutReferenceWorld(records);
            Require(world.OwnMarkerFrom(Key(0x600), 0, 0) is null, "There was a mark before one was set.");
            var marker = JsonSerializer.Deserialize<FalloutOwnMarker>(JsonSerializer.Serialize(new FalloutOwnMarker(Key(0x600), 5096, 200)))!;
            world.SetOwnMarker(marker);
            Require(world.OwnMarkerFrom(Key(0x600), 1000, 0) == (4096, 200) && world.OwnMarkerFrom(Key(0x601), 500, 0) == (0, 100) && world.OwnMarkerFrom(Key(0x602), 0, 0) is null,
                "The way to the mark is wrong, in the land itself, in one within it, or on another map.");
            var refused = 0;
            foreach (var bad in new[] { new FalloutOwnMarker(Key(0x601), 0, 0), new(Key(0x600), float.NaN, 0), new(new(File, 0), 0, 0) })
                try { world.SetOwnMarker(bad); } catch (InvalidDataException) { refused++; }
            Require(refused == 3 && world.OwnMarker == marker, "A mark on no map was taken.");
            world.SetOwnMarker(null);
            Require(world.OwnMarker is null, "The mark could not be taken away.");
        }, Record("WRLD", 0x600, Field("ICON", Text("map.dds")), Field("MNAM", Bounds())),
            Record("WRLD", 0x601, Field("WNAM", U32(0x600)), Field("PNAM", [4, 0]), Field("ONAM", Join(BitConverter.GetBytes(2f), BitConverter.GetBytes(1f), new byte[4])), Field("ICON", Text("map.dds")), Field("MNAM", Bounds())),
            Record("WRLD", 0x602, Field("ICON", Text("other.dds")), Field("MNAM", Bounds())));
    }

    private static void Perks()
    {
        uint next = 0x700;
        byte[] Words(string name, string value) => Record("GMST", next++, Field("EDID", Text(name)), Field("DATA", Text(value)));
        byte[] Ask(int operation, int function, uint argument, float wanted, bool or = false)
        {
            var data = new byte[28];
            data[0] = (byte)(operation << 5 | (or ? 1 : 0));
            BitConverter.GetBytes(wanted).CopyTo(data, 4);
            BitConverter.GetBytes((ushort)function).CopyTo(data, 8);
            BitConverter.GetBytes(argument).CopyTo(data, 12);
            return Field("CTDA", data);
        }
        byte[] Perk(uint id, string name, byte level, params byte[][] asks) => Record("PERK", id, [Field("EDID", Text(name)), Field("FULL", Text(name)), Field("DESC", Text("Helps.")), .. asks, Field("DATA", [0, level, 2, 1, 0])]);
        WithRecords(records =>
        {
            var perks = new[] { 0x801u, 0x802u, 0x803u, 0x804u }.Select(id => FalloutLevelUpPerkSource.Read(records, Key(id))).ToArray();
            Require(FalloutPerkWords.Sort(perks, form => form != Key(0x801)).Select(perk => perk.Name).SequenceEqual(["Delta", "Charlie", "Bravo", "Alpha"]), "Perks do not stand by whether they can be taken, level and name.");
            Require(FalloutPerkWords.Text(records, perks[1]) == "Ranks: 2\nReq: Level 6, STR 5 / STR < 3, Male, Alpha\n\nHelps.", "What a perk asks for was written wrongly: " + FalloutPerkWords.Text(records, perks[1]));
        }, Words("sRanksText", "Ranks"), Words("sRequirementsText", "Req"), Words("sLevelAbbrev", "Level"), Words("sMale", "Male"), Words("sFemale", "Female"),
            Record("AVIF", 0x300, Field("EDID", Text("AVStrength")), Field("ANAM", Text("STR"))),
            Perk(0x801, "Alpha", 2), Perk(0x802, "Bravo", 6, Ask(3, 495, 5, 5, true), Ask(4, 495, 5, 3), Ask(0, 70, 0, 1), Ask(0, 449, 0x801, 1), Ask(0, 586, 0, 1)), Perk(0x803, "Charlie", 4), Perk(0x804, "Delta", 2));
    }

    private static void Near(float value, float wanted, string error) => Require(MathF.Abs(value - wanted) < .0001f, error);
}
