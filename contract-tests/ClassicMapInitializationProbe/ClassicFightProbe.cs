using System.Text.Json;
using OpenNV.Runtime.Campaigns.Classic;
using OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>Fights in the made-up game, played with the player's own commands.</summary>
internal static class ClassicFightProbe
{
    private const int Start = 20100, Caliber = 4;

    internal static void Run()
    {
        Charges();
        UnnamedRounds();
        MismatchedRounds();
        CalledOff(ClassicInventedGame.Peacemaker, striking: false);
        CalledOff(ClassicInventedGame.Yielding, striking: true);
        BlowsAndBlasts();
        Traps();
        Tripwires();
        CalledOffWalk();
        EdgeOfTheMap();
        LargeCreatures();
        Armor();
        Death();
        Console.WriteLine("OPENNV_CLASSIC_FIGHT_PASS charges=true unnamedRounds=true mismatchedRounds=true calledOff=true damageType=true blast=true trap=true tripwire=true calledOffWalk=true edge=true large=true armor=true saves=true death=true");
    }

    // A creature's fiery breath has a magazine and no ammunition: nothing to look up, load or take out.
    private static void Charges()
    {
        const int charges = 4;
        var game = new ClassicInventedGame();
        var breath = game.AddGun(0, -1, charges, damage: 1);
        var beast = game.AddCreature(hitPoints: 60, skill: 200);
        game.Place(beast, Start + 5, team: 1, hitPoints: 60, breath, charges);
        var player = game.Begin(Start, out var restore);
        var foe = player.Level.Objects.TopLevelObjects.Single().Serial;
        player.Combat.RequestAttack(foe + 1, ClassicFighter.Player);
        Settle(player);
        var left = Held(player, foe).Object.InstanceValues[0];
        if (left == charges) throw new InvalidOperationException("The beast never breathed fire.");
        player = Reloaded(player, restore);
        if (Held(player, foe).Object.InstanceValues[0] != left) throw new InvalidOperationException("A reload changed the charges left.");
        var mine = player.Inventory.Give(breath, 1);
        if (Refusal(() => player.Inventory.Reload(mine)) is null || Refusal(() => player.Inventory.Unload(mine)) is null)
            throw new InvalidOperationException("Ammunition went into a weapon that takes none.");
    }

    // A map may leave the kind of rounds in a gun unsaid. They are then the kind its prototype names.
    private static void UnnamedRounds()
    {
        var game = new ClassicInventedGame();
        var rounds = game.AddAmmunition(Caliber, pack: 10);
        var gun = game.AddGun(Caliber, rounds, capacity: 6, damage: 1);
        var guard = game.AddCreature(hitPoints: 60, skill: 200);
        game.Place(guard, Start + 5, team: 1, hitPoints: 60, gun, rounds: 6);
        var player = game.Begin(Start, out var restore);
        var foe = player.Level.Objects.TopLevelObjects.Single().Serial;
        player.Combat.RequestAttack(foe + 1, ClassicFighter.Player);
        Settle(player);
        if (Held(player, foe).Object.InstanceValues is not [< 6, var kind] || kind != rounds)
            throw new InvalidOperationException("The guard's shots were not taken from the rounds its gun holds.");
        Reloaded(player, restore);
    }

    // A map may hand out a gun with rounds of another caliber in it. Those are fired, and nothing like them goes in after.
    private static void MismatchedRounds()
    {
        var game = new ClassicInventedGame();
        var rounds = game.AddAmmunition(Caliber, pack: 10);
        var others = game.AddAmmunition(Caliber + 1, pack: 10);
        var gun = game.AddGun(Caliber, rounds, capacity: 6, damage: 1);
        var guard = game.AddCreature(hitPoints: 60, skill: 200);
        game.Place(guard, Start + 5, team: 1, hitPoints: 60, gun, rounds: 6, loaded: others);
        var player = game.Begin(Start, out var restore);
        var foe = player.Level.Objects.TopLevelObjects.Single().Serial;
        player.Combat.RequestAttack(foe + 1, ClassicFighter.Player);
        Settle(player);
        if (Held(player, foe).Object.InstanceValues is not [< 6, var kind] || kind != others)
            throw new InvalidOperationException("The guard did not fire the rounds that came in its gun.");
        Reloaded(player, restore);
        var mine = player.Inventory.Give(gun, 1);
        var wrong = player.Inventory.Give(others, 10);
        if (Refusal(() => player.Inventory.Reload(mine, wrong)) is null) throw new InvalidOperationException("Rounds of another caliber went into a gun.");
    }

    // A character's own program may end the fight, when its turn comes or when it is hurt.
    private static void CalledOff(int program, bool striking)
    {
        var game = new ClassicInventedGame();
        var guard = game.AddCreature(hitPoints: 60, skill: 200);
        game.Place(guard, Start + 1, team: 1, hitPoints: 60, program: program);
        var player = game.Begin(Start, out var restore);
        var foe = player.Level.Objects.TopLevelObjects.Single().Serial;
        player.Combat.RequestAttack(foe + 1, ClassicFighter.Player);
        Settle(player);
        for (var deed = 0; deed < 40 && player.Combat.Phase == ClassicCombatPhase.PlayerTurn; deed++)
        {
            if (!striking || player.Combat.RequestPlayerAttack(foe) is not null) player.Combat.EndTurn();
            Settle(player);
        }
        if (player.Combat.Active != false || player.Combat.Members.Count != 0 || !player.Combat.IsLivingTarget(foe))
            throw new InvalidOperationException("A fight went on after it was called off.");
        Reloaded(player, restore);
    }

    // Whoever is hurt can ask what did it: the weapon of a blow, or an explosion. A blast hurts once.
    private static void BlowsAndBlasts()
    {
        const int laser = 1, explosion = 6, health = 60;
        var fight = new ClassicInventedGame();
        var rounds = fight.AddAmmunition(Caliber, pack: 10);
        var gun = fight.AddGun(Caliber, rounds, capacity: 6, damage: 1, damageType: laser);
        fight.Place(fight.AddCreature(health, skill: 200), Start + 5, team: 1, health, program: ClassicInventedGame.Witness);
        var player = fight.Begin(Start, out _);
        var foe = player.Level.Objects.TopLevelObjects.Single().Serial;
        player.Inventory.Give(gun, 1);
        player.Inventory.Give(rounds, 10);
        var held = player.Inventory.Carried.First(row => row.Object.Pid == gun).Id;
        player.Inventory.Equip(held, "right");
        if (player.Inventory.Held!.Object.InstanceValues[0] == 0) player.Inventory.Reload(held);
        player.Combat.RequestPlayerAttack(foe);
        for (var turn = 0; turn < 60 && !player.Dead && player.Combat.HitPointsOf(foe + 1) == health; turn++)
        {
            Settle(player);
            if (player.Combat.Phase == ClassicCombatPhase.PlayerTurn && player.Combat.RequestPlayerAttack(foe) is not null) player.Combat.EndTurn();
        }
        Settle(player);
        if (player.Doors.Globals.GetValueOrDefault(ClassicInventedGame.Seen) != laser) throw new InvalidOperationException("Nobody could tell what a weapon hurt them with.");

        var blast = new ClassicInventedGame();
        blast.Place(blast.AddCreature(health, skill: 0), Start + 20, team: 1, health, program: ClassicInventedGame.Bomber);
        player = blast.Begin(Start, out _);
        Idle(player);
        var bomber = player.Level.Objects.TopLevelObjects.Single().Serial;
        if (player.Combat.HitPointsOf(bomber + 1) != health - 1) throw new InvalidOperationException("A blast of one point did not hurt by one point.");
        if (player.Doors.Globals.GetValueOrDefault(ClassicInventedGame.Seen) != explosion) throw new InvalidOperationException("Nobody could tell that a blast hurt them.");
    }

    // A trap leaves the thing it shoots on the map and turns it to face its victim.
    private static void Traps()
    {
        var game = new ClassicInventedGame();
        game.Place(game.AddCreature(hitPoints: 60, skill: 0), Start + 20, team: 1, hitPoints: 60, program: ClassicInventedGame.Trapper);
        var player = game.Begin(Start, out _);
        Idle(player);
        if (player.Doors.Failures.Concat(player.Actors.Failures).FirstOrDefault() is { } fault) throw new InvalidOperationException("A trap failed: " + fault);
        if (player.Level.Objects.TopLevelObjects.SingleOrDefault(row => row.Pid == ClassicInventedGame.Marker) is not { Rotation: 3 }) throw new InvalidOperationException("The thing a trap left does not face its victim.");
    }

    // A tripwire that takes the controls away has to hear its own timer to give them back, also after a save in between.
    private static void Tripwires()
    {
        const int moment = 2;
        var game = new ClassicInventedGame();
        game.Trip(Start + 1);
        var player = game.Begin(Start, out var restore);
        Idle(player);
        player.RequestMove(Start + 1);
        for (var step = 0; step < moment && player.Tile == Start; step++) player.Advance(1);
        if (player.Spatial.Failures.FirstOrDefault() is { } fault) throw new InvalidOperationException("A tripwire failed: " + fault);
        if (!player.Progress.InterfaceDisabled) throw new InvalidOperationException("A tripwire did not take the controls away.");
        var restored = Reloaded(player, restore);
        foreach (var waiting in new[] { player, restored })
        {
            Idle(waiting);
            if (waiting.Progress.InterfaceDisabled) throw new InvalidOperationException("A tripwire never gave the controls back.");
        }
    }

    // Somebody whose way was blocked, and who then gave up, comes back from a save like anybody else.
    private static void CalledOffWalk()
    {
        const int home = Start + 20, wall = home + 1, begin = 1, end = 3, clear = 2;
        var game = new ClassicInventedGame();
        game.Place(game.AddCreature(hitPoints: 60, skill: 0), home, team: 1, hitPoints: 60);
        game.Block(wall);
        var player = game.Begin(Start, out var restore);
        var walker = player.Level.Objects.TopLevelObjects.First(row => row.Prototype.ObjectType == 1).Serial + 1;
        player.ActorMotion.Prepare([new(walker, home, wall, 0) { PriorAnimationCommands = 1 }], [new(begin, 1), new(end, 0)])();
        if (!player.ActorMotion.ObstacleContacts.Any()) throw new InvalidOperationException("A wall did not stop a walk.");
        player.ActorMotion.Prepare([], [new(clear, walker)])();
        Reloaded(player, restore);
    }

    // Nobody leaves the map in the middle of a fight. Whoever stands on its edge leaves once the fight is over, also after a save in between.
    private static void EdgeOfTheMap()
    {
        const int edge = Start + 1, arrival = Start + 40;
        var game = new ClassicInventedGame();
        game.Place(game.AddCreature(hitPoints: 60, skill: 0), Start + 5, team: 1, hitPoints: 60, program: ClassicInventedGame.Peacemaker);
        game.Edge(edge, arrival);
        var player = game.Begin(Start, out var restore);
        player.Combat.RequestAttack(ClassicFighter.Player, player.Level.Objects.TopLevelObjects.First(row => row.Prototype.ObjectType == 1).Serial + 1);
        Settle(player);
        player.RequestMove(edge);
        for (var step = 0; step < 5 && player.Tile == Start; step++) player.Advance(1);
        if (player.Tile != edge || player.Combat.Phase != ClassicCombatPhase.PlayerTurn) throw new InvalidOperationException("The player never reached the edge in the fight.");
        foreach (var fighter in new[] { player, Reloaded(player, restore) })
        {
            if (fighter.ExitAtPlayer(out var outside) is not null || outside || fighter.FreeToLeave()) throw new InvalidOperationException("The player left in the middle of a fight.");
            fighter.Combat.EndTurn();
            Settle(fighter);
            if (fighter.Combat.Active != false) throw new InvalidOperationException("The fight at the edge never ended.");
            if (!fighter.FreeToLeave() || fighter.FreeToLeave() || fighter.ExitAtPlayer(out _) is not { Tile: arrival }) throw new InvalidOperationException("The player was not let out after the fight.");
        }
    }

    // Something large takes up the hexes around it. From beside those it can be touched, and it reaches as far itself.
    private static void LargeCreatures()
    {
        const int health = 60;
        var game = new ClassicInventedGame();
        game.Place(game.AddCreature(health, skill: 200), Start + 8, team: 1, health, large: true);
        var player = game.Begin(Start, out _);
        var beast = player.Level.Objects.TopLevelObjects.Single();
        var beside = player.ActorMotion.Beside(beast).Where(player.Walkable.Contains).ToArray();
        if (beside.Length != 12 || beside.Any(tile => player.ActorMotion.Apart(tile, beast) != 1))
            throw new InvalidOperationException("Nobody can stand beside something large.");
        var strength = player.HitPoints;
        player.Combat.RequestAttack(beast.Serial + 1, ClassicFighter.Player);
        for (var turn = 0; turn < 40 && !player.Dead && (player.HitPoints == strength || player.Combat.HitPointsOf(beast.Serial + 1) == health); turn++)
        {
            Settle(player);
            if (player.Combat.Phase == ClassicCombatPhase.PlayerTurn && player.Combat.RequestPlayerAttack(beast.Serial) is not null && player.Combat.Phase == ClassicCombatPhase.PlayerTurn) player.Combat.EndTurn();
        }
        if (player.HitPoints == strength) throw new InvalidOperationException("Something large never came close enough to bite.");
        if (player.Combat.HitPointsOf(beast.Serial + 1) == health) throw new InvalidOperationException("A fist never reached something large.");
    }

    // Whoever puts on armor looks like it says, and still does after a reload.
    private static void Armor()
    {
        var game = new ClassicInventedGame();
        var suit = game.AddArmor();
        var player = game.Begin(Start, out var restore);
        player.Inventory.Equip(player.Inventory.Give(suit, 1), "armor");
        foreach (var wearer in new[] { player, Reloaded(player, restore) })
        {
            var drawn = new ClassicPlayerAnimation(path => wearer.Catalog.Read(path, out _), female: false, wearer.Choice.Campaign, wearer.Inventory).IdlePath;
            if (drawn != ClassicInventedGame.SuitArt) throw new InvalidOperationException($"Armor is drawn as {drawn}.");
        }
    }

    // A lost fight leaves the last save alone, however the player gets out of it.
    private static void Death()
    {
        var game = new ClassicInventedGame();
        var rounds = game.AddAmmunition(Caliber, pack: 10);
        var gun = game.AddGun(Caliber, rounds, capacity: 6, damage: 500);
        var guard = game.AddCreature(hitPoints: 60, skill: 200);
        game.Place(guard, Start + 5, team: 1, hitPoints: 60, gun, rounds: 6);
        var player = game.Begin(Start, out var restore);
        var path = Path.Combine(Path.GetTempPath(), "opennv-fight-probe-" + Guid.NewGuid().ToString("N") + ".json");
        try
        {
            player.Save(path);
            player.Combat.RequestAttack(player.Level.Objects.TopLevelObjects.Single().Serial + 1, ClassicFighter.Player);
            for (var turn = 0; turn < 40 && !player.Dead; turn++)
            {
                Settle(player);
                if (player.Combat.Phase == ClassicCombatPhase.PlayerTurn) player.Combat.EndTurn();
            }
            if (!player.Dead || player.HitPoints != 0) throw new InvalidOperationException("The player outlived a deadly fight.");
            if (Refusal(() => player.Save(path)) is null) throw new InvalidOperationException("A dead player was saved over the last game.");
            if (restore(path) is not { Dead: false, HitPoints: > 0 }) throw new InvalidOperationException("The last game did not outlive the player.");
        }
        finally { File.Delete(path); }
    }

    private static ClassicInventoryEntry Held(ClassicPlayerSession player, int serial) =>
        player.Inventory.ResidentHeld(serial) ?? throw new InvalidOperationException("The weapon is gone.");

    /// <summary>Lets time pass until the player may act again.</summary>
    private static void Settle(ClassicPlayerSession player)
    {
        const double tick = .1;
        for (var ticks = 0; ticks == 0 || player.Combat.Phase is ClassicCombatPhase.AttackPending or ClassicCombatPhase.ActorTurn; ticks++)
        {
            if (ticks > 5000) throw new InvalidOperationException("A turn never ended.");
            Pass(player, tick);
        }
    }

    /// <summary>Lets a few quiet seconds go by.</summary>
    private static void Idle(ClassicPlayerSession player)
    {
        for (var tick = 0; tick < 30; tick++) Pass(player, .1);
    }

    private static void Pass(ClassicPlayerSession player, double seconds)
    {
        player.Doors.Advance(seconds);
        player.ActorMotion.Advance(seconds);
        player.Animations.Advance(seconds);
        player.Combat.AdvanceAction(seconds);
    }

    private static ClassicPlayerSession Reloaded(ClassicPlayerSession player, Func<string, ClassicPlayerSession> restore)
    {
        var path = Path.Combine(Path.GetTempPath(), "opennv-fight-probe-" + Guid.NewGuid().ToString("N") + ".json");
        try
        {
            player.Save(path);
            var restored = restore(path);
            if (JsonSerializer.Serialize(restored.Combat.Save()) != JsonSerializer.Serialize(player.Combat.Save())) throw new InvalidOperationException("A reloaded fight is different.");
            return restored;
        }
        finally { File.Delete(path); }
    }

    private static string? Refusal(Action action)
    {
        try { action(); }
        catch (InvalidOperationException error) { return error.Message; }
        return null;
    }
}
