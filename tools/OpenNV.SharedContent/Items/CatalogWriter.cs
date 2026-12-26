using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.SharedContent;

namespace OpenNV.SharedContent.Items;

/// <summary>Everything that can be carried, read by the class the running game takes its item rules from.</summary>
internal sealed class CatalogWriter
{
    private const int WaysOfAttacking = 2;

    private readonly ExportJob _job;
    private readonly SharedPart _part;
    private readonly ClassicMapCatalog _catalog;
    private readonly ClassicItemDefinitions _definitions;
    private readonly ItemModels _models;
    private readonly WeaponSounds _sounds;

    internal CatalogWriter(ExportJob job, SharedPart part)
    {
        (_job, _part) = (job, part);
        _catalog = job.OpenGame(part);
        _definitions = new(_catalog);
        _models = new(job, part);
        _sounds = new(_catalog);
    }

    internal ItemCatalog Write()
    {
        var kinds = Fallout1NativeLists.Read(_catalog.Read("proto/items/items.lst", out _)).Count;
        return new([.. Enumerable.Range(1, kinds).Select(Describe).OfType<CatalogItem>()]);
    }

    private CatalogItem? Describe(int pid)
    {
        var id = SharedIdentity.Item(_job.Game, pid);
        try
        {
            return Describe(id, _definitions.Read(pid));
        }
        catch (Exception error) when (error is InvalidDataException or NotSupportedException or FileNotFoundException)
        {
            _part.Unsupported(id, error.Message);
            return null;
        }
    }

    private CatalogItem Describe(string id, ClassicItemDefinition item)
    {
        var kind = (ItemKind)item.Subtype;
        var ground = GroundArt(item.Pid);
        var held = _models.Held(item.Pid);
        var lying = kind == ItemKind.Container || ground is null ? null : _models.Lying(ground, item.Pid);
        if (lying is null && kind != ItemKind.Container)
            _part.Unsupported(id, $"There is no model of it on the ground, where the game shapes one from the picture {Path.GetFileName(ground)}.");
        if (held is null && item.Weapon is not null)
            _part.Unsupported(id, "There is no model of it in the hand, where the game shows the usual weapon of its hold.");
        return new(id, item.Pid, item.Name, item.Description, kind, item.Weight, item.Size, item.Cost, item.Icon, ground, Talk(item.Script),
            item.Weapon is { } weapon ? Rules(item, weapon) : null,
            item.Ammo is { } ammo ? new(ammo.Caliber, ammo.PackSize, ammo.ArmorClassModifier, ammo.ResistanceModifier, ammo.Multiplier, ammo.Divisor) : null,
            item.Armor is { } armour ? new(armour.ArmorClass, armour.Resistance, armour.Threshold, Known(armour.Perk)) : null,
            item.Drug is { } drug ? new(drug.Stats, drug.Immediate, drug.FirstDelay, drug.FirstEffect, drug.SecondDelay, drug.SecondEffect,
                drug.AddictionChance, drug.AddictionPerk, drug.AddictionDelay) : null,
            item.Misc is { } misc ? new(misc.Charges, misc.PowerType, Item(misc.PowerPid)) : null,
            kind == ItemKind.Container ? item.ContainerSize : null, item.KeyCode, held, lying);
    }

    private WeaponRules Rules(ClassicItemDefinition item, ClassicWeaponDefinition weapon) => new(
        weapon.Animation, item.TwoHanded, weapon.MinimumDamage, weapon.MaximumDamage, (DamageKind)weapon.DamageType, weapon.MinimumStrength,
        [.. Enumerable.Range(0, WaysOfAttacking).Select(mode => Attack(item, weapon, mode)).OfType<WeaponAttack>()],
        weapon.Capacity, weapon.Caliber, weapon.CriticalFailure, Item(weapon.AmmoPid), Known(weapon.Perk), Known(weapon.ProjectilePid),
        _sounds.Of(weapon));

    private static WeaponAttack? Attack(ClassicItemDefinition item, ClassicWeaponDefinition weapon, int mode)
    {
        var kind = item.AttackType(mode);
        if (kind is 0 or > ClassicAttackOption.Flame) return null;
        var first = mode == 0;
        return new((AttackKind)kind, (AttackSkill)item.AttackSkill(kind), first ? weapon.PrimaryRange : weapon.SecondaryRange,
            first ? weapon.PrimaryAp : weapon.SecondaryAp, kind == ClassicAttackOption.BurstFire ? weapon.BurstRounds : null);
    }

    private string? GroundArt(int pid)
    {
        var picture = Fallout1NativeObjectGraphReader.ResolvePrototype(_catalog, pid).Fid;
        return picture is { } fid && fid != uint.MaxValue ? ClassicMapCatalog.Canonical(Fallout1NativePrototypeReader.ResolveArt(_catalog, fid)) : null;
    }

    // The upper byte of a script number says what kind of thing it belongs to.
    private string? Talk(int script) => script < 0 ? null
        : SharedIdentity.Talk(_job.Game, Path.GetFileNameWithoutExtension(_catalog.ScriptPath(script & 0xffffff)));

    private string? Item(int pid) => pid > 0 ? SharedIdentity.Item(_job.Game, pid) : null;

    private static int? Known(int number) => number < 0 ? null : number;
}
