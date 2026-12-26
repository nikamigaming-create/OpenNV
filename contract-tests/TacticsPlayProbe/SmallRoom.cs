using OpenNV.Runtime.Campaigns.Tactics.Play;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.TacticsPlayProbe;

/// <summary>Two rooms with a door between them. A soldier stands in one, and a target with nothing to defend itself in the other.</summary>
internal static class SmallRoom
{
    private const int Side = 60, Wall = 30, DoorFrom = 28, DoorTo = 34, Soldier = 1, Target = 2, Door = 3, Chest = 4, Bystander = 5;

    internal static void Run()
    {
        WalksThroughTheDoor();
        StaysOutWhenItIsLocked();
        ShootsTheTarget();
        SearchesTheChest();
        GoesOnTheSameWay();
        IsLedByHand();
        FindsWhatIsPointedAt();
        FightsByTurns(TacticsFightMode.Individual);
        FightsByTurns(TacticsFightMode.Squad);
        ShootsAtWhoeverMoves();
        LearnsAndRemembers();
        HitsLessFromAfar();
        HidesBehindPeopleAndDarkness();
        SuffersFromBadHits();
    }

    /// <summary>A fight by turns begins with the first blow, waits for the player, and gives back the points with every round.</summary>
    private static void FightsByTurns(TacticsFightMode mode)
    {
        var play = Begin(locked: false, isArmed: true);
        var (soldier, target) = (play.Soldier(Soldier)!, play.Soldier(Target)!);
        play.Gate(Door)!.IsOpen = true;
        play.Turns.Choose(mode);
        play.Command.Choose([soldier]);
        play.Advance(1);
        Check.That(!play.Turns.IsOn, "nobody takes turns before the first blow");
        play.Command.Attack(target, again: true);
        Until(play, () => play.Turns.IsOn);
        Check.That(play.Turns is { Round: 1, IsPlayers: true } && soldier.ActionPoints == soldier.Sheet.MostActionPoints, "the first blow begins the first round");
        play.Advance(2);
        var seconds = play.Seconds;
        play.Advance(10);
        Check.That(play.Seconds == seconds && play.Turns.Waits, "the mission waits for the player");
        var from = soldier.Spot;
        void Walk(TacticsSpot to)
        {
            play.Command.MoveTo(to, runs: false);
            for (var tries = 0; tries < 300 && !play.Turns.Waits; tries++) play.Advance(.1);
            Check.That(play.Turns.Waits, "every walk comes to an end");
        }
        Walk(new(31, 1, 27));
        var (gone, paid) = (soldier.Spot.MetresTo(from), soldier.Sheet.MostActionPoints - soldier.ActionPoints);
        Check.That(gone > 3.5f && Math.Abs(paid - gone / soldier.Bearing.MetresPerSecond) < .3f, $"a walk of {gone:0.0} m costs {paid:0.0} points");
        Walk(new(31, 1, 2));
        Walk(new(31, 1, 27));
        Check.That(soldier.ActionPoints < 1 && soldier.Spot.Z < 25 && play.TakeHappenings().OfType<TacticsRefused>().Any(refused => refused.Why == TacticsRefusal.NoPoints), "a walk ends where the points do");
        play.Turns.EndTurn();
        Check.That(!play.Turns.IsPlayers, "then it is the other's turn");
        var stood = soldier.Spot;
        play.Command.MoveTo(new(31, 1, 10), runs: false);
        Check.That(play.TakeHappenings().OfType<TacticsRefused>().Any(refused => refused.Why == TacticsRefusal.NotNow), "nobody acts out of turn");
        Until(play, () => play.Turns.IsPlayers || !play.Turns.IsOn);
        Check.That(play.Turns.Round == 2 && soldier.Spot == stood, $"after everybody comes the next round, not {play.Turns.Round} with {soldier.Spot} instead of {stood}");
        Check.That(soldier.ActionPoints == soldier.Sheet.MostActionPoints, "and with it all points come back");
        Check.That(play.TakeHappenings().OfType<TacticsAttacked>().Any(attack => attack.Attacker == Target) || target.Spot.Z < 50, "the other did something with their turn");
    }

    /// <summary>Whoever has learned enough rises, gets better at what they choose, and still can do it after a saved game is loaded.</summary>
    private static void LearnsAndRemembers()
    {
        var play = Begin(locked: false);
        var soldier = play.Soldier(Soldier)!;
        var hitPoints = soldier.Sheet.MostHitPoints;
        play.Growth.Learn(TacticsLevels.BeginningOf(2) - 1);
        Check.That(soldier.Sheet.Level == 1 && !play.Growth.Improve(soldier, TacticsSkill.SmallGuns), "one point is missing for the second level");
        play.Growth.Learn(1);
        Check.That(soldier.Sheet is { Level: 2, SkillPoints: 15 } && soldier.Sheet.MostHitPoints == hitPoints + 5 && soldier.HitPoints == hitPoints + 5, "the second level gives hit points and skill points");
        var percent = soldier.Sheet.Skill(TacticsSkill.SmallGuns);
        Check.That(play.Growth.Improve(soldier, TacticsSkill.SmallGuns) && soldier.Sheet.Skill(TacticsSkill.SmallGuns) == percent + 1 && soldier.Sheet.SkillPoints == 14, "a skill point makes a better shot");
        play.Growth.Learn(TacticsLevels.BeginningOf(3) - soldier.Sheet.Learned);
        var sneak = soldier.Sheet.Skill(TacticsSkill.Sneak);
        var offered = TacticsPerks.For(soldier.Sheet);
        Check.That(soldier.Sheet.PerksToTake == 1 && offered.Any(perk => perk.Name == "hereandNow") && offered.All(perk => perk.Level <= 3), "people learn something special with the third level");
        var thief = offered.Single(perk => perk.Name == "thief");
        Check.That(play.Growth.Take(soldier, thief) && !play.Growth.Take(soldier, thief) && soldier.Sheet.Skill(TacticsSkill.Sneak) == sneak + 10, "and only once");
        Check.That(play.TakeHappenings().OfType<TacticsRose>().Select(rose => rose.Level).SequenceEqual([2, 3]), "every level is told");
        var saved = TacticsSave.Read(play.Save("", []).Write());
        var other = Begin(locked: false);
        other.Restore(saved);
        Check.That(other.Soldier(Soldier)!.Sheet is { Level: 3 } sheet && sheet.Rank("thief") == 1 && sheet.Skill(TacticsSkill.Sneak) == sneak + 10, "a saved game remembers what was learned");
    }

    private static void ShootsAtWhoeverMoves()
    {
        var play = Begin(locked: false, isArmed: true);
        var (soldier, target) = (play.Soldier(Soldier)!, play.Soldier(Target)!);
        play.Gate(Door)!.IsOpen = true;
        play.Turns.Choose(TacticsFightMode.Squad);
        play.Command.Choose([soldier]);
        play.Command.Attack(target);
        Until(play, () => play.Turns.IsOn);
        target.Hands[0] = null;
        soldier.LeastChance = 10;
        play.TakeHappenings();
        play.Command.Overwatch();
        Check.That(play.Turns.IsWatching(soldier) && !play.Turns.IsPlayers, "whoever keeps watch is done with their turn");
        play.Legs.Send(target, new(31, 1, 34), 2, runs: true);
        Until(play, () => play.Turns.IsPlayers || !play.Turns.IsOn);
        var shot = play.TakeHappenings().OfType<TacticsAttacked>().Where(attack => attack.Attacker == Soldier).ToArray();
        Check.That(shot.Length == 1, $"they shoot once at whoever moves, and not {shot.Length} times");
    }

    /// <summary>As somebody goes who is seen through their own eyes.</summary>
    private static void IsLedByHand()
    {
        var play = Begin(locked: false);
        var soldier = play.Soldier(Soldier)!;
        var north = new TacticsSpot(0, 0, 1);
        void Lead(double seconds)
        {
            for (var gone = 0d; gone < seconds; gone += .1)
            {
                play.Command.Steer(soldier, north, north, runs: true);
                play.Advance(.1);
            }
        }
        Lead(8);
        Check.That(soldier.Spot.Z < Wall, "a shut door stops whoever is led against it");
        play.Command.LetGo(soldier);
        Check.That(!soldier.IsMoving && soldier.Task is null, "nobody goes on who is led no longer");
        play.Gate(Door)!.IsOpen = true;
        play.Legs.Send(soldier, new(31, 1, 20), 1, runs: false);
        Until(play, () => !soldier.IsWalking);
        Lead(5);
        Check.That(soldier.Spot.Z > Wall + 4, "an open one lets them through");
        Check.That(soldier.Spot.Z < Side - 1, "and the wall behind it does not");
    }

    private static void FindsWhatIsPointedAt()
    {
        var play = Begin(locked: false);
        var (pointer, target) = (new TacticsPointer(play), play.Soldier(Target)!);
        TacticsPointed Down(TacticsSpot spot) => pointer.At(spot.Above(20), spot, _ => true);
        Check.That(Down(target.Spot) is { Target: TacticsTarget.Person, Slot: Target, Part: TacticsBodyPart.Head }, "from above one points at a head");
        Check.That(pointer.At(target.Spot.Above(20), target.Spot.Above(-1), _ => false) is { Target: TacticsTarget.Ground } ground && Math.Abs(ground.Spot.Y - target.Foothold.Y) < .01f, "whoever is not shown is not pointed at, but the ground is");
        var eyes = play.Soldier(Soldier)!.Eyes;
        Check.That(pointer.At(eyes, new(31, 4, Wall + 1), other => other.Slot != Soldier) is { Target: TacticsTarget.Gate, Slot: Door }, "the door is before the eyes");
    }

    private static void WalksThroughTheDoor()
    {
        var play = Begin(locked: false);
        var soldier = play.Soldier(Soldier)!;
        Check.That(!play.Sight.Sees(soldier, play.Soldier(Target)!), "a shut door hides what is behind it");
        Check.That(play.Legs.Send(soldier, new(31, 1, 46), 2, runs: false), "there is a way through the door");
        var seconds = Until(play, () => !soldier.IsWalking);
        Check.That(play.Gate(Door)!.IsOpen, "the door opens for whoever walks through it");
        Check.That(soldier.Spot.Z > Wall + 4, "the soldier gets to the other room");
        // Ten metres at a walk.
        Check.That(seconds is > 6 and < 12, $"walking takes its time, and not {seconds:0.0} s");
        Check.That(play.Sight.Sees(soldier, play.Soldier(Target)!), "nothing hides the target any more");
    }

    private static void StaysOutWhenItIsLocked()
    {
        var play = Begin(locked: true);
        Check.That(!play.Legs.Send(play.Soldier(Soldier)!, new(31, 1, 50), 2, runs: false), "there is no way through a locked door");
        Check.That(play.TakeHappenings() is [TacticsRefused { Why: TacticsRefusal.NoWay }], "and the soldier says so");
    }

    /// <summary>The class of a weapon says from where on the distance counts.</summary>
    private static void HitsLessFromAfar()
    {
        var play = Begin(locked: false);
        var (soldier, target) = (play.Soldier(Soldier)!, play.Soldier(Target)!);
        var mode = soldier.Mode! with { Metres = 60 };
        int Chance(TacticsArmsMode with, float metres) => TacticsFightRules.ChanceToHit(soldier, target, soldier.Weapon!.Kind.Weapon!, with, new(metres, 1, 0, TacticsBodyPart.Torso));
        var free = soldier.Perception * TacticsWeaponTable.MetresEachPerception("Short");
        Check.That(Chance(mode, free) == Chance(mode, free - 2), "what the eyes are good for costs nothing");
        Check.That(Chance(mode, free) - Chance(mode, free + 5) == 20, "and every metre beyond it four in a hundred");
        var scoped = mode with { MetresEachPerception = TacticsWeaponTable.MetresEachPerception("Scoped") };
        Check.That(Chance(scoped, free + 5) == Chance(mode, free), "a scope sees further");
        var thrown = mode with { Skill = TacticsSkill.Throwing };
        Check.That(TacticsFightRules.ReachOf(soldier, thrown) == soldier.Sheet[TacticsStat.Strength] * 3, "nobody throws further than they are strong");
    }

    private static void HidesBehindPeopleAndDarkness()
    {
        var play = Begin(locked: false);
        play.Gate(Door)!.IsOpen = true;
        var (soldier, target) = (play.Soldier(Soldier)!, play.Soldier(Target)!);
        var open = play.Fight.ChanceToHit(soldier, target);
        var bystander = Stand(new(Bystander, new("bystander", "", 2, "Human", "", false, 0, "Dummy", false, soldier.Sheet.Numbers)) { HitPoints = 10 }, 31, 40);
        var crowded = Begin(locked: false, others: [bystander]);
        crowded.Gate(Door)!.IsOpen = true;
        Check.That(open - crowded.Fight.ChanceToHit(crowded.Soldier(Soldier)!, crowded.Soldier(Target)!) == 10, "somebody in the way costs ten in a hundred");
        var lamp = new TacticsGleam(Chest, target.Spot.Above(10), 6, 1);
        var dark = Begin(locked: false, brightness: new(0, []));
        dark.Gate(Door)!.IsOpen = true;
        var lit = Begin(locked: false, brightness: new(0, [lamp]));
        lit.Gate(Door)!.IsOpen = true;
        var (unseen, seen) = (dark.Fight.ChanceToHit(dark.Soldier(Soldier)!, dark.Soldier(Target)!), lit.Fight.ChanceToHit(lit.Soldier(Soldier)!, lit.Soldier(Target)!));
        Check.That(open - unseen == 40 && seen > unseen && seen < open, $"darkness hides, and a lamp gives away: {open}, {seen}, {unseen}");
    }

    /// <summary>What bad hits leave behind hinders, goes into a saved game, and passes by itself or with a doctor.</summary>
    private static void SuffersFromBadHits()
    {
        var play = Begin(locked: false);
        play.Gate(Door)!.IsOpen = true;
        var (soldier, target) = (play.Soldier(Soldier)!, play.Soldier(Target)!);
        var whole = play.Fight.ChanceToHit(soldier, target);
        soldier.Injuries = TacticsInjury.RightArm;
        Check.That(whole - play.Fight.ChanceToHit(soldier, target) == 20, "with one arm it is harder to aim");
        soldier.Injuries = TacticsInjury.Arms;
        Check.That(soldier.Weapon?.Kind.Name != "gun", "without arms nobody holds a gun");
        soldier.Injuries = TacticsInjury.Legs;
        play.Command.Choose([soldier]);
        play.Command.MoveTo(new(31, 1, 20), runs: false);
        Check.That(soldier.Task is null && play.TakeHappenings().OfType<TacticsRefused>().Single().Why == TacticsRefusal.Crippled, "without legs nobody walks");
        var kept = play.Save("", []).Write();
        TacticsWounds.Mend(soldier);
        play.Restore(TacticsSave.Read(kept));
        Check.That(play.Soldier(Soldier)!.Injuries == TacticsInjury.Legs, "a saved game remembers it");
        (soldier.Injuries, soldier.RecoversAt) = (TacticsInjury.KnockedOut | TacticsInjury.LeftArm, play.Seconds + 5);
        Check.That(!play.Turns.MayAct(soldier), "whoever is out cold does nothing");
        play.Advance(6);
        Check.That(soldier.Injuries == TacticsInjury.LeftArm && play.Turns.MayAct(soldier), "they wake up, but the arm needs a doctor");
        void Batter(TacticsPlay where)
        {
            for (var blow = 0; blow < 200; blow++) where.Wounds.Strike(where.Soldier(Target)!, TacticsBodyPart.LeftLeg, where.Soldier(Soldier)!);
        }
        Batter(play);
        Check.That(target.Injuries == TacticsInjury.None, "a dummy has no bones to break");
        var armed = Begin(locked: false, isArmed: true);
        Batter(armed);
        Check.That(armed.Soldier(Target)!.Injuries.HasFlag(TacticsInjury.LeftLeg) && !armed.Soldier(Target)!.IsDead, "a bad hit on a leg breaks it and kills nobody");
    }

    private static void ShootsTheTarget()
    {
        var play = Begin(locked: false);
        var (soldier, target) = (play.Soldier(Soldier)!, play.Soldier(Target)!);
        soldier.Task = new TacticsAttack(Target, TacticsBodyPart.Torso, Repeats: true);
        play.Advance(1);
        Check.That(play.TakeHappenings().OfType<TacticsRefused>().Single().Why == TacticsRefusal.NotSeen, "nobody shoots through a door");
        play.Gate(Door)!.IsOpen = true;
        soldier.Task = new TacticsAttack(Target, TacticsBodyPart.Torso, Repeats: true);
        Until(play, () => target.IsDead);
        var happened = play.TakeHappenings();
        Check.That(happened.OfType<TacticsReloaded>().Any(), "a gun with four rounds has to be reloaded");
        Check.That(happened[^1] is TacticsDied { Soldier: Target, Killer: Soldier }, "the target dies by the soldier's hand");
        Check.That(soldier.ActionPoints < soldier.Sheet.MostActionPoints, "shooting costs action points");
        Check.That(soldier.Pack[0].Count < 40, "the rounds come out of the pack");
    }

    private static void SearchesTheChest()
    {
        var play = Begin(locked: false);
        var soldier = play.Soldier(Soldier)!;
        soldier.Task = new TacticsSearch(Chest);
        Until(play, () => soldier.Task is null);
        Check.That(play.TakeHappenings().OfType<TacticsSearched>().Single().Slot == Chest, "the soldier walks up to the chest and opens it");
        var chest = play.Store(Chest)!;
        Check.That(play.Handwork.Take(soldier, chest.Items, chest.Items[0]) && chest.Items.Count == 0 && soldier.Pack.Single().Count == 41, "what was in it lies with its like in the pack now");
    }

    /// <summary>The same orders and the same dice have to lead to the same end, or nothing could be saved.</summary>
    private static void GoesOnTheSameWay()
    {
        (int, ulong) Outcome()
        {
            var play = Begin(locked: false);
            play.Gate(Door)!.IsOpen = true;
            play.Soldier(Soldier)!.Task = new TacticsAttack(Target, TacticsBodyPart.Torso, Repeats: true);
            play.Advance(5);
            return (play.Soldier(Target)!.HitPoints, play.Dice.State);
        }
        Check.That(Outcome() == Outcome(), "chance repeats itself from the same start");
    }

    /// <summary>Lets time go by until something is so, and says how long it took.</summary>
    private static double Until(TacticsPlay play, Func<bool> isSo)
    {
        const double Patience = 300;
        while (!isSo())
        {
            Check.That(play.Seconds < Patience, "it happens at all");
            play.Advance(.1);
        }
        return play.Seconds;
    }

    /// <param name="isArmed">Whether the target is somebody who fights back.</param>
    private static TacticsPlay Begin(bool locked, bool isArmed = false, TacticsSoldier[]? others = null, TacticsBrightness? brightness = null)
    {
        var gate = new TacticsGate(Door, "door", new(new(DoorFrom, 1, Wall), new(DoorTo, 11, Wall + 2)), seenThrough: false, difficulty: 0) { IsLocked = locked };
        var board = new TacticsBoard(Map(), [gate]);
        var numbers = Abilities(6, 6, 5, 5, 5, 8, 5);
        var soldier = Stand(new(Soldier, new("soldier", "", TacticsPlay.Human, "Human", "", false, 0, "", false, numbers)) { Sentry = TacticsSentry.Off }, 31, 10);
        var rounds = new TacticsGearKind("rounds", "", "Ammo", .1f, 1, "") { Ammunition = new("9mm", "Ball", TacticsHarm.Normal) };
        var single = new TacticsArmsMode("single", TacticsSkill.SmallGuns, "Single", 20, TacticsSpread.Straight, 1, 1, true, 4, 0, false);
        var gun = new TacticsGearKind("gun", "", "Weapon", 4, 100, "") { Weapon = new("Pistol", 5, 9, TacticsHarm.Normal, "9mm", 4, 0, 3, [single]) };
        soldier.Hands[0] = new(10, gun) { Left = 4, Loaded = rounds };
        soldier.Pack.Add(new(11, rounds) { Count = 40 });
        var target = Stand(new(Target, new("target", "", 2, "Human", "", false, 10, isArmed ? "Aggressive" : "Dummy", false, numbers)) { HitPoints = isArmed ? 200 : new TacticsSheet("", "", 2, "", "", false, 0, "", false, numbers).MostHitPoints }, 31, 50);
        if (isArmed) (target.Hands[0], target.Ahead) = (new(13, gun) { Left = 4, Loaded = rounds }, new(0, 0, -1));
        var chest = new TacticsStore(Chest, "chest", new(50, 1, 10), lies: false) { Items = [new(12, rounds)] };
        return new(new() { Board = board, Soldiers = [soldier, target, .. others ?? []], Stores = [chest], Feelings = new(Strangers()), Brightness = brightness ?? TacticsBrightness.Daylight }, new(7));
    }

    /// <summary>The seven numbers everybody is made of, written as a file has them.</summary>
    private static TacticsAttributes Abilities(params int[] numbers)
    {
        var file = new MemoryStream();
        var writer = new BinaryWriter(file);
        writer.Write("<esh>\01\0"u8);
        writer.Write(numbers.Length);
        for (var number = 0; number < numbers.Length; number++)
        {
            var name = System.Text.Encoding.Latin1.GetBytes(TacticsAttributes.Stats[number]);
            writer.Write(name.Length);
            writer.Write(name);
            writer.Write((int)TacticsFieldKind.Whole);
            writer.Write(sizeof(int));
            writer.Write(numbers[number]);
        }
        return TacticsAttributes.Read(TacticsFields.Read(new(file.ToArray(), "abilities")));
    }

    /// <summary>A mission without anything in it, in which nobody thinks anything of anybody.</summary>
    private static TacticsMission Strangers()
    {
        var feelings = new TacticsReader(new byte[TacticsTeam.Most * TacticsTeam.Most], "feelings");
        return new(Map(), [])
        {
            Head = null!, Groups = ([], []), Zones = [], Players = [], Teams = [], Alliances = TacticsAlliances.Read(feelings), Speeches = [], Marks = [], Triggers = [], Rules = null!,
        };
    }

    private static TacticsSoldier Stand(TacticsSoldier soldier, int x, int z)
    {
        soldier.Foothold = new(x, 1, z);
        soldier.Spot = soldier.Foothold.Spot;
        return soldier;
    }

    private static TacticsMap Map()
    {
        TacticsPlacement[] tiles =
        [
            Tile(new(0, 0, 0), new(Side, 1, Side)),
            Tile(new(0, 1, Wall), new(DoorFrom, 11, Wall + 2)),
            Tile(new(DoorTo, 1, Wall), new(Side, 11, Wall + 2)),
        ];
        return new(default, new(Side, 20, Side), [], [], default, tiles, default);
    }

    private static TacticsPlacement Tile(TacticsPoint from, TacticsPoint to) => new(1, default, from, to, 0);
}
