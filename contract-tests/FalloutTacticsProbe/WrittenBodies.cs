using OpenNV.Runtime.Campaigns.Tactics.Bodies;
using OpenNV.Runtime.Campaigns.Tactics.Play;
using OpenNV.Runtime.Formats.Tactics;
using static SmallFiles;

/// <summary>Tries what a body does and when, and the lists of what everybody looks like, with a sprite made here.</summary>
internal static class WrittenBodies
{
    private const int ShotLeaves = -43, BlowLands = -42;

    internal static void Check()
    {
        CheckNames();
        CheckCourse();
        CheckLooks();
    }

    private static TacticsMotions Motions(params (string Name, int[] Steps)[] sequences) =>
        TacticsMotions.Of(new TacticsSprite(new(3, 9, 3), 0, 0, [.. sequences.Select(row => new TacticsSequence(row.Name, [.. row.Steps.Where(step => step >= 0)], 0) { Steps = row.Steps })], []));

    private static void CheckNames()
    {
        var motions = Motions(("StandAttackRifleBurst", [0]), ("StandAttackKnifeSlash", [0, 1]));
        Expect(motions.Find(TacticsMotionNames.Of(TacticsDeed.Single, TacticsStance.Prone, "Rifle"))?.Name == "StandAttackRifleBurst", "a sprite that cannot shoot lying shoots as it does standing");
        Expect(motions.Find(TacticsMotionNames.Of(TacticsDeed.Swing, TacticsStance.Stand, "Knife"))?.Seconds == .2, "a blow of two pictures");
        Expect(motions.Find(TacticsMotionNames.Of(TacticsDeed.Reload, TacticsStance.Stand, "Rifle")) is null, "what nobody painted");
    }

    private static void CheckCourse()
    {
        var course = new TacticsCourse(Motions(("StandAttackRifleSingle", [0, 1, ShotLeaves, 2, 3]), ("StandCrouch", [0, 1]), ("CrouchProne", [0, 1, 2]), ("StandRecoil", [0]), ("StandFallback", [0, 1]), ("Death", [0, BlowLands, 1])));
        var told = new List<TacticsMoment>();
        Expect(Math.Abs(course.Take(TacticsStance.Prone, atOnce: false) - .5) < 1e-9 && course.Stance == TacticsStance.Prone, "nobody lies down without crouching first");
        Expect(course.Take(TacticsStance.Prone, atOnce: false) == 0, "somebody who lies there already");
        course.Reset();
        Expect(course.Do(TacticsDeed.Single, "Rifle") == .4, "a shot of four pictures");
        course.Advance(.1, told.Add);
        Expect(told.Count == 0 && Math.Abs(course.Share - .25) < 1e-9, "a quarter of a shot");
        course.Advance(.15, told.Add);
        Expect(told is [TacticsMoment.Shot], "the shot leaves after two pictures");
        course.Advance(.2, told.Add);
        Expect(course.Deed is null && told.Count == 1, "the shot is over");
        course.Do(TacticsDeed.FallBack, "");
        course.Advance(5, told.Add);
        Expect(course.Deed == TacticsDeed.FallBack && course.Share == 1, "who is knocked down keeps lying");
        Expect(course.Die(TacticsDeath.Fire, atOnce: false) == .2 && course.Do(TacticsDeed.Single, "Rifle") == 0, "the dead do nothing");
        course.Reset();
        Expect(course.Die(TacticsDeath.Plain, atOnce: true) == 0 && course.Share == 1, "somebody who has been dead for long");
    }

    private static void CheckLooks()
    {
        const string People = """{"Sprites": ["a.spr"], "Outfits": ["Shirt"]}""", Armoured = """{"Sprites": ["b.spr"], "Outfits": ["Mail"]}""";
        static string List(string people) => $$"""
            {"Schema": "opennv-tactics-looks/v1", "People": [{{people}}], "Armours": [{"Items": ["mail.spr"], "Male": "b.spr"}, {"Items": ["suit.spr"], "Male": "sealed.spr", "Female": "sealed_f.spr"}], "Unarmoured": {"Male": "a.spr", "Female": "c.spr"},
             "Beasts": [], "Rigs": [{"Sprites": ["claw.spr"], "Model": "res://assets/tactics/creatures/claw.glb", "Rig": "Animal"},
              {"Sprites": ["sealed.spr", "sealed_f.spr"], "Model": "res://assets/tactics/armour/sealed.glb", "Rig": "Suit"}],
             "Things": [{"Sprites": ["box.spr"], "Model": "own:box", "Fit": "Box"}], "Arms": [], "Holds": {}, "Moves": {}, "Acts": {}, "Poses": {},
             "Missing": [{"Sprites": ["tank.spr"], "What": "Tank", "Metres": [1, 2, 3], "Special": ""}], "Invisible": ["mark.spr"]}
            """;
        var looks = TacticsLooks.Read(System.Text.Encoding.UTF8.GetBytes(List(People + ", " + Armoured)));
        Expect(looks.OriginOf("Sprites\\Claw.SPR") == TacticsOrigin.Own && looks.Of("claw.spr") is TacticsRigLook { Movements: ["idle", "walk", "run", "attack", "hit", "death"] }, "an animal brings its own rig and running clip");
        Refused(() => TacticsLooks.Read(System.Text.Encoding.UTF8.GetBytes(List(People).Replace("creatures/", "../", StringComparison.Ordinal))));
        Expect(looks.OriginOf("Sprites\\Box.SPR") == TacticsOrigin.Own && looks.OriginOf("tank.spr") == TacticsOrigin.Missing && looks.OriginOf("mark.spr") == TacticsOrigin.Invisible && looks.OriginOf("d.spr") is null, "where bodies come from");
        Expect(looks.Dressed("a.spr", null, "sprites/mail.spr", female: false).Sprite == "b.spr", "somebody puts armour on");
        Expect(looks.Dressed("b.spr", "mail.spr", null, female: true).Sprite == "c.spr", "and takes it off");
        var worn = looks.Dressed("b.spr", "mail.spr", "suit.spr", female: true);
        Expect(worn.Sprite == "sealed_f.spr" && looks.Of(worn.Sprite) is TacticsRigLook { Rig: TacticsRig.Suit, Movements.Length: 0 }, "a sealed suit uses the person's animation tracks");
        Expect(looks.Dressed(worn.Sprite, "suit.spr", "mail.spr", female: false).Sprite == "b.spr", "a person who started in a sealed suit can change clothes");
        Expect(looks.SealedSuit(@"Sprites\SUIT.spr", female: true) == "sealed_f.spr" && looks.SealedSuit("suit.spr", female: false) == "sealed.spr", "the equipped sealed suit supplies a complete body");
        Expect(looks.SealedSuit("mail.spr", female: true) is null && looks.SealedSuit(null, female: false) is null, "ordinary clothes cannot supply a missing body");
        Refused(() => TacticsLooks.Read(System.Text.Encoding.UTF8.GetBytes(List(People + ", " + People))));
    }
}
