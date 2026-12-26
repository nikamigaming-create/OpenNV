using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

internal sealed record ClassicWound(int Handle, int Damage, int Flags, int HitPoints, int Animation, ClassicActionClip? Clip, int Rotation);

/// <summary>One resolved attack. It is decided when it starts and takes effect when its animation ends.</summary>
internal sealed record ClassicStrike(int Attacker, int Target, ClassicAttackOption Option, int Location, int Chance, bool Hit, bool Critical,
    int Cost, int Rounds, int Mishap, int LandingTile, ClassicActionClip? Clip, int Rotation, ClassicWound[] Wounds, double Elapsed = 0)
{
    private const double Unseen = 0.3;
    internal double Contact => Clip?.ContactSeconds ?? 0;
    internal double Duration => Math.Max(Clip?.Duration ?? Unseen, Contact + Wounds.Max(row => (double?)row.Clip?.Duration) ?? 0);
}

internal sealed partial class ClassicCombatEncounter
{
    internal const int Uncalled = 8;
    private static readonly int[] LocationPenalty = [-40, -30, -30, 0, -20, -20, -60, -30, 0];
    private static readonly string[] LocationNames = ["head", "left arm", "right arm", "torso", "right leg", "left leg", "eyes", "groin", "body"];
    internal static string LocationName(int location) => LocationNames[location];
    private ClassicCombatTables? _tables;
    private ClassicCombatTables Tables => _tables ??= ClassicCombatTables.Read(_player.Catalog.Program());
    private readonly Dictionary<string, ClassicActionClip?> _clips = new(StringComparer.OrdinalIgnoreCase);

    private ClassicFighter Fighter(int handle) => new(_player, handle);

    internal bool Sheltered(int from, int to, int elevation)
    {
        var walls = new ClassicMapNavigation(_player.Level.Map, _player.Level.Objects, elevation,
            row => row.Prototype.ObjectType == 1 || (row.Flags & 0x80000000) != 0 ? false : _player.Doors.Blocks(row)).Blocked;
        return ClassicSight.Line(from, to).Any(tile => tile != from && tile != to && walls.Contains(tile));
    }

    private IEnumerable<ClassicFighter> Bodies(int elevation) => _player.Level.Objects.TopLevelObjects
        .Where(row => row.Prototype.ObjectType == 1 && row.Elevation == elevation && (row.Flags & 1) == 0).Select(row => Fighter(row.Serial + 1))
        .Concat(_player.Elevation == elevation ? [Fighter(PlayerHandle)] : []).Where(row => row.Living);

    /// <summary>Chance in percent before the roll. Values below zero are real; no roll can meet them.</summary>
    internal int Chance(ClassicFighter attacker, ClassicFighter target, ClassicAttackOption option, int location, int? fromTile = null)
    {
        var chance = attacker.Skill(option.Skill);
        var from = fromTile ?? attacker.Tile;
        var weapon = option.Item?.Definition;
        if (!option.Melee)
        {
            var perception = Math.Max(1, attacker.Stat(1) - ((attacker.Results & ClassicHitFlags.Blind) != 0 ? 5 : 0));
            var distance = ClassicHexGrid.Distance(from, target.Tile);
            var multiplier = option.Perk switch { 58 => 4, 64 => 5, _ => 2 };
            if (option.Perk == 64 && distance < 8) distance += 8;
            var excess = Math.Max(-2 * perception, distance - (attacker.IsPlayer ? perception - 2 : perception) * multiplier) - 2 * attacker.Perk(14);
            chance -= (excess >= 0 && (attacker.Results & ClassicHitFlags.Blind) != 0 ? 12 : 4) * excess;
            var line = ClassicSight.Line(from, target.Tile).ToHashSet();
            chance -= 10 * Bodies(attacker.Elevation).Count(row => row.Handle != attacker.Handle && row.Handle != target.Handle && line.Contains(row.Tile));
        }
        if (weapon?.Weapon is { } held)
        {
            if (attacker.Trait(3)) chance += (weapon.ExtendedFlags & 0x200) != 0 ? -40 : 20;
            chance -= 20 * Math.Max(0, held.MinimumStrength - attacker.Stat(0));
            if (option.Perk == 59) chance += 20;
        }
        var spare = Active == true && TurnHandle != target.Handle ? target.IsPlayer ? PlayerActionPoints : _order.FirstOrDefault(row => row.Handle == target.Handle)?.ActionPoints ?? 0 : 0;
        chance -= Math.Max(0, target.Stat(9) + spare + (option.Melee ? 0 : _player.Inventory.LoadedAmmunition(option.Item)?.ArmorClassModifier ?? 0));
        chance += option.Melee ? LocationPenalty[location] / 2 : LocationPenalty[location];
        if (target.Source is { } body && (body.Flags & 0x800) != 0) chance += 15;
        if (attacker.IsPlayer && !option.Melee && option.Perk != 66)
            chance -= ClassicCombatLight.PlayerPenalty(_player, target.Tile, (light, tile) => !Sheltered(light, tile, attacker.Elevation));
        if ((target.Results & (ClassicHitFlags.KnockedOut | ClassicHitFlags.KnockedDown)) != 0) chance += 40;
        return Math.Clamp(chance, -100, 95);
    }

    private enum Outcome { CriticalFailure, Failure, Success, CriticalSuccess }

    private Outcome Roll(ClassicDice dice, int chance, int bonus)
    {
        var margin = chance - dice.Roll(1, 100, "hit");
        // Luck decides nothing on the first day of a campaign.
        if ((_player.Doors.CurrentGameTime ?? 0) / 864000 < 1) return margin >= 0 ? Outcome.Success : Outcome.Failure;
        if (margin >= 0) return dice.Roll(1, 100, "critical") <= margin / 10 + bonus ? Outcome.CriticalSuccess : Outcome.Success;
        return dice.Roll(1, 100, "critical") <= -margin / 10 ? Outcome.CriticalFailure : Outcome.Failure;
    }

    private int Damage(ClassicDice dice, ClassicFighter attacker, ClassicFighter target, ClassicAttackOption option, int rounds, int multiplier, int flags)
    {
        if ((target.Flags & 0x400) != 0) return 0;
        var ammunition = option.Melee ? null : _player.Inventory.LoadedAmmunition(option.Item);
        var threshold = target.Stat(17 + option.DamageType);
        var resistance = target.Stat(24 + option.DamageType);
        if ((flags & ClassicHitFlags.BypassArmor) != 0 && option.DamageType != 5)
        {
            threshold = threshold * 20 / 100;
            resistance = resistance * 20 / 100;
        }
        else
        {
            if (option.Perk == 60) threshold = threshold * 20 / 100;
            resistance += ammunition?.ResistanceModifier ?? 0;
            if (attacker.Trait(4)) resistance += 30;
        }
        resistance = Math.Clamp(resistance, 0, 100);
        var bonus = option.Melee ? 0 : 2 * attacker.Perk(4);
        var total = 0;
        for (var round = 0; round < rounds; round++)
        {
            var damage = (long)(dice.Roll(option.Minimum, option.Maximum, "damage") + bonus) * multiplier * Math.Max(1, ammunition?.Multiplier ?? 1) /
                Math.Max(1, ammunition?.Divisor ?? 1) / 2 - threshold;
            if (damage > 0) total += (int)(damage - damage * resistance / 100);
        }
        return total;
    }

    private ClassicStrike Resolve(ClassicFighter attacker, ClassicFighter target, ClassicAttackOption option, int location, int cost, ClassicDice dice)
    {
        var chance = Chance(attacker, target, option, location);
        var hits = new Dictionary<int, (int Rounds, int Multiplier, int Flags)>();
        void Add(int handle, int rounds, int multiplier = 2, int flags = 0)
        {
            var known = hits.GetValueOrDefault(handle, (0, 2, 0));
            hits[handle] = (known.Item1 + rounds, Math.Max(known.Item2, multiplier), known.Item3 | flags);
        }
        var spent = option.Type switch
        {
            ClassicAttackOption.BurstFire => Math.Min(option.Burst, option.Rounds),
            _ when option.Item?.Definition.Weapon is { Capacity: > 0 } => Math.Min(1, option.Rounds),
            _ => 0
        };
        var luck = attacker.Stat(15) - LocationPenalty[location];
        var outcome = Roll(dice, chance, luck);
        var landing = -1;
        if (option.Type == ClassicAttackOption.BurstFire && outcome != Outcome.CriticalFailure)
        {
            if (outcome == Outcome.CriticalSuccess) chance += 20;
            var center = Math.Max(1, spent / 3);
            var left = spent / 3;
            var right = Math.Max(0, spent - center - left);
            var main = Math.Max(1, center / 2);
            center -= main;
            var landed = Enumerable.Range(0, main).Count(_ => dice.Roll(1, 100, "round") <= chance);
            if (landed != 0) Add(target.Handle, landed);
            center += main - landed;
            // Rounds that miss, and both sides of the spray, travel on.
            var facing = ClassicMapProjection.RotationToward(attacker.Tile, target.Tile);
            var end = target.Tile;
            for (var step = ClassicHexGrid.Distance(attacker.Tile, target.Tile); step < option.Range && ClassicHexGrid.Neighbor(end, facing) is >= 0 and var beyond; step++) end = beyond;
            foreach (var (count, tile) in new[] { (center, end), (left, ClassicHexGrid.Neighbor(target.Tile, (facing + 4) % 6)), (right, ClassicHexGrid.Neighbor(target.Tile, (facing + 2) % 6)) })
            {
                if (count <= 0 || tile < 0 || tile == attacker.Tile) continue;
                var remaining = count;
                var path = ClassicSight.Line(attacker.Tile, tile);
                foreach (var body in path.Skip(1).SelectMany(at => Bodies(attacker.Elevation).Where(row => row.Tile == at && row.Handle != attacker.Handle)))
                {
                    if (Sheltered(attacker.Tile, body.Tile, attacker.Elevation)) break;
                    var own = Chance(attacker, body, option, Uncalled);
                    var struck = Enumerable.Range(0, remaining).Count(_ => dice.Roll(1, 100, "round") <= own);
                    if (struck != 0) Add(body.Handle, struck);
                    remaining -= struck;
                }
            }
            if (outcome == Outcome.CriticalSuccess && !hits.ContainsKey(target.Handle)) Add(target.Handle, 1);
            outcome = !hits.ContainsKey(target.Handle) ? Outcome.Failure : outcome == Outcome.CriticalSuccess ? outcome : Outcome.Success;
        }
        else if (outcome >= Outcome.Success) Add(target.Handle, 1);
        var critical = outcome == Outcome.CriticalSuccess;
        if (critical)
        {
            var row = Tables.Critical(target.BodyType, location, dice.Roll(1, 100, "effect") + attacker.Stat(16) + 20 * attacker.Perk(21));
            var flags = row.Flags;
            if (row.Stat >= 0 && dice.Roll(1, 10, "resist") > target.Stat(row.Stat) + row.Modifier) flags |= row.FailedFlags;
            var known = hits[target.Handle];
            hits[target.Handle] = (known.Rounds, row.Multiplier, known.Flags | flags);
        }
        var mishap = 0;
        // The player is spared critical failures for the first six days.
        if (outcome == Outcome.CriticalFailure && !(attacker.IsPlayer && (_player.Doors.CurrentGameTime ?? 0) / 864000 < 6))
        {
            mishap = Tables.Failure(option.Item?.Definition.Weapon?.CriticalFailure ?? 0, dice.Roll(1, 100, "mishap") - 5 * (attacker.Stat(6) - 5));
            if ((mishap & (ClassicHitFlags.HitSelf | ClassicHitFlags.Explode)) != 0) Add(attacker.Handle, 1);
        }
        if (option.Blast > 0 && outcome != Outcome.CriticalFailure)
        {
            landing = target.Tile;
            if (outcome == Outcome.Failure)
                for (var step = Math.Max(1, ClassicHexGrid.Distance(attacker.Tile, target.Tile) / 4); step > 0; step--)
                    if (ClassicHexGrid.Neighbor(landing, dice.Roll(0, 5, "scatter")) is >= 0 and var next) landing = next;
            foreach (var body in Bodies(attacker.Elevation).Where(row => ClassicHexGrid.Distance(row.Tile, landing) <= option.Blast).ToArray())
                if (!hits.ContainsKey(body.Handle) && (body.Tile == landing || !Sheltered(landing, body.Tile, attacker.Elevation))) Add(body.Handle, 1);
        }
        else if (option.Type == ClassicAttackOption.Throw) landing = target.Tile;
        var wounds = new List<ClassicWound>();
        foreach (var (handle, hit) in hits)
        {
            var body = handle == attacker.Handle ? attacker : handle == target.Handle ? target : Fighter(handle);
            var damage = Damage(dice, attacker, body, option, hit.Rounds, hit.Multiplier, hit.Flags);
            wounds.Add(Wound(attacker, body, option, damage, hit.Flags));
        }
        if ((mishap & ClassicHitFlags.HurtSelf) != 0 && wounds.All(row => row.Handle != attacker.Handle))
            wounds.Add(Wound(attacker, attacker, option, dice.Roll(1, 5, "hurt"), 0));
        if ((mishap & ClassicHitFlags.RandomLimb) != 0)
        {
            var limb = ClassicHitFlags.LeftLeg << dice.Roll(0, 3, "limb");
            var at = wounds.FindIndex(row => row.Handle == attacker.Handle);
            if (at < 0) wounds.Add(Wound(attacker, attacker, option, 0, limb)); else wounds[at] = wounds[at] with { Flags = wounds[at].Flags | limb };
        }
        if (wounds.All(row => row.Handle != target.Handle)) wounds.Add(new(target.Handle, 0, 0, target.HitPoints, 13, target.Conscious ? Clip(target, 13) : null, target.Rotation));
        return new(attacker.Handle, target.Handle, option, location, chance, hits.ContainsKey(target.Handle), critical, cost, spent, mishap, landing,
            Clip(attacker, option.Animation) ?? Clip(attacker, 16), attacker.Tile == target.Tile ? attacker.Rotation : ClassicMapProjection.RotationToward(attacker.Tile, target.Tile), [.. wounds]);
    }

    private ClassicWound Wound(ClassicFighter attacker, ClassicFighter body, ClassicAttackOption option, int damage, int flags)
    {
        var left = (flags & ClassicHitFlags.Dead) != 0 ? 0 : Math.Max(0, body.HitPoints - damage);
        var behind = body.Handle != attacker.Handle && body.Tile != attacker.Tile &&
            !ClassicSight.InFront(body.Rotation, ClassicMapProjection.RotationToward(body.Tile, attacker.Tile));
        var fall = behind ? 21 : 20;
        int[] poses = left == 0 ? [.. Deaths(option, damage), fall, 41 - fall]
            : (flags & (ClassicHitFlags.KnockedOut | ClassicHitFlags.KnockedDown)) != 0 ? [fall, 41 - fall] : [behind ? 15 : 14, 14];
        foreach (var pose in poses)
            if (Clip(body, pose) is { } clip) return new(body.Handle, damage, flags, left, pose, clip, body.Rotation);
        return new(body.Handle, damage, flags, left, poses[^1], null, body.Rotation);
    }

    // Heavier damage has its own way to die. A body without that art falls.
    private static int[] Deaths(ClassicAttackOption option, int damage) => (option.DamageType, damage) switch
    {
        (_, < 15) => [],
        (0, _) when option.Type == ClassicAttackOption.BurstFire => damage >= 45 ? [25, 26] : [26],
        (0, >= 45) => [23],
        (1, >= 45) => [28],
        (2, >= 45) => [24, 33],
        (2, _) => [33],
        (3, >= 45) => [32, 29],
        (4, >= 45) => [30, 27],
        (4, _) => [27],
        (6, >= 45) => [31, 25],
        (6, _) => [23],
        _ => [],
    };

    private ClassicActionClip? Clip(ClassicFighter fighter, int animation)
    {
        try
        {
            uint art;
            if (fighter.IsPlayer)
            {
                var source = ClassicPlayerAnimation.SourceArt(path => _player.Catalog.Read(path, out _), _player.Choice.Character.Female, _player.Choice.Campaign, _player.Inventory);
                art = 0x01000000u | (uint)source.Index | (uint)source.Weapon << 12;
            }
            else
            {
                art = fighter.Source!.Fid & 0xff00ffffu;
                if (fighter.Held?.Definition.Weapon is { } weapon && animation is >= 36 and < 48) art = art & ~0xf000u | (uint)weapon.Animation << 12;
            }
            return Clip(ClassicArtCache.ResolveCritter(path => _player.Catalog.Read(path, out _), art | (uint)animation << 16, 0).Path);
        }
        catch (Exception error) when (error is FileNotFoundException or InvalidDataException or NotSupportedException) { return null; }
    }

    private ClassicActionClip? Clip(string path)
    {
        if (_clips.TryGetValue(path, out var known)) return known;
        try { known = ClassicActionClip.Read(name => _player.Catalog.Read(name, out _), path); }
        catch (Exception error) when (error is FileNotFoundException or InvalidDataException or NotSupportedException) { }
        return _clips[path] = known;
    }
}
