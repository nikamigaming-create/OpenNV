using OpenNV.Runtime.Campaigns.Tactics.Play;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.TacticsPlayProbe;

/// <summary>Two rooms with a door between them. A soldier stands in one, and a target with nothing to defend itself in the other.</summary>
internal static class SmallRoom
{
    internal const int Side = 60, Wall = 30, DoorFrom = 28, DoorTo = 34, Soldier = 1, Target = 2, Door = 3, Chest = 4, Bystander = 5;

    internal static void Run()
    {
        WalksThroughTheDoor();
        StaysOutWhenItIsLocked();
        GetsToNobodyWithPeopleAllAround();
        ShootsTheTarget();
        SearchesTheChest();
        LoadsAndUnloadsByHand();
        ChoosesRoundsForABurst();
        CarriesNoMoreThanTheyCan();
        SplitsAHeap();
        BartersOnlyForEnough();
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
        ReadsWaypointNumbers();
        StandsBesideTheWall();
        FitsTheActor();
        FixtureTests.Run(Strangers());
    }

    private static void FitsTheActor()
    {
        var small = TacticsBearing.Of(TacticsStance.Stand, 2);
        var big = TacticsBearing.Of(TacticsStance.Stand, 10);
        Check.That(small.Height == 2 && small.EyeHeight is > 0 and < 2, "small creatures see from below their own height");
        Check.That(big.Height == 10 && big.EyeHeight is > 8 and < 10, "tall actors can see over a human");
        Check.That(TacticsBearing.Of(TacticsStance.Prone, 2).Height == 2, "going prone never makes a small creature taller");
        Check.That(TacticsBearing.Of(TacticsStance.Crouch, null) == TacticsBearing.Of(TacticsStance.Crouch), "an unspecified height uses the usual stance");
    }

    private static void StandsBesideTheWall()
    {
        var board = Begin(locked: false, isArmed: false).Board;
        var height = TacticsBearing.Of(TacticsStance.Stand).Height;
        var place = new TacticsFoothold(12, 2, 15);
        var body = TacticsBoard.Body(place, height);
        Check.That(body.From + body.To == place.Spot * 2 + new TacticsSpot(0, height, 0), "body centred on feet");
        var left = new TacticsBox(new(8, 2, 14), new(11, 6, 16));
        var right = new TacticsBox(new(13, 2, 14), new(16, 6, 16));
        Check.That(!body.Touches(left) && !body.Touches(right), "both sides of a passage have the same clearance");
        Check.That(TacticsBoard.Body(place with { X = 13 }, height).Touches(right), "a step into solid scenery is obstructed");
        Check.That(board.TryStand(12, Wall - 1, 1, height, out _) && board.TryStand(12, Wall + 3, 1, height, out _),
            "feet can stand one unit away from either face of the wall");
        Check.That(!board.TryStand(12, Wall, 1, height, out _) && !board.TryStand(12, Wall + 2, 1, height, out _),
            "neither face of the wall permits a foot inside it");
    }

    private static void ReadsWaypointNumbers()
    {
        Check.That(TacticsMuster.Numbers("2.0, 0; -1.00 14").SequenceEqual([2, 0, 14]), "a waypoint can be written as a decimal whole number");
        Check.That(TacticsMuster.Numbers(null).Length == 0, "a missing waypoint list ends the way");
        try
        {
            TacticsMuster.Numbers("2.5");
            throw new InvalidOperationException("A fractional waypoint must not silently go to another post.");
        }
        catch (OverflowException) { }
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
        play.Growth.TakeBack(soldier, TacticsSkill.SmallGuns);
        Check.That(soldier.Sheet.Skill(TacticsSkill.SmallGuns) == percent && soldier.Sheet.SkillPoints == 15, "taking back an improvement refunds the original price and restores the skill");
        Check.That(play.Growth.Improve(soldier, TacticsSkill.SmallGuns) && soldier.Sheet.SkillPoints == 14, "the refunded point can be spent again");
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

    private static void GetsToNobodyWithPeopleAllAround()
    {
        const int Away = 6, Apart = 3;
        var numbers = Abilities(5, 5, 5, 5, 5, 5, 5);
        var ring = new List<TacticsSoldier>();
        for (var x = -Away; x <= Away; x += Apart)
            for (var z = -Away; z <= Away; z += Apart)
                if (Math.Max(Math.Abs(x), Math.Abs(z)) == Away)
                    ring.Add(Stand(new(100 + ring.Count, new("friend", "", 2, "Human", "", false, 0, "Dummy", false, numbers)) { HitPoints = 10 }, 31 + x, 48 + z));
        var play = Begin(locked: false, others: [.. ring]);
        var (soldier, middle) = (play.Soldier(Soldier)!, new TacticsSpot(31, 1, 48));
        Check.That(!play.Legs.Send(soldier, middle, 2, runs: false), "nobody gets to somebody who has people all around");
        ring[^1].IsAway = true;
        Check.That(play.Legs.Send(soldier, middle, 2, runs: false), "they do as soon as one of those steps aside");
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
        Check.That(unseen == 1 && seen > unseen && seen < open, $"a dim target is harder to hit until the minimum chance: {open}, {seen}, {unseen}");
        // Repeat with enough accuracy to measure the full penalty before the one-percent floor.
        soldier.Stance = dark.Soldier(Soldier)!.Stance = TacticsStance.Prone;
        var steady = play.Fight.ChanceToHit(soldier, target);
        var shaded = dark.Fight.ChanceToHit(dark.Soldier(Soldier)!, dark.Soldier(Target)!);
        Check.That(steady - shaded == 40 && shaded > 1, $"a shot in darkness costs forty points: {steady}, {shaded}");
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

    private static void ChoosesRoundsForABurst()
    {
        var play = Begin(locked: false);
        var soldier = play.Soldier(Soldier)!;
        var kind = soldier.Weapon!.Kind;
        var single = kind.Weapon!.Modes[0];
        var burst = single with { Name = "burst", Rounds = 3 };
        var gun = new TacticsGear(10, kind with { Weapon = kind.Weapon with { Modes = [single, burst] } }) { Mode = 1 };
        soldier.Hands[0] = gun;
        var ball = soldier.Pack.Single();
        var other = ball.Kind with { Name = "AP rounds", Ammunition = ball.Kind.Ammunition! with { Variant = "AP" } };
        var one = new TacticsGear(15, other);
        soldier.Pack.Insert(0, one);
        soldier.ActionPoints = 6;
        Check.That(TacticsFight.IsOfUse(soldier, gun) && play.Fight.Reload(soldier), "the later heap can supply a burst");
        Check.That(gun.Loaded == ball.Kind && gun.Left == 4 && ball.Count == 36 && one.Count == 1 && soldier.ActionPoints == 4, "the burst uses the full heap and spends one reload");
        gun.Left = 0;
        gun.Loaded = null;
        play.Fight.LoadFromPack(soldier, gun);
        Check.That(gun.Loaded == ball.Kind && gun.Left == 4 && ball.Count == 32, "automatic loading respects the selected mode too");
        gun.Left = 0;
        gun.Loaded = null;
        soldier.Pack.Remove(ball);
        Check.That(!TacticsFight.IsOfUse(soldier, gun) && play.Fight.Reload(soldier) && gun.Left == 1 && gun.Loaded == other,
            "a manual partial reload is possible without promising a burst");
        soldier.Pack.Add(ball);
        Check.That(!TacticsFight.IsOfUse(soldier, gun) && !play.Fight.Reload(soldier) && gun.Left == 1 && ball.Count == 32, "a magazine never mixes variants");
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

    private static void LoadsAndUnloadsByHand()
    {
        var play = Begin(locked: false);
        var soldier = play.Soldier(Soldier)!;
        var (gun, rounds) = (soldier.Hands[0]!, soldier.Pack[0]);
        var (hand, pack) = (new TacticsHandShelf(play, soldier, 0), new TacticsPackShelf(play, soldier));
        gun.Left = 1;
        Check.That(hand.WhyNot(rounds, rounds.Count, pack) is null, "rounds that fit can be laid on the gun");
        pack.Remove(rounds);
        hand.Put(rounds);
        Check.That(gun.Left == 4 && soldier.Pack.Single().Count == 37, "the gun takes three, and the others stay in the pack");
        Check.That(new TacticsArmourShelf(soldier).WhyNot(gun, 1, hand) == TacticsRefusal.NotNow, "nobody wears a gun");
        hand.Remove(gun);
        pack.Put(gun);
        Check.That(soldier.Hands[0] is null && soldier.Pack.Contains(gun), "what was in the hand is in the pack now");
    }

    private static void CarriesNoMoreThanTheyCan()
    {
        var play = Begin(locked: false);
        var soldier = play.Soldier(Soldier)!;
        var chest = new TacticsHeapShelf(play.Store(Chest)!.Items);
        var pack = new TacticsPackShelf(play, soldier);
        var rounds = chest.Things[0];
        rounds.Count = 10000;
        Check.That(pack.WhyNot(rounds, rounds.Count, chest) == TacticsRefusal.TooHeavy, "a ton of rounds is too heavy");
        Check.That(pack.WhyNot(rounds, 10, chest) is null, "ten of them are not");
        Check.That(new TacticsPackShelf(play, play.Soldier(Target)!).WhyNot(soldier.Pack[0], 1, pack) == TacticsRefusal.TooFar, "nobody hands anything through a wall");
    }

    private static void SplitsAHeap()
    {
        var play = Begin(locked: false);
        var heap = play.Soldier(Soldier)!.Pack[0];
        var part = play.Split(heap, 15);
        Check.That(heap.Count == 25 && part.Count == 15 && part.IsLike(heap) && part != heap, "a heap of forty is one of twenty five and one of fifteen now");
    }

    private static void BartersOnlyForEnough()
    {
        var play = Begin(locked: false);
        var (buyer, trader) = (play.Soldier(Soldier)!, play.Soldier(Target)!);
        var coin = new TacticsGearKind("coin", "", "Money", 0, 1, "");
        trader.Pack.Add(new(20, coin) { Count = 500 });
        var trade = new TacticsTrade(play, buyer, trader, coin);
        void Lay(TacticsShelf from, TacticsShelf on, TacticsGear gear)
        {
            from.Remove(gear);
            on.Put(gear);
        }
        var (own, theirs) = (new TacticsPackShelf(play, buyer) { Owner = buyer }, new TacticsPackShelf(play, trader) { Owner = trader });
        var coins = trader.Pack[0];
        Check.That(own.WhyNot(coins, 1, theirs) is not null && trade.GivenShelf.WhyNot(coins, 1, theirs) is not null, "nobody takes what is still the trader's");
        Lay(theirs, trade.WantedShelf, coins);
        Check.That(trade.Price == 500 && !trade.Offer() && buyer.Pack.Count == 1, "five hundred coins are not to be had for nothing");
        trade.Clear();
        Check.That(trader.Pack.Single().Count == 500 && trade.Wanted.Count == 0, "and go back to whom they belong");
        Lay(own, trade.GivenShelf, buyer.Pack[0]);
        var few = play.Split(trader.Pack[0], trade.Worth);
        trade.WantedShelf.Put(few);
        Check.That(trade.Worth > 0 && trade.Offer(), "the trader takes what is worth as much");
        Check.That(buyer.Pack.Single() == few && trader.Pack.Any(gear => gear.Kind.Name == "rounds") && trade.Given.Count == 0, "and the things change hands");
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
    internal static TacticsAttributes Abilities(params int[] numbers)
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
            Head = null!,
            Groups = ([], []),
            Zones = [],
            Players = [],
            Teams = [],
            Alliances = TacticsAlliances.Read(feelings),
            Speeches = [],
            Marks = [],
            Triggers = [],
            Rules = null!,
        };
    }

    private static TacticsSoldier Stand(TacticsSoldier soldier, int x, int z)
    {
        soldier.Foothold = new(x, 1, z);
        soldier.Spot = soldier.Foothold.Spot;
        return soldier;
    }

    internal static TacticsMap Map()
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
