using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Play;

/// <summary>Turns the things of a mission into items one can carry and use.</summary>
internal sealed class TacticsItemReader(IReadOnlyList<TacticsEntity> entities)
{
    private const int MostModes = 6;

    private readonly Dictionary<int, TacticsEntity> _bySlot = entities.ToDictionary(entity => entity.Slot);
    private readonly Dictionary<string, TacticsItemKind> _kinds = new(StringComparer.OrdinalIgnoreCase);

    internal static bool IsItem(TacticsEntity entity) =>
        entity.Kind is "Weapon" or "Ammo" or "Armour" or "Consumable" or "SkillConsumable" or "GenericItem" or "Keys" or "Lockpick" or "Book" or "TrapTrigger" or "Trap";

    internal TacticsItem? Item(int? slot) =>
        slot is { } number && _bySlot.TryGetValue(number, out var entity) && IsItem(entity) ? Item(entity) : null;

    internal TacticsItem Item(TacticsEntity entity)
    {
        var kind = KindOf(entity);
        var item = new TacticsItem(entity.Slot, kind) { Count = entity.Values.Whole("Count", 1) };
        // Whoever carries a gun at the start has it loaded with what its maker meant for it.
        if (kind.Weapon is { Calibre.Length: > 0 } gun) (item.Left, item.Loaded) = (gun.Magazine, UsualAmmunition(gun, entity.Values));
        if (kind.Kit is { } kit) item.Left = entity.Values.Whole("Remaining uses", kit.Uses);
        return item;
    }

    /// <summary>Everything in a pack or chest. How many there are of each stands in the pack, not at the thing itself.</summary>
    internal List<TacticsItem> Pack(int? slot)
    {
        var items = new List<TacticsItem>();
        if (slot is not { } number || !_bySlot.TryGetValue(number, out var pack)) return items;
        for (var place = 0; place < pack.Values.Whole("IListSz"); place++)
        {
            if (Item(pack.Values.LinkedSlot($"ILink{place}")) is not { } item) continue;
            item.Count = pack.Values.Whole($"ILinkCnt{place}", 1);
            items.Add(item);
        }
        return items;
    }

    private TacticsItemKind KindOf(TacticsEntity entity)
    {
        var tag = entity.Values.Word("Tag Name");
        var source = entity.Values.Word("EntPath");
        // Two keys may come from one file and still open different doors.
        var name = source + "|" + tag;
        if (source.Length > 0 && _kinds.TryGetValue(name, out var known)) return known;
        var values = entity.Values;
        var kind = new TacticsItemKind(values.Word("Display Name"), tag, entity.Kind, values.Number("Weight"), values.Whole("ValueBase"), values.Word("Sprite"))
        {
            Weapon = entity.Kind == "Weapon" ? ReadWeapon(values) : null,
            Ammunition = entity.Kind == "Ammo" ? ReadAmmunition(values) : null,
            Armour = entity.Kind == "Armour" ? TacticsAttributes.Read(values, "Effect") : null,
            Remedy = entity.Kind == "Consumable" && values.Whole("Maximum") > 0 ? new(values.Whole("Minimum"), values.Whole("Maximum")) : null,
            Kit = entity.Kind == "SkillConsumable" && Enum.TryParse<TacticsSkill>(values.Word("skillType"), true, out var skill) ? (skill, values.Whole("Number of uses", 1)) : null,
        };
        if (source.Length > 0) _kinds[name] = kind;
        return kind;
    }

    private static TacticsAmmunition ReadAmmunition(IReadOnlyDictionary<string, byte[]> values) =>
        new(values.Word("Ammo Type", TacticsWeaponTable.UsualCalibre), values.Word("Ammo Variant", TacticsWeaponTable.UsualVariant), HarmOf(values, "Base Damage Type"));

    private static TacticsItemKind UsualAmmunition(TacticsWeapon gun, IReadOnlyDictionary<string, byte[]> values)
    {
        var variant = values.Word("Default Ammo Variant", TacticsWeaponTable.UsualVariant);
        return new(gun.Calibre, "", "Ammo", 0, 0, "") { Ammunition = new(gun.Calibre, variant, gun.Harm) };
    }

    private static TacticsWeapon ReadWeapon(IReadOnlyDictionary<string, byte[]> values)
    {
        var modes = new List<TacticsWeaponMode>();
        for (var number = 0; number < MostModes; number++)
        {
            var mode = values.Inner($"Mode[{number}]");
            if (mode.Switch("Enable this mode")) modes.Add(ReadMode(mode, values.Whole("Critical Chance")));
        }
        var family = values.Word("Weapon Item Type", "Thrown");
        var magazine = values.Whole("Magazine capacity");
        return new(family, values.Whole("Minimum Damage", 1), values.Whole("MaximumDamage", 1), HarmOf(values, "Default Base Damage Type"),
            magazine > 0 ? values.Word("Type of ammo", TacticsWeaponTable.UsualCalibre) : "", magazine, values.Number("Damage radius"),
            TacticsAttributes.Read(values, "Requirements").Special(TacticsStat.Strength), modes);
    }

    private static TacticsWeaponMode ReadMode(IReadOnlyDictionary<string, byte[]> mode, int critical)
    {
        var skill = Enum.TryParse<TacticsSkill>(mode.Word("Weapon Skill"), true, out var named) ? named : TacticsSkill.SmallGuns;
        var spread = Enum.TryParse<TacticsSpread>(mode.Word("Spread (Arc)"), true, out var wide) ? wide : TacticsSpread.Straight;
        return new(mode.Word("Display Name"), skill, mode.Word("Animation Name", "Single"), mode.Number("Maximum Range", TacticsWeaponTable.ArmsLengthMetres), spread,
            mode.Whole("Ammo Usage"), mode.Number("Damage Multiplier", 1), mode.Switch("Can Call Shot"), TacticsWeaponTable.ActionPoints(mode.Word("Action Cost (type)")),
            mode.Whole("Critical Chance", critical), mode.Switch("Destroy On Use"));
    }

    private static TacticsHarm HarmOf(IReadOnlyDictionary<string, byte[]> values, string name) =>
        Enum.TryParse<TacticsHarm>(values.Word(name), true, out var harm) ? harm : TacticsHarm.Normal;
}
