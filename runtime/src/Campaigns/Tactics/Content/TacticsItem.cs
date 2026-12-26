using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Content;

/// <summary>Something that can be carried. Where a value is missing, the game takes its usual one, which stands in no file.</summary>
/// <param name="Count">How many of them lie on one heap.</param>
/// <param name="Requirements">What somebody has to be able to do to use it well.</param>
/// <param name="Effect">What it changes in whoever has it.</param>
/// <param name="Use">What it is good for.</param>
internal sealed record TacticsItem(TacticsPlaced Placed, float? Weight, int? Value, int Count, bool? CanBeLooted, bool LeavesWithMission, TacticsAttributes Requirements, TacticsAttributes Effect, TacticsUse Use)
{
    internal static readonly IReadOnlySet<string> Kinds = new HashSet<string>(StringComparer.Ordinal)
    {
        "Weapon", "VehicleWeapon", "Ammo", "Armour", "Consumable", "SkillConsumable", "Book", "Trap", "TrapTrigger", "GenericItem", "Keys", "Holodisk", "Lockpick", "CaptureItem",
    };

    internal static TacticsItem Read(TacticsEntity entity, TacticsEntityReader others)
    {
        var form = new TacticsForm(entity.Values);
        var placed = TacticsPlaced.Read(entity, form);
        var item = new TacticsItem(placed, form.Number("Weight"), form.Whole("ValueBase"), form.Whole("Count") ?? 1, form.Switch("Lootable"), form.Switch("Remove on Exit") ?? false,
            form.Attributes("Requirements"), form.Attributes("Effect"), TacticsUse.Read(entity.Kind, form, others));
        // Things have the dyes of people, though nobody sees them.
        TacticsDyes.Read(form);
        return item with { Placed = placed with { NotUnderstood = form.NotUnderstood() } };
    }
}

internal abstract record TacticsUse
{
    internal static TacticsUse Read(string kind, TacticsForm form, TacticsEntityReader others) => kind switch
    {
        "Weapon" or "VehicleWeapon" => TacticsWeapon.Read(form, others),
        "Ammo" => new TacticsAmmo(form.Text("Ammo Type"), form.Text("Ammo Variant"), form.Text("Base Damage Type"), form.Text("Special Damage Type"), form.Text("Impact Sound fx"), form.Text("Impact fx")),
        "Armour" => new TacticsArmour(form.Text("Armour Type")),
        "Consumable" => TacticsConsumable.Read(form),
        "SkillConsumable" => new TacticsSkillAid(form.Text("skillType"), form.Whole("Number of uses"), form.Whole("Remaining uses")),
        "Book" => new TacticsBook(form.Text("Skill Effected")),
        "Trap" => TacticsTrap.Read(form),
        "Holodisk" => new TacticsHolodisk(form.Text("Text Label")),
        "CaptureItem" => new TacticsFlag(form.Whole("CaptureTeam"), form.Link("InvObject")),
        _ => new TacticsPlainUse(),
    };
}

/// <summary>Good for nothing but itself: keys, lockpicks, triggers of bombs and whatever somebody asks for.</summary>
internal sealed record TacticsPlainUse : TacticsUse;

internal sealed record TacticsAmmo(string? Type, string? Variant, string? Damage, string? SpecialDamage, string? HitSound, string? HitSprite) : TacticsUse;

internal sealed record TacticsArmour(string? Type) : TacticsUse;

/// <summary>A kit that helps with a skill until it is used up.</summary>
internal sealed record TacticsSkillAid(string? Skill, int? Uses, int? Left) : TacticsUse;

internal sealed record TacticsBook(string? Skill) : TacticsUse;

internal sealed record TacticsHolodisk(string? Text) : TacticsUse;

/// <summary>What the teams of a multiplayer game steal from each other.</summary>
internal sealed record TacticsFlag(int? Team, TacticsLink? Shown) : TacticsUse;

/// <param name="Ammo">The kind of ammunition that fits, and <paramref name="Variant"/> the one it is usually loaded with.</param>
/// <param name="Radius">How far around the hit there is damage, in metres.</param>
/// <param name="BreaksUser">Whoever uses it is lost with it.</param>
/// <param name="Loaded">What is in it.</param>
/// <param name="Modes">The ways to use it, by their numbers. Most weapons do not have all six.</param>
internal sealed record TacticsWeapon(string? Type, int? LeastDamage, int? MostDamage, string? Damage, string? SpecialDamage, float? Radius, string? Ammo, string? Variant, int? Magazine, string? Sound,
    string? Projectile, string? Perk, bool? CanBeRemoved, bool BreaksUser, TacticsAttributes Modifiers, TacticsItem? Loaded, TacticsLink? Target, IReadOnlyDictionary<int, TacticsWeaponMode> Modes) : TacticsUse
{
    private const int MostModes = 6;

    internal static TacticsWeapon Read(TacticsForm form, TacticsEntityReader others)
    {
        var modes = new Dictionary<int, TacticsWeaponMode>();
        for (var number = 0; number < MostModes; number++)
            if (form.Within($"Mode[{number}]", TacticsWeaponMode.Read) is { Enabled: true } mode) modes[number] = mode;
        return new(form.Text("Weapon Item Type"), form.Whole("Minimum Damage"), form.Whole("MaximumDamage"), form.Text("Default Base Damage Type"), form.Text("Default Special Damage Type"),
            form.Number("Damage radius"), form.Text("Type of ammo"), form.Text("Default Ammo Variant"), form.Whole("Magazine capacity"), form.Text("Sound Type"), form.Text("Projectile sprite name"),
            form.Text("Weapon Perk"), form.Switch("CanBeRemoved"), form.Switch("Destroy User") ?? false, form.Attributes("Modifiers"), others.Item(form, "Ammo"), form.Link("target"), modes);
    }
}

/// <summary>One way to use a weapon.</summary>
/// <param name="Name">The key of its name in the texts: mode_...</param>
/// <param name="Cost">The name of its price in action points, which the program itself knows.</param>
/// <param name="Movement">The name of the movement that is played.</param>
/// <param name="AmmoUse">How many rounds are used up at once.</param>
/// <param name="Range">In metres.</param>
internal sealed record TacticsWeaponMode(bool Enabled, string? Name, string? Skill, string? Cost, string? Movement, string? RangeClass, float? Range, string? Spread, int? AmmoUse, float? DamageFactor, int? CriticalChance,
    int? KnockOverChance, float? KnockOverFactor, bool CanAim, bool HasProjectile, bool UsesItUp, string? HitSprite, string? HitSound, string? Flash)
{
    internal static TacticsWeaponMode Read(TacticsForm form) => new(form.Switch("Enable this mode") ?? false, form.Text("Display Name"), form.Text("Weapon Skill"), form.Text("Action Cost (type)"), form.Text("Animation Name"),
        form.Text("Range Class"), form.Number("Maximum Range"), form.Text("Spread (Arc)"), form.Whole("Ammo Usage"), form.Number("Damage Multiplier"), form.Whole("Critical Chance"), form.Whole("Knock Over Chance"),
        form.Number("KnockOver Multiplier"), form.Switch("Can Call Shot") ?? false, form.Switch("Has Projectile") ?? false, form.Switch("Destroy On Use") ?? false, form.Text("Impact fx"), form.Text("Impact Sound FX"), form.Text("Light FX"));
}

/// <summary>Food, drink or medicine. It works in up to three steps, and somebody may come to need it.</summary>
/// <param name="Least">The fewest points it heals, and <paramref name="Most"/> the most.</param>
/// <param name="Heals">Which points these are. Usually hit points.</param>
/// <param name="ChanceOfAddiction">In percent.</param>
internal sealed record TacticsConsumable(string? Category, int? Least, int? Most, string? Heals, IReadOnlyList<TacticsDose> Doses, TacticsDose? Addiction, int? ChanceOfAddiction, int? OverdosePoints) : TacticsUse
{
    private static readonly string[] Steps = ["Primary", "Secondary", "Final"];

    internal static TacticsConsumable Read(TacticsForm form)
    {
        var doses = new List<TacticsDose>();
        for (var step = 0; step < Steps.Length; step++)
            if (TacticsDose.Read(form, Steps[step], $"Effect[{step}]") is { } dose) doses.Add(dose);
        return new(form.Text("Category"), form.Whole("Minimum"), form.Whole("Maximum"), form.Text("Effected Attribute"), doses, TacticsDose.Read(form, "Addiction", "Addiction"),
            form.Whole("ChanceOfAddiction"), form.Whole("Overdose Points"));
    }
}

/// <summary>One step of the working of a medicine.</summary>
/// <param name="Enabled">Nothing where the game's usual answer is meant.</param>
/// <param name="Changes">What it changes in the abilities, and <paramref name="Points"/> what it changes in the points of health, poison and radiation.</param>
internal sealed record TacticsDose(string Step, bool? Enabled, int? Duration, string? DurationUnit, TacticsAttributes Changes, IReadOnlyDictionary<string, int> Points)
{
    private static readonly string[] Kinds = ["hitPoints", "radPoints", "poisonPoints", "poisonLevel"];

    internal static TacticsDose? Read(TacticsForm form, string step, string prefix)
    {
        var enabled = form.Switch(prefix + " Enabled");
        var (duration, unit) = (form.Whole(prefix + " Duration"), form.Text(prefix + " Duration Type"));
        var changes = form.Attributes(step + " Effect");
        var points = form.Within(step + " Status Effect", ReadPoints) ?? [];
        return enabled == false ? null : new(step, enabled, duration, unit, changes, points);
    }

    private static Dictionary<string, int> ReadPoints(TacticsForm form)
    {
        var points = new Dictionary<string, int>(StringComparer.Ordinal);
        foreach (var kind in Kinds)
            if (form.Whole(kind) is { } change) points[kind] = change;
        return points;
    }
}

/// <param name="Reach">How near somebody has to come, in metres.</param>
/// <param name="Delay">The seconds until it goes off.</param>
/// <param name="Frequency">The radio frequency it listens to.</param>
internal sealed record TacticsTrap(string? Type, int? Difficulty, int? LeastDamage, int? MostDamage, float? Radius, string? Damage, string? SpecialDamage, string? Variant, int? CriticalChance, string? HitSprite,
    float? Reach, float? Delay, float? Frequency, bool Armed, bool Hidden, int? SkillRoll) : TacticsUse
{
    internal static TacticsTrap Read(TacticsForm form)
    {
        // The moment it goes off, which only a running game knows.
        form.Pass("Detonation TimeLo", "Detonation TimeHi");
        return new(form.Text("Trap Type"), form.Whole("Difficulty"), form.Whole("Min Damage"), form.Whole("Max Damage"), form.Number("Damage Radius"), form.Text("Damage Base Type"), form.Text("Damage Special Type"),
            form.Text("Ammo Variant"), form.Whole("Critical Chance"), form.Text("Impact FX"), form.Number("Proximity Range"), form.Number("Detonation Delay"), form.Number("Frequency"), form.Switch("Activated") ?? false,
            form.Switch("Hidden") ?? false, form.Whole("Skill Roll"));
    }
}
