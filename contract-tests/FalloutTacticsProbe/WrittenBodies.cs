using System.Numerics;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Tactics.Bodies;
using OpenNV.Runtime.Campaigns.Tactics.Content;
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
        CheckSpeech();
        CheckJaw();
        CheckReactions();
        CheckFixtures();
        CheckFloating();
        CheckLooks();
    }

    private static TacticsMotions Motions(params (string Name, int[] Steps)[] sequences) =>
        TacticsMotions.Of(new TacticsSprite(new(3, 9, 3), 0, 0, [.. sequences.Select(row => new TacticsSequence(row.Name, [.. row.Steps.Where(step => step >= 0)], 0) { Steps = row.Steps })], []));

    private static void CheckReactions()
    {
        TacticsRace[] races =
        [
            new(1, "RobotHumanoid", "RobotHumanoid", "RobotHumanoid", false),
            new(2, "RobotSecurity", "RobotSecurity", "RobotHumanoid", false),
            new(3, "Ghoul", "Humanoid", "Ghoul", true),
            new(4, "CitizenThin", "Humanoid", "Human", false),
            new(5, "Dummy", "Humanoid", "Human", false),
            new(6, "GunTurret01", "GunTurret01", "Critter", false),
            new(7, "UniqueOther", "Object", "None", false),
        ];
        string[] keys = ["RbtHumDeath", "RBTsecHit", "GhoulM2Death", "GhoulM2Hit", "NormalM3Hit", "NormalF2Hit", "TurretDeath", "WolfHit", "WolfAttack", "BrahminHit"];
        var effects = keys.ToDictionary(key => key, key => (IReadOnlyList<string>)[key + "1.wav"], StringComparer.OrdinalIgnoreCase);
        var sounds = new TacticsSounds(effects, [], []);
        TacticsCry Ask(string race, string sprite, string how = "hit", bool female = false) => sounds.Cry(races, race, sprite, female, 1, how);
        Expect(Ask("robotsecurity", @"SPRITES\ROBOTS\Security.spr").Files.Single() == "RBTsecHit1.wav", "robot alias and archive spelling");
        Expect(Ask("RobotHumanoid", "robots/humanoid.spr") is { Group: "RBThum", Files.Count: 0 }, "a robot with no hit stays silent");
        Expect(Ask("RobotHumanoid", "robots/humanoid.spr", "death").Files.Single() == "RbtHumDeath1.wav", "a missing hit does not suppress death");
        Expect(Ask("RobotHumanoid", "robots/security.spr").Group is null, "wrong kind of robot");
        Expect(Ask("GunTurret01", "items/tank.spr", "death").Group is null, "an object with turret statistics is not necessarily a turret");
        Expect(Ask("Unknown", "critters/wolf.spr").Files.Count == 1, "the exact sprite takes precedence");
        Expect(Ask("Wolf", "critters/wolf.spr", "attack").Files.Single() == "WolfAttack1.wav", "animal attack and pain use distinct effects");
        Expect(Ask("Ghoul", "characters/ghoul.spr").Group == "GhoulM2" && Ask("Ghoul", "characters/ghoularmour.spr", "death").Group == "GhoulM2", "one voice with and without armour");
        Expect(Ask("Ghoul", "characters/ghoul.spr", female: true).Files.Count == 0, "no unrelated voice for a missing female ghoul effect");
        Expect(Ask("CitizenThin", "characters/citizenthinmale.spr").Files.Single() == "NormalM3Hit1.wav", "human voice");
        Expect(Ask("Human", "characters/power.spr", female: true).Files.Single() == "NormalF2Hit1.wav", "human voice under armour");
        Expect(Ask("Dummy", "characters/dummy.spr").Files.Count == 0 && Ask("Unknown", "characters/anything.spr").Files.Count == 0, "no generic cries for dummies or unknowns");
        Expect(Ask("UniqueOther", "critters/brahmintippable.spr").Files.Count == 1 && Ask("UniqueOther", "critters/brahminghost.spr").Group is null, "the tippable animal does not match every variant");
        effects["SecurityHit"] = ["SecurityHit.wav"];
        Expect(Ask("RobotSecurity", "robots/security.spr").Files.Single() == "SecurityHit.wav", "a direct name overrides the abbreviated one");
    }

    private static void CheckFloating()
    {
        TacticsOutline Box(int centre, int top) => new(centre - 6, top, centre + 6, 100);
        TacticsSprite sprite = new(new(2, 8, 2), 100, 100, [new("StandBreathe", [0, 1], 0)],
            [new("Float", 2, 4, [Box(100, 45), Box(100, 45), Box(100, 45), Box(100, 45),
                Box(94, 35), Box(106, 35), Box(106, 35), Box(94, 35)], 0)]);
        var motion = new TacticsFloatingMotion(sprite);
        var a = motion.At("StandBreathe", 0, true);
        var b = motion.At("StandBreathe", 1, true);
        var mid = motion.At("StandBreathe", .5, true);
        Expect(Math.Abs(a.Right) + Math.Abs(a.Forward) < .001 && a.Up > 1, "an airborne shadow does not pin the actor to the floor");
        Expect(Math.Abs(b.Right) < .001 && Math.Abs(b.Forward - .25f) < .001 && b.Up > mid.Up && mid.Up > a.Up, "four projected views recover a forward step and smooth rise");
        Expect(motion.At("StandBreathe", 2, true) == a && motion.At("StandBreathe", 2, false) == b, "an idle loops and a fall holds its last frame");
        Refused(() => new TacticsFloatingMotion(sprite with { Animations = [] }));
        Refused(() => new TacticsFloatingMotion(sprite with { Animations = [sprite.Animations[0] with { Directions = 1 }] }));
    }

    private static void CheckFixtures()
    {
        var sprite = new TacticsSprite(default, 0, 0, [
            new("Loop", [0, 1, 1, 0, 4, 2], 0) { Steps = [0, -40, 1, 1, 0, 4, 2, -4] },
            new("Fall", [0, 1, 2], 1),
            new("Invalid", [5], 0),
        ], [new("Step", 5, 1, [], 0), new("Fall", 3, 1, [], 0)]);
        static bool Has(string name) => name is "cycle_0" or "once_1";
        var loop = TacticsFixtureClock.Bind(sprite, 0, Has)!;
        var fall = TacticsFixtureClock.Bind(sprite, 1, Has)!;
        Expect(loop.Share(.05) == .1 && loop.Share(.15) == .2 && loop.Share(.25) == .1, "a step, a hold, a reverse step at ten frames per second");
        Expect(loop.Share(.35) == .9 && loop.Share(.45) == .8 && loop.Share(.6) == 0, "walking back across zero, a cut and replay");
        Expect(fall.Share(.1) == .5 && fall.Share(20) == 1 && fall.Share(0) == 0, "a fall settles and a loaded mission can restart it");
        Expect(TacticsFixtureClock.Bind(sprite, 0, _ => false) is null, "an unrelated clip will not do");
        Refused(() => TacticsFixtureClock.Bind(sprite, 2, Has));
        Refused(() => TacticsFixtureClock.Bind(sprite, 0, _ => true));
        Refused(() => TacticsFixtureClock.Bind(sprite, -1, Has));
        Refused(() => TacticsFixtureClock.Bind(sprite with { Animations = [] }, 0, Has));
    }

    private static void CheckJaw()
    {
        var rest = Quaternion.CreateFromAxisAngle(Vector3.UnitY, .74f);
        Quaternion Open(float degrees) => rest * Quaternion.CreateFromAxisAngle(Vector3.UnitX, MathF.PI / 180 * degrees);
        var swing = TacticsSpeechClock.JawTravel(rest, [Open(1), Open(11)], [Open(4), -Open(32), Open(4)]);
        Expect(Vector3.Distance(swing, new(21, 0, 0)) < .001f, "speech uses the spare opening of a hinged jaw, even with reversed quaternion signs");
        var mirrored = TacticsSpeechClock.JawTravel(rest, [Open(-4)], [Open(-27)]);
        Expect(Vector3.Distance(mirrored, new(-23, 0, 0)) < .001f, "a mirrored hinge keeps its opening direction");
        Refused(() => TacticsSpeechClock.JawTravel(rest, [], [Open(30)]));
        Refused(() => TacticsSpeechClock.JawTravel(rest, [Open(11)], [Open(10)]));
        Refused(() => TacticsSpeechClock.JawTravel(rest, [Open(1)], [Open(30), Open(-12)]));
        Refused(() => TacticsSpeechClock.JawTravel(rest, [rest * Quaternion.CreateFromAxisAngle(Vector3.UnitZ, .25f)], [Open(30)]));
        Refused(() => TacticsSpeechClock.JawTravel(rest, [Open(1)], [default]));
    }

    private static void CheckSpeech()
    {
        var clock = new TacticsSpeechClock();
        var poses = new List<(double? At, double Length, ClassicMouth Mouth)>();
        void Speak(double? at, double length, ClassicMouth mouth) => poses.Add((at, length, mouth));
        const int rate = 22050;
        var samples = new float[rate];
        for (var i = rate / 5; i < rate / 2; i++) samples[i] = .35f * MathF.Sin(i * MathF.Tau * 220 / rate);
        var mono = TacticsSpeechClock.Analyse(rate, 1, samples);
        var stereo = TacticsSpeechClock.Analyse(rate, 2, samples.SelectMany(value => new[] { value, value }).ToArray());
        Expect(mono.At(.319) == stereo.At(.319) && mono.At(.319).Open > .5, "a stereo voice drives the same mouth as mono");
        Expect(mono.At(.09) == default && mono.At(.7) == default, "a silent lead and a silent tail leave the mouth closed");

        var pending = clock.Version;
        clock.Hush();
        clock.Begin(pending, 3, 1, mono, Speak);
        clock.Advance(.3, 0, 0);
        Expect(clock.Speaker is null && poses.Count == 0, "a skipped line cannot come back when its recording arrives");
        clock.Begin(clock.Version, 7, 1, mono, Speak);
        clock.Advance(0, .005, .02);
        Expect(poses.Count == 0, "the voice is still in the output buffer");
        clock.Advance(.30, .03, .01);
        Expect(clock.Speaker == 7 && poses.Count == 1 && Math.Abs(poses[0].At!.Value - .32) < 1e-9 &&
            poses[0].Length == 1 && poses[0].Mouth.Jaw > 0, "a recorded line opens only its speaker's mouth on the audible frame");
        clock.Advance(.26, .01, .01);
        Expect(poses[1] == poses[0], "late mixer readings cannot repeat a gesture backwards");
        clock.Hush();
        clock.Hush();
        Expect(poses.Count == 3 && poses[^1] == (null, 0d, default(ClassicMouth)) && clock.Speaker is null, "an interrupted line releases exactly one speaking pose");
        clock.Begin(clock.Version, 8, 1, null, Speak);
        clock.Advance(.2, 0, 0);
        Expect(poses[^1] == (.2, 1d, default(ClassicMouth)), "a body without lips can follow the recording");
        clock.Advance(1, 0, 0);
        Expect(poses.Count == 5 && poses[^1].At is null && clock.Speaker is null, "the end of a line restores the idle pose");
    }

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
        const string old = "sprites/characters/old.spr", male = "sprites/characters/fieldmale.spr", female = "sprites/characters/fieldfemale.spr";
        var kinds = new TacticsRace[] { new(0, "Field", "Humanoid", "Human", false), new(1, "Object", "Object", "None", false) };
        var characters = TacticsLooks.Read(System.Text.Encoding.UTF8.GetBytes(List(People.Replace("a.spr", "characters/fieldmale.spr\", \"characters/fieldfemale.spr", StringComparison.Ordinal))));
        string? Resolve(string declared, string race, TacticsGender gender = TacticsGender.Male, bool armour = false) =>
            TacticsRaceSprite.Of(kinds, characters, path => path is male or female, declared, race, gender, armour);
        Expect(Resolve(old, "FIELD") == male && Resolve(old, "Field", TacticsGender.Female) == female, "a missing unarmoured character uses the race and gender in the install");
        Expect(Resolve(male, "Field") is null && Resolve(old, "Field", armour: true) is null, "an explicit sprite or armour always wins");
        Expect(Resolve(old, "Object") is null && Resolve(old, "Field", TacticsGender.Neither) is null && Resolve("sprites/items/old.spr", "Field") is null,
            "a character convention cannot invent art for objects or unclassified actors");
        Expect(TacticsRaceSprite.Of(kinds, characters, _ => false, old, "Field", TacticsGender.Male, false) is null,
            "a name in our table is insufficient without its installed sprite");
        Expect(looks.OriginOf("Sprites\\Claw.SPR") == TacticsOrigin.Own && looks.Of("claw.spr") is TacticsRigLook { Movements: ["idle", "walk", "run", "attack", "hit", "death"] }, "an animal brings its own rig and running clip");
        Refused(() => TacticsLooks.Read(System.Text.Encoding.UTF8.GetBytes(List(People).Replace("creatures/", "../", StringComparison.Ordinal))));
        Expect(looks.OriginOf("Sprites\\Box.SPR") == TacticsOrigin.Own && looks.OriginOf("tank.spr") == TacticsOrigin.Missing && looks.OriginOf("mark.spr") == TacticsOrigin.Invisible && looks.OriginOf("d.spr") is null, "where bodies come from");
        Expect(looks.Dressed("a.spr", null, "sprites/mail.spr", female: false).Sprite == "b.spr", "somebody puts armour on");
        Expect(looks.Dressed("b.spr", "mail.spr", null, female: true).Sprite == "c.spr", "and takes it off");
        var table = """{"Schema":"opennv-tactics-clothing/v1","Outfits":[{"Sprites":["b.spr"],"Layer":"Team","Model":"mask"}]}""";
        TacticsClothing Gear(string text) => TacticsClothing.Read(System.Text.Encoding.UTF8.GetBytes(text), looks);
        var clothes = Gear(table);
        var specific = Gear(table.Replace("\"mask\"", "\"collar\",\"Armour\":\"mail.spr\"", StringComparison.Ordinal));
        Expect(specific.Of("b.spr") is null && specific.Of("b.spr", "sprites/mail.spr")?.Model == "collar",
            "two items worn over the same sprite can have distinct three-dimensional accessories");
        Refused(() => Gear(table.Replace("\"mask\"", "\"collar\",\"Armour\":\"unknown.spr\"", StringComparison.Ordinal)));
        var outfit = clothes.Of(looks.Dressed("a.spr", null, "mail.spr", female: false).Sprite)!;
        Expect(outfit.Asset == "res://assets/tactics/characters/mask.glb" && clothes.Of("a.spr") is null, "an accessory belongs to the clothes currently worn");
        var colours = new OpenNV.Runtime.Campaigns.Tactics.Content.TacticsDyes(new(new(1, 0, 0), 1, 1), null, null, new(new(0, 1, .5f), .5f, 1));
        Expect(TacticsClothing.Factor(outfit.Colour(colours)!) == (.5f, 1, .75f), "team channels and strength are multiplied in the source colour domain");
        Expect(outfit.Colour(colours with { Team = null }) == colours.Base, "base colour is retained where a team was not assigned");
        Refused(() => Gear(table.Replace("mask", "../mask", StringComparison.Ordinal)));
        Refused(() => Gear(table.Replace("b.spr", "box.spr", StringComparison.Ordinal)));
        var worn = looks.Dressed("b.spr", "mail.spr", "suit.spr", female: true);
        Expect(worn.Sprite == "sealed_f.spr" && looks.Of(worn.Sprite) is TacticsRigLook { Rig: TacticsRig.Suit, Movements.Length: 0 }, "a sealed suit uses the person's animation tracks");
        Expect(looks.Dressed(worn.Sprite, "suit.spr", "mail.spr", female: false).Sprite == "b.spr", "a person who started in a sealed suit can change clothes");
        Expect(looks.SealedSuit(@"Sprites\SUIT.spr", female: true) == "sealed_f.spr" && looks.SealedSuit("suit.spr", female: false) == "sealed.spr", "the equipped sealed suit supplies a complete body");
        Expect(looks.SealedSuit("mail.spr", female: true) is null && looks.SealedSuit(null, female: false) is null, "ordinary clothes cannot supply a missing body");
        Refused(() => TacticsLooks.Read(System.Text.Encoding.UTF8.GetBytes(List(People + ", " + People))));
    }
}
