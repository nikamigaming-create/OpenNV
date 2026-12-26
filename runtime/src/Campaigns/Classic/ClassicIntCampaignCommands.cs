namespace OpenNV.Runtime.Campaigns.Classic;

/// <summary>The part of a running program a campaign command may use.</summary>
internal sealed class ClassicIntCommandFrame(ClassicIntExpressionContext game, List<int> stack, IReadOnlyDictionary<int, int> globals,
    IReadOnlyCollection<ClassicIntWorldObject> objects, Func<int, ClassicIntWorldObject> find,
    Func<string, Exception> failure, Func<int, int, int> roll)
{
    internal ClassicIntExpressionContext Game { get; } = game;
    internal IReadOnlyCollection<ClassicIntWorldObject> Objects { get; } = objects;
    internal required ClassicIntScriptEffects Effects { get; set; }
    internal required ClassicIntTimerState Timers { get; set; }
    internal Exception Fail(string reason) => failure(reason);
    internal int Roll(int minimum, int maximum) => roll(minimum, maximum);
    internal ClassicIntWorldObject Find(int handle) => find(handle);
    internal void Push(int value) => stack.Add(value);
    internal void Push(bool value) => stack.Add(value ? 1 : 0);

    internal int Pop()
    {
        if (stack.Count == 0) throw Fail("stack-underflow");
        var value = stack[^1];
        stack.RemoveAt(stack.Count - 1);
        return value;
    }

    internal int Global(int index) => globals.TryGetValue(index, out var value) ? value : throw Fail("global-variable");
    internal bool Critter(int handle) => handle != 0 && Find(handle).Pid is { } pid && pid >> 24 == 1;
    internal bool Player(int handle) => handle == Game.DudeObject;

    internal int Stat(int handle, int stat) => Effects.Stats.TryGetValue((handle, stat), out var changed) ? changed
        : Game.CritterStats.TryGetValue((handle, stat), out var value) ? value : throw Fail($"critter-stat-{stat}");

    internal void SetStat(int handle, int stat, int value) => Effects = Effects with
    { Stats = new Dictionary<(int, int), int>(Effects.Stats) { [(handle, stat)] = value } };

    internal bool Dead(int handle) => Effects.Deaths.ContainsKey(handle) ||
        Game.CritterStates?.TryGetValue(handle, out var state) == true && (state & 1) != 0;

    internal void Kill(int handle, int animation)
    {
        if (Dead(handle)) return;
        SetStat(handle, ClassicIntScriptEffects.HitPoints, 0);
        Effects = Effects with { Deaths = new Dictionary<int, int>(Effects.Deaths) { [handle] = animation } };
    }
}

/// <summary>Skill checks, health, progress, time and travel commands of the classic script language.</summary>
internal static class ClassicIntCampaignCommands
{
    private const int CriticalFailure = 0, Failure = 1, Success = 2, CriticalSuccess = 3;
    private const int CriticalChance = 15, Threshold = 17, Resistance = 24, RadiationResistance = 31, PoisonResistance = 32;
    private const int FirstDamageType = 0, LastDamageType = 6;
    private const int BypassArmor = 0x100, WithoutAnimation = 0x200;
    private const int TicksPerDay = 864000;

    /// <returns>False when the opcode is not one of these commands.</returns>
    internal static bool Execute(ushort opcode, ClassicIntCommandFrame run)
    {
        switch (opcode)
        {
            case 0x80a1: // give_exp_points(points)
                run.Effects = run.Effects with { Experience = checked(run.Effects.Experience + run.Pop()) };
                return true;
            case 0x80a6: // get_pc_stat(stat)
                {
                    var stat = run.Pop();
                    var progress = run.Game.Progress ?? throw run.Fail("missing-player-progress");
                    var experience = checked(progress.Experience + run.Effects.Experience);
                    run.Push(stat switch
                    {
                        0 => progress.UnspentSkillPoints,
                        1 => ClassicIntPlayerProgress.Level(experience),
                        2 => experience,
                        3 => run.Global(0),
                        _ => throw run.Fail($"unsupported-player-stat-{stat}"),
                    });
                    return true;
                }
            case 0x80ab: // using_skill(critter, skill): only sneaking stays active between events
                {
                    var skill = run.Pop();
                    var handle = run.Pop();
                    run.Push(skill == 8 && run.Player(handle) && run.Game.Sneaking);
                    return true;
                }
            case 0x80ac: // roll_vs_skill(critter, skill, modifier)
                {
                    var modifier = run.Pop();
                    var skill = run.Pop();
                    var handle = run.Pop();
                    if (!run.Critter(handle))
                    {
                        run.Push(CriticalFailure);
                        return true;
                    }
                    if (run.Game.Skills?.TryGetValue((handle, skill), out var value) != true) throw run.Fail("missing-effective-skill-owner");
                    run.Push(Check(run, checked(value + modifier), run.Stat(handle, CriticalChance)));
                    return true;
                }
            case 0x80ae: // do_check(critter, stat, modifier)
                {
                    var modifier = run.Pop();
                    var stat = run.Pop();
                    var handle = run.Pop();
                    // Only the seven attributes can be rolled against.
                    if (stat is < 0 or > 6 || !run.Critter(handle))
                    {
                        run.Push(CriticalFailure);
                        return true;
                    }
                    run.Push(run.Roll(1, 10) <= run.Stat(handle, stat) + modifier ? Success : Failure);
                    return true;
                }
            case 0x80af: // is_success(roll)
                run.Push(run.Pop() is Success or CriticalSuccess);
                return true;
            case 0x80b0: // is_critical(roll)
                run.Push(run.Pop() is CriticalFailure or CriticalSuccess);
                return true;
            case 0x80b2: // mark_area_known(kind, area, state)
                {
                    var state = run.Pop();
                    var area = run.Pop();
                    var kind = run.Pop();
                    if (kind is not (0 or 1) || area < 0) throw run.Fail($"unsupported-area-mark-{kind}/{area}");
                    run.Effects = run.Effects with { Areas = [.. run.Effects.Areas, new(kind, area, state)] };
                    return true;
                }
            case 0x80be: // target_obj
                run.Push(run.Game.TargetObject);
                return true;
            case 0x80c0: // obj_being_used_with
                run.Push(run.Game.UsedItem);
                return true;
            case 0x80fa: // action_being_used
                run.Push(run.Game.UsedSkill);
                return true;
            case 0x80cb: // set_critter_stat(player, stat, increment)
                {
                    var increment = run.Pop();
                    var stat = run.Pop();
                    var handle = run.Pop();
                    if (!run.Player(handle) || stat is < 0 or > 34) throw run.Fail($"unsupported-stat-change-{stat}");
                    var changed = checked(run.Stat(handle, stat) + increment);
                    run.SetStat(handle, stat, stat < 7 ? Math.Clamp(changed, 1, 10) : changed);
                    return true;
                }
            case 0x813c: // critter_mod_skill(player, skill, points)
                {
                    var points = run.Pop();
                    var skill = run.Pop();
                    var handle = run.Pop();
                    if (!run.Player(handle) || skill is < 0 or >= 18) throw run.Fail($"unsupported-skill-change-{skill}");
                    run.Effects = run.Effects with
                    {
                        SkillPoints = new Dictionary<int, int>(run.Effects.SkillPoints)
                        { [skill] = checked(run.Effects.SkillPoints.GetValueOrDefault(skill) + points) }
                    };
                    return true;
                }
            case 0x80e8: // critter_heal(critter, amount)
                {
                    var amount = run.Pop();
                    var handle = run.Pop();
                    if (!run.Critter(handle)) throw run.Fail("healed-object-not-critter");
                    if (run.Dead(handle)) return true;
                    var health = Math.Min(run.Stat(handle, 7), checked(run.Stat(handle, ClassicIntScriptEffects.HitPoints) + amount));
                    if (health <= 0) run.Kill(handle, 0);
                    else run.SetStat(handle, ClassicIntScriptEffects.HitPoints, health);
                    return true;
                }
            case 0x80ed: // kill_critter(critter, animation)
                {
                    var animation = run.Pop();
                    var handle = run.Pop();
                    if (handle == 0) return true;
                    if (!run.Critter(handle)) throw run.Fail("killed-object-not-critter");
                    run.Kill(handle, animation);
                    return true;
                }
            case 0x80ee: // kill_critter_type(pid, animation)
                {
                    var animation = run.Pop();
                    var pid = run.Pop();
                    foreach (var target in run.Objects.Where(row => row.Pid == pid && row.Visible && run.Critter(row.Handle)).ToArray())
                        run.Kill(target.Handle, animation);
                    return true;
                }
            case 0x80ef: // critter_dmg(critter, amount, type and flags)
                {
                    var flags = run.Pop();
                    var amount = run.Pop();
                    var handle = run.Pop();
                    if (handle == 0) return true;
                    if (!run.Critter(handle)) throw run.Fail("damaged-object-not-critter");
                    var type = flags & ~(BypassArmor | WithoutAnimation);
                    if (type is < FirstDamageType or > LastDamageType) throw run.Fail($"unsupported-damage-type-{type}");
                    if (run.Dead(handle)) return true;
                    if ((flags & BypassArmor) == 0) amount = Armored(run, handle, amount, type);
                    Hurt(run, handle, amount);
                    return true;
                }
            case 0x80fc: // game_time_advance(ticks)
                {
                    var ticks = run.Pop();
                    if (ticks < 0) throw run.Fail("negative-time-advance");
                    run.Timers = run.Timers with { CurrentTick = checked(run.Timers.CurrentTick + ticks) };
                    return true;
                }
            case 0x80fd: // radiation_inc(player, amount)
            case 0x80fe: // radiation_dec(player, amount)
                {
                    var amount = run.Pop();
                    var handle = run.Pop();
                    if (!run.Player(handle)) return true;
                    Contaminate(run, handle, opcode == 0x80fd ? amount : checked(-amount), ClassicIntScriptEffects.Radiation, RadiationResistance);
                    return true;
                }
            case 0x8122: // poison(player, amount)
                {
                    var amount = run.Pop();
                    var handle = run.Pop();
                    if (!run.Player(handle)) return true;
                    Contaminate(run, handle, amount, ClassicIntScriptEffects.Poison, PoisonResistance);
                    return true;
                }
            case 0x8123: // get_poison(critter)
                {
                    var handle = run.Pop();
                    run.Push(run.Player(handle) ? run.Stat(handle, ClassicIntScriptEffects.Poison) : 0);
                    return true;
                }
            case 0x8133: // game_ui_disable
            case 0x8134: // game_ui_enable
                run.Effects = run.Effects with { InterfaceDisabled = opcode == 0x8133 };
                return true;
            case 0x8135: // game_ui_is_disabled
                run.Push(run.Effects.InterfaceDisabled ?? run.Game.InterfaceDisabled);
                return true;
            case 0x8136: // gfade_out(time)
            case 0x8137: // gfade_in(time)
                _ = run.Pop();
                run.Effects = run.Effects with { Fades = [.. run.Effects.Fades, opcode == 0x8136] };
                return true;
            case 0x814d: // jam_lock(object)
                {
                    var handle = run.Pop();
                    _ = run.Find(handle);
                    run.Effects = run.Effects with { JammedLocks = [.. run.Effects.JammedLocks, handle] };
                    return true;
                }
            case 0x8153: // terminate_combat
                run.Effects = run.Effects with { CombatEnded = true };
                return true;
            case 0x80a8: // set_map_start(x, y, elevation, rotation)
                {
                    var rotation = run.Pop();
                    var elevation = run.Pop();
                    var y = run.Pop();
                    run.Effects = run.Effects with { MapStart = new(run.Pop(), y, elevation, rotation) };
                    return true;
                }
            case 0x80e5: // wm_area_set_pos(area, x, y)
                {
                    var y = run.Pop();
                    var x = run.Pop();
                    var area = run.Pop();
                    run.Effects = run.Effects with { AreaPositions = new Dictionary<int, (int, int)>(run.Effects.AreaPositions) { [area] = (x, y) } };
                    return true;
                }
            case 0x80e6: // set_exit_grids(floor, map, elevation, tile, rotation)
                {
                    var rotation = run.Pop();
                    var tile = run.Pop();
                    var elevation = run.Pop();
                    var map = run.Pop();
                    run.Effects = run.Effects with { ExitGrids = [.. run.Effects.ExitGrids, new(run.Pop(), map, elevation, tile, rotation)] };
                    return true;
                }
            case 0x8103: // critter_rm_trait(critter, kind, trait, amount)
                {
                    var amount = run.Pop();
                    var trait = run.Pop();
                    var kind = run.Pop();
                    var handle = run.Pop();
                    if (kind != 0 || !run.Player(handle)) throw run.Fail($"unsupported-trait-removal-{kind}");
                    run.Effects = run.Effects with { Perks = new Dictionary<int, int>(run.Effects.Perks) { [trait] = run.Effects.Perks.GetValueOrDefault(trait) - amount } };
                    return true;
                }
            case 0x8107: // obj_set_light_level(object, percent, distance)
                {
                    var distance = run.Pop();
                    var intensity = run.Pop();
                    var handle = run.Pop();
                    _ = run.Find(handle);
                    run.Effects = run.Effects with { Lights = new Dictionary<int, (int, int)>(run.Effects.Lights) { [handle] = (Math.Clamp(intensity, 0, 100), distance) } };
                    return true;
                }
            case 0x8115: // play_gmovie(film)
                run.Effects = run.Effects with { Films = [.. run.Effects.Films, run.Pop()] };
                return true;
            case 0x8146: // endgame_slideshow
            case 0x8148: // endgame_movie
                run.Effects = run.Effects with { Films = [.. run.Effects.Films, opcode == 0x8146 ? ClassicIntScriptEffects.ClosingPictures : ClassicIntScriptEffects.ClosingFilm] };
                return true;
            case 0x8124: // party_add(critter)
            case 0x8125: // party_remove(critter)
                {
                    var handle = run.Pop();
                    if (!run.Critter(handle) || run.Player(handle)) throw run.Fail("party-member-not-critter");
                    run.Effects = run.Effects with { Party = new Dictionary<int, bool>(run.Effects.Party) { [handle] = opcode == 0x8124 } };
                    return true;
                }
            case 0x8129: // gdialog_mod_barter(modifier)
                run.Effects = run.Effects with { Barter = true, BarterModifier = run.Pop() };
                return true;
            case 0x814e: // gdialog_set_barter_mod(modifier)
                run.Effects = run.Effects with { BarterModifier = run.Pop() };
                return true;
            case 0x811a: // explosion(tile, elevation, damage)
                {
                    var damage = run.Pop();
                    var elevation = run.Pop();
                    var tile = run.Pop();
                    if (tile == -1) return true;
                    run.Effects = run.Effects with { Explosions = [.. run.Effects.Explosions, new(tile, elevation, run.Game.SelfObject, Math.Max(0, damage))] };
                    // The blast reaches two hexes and every wall or door on the way stops it.
                    foreach (var target in run.Objects.Where(row => row.Visible && row.Elevation == elevation && row.Tile >= 0 && run.Critter(row.Handle) &&
                        ClassicHexGrid.Distance(row.Tile, tile) <= BlastRadius).OrderBy(row => row.Handle).ToArray())
                    {
                        if (run.Dead(target.Handle) || run.Game.ActorQueries?.Sheltered(tile, target.Tile, elevation) == true) continue;
                        Hurt(run, target.Handle, Armored(run, target.Handle, run.Roll(Math.Min(1, damage), damage), ExplosionDamage));
                    }
                    return true;
                }
            case 0x812c: // inven_unwield
                run.Effects = run.Effects with { Wields = new Dictionary<int, int>(run.Effects.Wields) { [run.Game.SelfObject] = 0 } };
                return true;
            case 0x8143: // attack_setup(attacker, victim)
                {
                    var victim = run.Pop();
                    var attacker = run.Pop();
                    // Naming nobody, or a body, starts nothing.
                    if (run.Critter(attacker) && run.Critter(victim) && attacker != victim && !run.Dead(attacker) && !run.Dead(victim))
                        run.Effects = run.Effects with { Attacks = [.. run.Effects.Attacks, (attacker, victim)] };
                    return true;
                }
            case 0x8145: // use_obj_on_obj(item, target)
                {
                    var target = run.Pop();
                    var item = run.Pop();
                    if (item == 0 || target == 0) return true;
                    _ = run.Find(target);
                    if (run.Find(item).Pid is not { } pid || pid >> 24 != 0) throw run.Fail("used-object-not-item");
                    run.Effects = run.Effects with { ItemUses = [.. run.Effects.ItemUses, (item, pid, target, run.Game.SelfObject)] };
                    return true;
                }
            default:
                return false;
        }
    }

    private const int BlastRadius = 2, ExplosionDamage = 6;

    /// <summary>A percent roll with its critical band. The first campaign day has no criticals.</summary>
    internal static int Check(ClassicIntCommandFrame run, int chance, int critical)
    {
        var margin = chance - run.Roll(1, 100);
        var criticals = run.Timers.CurrentTick >= TicksPerDay;
        if (margin < 0) return criticals && run.Roll(1, 100) <= -margin / 10 ? CriticalFailure : Failure;
        return criticals && run.Roll(1, 100) <= margin / 10 + critical ? CriticalSuccess : Success;
    }

    internal static int Armored(ClassicIntCommandFrame run, int handle, int amount, int type)
    {
        var remaining = amount - run.Stat(handle, Threshold + type);
        return remaining <= 0 ? 0 : remaining - remaining * Math.Clamp(run.Stat(handle, Resistance + type), 0, 100) / 100;
    }

    internal static void Hurt(ClassicIntCommandFrame run, int handle, int amount)
    {
        if (amount < 0) throw run.Fail("negative-damage");
        if (amount == 0) return;
        run.Effects = run.Effects with { Wounds = [.. run.Effects.Wounds, (handle, run.Game.SelfObject, amount)] };
        var health = run.Stat(handle, ClassicIntScriptEffects.HitPoints) - amount;
        if (health <= 0) run.Kill(handle, 0);
        else run.SetStat(handle, ClassicIntScriptEffects.HitPoints, health);
    }

    private static void Contaminate(ClassicIntCommandFrame run, int handle, int amount, int stat, int resistance)
    {
        if (amount > 0) amount -= amount * Math.Clamp(run.Stat(handle, resistance), 0, 100) / 100;
        run.SetStat(handle, stat, Math.Max(0, checked(run.Stat(handle, stat) + amount)));
    }
}
