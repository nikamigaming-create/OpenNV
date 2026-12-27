using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>A lit charge: the item it lies in, when it goes off, and how hard.</summary>
public sealed record ClassicCharge(string Item, long DueTick, int Minimum, int Maximum);
/// <summary>What a drug still has to do: at which tick, to which values, by how much.</summary>
public sealed record ClassicDrugWave(long DueTick, int[] Stats, int[] Amounts);

/// <summary>What a person does to the world besides walking, talking and fighting.</summary>
internal sealed partial class ClassicPlayerSession
{
    private const int Dude = int.MaxValue;
    private const int BlastRadius = 3, Explosive = 6, TicksPerSecond = 10, TicksPerDay = 864000;
    internal const int FirstAid = 6, Doctor = 7, Sneak = 8, Lockpick = 9, Steal = 10, Traps = 11, Barter = 15;
    private readonly Queue<(string Map, ClassicIntExplosion Blast)> _blasts = [];

    private static bool OwnFault(Exception error) => error is InvalidDataException or InvalidOperationException or NotSupportedException or FileNotFoundException or OverflowException;

    // Everybody near a blast is hurt, and everything near it hears that it was damaged by an explosion.
    private void Explode(ClassicIntExplosion blast)
    {
        Exploded?.Invoke(blast);
        var dice = new ClassicDice(this);
        var bodies = _level.Objects.TopLevelObjects.Where(row => row.Prototype.ObjectType == 1 && row.Elevation == blast.Elevation && Combat.IsLivingTarget(row.Serial))
            .Select(row => row.Serial + 1).Append(Dude).Where(handle => handle != Dude || Elevation == blast.Elevation && HitPoints > 0).Select(handle => new ClassicFighter(this, handle)).ToArray();
        var experience = 0;
        foreach (var body in bodies.Where(row => ClassicHexGrid.Distance(row.Tile, blast.Tile) <= BlastRadius))
        {
            if ((body.Flags & 0x400) != 0 || body.Tile != blast.Tile && Combat.Sheltered(blast.Tile, body.Tile, blast.Elevation)) continue;
            var force = dice.Roll(Math.Min(1, blast.Damage), blast.Damage, "explosion");
            if (blast.Minimum > 0) force = dice.Roll(blast.Minimum, blast.Damage, "explosion");
            force = Math.Max(0, force - body.Stat(17 + Explosive));
            force -= force * Math.Clamp(body.Stat(24 + Explosive), 0, 100) / 100;
            if (force <= 0) continue;
            var left = Math.Max(0, body.HitPoints - force);
            if (body.IsPlayer)
            {
                SetHealth(left);
                Changed?.Invoke();
                continue;
            }
            Combat.RecordHealth(MapPath, body.Handle - 1, null, left, 20);
            _consequences.Enqueue((MapPath, body.Handle - 1, blast.Source, force, left == 0, true));
            if (left == 0 && blast.Source == Dude) experience += body.Experience;
        }
        dice.Commit();
        AwardCombatExperience(experience);
        foreach (var row in _level.Objects.TopLevelObjects.Where(row => row.Prototype.ObjectType != 1 && row.Elevation == blast.Elevation && row.Tile >= 0 &&
            ClassicHexGrid.Distance(row.Tile, blast.Tile) <= BlastRadius).ToArray())
            try
            {
                if (Actors.Destroyed(MapPath, row.Serial)) continue;
                if (Animations.Contains(row.Serial)) Doors.AnswerBlow(ClassicDoorWorld.Explosion, () => Animations.Damage(row.Serial, BlastSource));
                else if (Doors.Program(row.Serial) is not null) Doors.AnswerBlow(ClassicDoorWorld.Explosion, () => Doors.Send(row.Serial, 14, BlastSource));
            }
            catch (Exception error) when (OwnFault(error)) { Doors.Notify(error.Message); }
    }
    private const int BlastSource = 20;

    // ---------------------------------------------------------------- charges

    private static readonly Dictionary<int, (int Lit, int Minimum, int Maximum)> Explosives = new() { [51] = (206, 30, 50), [85] = (209, 40, 80) };
    internal static bool IsExplosive(int pid) => Explosives.ContainsKey(pid);

    /// <summary>Sets the timer of an explosive. Clumsy hands shorten it.</summary>
    internal void Light(string id, int seconds)
    {
        Combat.RequireExploration();
        if (seconds is < 1 or > 180) throw new InvalidOperationException("The timer runs from one second to three minutes.");
        var entry = Inventory.Carried.Single(row => row.Id == id);
        if (!Explosives.TryGetValue(entry.Object.Pid, out var kind)) throw new InvalidOperationException("That has no timer.");
        var dice = new ClassicDice(this);
        var margin = SkillOf(Traps) - dice.Roll(1, 100, "traps");
        var fumbled = margin < 0 && dice.Roll(1, 100, "traps") <= -margin / 10;
        dice.Commit();
        var delay = margin >= 0 ? seconds : fumbled ? 0 : seconds / 2;
        var lit = Inventory.Exchange(entry, kind.Lit);
        Progress = Progress with { Charges = [.. Progress.Charges, new(lit, checked((Doors.CurrentGameTime ?? 0) + delay * TicksPerSecond), kind.Minimum, kind.Maximum)] };
        Doors.Notify("You set the timer.");
        SettleConsequences();
    }

    // Nobody outruns a lit charge by leaving the map it is on.
    private void Detonate(bool leaving = false)
    {
        if (Progress.Charges.Length == 0) return;
        var now = Doors.CurrentGameTime ?? 0;
        foreach (var charge in Progress.Charges.Where(row => leaving || row.DueTick <= now).ToArray())
        {
            Progress = Progress with { Charges = [.. Progress.Charges.Where(row => row.Item != charge.Item)] };
            if (Inventory.Whereabouts(charge.Item) is not { } entry) continue;
            var (tile, floor) = entry.Location switch
            {
                { Kind: "player" } => (Tile, Elevation),
                { Kind: "ground" } at when at.Map == MapPath => (at.Tile!.Value, at.Elevation!.Value),
                { Kind: "container", Host: { } host } at when at.Map == MapPath && _level.Objects.TopLevelObjects.FirstOrDefault(row => row.Serial == host) is { } owner =>
                    (owner.Prototype.ObjectType == 1 ? ActorMotion.CurrentTile(owner) : owner.Tile, owner.Elevation),
                _ => (-1, 0),
            };
            Inventory.Move(entry, ClassicItemLocation.Removed, entry.Amount);
            if (tile >= 0) _blasts.Enqueue((MapPath, new(tile, floor, Dude, charge.Maximum, charge.Minimum)));
        }
    }

    // ----------------------------------------------------------------- skills

    internal int SkillOf(int skill) => (EffectiveSkills() ?? throw new NotSupportedException("Skill rules for this campaign are unavailable."))[skill];

    /// <summary>Applies a skill as a person does: the thing itself decides first, and what it leaves open has an ordinary result.</summary>
    internal string? ApplySkill(int skill, int target)
    {
        Combat.RequireExploration();
        if (skill == Sneak)
        {
            Sneaking = !Sneaking;
            Changed?.Invoke();
            return Sneaking ? "You are sneaking." : "You stop sneaking.";
        }
        if (UseSkillOn(skill, target)) return null;
        if (skill is not (FirstAid or Doctor)) return target == Dude || Actors.Contains(target - 1) ? "That does nothing." : null;
        if (target != Dude && !Combat.IsLivingTarget(target - 1)) return "It is too late for that.";
        return Treat(skill, target);
    }

    // First aid closes wounds. A doctor also mends limbs. Each works three times a day.
    private string Treat(int skill, int target)
    {
        var now = Doors.CurrentGameTime ?? 0;
        var uses = Progress.Treatments.Where(row => row[0] == skill && now - row[1] < TicksPerDay).ToArray();
        if (uses.Length >= 3) return "You have done all you can for today.";
        var health = Combat.HitPointsOf(target);
        var most = Combat.MaximumHitPoints(target);
        const int limbs = ClassicHitFlags.LeftLeg | ClassicHitFlags.RightLeg | ClassicHitFlags.LeftArm | ClassicHitFlags.RightArm | ClassicHitFlags.Blind;
        var hurt = skill == Doctor ? new ClassicFighter(this, target).Results & limbs : 0;
        if (health >= most && hurt == 0) return target == Dude ? "You are healthy." : "They are healthy.";
        var dice = new ClassicDice(this);
        var mended = 0;
        for (var limb = 1; limb <= hurt; limb <<= 1)
            if ((hurt & limb) != 0 && dice.Roll(1, 100, "doctor") <= SkillOf(skill)) mended |= limb;
        var healed = dice.Roll(1, 100, "healing") <= SkillOf(skill) ? Math.Min(most - health, skill == Doctor ? dice.Roll(4, 10, "healing") : dice.Roll(1, 5, "healing")) : 0;
        dice.Commit();
        if (mended != 0)
        {
            if (target == Dude) Combat.InjurePlayer(0, mended);
            else Actors.Mend(target - 1, mended);
        }
        if (healed > 0)
        {
            if (target == Dude) SetHealth(health + healed); else Combat.RecordHealth(MapPath, target - 1, null, health + healed, 0);
        }
        if (healed > 0 || mended != 0)
        {
            Progress = Progress with { Treatments = [.. uses, .. Progress.Treatments.Where(row => row[0] != skill), new long[] { skill, now }] };
            AwardCombatExperience(skill == Doctor ? 50 : 25);
        }
        Doors.PassTime((skill == Doctor ? 3600 : 1800) * TicksPerSecond);
        Changed?.Invoke();
        return healed > 0 || mended != 0 ? $"You heal {healed} hit points{(mended != 0 ? " and mend what was broken" : "")}." : "You fail to do any good.";
    }

    /// <summary>Lets hours go by, healing on the way.</summary>
    internal void Rest(int minutes)
    {
        if (minutes is < 1 or > 24 * 60) throw new InvalidOperationException("Rest for up to a day at a time.");
        Combat.RequireExploration();
        for (var left = minutes; left > 0 && Doors.Conversation is null && Combat.Active != true && PendingTravel is null && HitPoints > 0; left -= 180)
        {
            Doors.PassTime(Math.Min(left, 180) * 60 * TicksPerSecond);
            SettleConsequences();
            if (left >= 180 && HitPoints > 0) SetHealth(Math.Min(Stats.HitPoints, HitPoints + ScriptStats()[(Dude, 14)]));
        }
        Changed?.Invoke();
    }

    // ------------------------------------------------------------------ drugs

    /// <summary>What a drug does now, and what it will do later. False when the item is no drug.</summary>
    private bool Swallow(int item, int pid)
    {
        if (Inventory.Definition(pid).Drug is not { } drug) return false;
        Inventory.Consume(item);
        var now = Doors.CurrentGameTime ?? 0;
        var stats = drug.Stats;
        var first = (int[])drug.Immediate.Clone();
        if (stats[0] == -2)
        {
            var dice = new ClassicDice(this);
            first[1] = dice.Roll(first[0], first[1], "drug");
            dice.Commit();
        }
        Feel(stats, first);
        var waves = new List<ClassicDrugWave>(Progress.DrugWaves);
        if (drug.FirstDelay > 0) waves.Add(new(checked(now + drug.FirstDelay * 60 * TicksPerSecond), stats, drug.FirstEffect));
        if (drug.SecondDelay > 0) waves.Add(new(checked(now + drug.SecondDelay * 60 * TicksPerSecond), stats, drug.SecondEffect));
        Progress = Progress with { DrugWaves = [.. waves.OrderBy(row => row.DueTick)] };
        return true;
    }

    private void Feel(int[] stats, int[] amounts)
    {
        var special = (int[])Progress.Drugged.Clone();
        var bonuses = new Dictionary<int, int>(Progress.Bonuses);
        int health = 0, poison = Progress.Poison, radiation = Progress.Radiation;
        for (var index = stats[0] == -2 ? 1 : 0; index < 3; index++)
            switch (stats[index])
            {
                case >= 0 and < 7 and var attribute:
                    special[attribute] += amounts[index];
                    break;
                case >= 7 and < 35 and var derived:
                    bonuses[derived] = bonuses.GetValueOrDefault(derived) + amounts[index];
                    break;
                case 35:
                    health += amounts[index];
                    break;
                case 36:
                    poison = Math.Max(0, poison + amounts[index]);
                    break;
                case 37:
                    radiation = Math.Max(0, radiation + amounts[index]);
                    break;
            }
        Progress = Progress with { Drugged = special, Bonuses = bonuses, Poison = poison, Radiation = radiation };
        Stats = CurrentStats();
        SetHealth(Math.Clamp(HitPoints + health, 0, Stats.HitPoints));
        Changed?.Invoke();
    }

    private void Wear()
    {
        var now = Doors.CurrentGameTime ?? 0;
        while (Progress.DrugWaves is [var wave, ..] && wave.DueTick <= now)
        {
            Progress = Progress with { DrugWaves = Progress.DrugWaves[1..] };
            Feel(wave.Stats, wave.Amounts);
        }
    }

    // --------------------------------------------------------------- stealing

    private (string Map, int Serial, int Count)? _theft;

    /// <summary>What can be lifted from somebody: all but what they hold or wear.</summary>
    internal IReadOnlyList<ClassicInventoryEntry> Pockets(int serial) => Inventory.Pockets(serial);

    /// <summary>Takes something out of a pocket, or slips something in. False when the owner noticed.</summary>
    internal bool PickPocket(int serial, string id, int quantity, bool plant = false)
    {
        Combat.RequireExploration();
        if (!Combat.IsLivingTarget(serial)) throw new InvalidOperationException("There is nobody to steal from.");
        var body = _level.Objects.TopLevelObjects.Single(row => row.Serial == serial);
        if (Moving || body.Elevation != Elevation || ClassicHexGrid.Distance(Tile, ActorMotion.CurrentTile(body)) > 1) throw new InvalidOperationException("Walk up to them first.");
        var entry = (plant ? Inventory.Carried : Pockets(serial)).Single(row => row.Id == id);
        var count = _theft is { } known && known.Map == MapPath && known.Serial == serial ? known.Count + 1 : 1;
        var victim = new ClassicFighter(this, serial + 1);
        var chance = SkillOf(Steal) + 1 - count;
        if (Progress.Perks.GetValueOrDefault(37) == 0)
        {
            chance -= 4 * entry.Definition.Size;
            if (ClassicSight.InFront(victim.Rotation, ClassicMapProjection.RotationToward(victim.Tile, Tile))) chance -= 25;
        }
        if (!victim.Conscious) chance += 20;
        var dice = new ClassicDice(this);
        var margin = Math.Min(95, chance) - dice.Roll(1, 100, "steal");
        var decisive = dice.Roll(1, 100, "steal") <= Math.Abs(margin) / 10;
        var noticed = margin >= 0 ? !decisive && dice.Roll(1, 100, "notice") <= victim.Skill(Steal) - margin : decisive || dice.Roll(1, 100, "notice") <= victim.Skill(Steal) - margin;
        dice.Commit();
        _theft = (MapPath, serial, count);
        if (!noticed)
        {
            Inventory.Hand(entry, plant ? ClassicItemLocation.Container(MapPath, serial) : ClassicItemLocation.Player, quantity);
            AwardCombatExperience(Math.Min(10 * count, Math.Max(0, 300 - SkillOf(Steal))));
            return true;
        }
        Doors.Notify("You are caught.");
        if (Actors.Contains(serial)) Actors.Dispatch(serial, 4, sourceObject: Dude);
        SettleConsequences();
        return false;
    }

    // ----------------------------------------------------------------- barter

    /// <summary>Who is trading, while a conversation has turned to trade.</summary>
    internal int? Merchant => Doors.Conversation is { } open && open.Start.ObjectHandle - 1 is var serial && Actors.Contains(serial) ? serial : null;

    /// <summary>Whether whoever is talking deals in goods.</summary>
    internal bool Trades => Merchant is { } serial && Metarule(50, serial + 1) == 1;

    internal int Worth(ClassicInventoryEntry entry, int amount)
    {
        if (entry.Definition.Ammo is { } ammo) return entry.Definition.Cost * amount / Math.Max(1, ammo.PackSize);
        var value = entry.Definition.Cost;
        if (entry.Definition.Weapon is { Capacity: > 0 } && entry.Object.InstanceValues is [> 0 and var rounds, var pid] && Inventory.Definition(pid) is { Ammo: { } loaded } box)
            value += box.Cost * rounds / Math.Max(1, loaded.PackSize);
        return checked(value * amount);
    }

    /// <summary>What a merchant asks for goods, from both sides' skill and how well they get along.</summary>
    internal int Price(int merchant, IEnumerable<(ClassicInventoryEntry Entry, int Amount)> goods)
    {
        int money = 0, value = 0;
        foreach (var (entry, amount) in goods)
            if (entry.Object.Pid == ClassicInventory.CurrencyPid) money += amount; else value = checked(value + Worth(entry, amount));
        var theirs = new ClassicFighter(this, merchant + 1).Skill(Barter);
        var mood = Actors.Local(merchant, 0) is var feeling && Choice.Campaign == "fallout-1" ? feeling >= 76 ? -15 : feeling is > 0 and < 26 ? 25 : 0 : feeling > 10 ? -15 : feeling < -10 ? 25 : 0;
        var haggle = Math.Max(0, 100 + mood + Progress.BarterModifier - (Progress.Perks.GetValueOrDefault(17) > 0 ? 25 : 0)) / 100.0;
        return checked(money + (int)(value * 2 * (160.0 + theirs) / (160.0 + SkillOf(Barter)) * haggle));
    }

    /// <summary>Swaps goods for an offer. The merchant refuses an offer worth less than the price.</summary>
    internal string? Trade(IReadOnlyList<(string Id, int Amount)> wanted, IReadOnlyList<(string Id, int Amount)> offered)
    {
        if (Merchant is not { } merchant) throw new InvalidOperationException("Nobody is trading.");
        var stock = Inventory.Pockets(merchant);
        var goods = wanted.Select(row => (Entry: stock.Single(item => item.Id == row.Id), row.Amount)).ToArray();
        var offer = offered.Select(row => (Entry: Inventory.Carried.Single(item => item.Id == row.Id), row.Amount)).ToArray();
        if (goods.Concat(offer).Any(row => row.Amount <= 0 || row.Amount > row.Entry.Amount)) throw new InvalidOperationException("There are not that many.");
        if (offer.Sum(row => Worth(row.Entry, row.Amount)) < Price(merchant, goods)) return "That offer is not good enough.";
        if (!Inventory.Swap(goods, offer, ClassicItemLocation.Container(MapPath, merchant))) return "You cannot carry that much.";
        return null;
    }
}
