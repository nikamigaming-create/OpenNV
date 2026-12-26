using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Play;

/// <summary>Everything people do with their hands besides fighting: doors, chests, switches, locks and wounds. They walk up to it first.</summary>
internal sealed class TacticsHandwork(TacticsPlay play, TacticsLegs legs)
{
    private const float ReachMetres = 2;
    private const int Points = 3;
    // Whatever one does, one time in twenty goes wrong.
    private const int BestChance = 95;
    // Fallout 2 heals this much with first aid and with a doctor's skill.
    private static readonly (int Least, int Most) FirstAid = (1, 5), Doctor = (4, 10);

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
        if (soldier.ActionPoints < Cost(work)) return;
        soldier.ActionPoints -= Cost(work);
        soldier.Task = null;
        switch (work)
        {
            case TacticsUseGate use: Turn(soldier, play.Gate(use.Gate)!); break;
            case TacticsSearch search: Search(soldier, search.Slot); break;
            case TacticsTalk talk: play.Tell(new TacticsTalked(soldier.Slot, talk.Slot)); break;
            case TacticsThrowSwitch thrown: play.Tell(new TacticsSwitchThrown(soldier.Slot, thrown.Slot)); break;
            case TacticsUseSkill skill: UseSkill(soldier, skill); break;
            default: throw new InvalidOperationException($"Nobody knows how to do {work.GetType().Name}.");
        }
    }

    private static int Cost(TacticsTask work) => work is TacticsTalk ? 0 : Points;

    /// <summary>Where the work is done. Null when what it is done to is gone.</summary>
    private TacticsSpot? SpotOf(TacticsTask work) => work switch
    {
        TacticsUseGate use => play.Gate(use.Gate) is { } gate ? Foot(gate) : null,
        TacticsSearch search => SpotOf(search.Slot),
        TacticsTalk talk => play.Soldier(talk.Slot) is { IsDead: false } other ? other.Spot : null,
        TacticsThrowSwitch thrown => play.Switches.TryGetValue(thrown.Slot, out var spot) ? spot : null,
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
        if (gate.IsOpen && play.Soldiers.Any(other => other.Body.Touches(gate.Box))) return;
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
            store.IsLocked = false;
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
    }

    private static bool HasKey(TacticsSoldier soldier, string tag) =>
        tag.Length > 0 && soldier.Carried.Any(item => item.Kind.Entity == "Keys" && item.Kind.Tag == tag);

    /// <summary>Moves a thing out of a chest or from a body into somebody's pack, unless it is too heavy for them.</summary>
    internal bool Take(TacticsSoldier soldier, List<TacticsItem> from, TacticsItem item)
    {
        if (soldier.Weight + item.Weight > soldier.MostWeight)
        {
            play.Tell(new TacticsRefused(soldier.Slot, TacticsRefusal.TooHeavy));
            return false;
        }
        from.Remove(item);
        soldier.Pack.Add(item);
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
        if (worked is { } outcome) play.Tell(new TacticsSkillUsed(soldier.Slot, use.Skill, use.Slot, outcome));
        else play.Tell(new TacticsRefused(soldier.Slot, TacticsRefusal.Hopeless));
    }

    private bool? PickLock(TacticsSoldier soldier, int slot)
    {
        var (gate, store) = (play.Gate(slot), play.Store(slot));
        if (gate is not { IsLocked: true } && store is not { IsLocked: true }) return null;
        var chance = soldier.Sheet.Skill(TacticsSkill.Lockpick) + (gate?.Ease ?? store!.Ease);
        if (chance <= 0) return null;
        if (!play.Dice.Hits(Math.Min(chance, BestChance))) return false;
        if (gate is not null) gate.IsLocked = false;
        if (store is not null) store.IsLocked = false;
        return true;
    }

    /// <summary>Takes one use of a kit. The game says nobody heals without one.</summary>
    private bool? Heal(TacticsSoldier soldier, TacticsUseSkill use, (int Least, int Most) gain)
    {
        if (play.Soldier(use.Slot) is not { IsDead: false } hurt || hurt.HitPoints >= hurt.Sheet.MostHitPoints) return null;
        if (soldier.Carried.FirstOrDefault(item => item.Kind.Kit is { } kit && kit.Skill == use.Skill && item.Left > 0) is not { } bag)
        {
            play.Tell(new TacticsRefused(soldier.Slot, TacticsRefusal.NoKit));
            return false;
        }
        bag.Left--;
        if (bag.Left == 0) soldier.Pack.Remove(bag);
        if (!play.Dice.Hits(Math.Min(soldier.Sheet.Skill(use.Skill), BestChance))) return false;
        hurt.Heal(play.Dice.Roll(gain.Least, gain.Most));
        return true;
    }
}
