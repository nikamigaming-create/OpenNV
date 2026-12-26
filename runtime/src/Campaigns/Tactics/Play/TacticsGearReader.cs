namespace OpenNV.Runtime.Campaigns.Tactics.Play;

/// <summary>Turns the items a mission holds into gear one can carry and use, and fills in what its files leave to the game.</summary>
internal sealed class TacticsGearReader
{
    // Things that no mission numbers, such as bare fists, count down from here.
    private int _unnumbered;

    internal TacticsGear? Gear(Content.TacticsItem? item, int count = 1)
    {
        if (item is null) return null;
        var kind = KindOf(item);
        var slot = item.Placed.Slot > 0 ? item.Placed.Slot : NextNumber();
        var gear = new TacticsGear(slot, kind) { Count = Math.Max(count, item.Count) };
        // Whoever carries a gun at the start has it loaded with what its maker meant for it.
        if (item.Use is Content.TacticsWeapon weapon && kind.Weapon is { Calibre.Length: > 0 } gun) (gear.Left, gear.Loaded) = (gun.Magazine, UsualRounds(weapon, gun));
        if (item.Use is Content.TacticsSkillAid kit) gear.Left = kit.Left ?? kit.Uses ?? 1;
        return gear;
    }

    /// <summary>A number for a thing that comes from another mission.</summary>
    internal int NextNumber() => --_unnumbered;

    internal List<TacticsGear> Pack(IEnumerable<Content.TacticsCarried> things) => things.Select(carried => Gear(carried.Item, carried.Count)!).ToList();

    private static TacticsGearKind KindOf(Content.TacticsItem item) =>
        new(item.Placed.Name ?? "", item.Placed.Tag ?? "", item.Placed.Kind, item.Weight ?? 0, item.Value ?? 0, item.Placed.Sprite ?? "")
        {
            Weapon = item.Use is Content.TacticsWeapon weapon ? Arms(weapon, item) : null,
            Ammunition = item.Use is Content.TacticsAmmo rounds ? new(rounds.Type ?? TacticsWeaponTable.UsualCalibre, rounds.Variant ?? TacticsWeaponTable.UsualVariant, HarmOf(rounds.Damage)) : null,
            Armour = item.Use is Content.TacticsArmour ? item.Effect : null,
            Remedy = item.Use is Content.TacticsConsumable { Most: > 0 } chem ? new(chem.Least ?? 0, chem.Most.Value) : null,
            Kit = item.Use is Content.TacticsSkillAid { Skill: { } skill } ? SkillOf(skill) : null,
            Uses = item.Use is Content.TacticsSkillAid aid ? aid.Uses ?? 1 : 0,
        };

    private static TacticsGearKind UsualRounds(Content.TacticsWeapon weapon, TacticsArms gun) =>
        TacticsGearKind.Of(new(gun.Calibre, weapon.Variant ?? TacticsWeaponTable.UsualVariant, gun.Harm));

    private static TacticsArms Arms(Content.TacticsWeapon weapon, Content.TacticsItem item)
    {
        var modes = weapon.Modes.OrderBy(mode => mode.Key).Select(mode => Mode(mode.Value)).ToArray();
        var magazine = weapon.Magazine ?? 0;
        var calibre = magazine > 0 ? weapon.Ammo ?? TacticsWeaponTable.UsualCalibre : "";
        return new(weapon.Type ?? "Thrown", weapon.LeastDamage ?? 1, weapon.MostDamage ?? 1, HarmOf(weapon.Damage), calibre, magazine, weapon.Radius ?? 0, item.Requirements["strength"], modes) { Sound = weapon.Sound ?? "" };
    }

    private static TacticsArmsMode Mode(Content.TacticsWeaponMode mode)
    {
        var spread = Enum.TryParse<TacticsSpread>(mode.Spread, true, out var wide) ? wide : TacticsSpread.Straight;
        return new(mode.Name ?? "", mode.Skill is { } skill ? SkillOf(skill) : TacticsSkill.SmallGuns, mode.Movement ?? "Single", mode.Range ?? TacticsWeaponTable.ArmsLengthMetres, spread, mode.AmmoUse ?? 0,
            mode.DamageFactor ?? 1, mode.CanAim, TacticsWeaponTable.ActionPoints(mode.Cost ?? ""), mode.CriticalChance ?? 0, mode.UsesItUp)
        {
            MetresEachPerception = TacticsWeaponTable.MetresEachPerception(mode.RangeClass ?? ""),
        };
    }

    private static TacticsSkill SkillOf(string name) => Enum.Parse<TacticsSkill>(name, ignoreCase: true);

    private static TacticsHarm HarmOf(string? name) => Enum.TryParse<TacticsHarm>(name, true, out var harm) ? harm : TacticsHarm.Normal;
}
