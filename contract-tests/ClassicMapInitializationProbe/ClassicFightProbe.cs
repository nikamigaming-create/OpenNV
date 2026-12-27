using System.Text.Json;
using OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>Fights in the made-up game, played with the player's own commands.</summary>
internal static class ClassicFightProbe
{
    private const int Start = 20100, Caliber = 4;

    internal static void Run()
    {
        Charges();
        UnnamedRounds();
        Death();
        Console.WriteLine("OPENNV_CLASSIC_FIGHT_PASS charges=true unnamedRounds=true saves=true death=true");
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
            player.Doors.Advance(tick);
            player.ActorMotion.Advance(tick);
            player.Animations.Advance(tick);
            player.Combat.AdvanceAction(tick);
        }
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
