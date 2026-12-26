using System.Buffers.Binary;
using System.Text;
using System.Text.Json;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.World.Cells;

/// <summary>Who notices whom, what is heard, how long a lost foe is looked for, what friends forgive, and when somebody runs.</summary>
internal static class NoticingContracts
{
    private const uint Coward = 0x900, Friendly = 0x901, Frenzied = 0x902, Stranger = 0x903;

    internal static void Run()
    {
        var directory = Path.Combine(Path.GetTempPath(), "opennv-noticing-" + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(directory);
        try
        {
            uint next = 0x800;
            byte[] Setting(string name, double value) => Record("GMST", next++, Field("EDID", Encoding.ASCII.GetBytes(name + '\0')),
                Field("DATA", name[0] == 'i' ? BitConverter.GetBytes((int)value) : BitConverter.GetBytes((float)value)));
            (string Name, double Value)[] settings =
            [
                ("fSneakBaseValue", -35), ("fSneakSkillMult", .5), ("fSneakPerceptionSkillMin", 10), ("fSneakPerceptionSkillMax", 90), ("fSneakMaxDistance", 2500), ("fSneakExteriorDistanceMult", 2),
                ("fSneakDistanceAttenuationExponent", 2), ("fDetectionViewCone", 190), ("fSneakAlertMod", .2), ("fSneakCombatMod", -.4), ("fSneakSleepBonus", -.2), ("fSneakLightMult", 1.4),
                ("fSneakLightMoveMult", .01), ("fSneakLightRunMult", .2), ("fSneakSoundsMult", 1.6), ("fSneakSoundLosMult", .1), ("fSneakBootWeightBase", 12), ("fSneakBootWeightMult", .5),
                ("fSneakRunningMult", 1.5), ("fSneakActionMult", 2), ("iSneakLevelBonus", 5), ("fSneakSeenMin", 0), ("fSneakLostMin", -20), ("fSneakNoticedMin", -20),
                ("iSoundLevelLoud", 100), ("iSoundLevelNormal", 50), ("iSoundLevelSilent", 10), ("fCombatDetectionLostTime", 15), ("fCombatSearchTargetHiddenRemoveTime", 10), ("fCombatTargetLostRemoveTime", 30),
                ("fFriendHitTimer", 10), ("iAllyHitCombatAllowed", 1000), ("iAllyHitNonCombatAllowed", 3), ("iFriendHitCombatAllowed", 4), ("iFriendHitNonCombatAllowed", 0),
                ("fConfidenceCowardly", 1000), ("fConfidenceCautious", .375), ("fConfidenceAverage", .1875), ("fConfidenceBrave", .0375), ("fConfidenceFoolhardy", 0)
            ];
            byte[] silenced = new byte[196];
            BinaryPrimitives.WriteUInt32LittleEndian(silenced.AsSpan(140), 11);
            File.WriteAllBytes(Path.Combine(directory, "Notice.esm"), [.. Record("TES4", 0, Field("HEDR", [.. BitConverter.GetBytes(1.34f), .. new byte[8]])),
                .. settings.SelectMany(setting => Setting(setting.Name, setting.Value)),
                .. Record("FACT", 0x880, Field("XNAM", [.. BitConverter.GetBytes(0x880), .. new byte[4], .. BitConverter.GetBytes(3)])),
                .. Record("IMOD", 0x890), .. Record("WEAP", 0x891, Field("DNAM", silenced), Field("VNAM", BitConverter.GetBytes(0)), Field("WMI1", BitConverter.GetBytes(0x890))),
                .. Creature(Coward, 1, true), .. Creature(Friendly, 1, true), .. Creature(Frenzied, 3, true), .. Creature(Stranger, 1, false),
                .. Record("CELL", 0xa00, Field("DATA", [1])), .. Group(0xa00, Reference(0xa10, Coward), Reference(0xa11, Friendly), Reference(0xa12, Frenzied), Reference(0xa13, Stranger))]);
            using var records = FalloutPluginStack.Load(directory, ["Notice.esm"]);
            Scores(FalloutDetection.Read(records));
            Noises(records);
            Searches(records);
            Hits(records);
            Courage(records);
            Orders(records);
        }
        finally { Directory.Delete(directory, recursive: true); }
        Warnings();
        Console.WriteLine("OPENNV_NOTICING_CONTRACT_PASS standing behind asleep outdoors level weight fight noise walls silencer search patience orders friendly-hits courage warnings");
    }

    private static void Scores(FalloutDetection rules)
    {
        var standing = new FalloutDetectionSample(600) { Ahead = true, ClearLine = true, Light = 20 };
        Require(rules.Notices(standing), "Somebody who stands in plain view close by is not noticed.");
        Require(rules.Notices(standing with { DistanceGameUnits = 2000, Outdoors = true }) && !rules.Notices(standing with { DistanceGameUnits = 2000 }), "Out in the open one does not see twice as far.");
        Require(!rules.Notices(standing with { Ahead = false }) && !rules.Notices(standing with { ClearLine = false }), "Somebody who stands still behind a back or a wall is noticed.");
        Require(rules.Notices(standing with { Ahead = false, SoundLevel = 50 }), "A shot fired behind a back goes unnoticed.");
        Require(!rules.Notices(standing with { Asleep = true }), "A sleeper sees.");
        Require(!rules.Notices(standing with { Sneaking = true, Sneak = 100 }) && rules.Notices(standing with { Reach = 1 }) && !rules.Notices(standing with { Reach = 0 }), "Going crouched or unseen hides nobody.");
        var crouched = standing with { DistanceGameUnits = 300, Sneaking = true, Sneak = 40 };
        Require(rules.Score(crouched with { LevelsAbove = 3 }) < rules.Score(crouched) && rules.Score(crouched with { LevelsAbove = -3 }) > rules.Score(crouched) &&
            rules.Score(crouched with { LevelsAbove = 90 }) == rules.Score(crouched with { LevelsAbove = 5 }), "The difference in level does not tell, or tells without end.");
        var walking = crouched with { Moving = true };
        Require(rules.Score(walking with { ArmorWeight = 40 }) > rules.Score(walking) && rules.Score(walking with { Running = true }) > rules.Score(walking) &&
            rules.Score(walking with { Running = true, RunsSilently = true }) == rules.Score(walking), "Heavy armor or running makes no noise, or silent running does.");
        Require(rules.Score(walking with { FightsThis = true }) > rules.Score(walking) && rules.Score(walking with { FightsAnother = true }) < rules.Score(walking) &&
            rules.Attention(false, true, false, false) == 1.2f && MathF.Abs(rules.Attention(false, false, true, false) - .8f) < 1e-5f && rules.Attention(false, false, false, true) == .8f,
            "A fight does not sharpen the eye for the foe and dull it for others.");
    }

    private static void Noises(FalloutPluginStack records)
    {
        var rules = FalloutDetection.Read(records);
        int loud = FalloutNoises.Loudness(records, 0), normal = FalloutNoises.Loudness(records, 1), silent = FalloutNoises.Loudness(records, 2);
        Require((loud, normal, silent) == (100, 50, 10), "How loud a weapon is was read wrong.");
        Require(rules.Hears(1500, false, 5, false, true, loud) && !rules.Hears(1500, false, 5, false, false, silent) && rules.Hears(1000, false, 5, false, false, loud) &&
            !rules.Hears(1900, false, 5, false, false, loud) && !rules.Hears(10, false, 5, false, true, 0), "Walls, distance or a silencer do not tell.");
        var player = records.RuntimeFormKey(0x14);
        var noises = new FalloutNoises();
        noises.Make(player, 1, 2, 3, normal, true);
        var first = noises.Order;
        noises.Make(new("Notice.esm", 0xa10), 4, 5, 6, loud, false);
        Require(noises.Since(0).First().Level == loud && noises.Since(first).Count() == 1 && noises.LevelOf(player, 1.2) == normal && noises.LevelOf(new("Notice.esm", 0xa10), 1.2) == 0, "Noises lost their order, their loudness or whose they are.");
        noises.Advance(2, 10);
        Require(noises.LevelOf(player, 1.2) == 0 && noises.Since(0).Count() == 2, "A shot stays in the air too long, or is forgotten at once.");
        noises.Advance(9, 10);
        Require(!noises.Since(0).Any(), "An old noise is still heard.");
        using var world = new FalloutReferenceWorld(records);
        Require(world.Loudness(new("Notice.esm", 0x891)) == loud && world.Loudness(new("Notice.esm", 0x891), 1) == silent && world.Loudness(null) == silent, "A silencer does not hush a weapon.");
        var search = new FalloutInvestigation(player, [1, 2, 3]);
        var patience = FalloutSearchPatience.Read(records);
        var (onTheWay, over) = search.Advance(20, false, patience);
        Require(!over && onTheWay.Looking == 0, "Somebody gives up a noise on the way there.");
        var (looking, done) = onTheWay.Advance(9.9, true, patience);
        Require(!done && looking.Advance(.2, true, patience).Over && onTheWay.Advance(11, false, patience).Over, "Somebody never stops looking for a noise.");
        JsonSerializer.Deserialize<FalloutInvestigation>(JsonSerializer.Serialize(looking with { Position = [1, 2, 3], Rotation = [0, 0, 0, 1] }))!.Validate();
        Reject(() => (looking with { Position = [1, 2, 3] }).Validate());
        Reject(() => (looking with { Place = [1, float.NaN, 3] }).Validate());
    }

    private static void Searches(FalloutPluginStack records)
    {
        var patience = FalloutSearchPatience.Read(records);
        static float Middle() => .5f;
        Require(patience.For(true, false, () => 0) == 20 && patience.For(true, false, () => 1) == 23 && patience.For(false, false, Middle) == 10, "How long a foe is looked for is wrong.");
        var search = new FalloutTargetSearch().Finds();
        var (lost, given) = search.Misses(.2, [1, 2, 3], true, patience, Middle);
        Require(!given && lost.Lost && lost.Believed!.SequenceEqual([1f, 2f, 3f]), "A lost foe is not looked for where they were last seen.");
        (lost, given) = lost.Misses(21, [9, 9, 9], true, patience, () => 1);
        Require(!given && lost.Believed!.SequenceEqual([1f, 2f, 3f]), "Somebody follows a foe they do not see.");
        Require(lost.Misses(1, [9, 9, 9], true, patience, Middle).GivesUp && !lost.Finds().Lost, "A search does not end.");
        Require(lost.Hears([4, 5, 6]).Misses(1, [9, 9, 9], true, patience, Middle) is { GivesUp: false, State: { } led } && led.Believed!.SequenceEqual([4f, 5f, 6f]), "A noise does not lead on.");
        var never = new FalloutTargetSearch().Misses(9, [0, 0, 0], true, patience, Middle);
        Require(!never.GivesUp && never.State.Misses(1.1, [0, 0, 0], true, patience, Middle).GivesUp, "Somebody never seen is looked for too long or not at all.");
        var ordered = new FalloutTargetSearch(Ordered: true).Misses(500, [0, 0, 0], true, patience, Middle);
        Require(!ordered.GivesUp && ordered.State.Misses(1, [0, 0, 0], false, patience, Middle).GivesUp, "An order to fight is given up too soon, or kept when nobody is there.");
        var saved = new FalloutActorEngagement(new("Notice.esm", 0xa10), Search: lost);
        var cold = JsonSerializer.Deserialize<FalloutActorEngagement>(JsonSerializer.Serialize(saved))!;
        cold.Validate();
        Require(cold.Search!.UnseenSeconds == lost.UnseenSeconds && JsonSerializer.Deserialize<FalloutActorEngagement>("{\"Target\":" + JsonSerializer.Serialize(saved.Target) + "}")!.Search is null, "A search is lost with a save, or an old save asks for one.");
        Reject(() => new FalloutTargetSearch(Believed: [1, 2]).Validate());
    }

    private static void Hits(FalloutPluginStack records)
    {
        const uint ally = 2, friend = 3, neutral = 0;
        FalloutFormKey me = new("Notice.esm", 0xa10), one = new("Notice.esm", 0xa11), two = new("Notice.esm", 0xa12);
        var hits = new FalloutFriendlyHits(records);
        Require(!hits.Forgives(me, one, neutral, true) && !hits.Forgives(me, one, friend, false), "A stranger, or a friend out of a fight, is let off.");
        hits.Advance(11);
        for (var hit = 0; hit < 4; hit++)
        {
            Require(hits.Forgives(me, one, friend, true) && hits.Forgives(me, one, friend, true), "A friend's stray shot, or its second pellet, is not forgiven.");
            hits.Advance(1);
        }
        Require(hits.Count(me, one) == 4 && hits.Count(me, two) == 0 && hits.Count(me) == 4 && !hits.Forgives(me, one, friend, true) && hits.Forgives(me, two, friend, true), "Hits are not counted apart for each attacker.");
        hits.Advance(11);
        Require(hits.Count(me) == 0 && hits.Forgives(me, one, friend, true), "Old hits are held against a friend.");
        hits.Advance(11);
        for (var hit = 0; hit < 3; hit++)
        {
            Require(hits.Forgives(me, one, ally, false), "An ally's slip is not forgiven.");
            hits.Advance(1);
        }
        Require(!hits.Forgives(me, one, ally, false) && hits.Forgives(me, one, ally, true), "An ally may strike without end out of a fight, or not in one.");
    }

    private static void Courage(FalloutPluginStack records)
    {
        Require(FalloutCourage.Strength(10, 25, 100) == 2.5 && FalloutCourage.Strength(0, 500, 100) == 1, "A fighter is weighed wrong.");
        Require(FalloutCourage.Runs(records, 0, 1000, 1) && !FalloutCourage.Runs(records, 4, .001, 1000), "A coward stands, or the foolhardy run.");
        Require(FalloutCourage.Runs(records, 1, 3, 10) && !FalloutCourage.Runs(records, 2, 3, 10) && FalloutCourage.Runs(records, 2, 1.8, 10) && !FalloutCourage.Runs(records, 3, 1.8, 10) &&
            FalloutCourage.Runs(records, 3, .3, 10) && !FalloutCourage.Runs(records, 1, 5, 0), "Confidence does not tell when somebody runs.");
    }

    private static void Orders(FalloutPluginStack records)
    {
        using var world = new FalloutReferenceWorld(records);
        FalloutFormKey Key(uint id) => new("Notice.esm", id);
        world.LoadCell(FalloutCellSceneReader.Read(records, Key(0xa00)));
        Require(world.ActorRelation(Key(0xa10), Key(0xa11)) == 3, "The test's friends are none.");
        world.StartCombat(Key(0xa10), Key(0xa11));
        Require(world.Get(Key(0xa10)).Engagement is null, "A friend was set on a friend.");
        world.StartCombat(Key(0xa12), Key(0xa11));
        Require(world.Get(Key(0xa12)).Engagement?.Target == Key(0xa11), "The frenzied spare a friend.");
        world.Get(Key(0xa10)).Investigation = new(Key(0xa13), [1, 2, 3]);
        var cold = JsonSerializer.Deserialize<FalloutReferenceSnapshot[]>(JsonSerializer.Serialize(world.Capture()))!;
        using var again = new FalloutReferenceWorld(records);
        again.Restore(cold);
        Require(again.Get(Key(0xa10)).Investigation?.Maker == Key(0xa13), "Whoever went to look for a noise forgot it with a save.");
        Reject(() => FalloutReferenceSnapshot.Validate([world.Get(Key(0xa10)).Capture() with { Engagement = new(Key(0xa13)) }]));
        world.StartCombat(Key(0xa10), Key(0xa13));
        Require(world.Get(Key(0xa10)) is { Investigation: null, Engagement: { Search.Ordered: true } order } && order.Target == Key(0xa13), "An order to fight a stranger was not taken, or not kept as one.");
        world.Get(Key(0xa11)).EssentialKnockout = new(10);
        world.StartCombat(Key(0xa13), Key(0xa11));
        Require(world.Get(Key(0xa13)).Engagement is null, "Somebody goes for whoever lies knocked out.");
    }

    // Warned at once, after five seconds and after ten: the attack comes at fifteen.
    private static void Warnings()
    {
        var warning = new FalloutAggroRadiusWarning(new("Notice.esm", 0xa10), RemainingSeconds: 5);
        double seconds = 0;
        var said = new List<double> { 0 };
        while (true)
        {
            var (next, attack) = warning.Advance(.5, 5, 2);
            seconds += .5;
            if (attack) break;
            if (next.Warnings > warning.Warnings) said.Add(seconds);
            warning = next;
            Require(seconds < 60, "The attack never comes.");
        }
        Require(seconds == 15 && said.SequenceEqual([0, 5, 10]), $"The attack came after {seconds} seconds and {said.Count} warnings.");
        Require(new FalloutAggroRadiusWarning(new("Notice.esm", 0xa10), RemainingSeconds: 5).Advance(0, 5, 0).Attack, "Somebody who gives no warning gave one.");
    }

    private static byte[] Creature(uint id, byte aggression, bool together)
    {
        var mind = new byte[20];
        mind[0] = aggression;
        mind[1] = 2;
        return Record("CREA", id, [Field("ACBS", new byte[24]), Field("AIDT", mind), .. together ? [Field("SNAM", [.. BitConverter.GetBytes(0x880), .. new byte[4]])] : Array.Empty<byte[]>()]);
    }

    private static byte[] Reference(uint id, uint of) => Record("ACRE", id, Field("NAME", BitConverter.GetBytes(of)), Field("DATA", new byte[24]));

    private static byte[] Group(uint cell, params byte[][] references)
    {
        byte[] inner = Wrap(cell, 9, [.. references.SelectMany(reference => reference)]);
        return Wrap(cell, 6, inner);
        static byte[] Wrap(uint label, int type, byte[] data)
        {
            var result = new byte[24 + data.Length];
            Encoding.ASCII.GetBytes("GRUP", result);
            BinaryPrimitives.WriteInt32LittleEndian(result.AsSpan(4), result.Length);
            BinaryPrimitives.WriteUInt32LittleEndian(result.AsSpan(8), label);
            BinaryPrimitives.WriteInt32LittleEndian(result.AsSpan(12), type);
            data.CopyTo(result, 24);
            return result;
        }
    }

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
        byte[] data = [.. fields.SelectMany(field => field)];
        var result = new byte[24 + data.Length];
        Encoding.ASCII.GetBytes(signature, result);
        BinaryPrimitives.WriteInt32LittleEndian(result.AsSpan(4), data.Length);
        BinaryPrimitives.WriteUInt32LittleEndian(result.AsSpan(12), id);
        data.CopyTo(result, 24);
        return result;
    }

    private static void Reject(Action action)
    {
        try { action(); } catch (InvalidDataException) { return; }
        throw new InvalidDataException("Something invalid was accepted.");
    }

    private static void Require(bool condition, string message)
    {
        if (!condition) throw new InvalidDataException(message);
    }
}
