using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Play;

/// <summary>Everything people do with their hands besides fighting: doors, chests, switches, locks and wounds. They walk up to it first.</summary>
internal sealed class TacticsHandwork(TacticsPlay play, TacticsLegs legs)
{
    private const float ReachMetres = 2;
    internal const int Points = 3;
    private const int EachStat = 2;
    // Whatever one does, one time in twenty goes wrong.
    private const int BestChance = 95;
    // Fallout 2 heals this much with first aid and with a doctor's skill.
    private static readonly (int Least, int Most) FirstAid = (1, 5), Doctor = (4, 10), EachHealer = (4, 10);

    internal void Do(TacticsSoldier soldier, TacticsTask work)
    {
        if (SpotOf(work) is not { } spot)
        {
            soldier.Task = null;
            return;
        }
        if (soldier.Spot.MetresTo(spot) > ReachMetres)
        {
            legs.Send(soldier, spot, ReachMetres / TacticsPoint.Metres, runs: false, work);
            return;
        }
        soldier.Face(spot);
        var cost = Cost(soldier, work);
        if (soldier.ActionPoints < cost) return;
        soldier.ActionPoints -= cost;
        soldier.Task = null;
        switch (work)
        {
            case TacticsUseGate use: Turn(soldier, play.Gate(use.Gate)!); break;
            case TacticsSearch search: Search(soldier, search.Slot); break;
            case TacticsTalk talk: Talk(soldier, play.Soldier(talk.Slot)!); break;
            case TacticsThrowSwitch thrown: Throw(soldier, play.Thing(thrown.Slot)!); break;
            case TacticsUseSkill skill: UseSkill(soldier, skill); break;
            default: throw new InvalidOperationException($"Nobody knows how to do {work.GetType().Name}.");
        }
    }

    private static int Cost(TacticsSoldier soldier, TacticsTask work) => work switch
    {
        TacticsTalk => 0,
        TacticsUseSkill { Skill: TacticsSkill.FirstAid or TacticsSkill.Doctor } => Math.Max(1, Points - EachStat * soldier.Sheet.Rank("stat")),
        _ => Points,
    };

    /// <summary>Where the work is done. Null when what it is done to is gone.</summary>
    internal TacticsSpot? SpotOf(TacticsTask work) => work switch
    {
        TacticsUseGate use => play.Gate(use.Gate) is { } gate ? Foot(gate) : null,
        TacticsSearch search => SpotOf(search.Slot),
        TacticsTalk talk => play.Soldier(talk.Slot) is { IsHere: true } other ? other.Spot : null,
        TacticsThrowSwitch thrown => play.Thing(thrown.Slot) is { Lever: not null } thing ? thing.Spot : null,
        TacticsUseSkill skill => play.Gate(skill.Slot) is { } gate ? Foot(gate) : SpotOf(skill.Slot),
        _ => null,
    };

    private TacticsSpot? SpotOf(int slot) => play.Soldier(slot)?.Spot ?? play.Store(slot)?.Spot;

    private static TacticsSpot Foot(TacticsGate gate)
    {
        var middle = (gate.Box.From + gate.Box.To) * .5f;
        return middle with { Y = gate.Box.From.Y };
    }

    private void Turn(TacticsSoldier soldier, TacticsGate gate)
    {
        if (gate.IsLocked && !TacticsLegs.HasKey(soldier, gate))
        {
            play.Tell(new TacticsRefused(soldier.Slot, TacticsRefusal.Locked));
            return;
        }
        // Nobody shuts a door on somebody.
        if (gate.IsOpen && play.Soldiers.Any(other => other.IsHere && other.Body.Touches(gate.Box))) return;
        (gate.IsLocked, gate.IsOpen) = (false, !gate.IsOpen);
        play.Tell(new TacticsGateMoved(gate.Slot, gate.IsOpen));
    }

    private void Search(TacticsSoldier soldier, int slot)
    {
        if (play.Store(slot) is { } store)
        {
            if (store.IsLocked && !HasKey(soldier, store.Tag))
            {
                play.Tell(new TacticsRefused(soldier.Slot, TacticsRefusal.Locked));
                return;
            }
            (store.IsLocked, store.IsOpen) = (false, true);
            if (store.Lies)
            {
                foreach (var item in store.Items.ToArray()) Take(soldier, store.Items, item);
                play.Clear(store);
            }
        }
        else if (play.Soldier(slot) is not { IsDead: true })
        {
            return;
        }
        play.Tell(new TacticsSearched(soldier.Slot, slot));
        play.Story.OpenScreen("Loot", play.Store(slot)?.Tag ?? play.Soldier(slot)?.Sheet.Tag ?? "", play.Seconds);
    }

    private void Talk(TacticsSoldier soldier, TacticsSoldier other)
    {
        other.Face(soldier.Spot);
        play.Tell(new TacticsTalked(soldier.Slot, other.Slot));
        if (other.SaysWhenAsked is { } speech && play.Speak(other, speech) is { } window) play.Story.Open(window);
    }

    private void Throw(TacticsSoldier soldier, TacticsThing thing)
    {
        var lever = thing.Lever!;
        if (lever.KeyTag.Length > 0 && !soldier.Carried.Any(item => item.Kind.Tag.Equals(lever.KeyTag, StringComparison.OrdinalIgnoreCase)))
        {
            play.Tell(new TacticsRefused(soldier.Slot, TacticsRefusal.Locked));
            return;
        }
        if (lever.Difficulty is { } difficulty)
        {
            var worked = play.Dice.Hits(Math.Clamp(soldier.Sheet.Skill(TacticsSkill.Science) - difficulty, 0, BestChance));
            play.Tell(new TacticsSkillUsed(soldier.Slot, TacticsSkill.Science, thing.Slot, worked));
            if (!worked) return;
        }
        thing.IsOn = !thing.IsOn;
        play.Tell(new TacticsSwitched(thing.Slot, thing.IsOn));
    }

    private static bool HasKey(TacticsSoldier soldier, string tag) =>
        tag.Length > 0 && soldier.Carried.Any(item => item.Kind.Entity == "Keys" && item.Kind.Tag == tag);

    /// <summary>Moves a thing out of a chest or from a body into somebody's pack, unless it is too heavy for them.</summary>
    internal bool Take(TacticsSoldier soldier, List<TacticsGear> from, TacticsGear item)
    {
        if (soldier.Weight + item.Weight > soldier.MostWeight)
        {
            play.Tell(new TacticsRefused(soldier.Slot, TacticsRefusal.TooHeavy));
            return false;
        }
        from.Remove(item);
        soldier.Stow(item);
        return true;
    }

    /// <summary>Puts something from the pack into the hand somebody uses, or a piece of armour on. What was there goes into the pack.</summary>
    internal static void Equip(TacticsSoldier soldier, TacticsGear gear)
    {
        if (!soldier.Pack.Remove(gear)) return;
        var before = gear.Kind.Armour is null ? soldier.Hands[soldier.ActiveHand] : soldier.Armour;
        if (gear.Kind.Armour is null) soldier.Hands[soldier.ActiveHand] = gear;
        else soldier.Armour = gear;
        if (before is not null) soldier.Pack.Add(before);
    }

    /// <summary>Takes one chem. Says no when it does nothing that can be done yet.</summary>
    internal bool Swallow(TacticsSoldier soldier, TacticsGear gear)
    {
        if (gear.Kind.Remedy is not { } remedy || !play.Turns.TryPay(soldier, TacticsTurns.SwallowPoints / (1f + soldier.Sheet.Rank("quickPockets")))) return false;
        soldier.Heal(play.Dice.Roll(remedy.Least, remedy.Most));
        gear.Count--;
        if (gear.Count == 0) soldier.Pack.Remove(gear);
        return true;
    }

    private void UseSkill(TacticsSoldier soldier, TacticsUseSkill use)
    {
        var worked = use.Skill switch
        {
            TacticsSkill.Lockpick => PickLock(soldier, use.Slot),
            TacticsSkill.FirstAid => Heal(soldier, use, FirstAid),
            TacticsSkill.Doctor => Heal(soldier, use, Doctor),
            _ => null,
        };
        if (worked is { } outcome)
        {
            play.Tell(new TacticsSkillUsed(soldier.Slot, use.Skill, use.Slot, outcome));
            play.Story.Note(TacticsStory.SkillEvent(soldier.Sheet.Tag, use.Skill.ToString(), play.Soldier(use.Slot)?.Sheet.Tag ?? ""), play.Seconds);
        }
        else play.Tell(new TacticsRefused(soldier.Slot, TacticsRefusal.Hopeless));
    }

    private bool? PickLock(TacticsSoldier soldier, int slot)
    {
        var (gate, store) = (play.Gate(slot), play.Store(slot));
        if (gate is not { IsLocked: true } && store is not { IsLocked: true }) return null;
        if ((gate is null ? store!.Difficulty : gate.Difficulty) is not { } difficulty) return null;
        var chance = soldier.Sheet.Skill(TacticsSkill.Lockpick) - difficulty;
        if (chance <= 0) return null;
        if (!play.Dice.Hits(Math.Min(chance, BestChance))) return false;
        if (gate is not null) gate.IsLocked = false;
        if (store is not null) store.IsLocked = false;
        return true;
    }

    // First aid is for wounds. Whoever cannot see, walk or wake up needs a doctor.
    private static bool Needs(TacticsSoldier hurt, TacticsSkill skill) => hurt.HitPoints < hurt.Sheet.MostHitPoints || skill == TacticsSkill.Doctor && hurt.Injuries != TacticsInjury.None;

    /// <summary>Takes one use of a kit. The game says nobody heals without one.</summary>
    private bool? Heal(TacticsSoldier soldier, TacticsUseSkill use, (int Least, int Most) gain)
    {
        if (play.Soldier(use.Slot) is not { IsHere: true } hurt || !Needs(hurt, use.Skill)) return null;
        if (soldier.Carried.FirstOrDefault(item => item.Kind.Kit == use.Skill && item.Left > 0) is not { } bag)
        {
            play.Tell(new TacticsRefused(soldier.Slot, TacticsRefusal.NoKit));
            return false;
        }
        bag.Left--;
        if (bag.Left == 0) soldier.Pack.Remove(bag);
        if (!play.Dice.Hits(Math.Min(soldier.Sheet.Skill(use.Skill), BestChance))) return false;
        if (use.Skill == TacticsSkill.Doctor) TacticsWounds.Mend(hurt);
        var healer = soldier.Sheet.Rank("healer");
        hurt.Heal(play.Dice.Roll(gain.Least + healer * EachHealer.Least, gain.Most + healer * EachHealer.Most));
        return true;
    }
}
