using System.Buffers.Binary;

namespace OpenNV.Runtime.Content;

internal sealed record FalloutWeaponPresentation(FalloutFormKey Form, FalloutNpcAppearancePart? Model,
    string AnimationGroup, float AnimationMultiplier, byte Grip)
{
    // The two games number the same grips and movements differently, and the
    // numbers never clash. New Vegas still carries a few things numbered the older way.
    internal bool StandaloneFallout3 { get; init; }
    internal string? HandGripGroup => Grip switch
    {
        255 => null,
        >= 171 and <= 173 => AnimationGroup + "handgrip" + (Grip - 170),
        >= 230 and <= 235 => AnimationGroup + "handgrip" + (Grip - 229),
        _ => throw new NotSupportedException($"WEAP grip {Grip} is unbound.")
    };
    internal int ClipSize { get; init; }
    internal int ConditionHealth { get; init; }
    internal byte AmmoUse { get; init; }
    internal byte ReloadAnimation { get; init; }
    internal byte AttackAnimation { get; init; }
    internal float AttackMultiplier { get; init; } = 1;
    internal bool Automatic { get; init; }
    internal float SourceFireRate { get; init; }
    internal float AttackShotsPerSecond { get; init; }
    internal bool NpcsUseAmmo { get; init; }
    // GECK Weapons: seconds per generated round, directly into the clip;
    // positive values disable manual reload. Zero disables regeneration.
    // https://geckwiki.com/index.php/Weapons
    internal float AmmoRegenerationSeconds { get; init; }
    /// <summary>After how many shots one of them costs nothing; 0 for never.</summary>
    internal int FreeShotEvery { get; init; }
    internal float SightFieldOfViewDegrees { get; init; }
    internal bool FirstPersonIronSightsAnimation { get; init; } = true;
    internal bool ThirdPersonIronSightsAnimation { get; init; } = true;
    internal string AimGroup(bool firstPerson, bool aiming) => AnimationGroup +
        (aiming && (firstPerson ? FirstPersonIronSightsAnimation : ThirdPersonIronSightsAnimation) ? "aimis" : "aim");
    internal int EquipmentType { get; init; }
    internal uint WeaponAnimationType { get; init; }
    internal uint OnHitBehavior { get; init; }
    internal bool IsMeleeWeapon => (EquipmentType is 3 or 4 || WeaponAnimationType is 0 or 1 or 2) && WeaponAnimationType is not (11 or 12);
    // One grenade is filed with the mines and is thrown like any other.
    internal bool IsMine => EquipmentType == 6 && WeaponAnimationType != 10 || WeaponAnimationType is 11 or 12;
    /// <summary>Used without anything leaving it: binoculars, a camera, a pointer whose script does the rest. It may still use up film or a charge.</summary>
    internal bool IsNonDischargeAction => !IsMeleeWeapon && !IsMine && !HasProjectile;
    internal bool HasProjectile { get; init; }
    internal bool IsThrownWeapon => WeaponAnimationType is 10 or 13;
    internal bool Playable { get; init; }
    internal bool Embedded { get; init; }
    internal FalloutFormKey? BipedList { get; init; }
    internal bool DefaultUnarmed { get; init; }
    internal string? EmbeddedNodeName { get; init; }

    internal string ResolveEmbeddedProjectileNode(IEnumerable<string> sourceNodes)
    {
        // The node the weapon names, else any place shots leave from, else the hand on the side the name speaks of.
        var nodes = sourceNodes.ToArray();
        var left = EmbeddedNodeName?.Contains("LHand", StringComparison.OrdinalIgnoreCase) == true;
        return nodes.FirstOrDefault(name => name.Equals(EmbeddedNodeName, StringComparison.Ordinal)) ??
            nodes.FirstOrDefault(name => name.Equals(EmbeddedNodeName, StringComparison.OrdinalIgnoreCase)) ??
            nodes.FirstOrDefault(name => name.StartsWith("ProjectileNode", StringComparison.OrdinalIgnoreCase)) ??
            nodes.FirstOrDefault(name => name.Equals(left ? "Bip01 L Hand" : "Bip01 R Hand", StringComparison.OrdinalIgnoreCase)) ??
            nodes.FirstOrDefault(name => name.Equals("Weapon", StringComparison.OrdinalIgnoreCase)) ??
            throw new NotSupportedException($"Embedded weapon {Form} has no node {EmbeddedNodeName} and no hand to fire from.");
    }
    internal float Reach { get; init; }
    internal float MaximumRange { get; init; }
    internal string? ShellModel { get; init; }
    // NAM0=None is distinct from a source ammo list whose rounds are absent.
    internal bool HasAmmunitionSource { get; init; }
    internal static bool IsAttackGroup(string group) => group.StartsWith("attack", StringComparison.Ordinal) ||
        group is "placemine" or "placemine2";
    internal string AttackGroup => AttackAnimation switch
    {
        26 => "attackleft",
        32 => "attackright",
        38 => "attack3",
        44 => "attack4",
        50 => "attack5",
        56 => "attack6",
        62 => "attack7",
        68 => "attack8",
        74 => "attackloop",
        80 => "attackspin",
        86 => "attackspin2",
        97 or 102 => "placemine",
        103 or 108 => "placemine2",
        109 or 114 => "attackthrow",
        115 or 120 => "attackthrow2",
        121 or 126 => "attackthrow3",
        127 or 132 => "attackthrow4",
        133 or 138 => "attackthrow5",
        144 => "attack9",
        150 => "attackthrow6",
        156 => "attackthrow7",
        162 => "attackthrow8",
        255 when WeaponAnimationType is 0 or 1 or 2 => "attackleft",
        255 when WeaponAnimationType is 3 or 4 => "attackright",
        255 when WeaponAnimationType is 10 or 13 => "attackthrow",
        255 when WeaponAnimationType is 11 or 12 => "placemine",
        255 => "attackright",
        _ => throw new NotSupportedException($"WEAP attack group {AttackAnimation} has no selection owner.")
    };
    /// <summary>The names under which somebody may know how to use this, the best first.</summary>
    internal string[] AttackGroups => [.. new[] { AttackGroup, "attack", "attackloop", "attackleft", "attackright", "attackspin", "attack3", "attack4", "attack5", "attack6", "attack7", "attack8" }.Distinct().Select(group => AnimationGroup + group)];
    /// <summary>What serves where the files leave out the movement asked for: the other hand's, or the plain way of laying a mine.</summary>
    internal static string? Instead(string group) => group.Contains("attackleft", StringComparison.Ordinal) ? group.Replace("attackleft", "attackright", StringComparison.Ordinal) :
        group.Contains("attackright", StringComparison.Ordinal) ? group.Replace("attackright", "attackleft", StringComparison.Ordinal) : group == "placemine2" ? "placemine" : null;
    internal IReadOnlyList<FalloutFormKey> Ammunition { get; init; } = [];
    internal IReadOnlyDictionary<string, FalloutFormKey> Sounds { get; init; } = new Dictionary<string, FalloutFormKey>();
    internal string ReloadGroup => ReloadAnimation < 23 ? "reload" + "abcdefghijklmnopqrswxyz"[ReloadAnimation] :
        throw new NotSupportedException($"WEAP reload group {ReloadAnimation} is unbound.");

    /// <summary>The movement for loading it, or when the files leave that one out, the first other one for a weapon held this way.</summary>
    internal string? FindReload(FalloutActorAnimationResources files, string directory, string group) => files.Find(directory, AnimationGroup + group) ??
        "abcdefghijklmnopqr".Select(letter => files.Find(directory, AnimationGroup + "reload" + letter)).FirstOrDefault(path => path is not null);

    /// <summary>What can be loaded into a weapon at all: rounds, and whatever lies about for the launcher that throws it.</summary>
    internal static bool CanLoad(string kind) => kind is "AMMO" or "MISC" or "BOOK" or "ALCH" or "INGR" or "ARMO" or "KEYM" or "IMOD" or "CMNY";

    internal static bool IsSupportedDnamExtent(int length) => length is
        120 or 124 or 136 or 164 or 172 or 180 or 196 or 200 or 204;

    internal static uint ReadScriptAnimationType(FalloutPluginRecord weapon)
    {
        if (weapon.Signature != "WEAP") throw new InvalidDataException("Weapon animation query requires WEAP.");
        var data = weapon.ReadSubrecords().Single(field => field.Signature == "DNAM").Data.Span;
        if (!IsSupportedDnamExtent(data.Length)) throw new NotSupportedException($"WEAP DNAM extent {data.Length} is unbound.");
        return ScriptAnimationType(BinaryPrimitives.ReadUInt32LittleEndian(data));
    }

    internal const uint BareHands = 1;
    // GetWeaponAnimType exposes the animation group, not the WEAP DNAM type.
    internal static uint ScriptAnimationType(uint weaponType) => weaponType switch
    {
        0 => 1,
        1 => 2,
        2 => 3,
        3 or 4 => 4,
        5 or 7 => 5,
        6 => 6,
        8 => 7,
        9 => 8,
        10 or 13 => 9,
        11 => 10,
        12 => 11,
        _ => 0,
    };

    internal static FalloutWeaponPresentation Read(FalloutPluginStack records, FalloutFormKey key, bool firstPerson = true,
        byte weaponMods = 0, IFalloutFormLists? formLists = null)
    {
        var weapon = records.GetEffective(key);
        if (weapon.Signature != "WEAP") throw new InvalidDataException("Equipped weapon is not WEAP.");
        var fields = weapon.ReadSubrecords().ToArray();
        var embeddedNodeFields = fields.Where(field => field.Signature == "NNAM").ToArray();
        if (embeddedNodeFields.Length > 1) throw new InvalidDataException("Weapon embedded node is duplicated.");
        if (embeddedNodeFields.Length == 1 && embeddedNodeFields[0].Data.Length == 0)
            throw new InvalidDataException("Weapon embedded node lacks its source string terminator.");
        var embeddedNode = embeddedNodeFields.Length == 0 ? null : FalloutDialogueTopic.Text(embeddedNodeFields[0].Data.Span);
        var data = fields.Single(field => field.Signature == "DNAM").Data.Span;
        if (!IsSupportedDnamExtent(data.Length)) throw new NotSupportedException($"WEAP DNAM extent {data.Length} is unbound.");
        var type = BinaryPrimitives.ReadUInt32LittleEndian(data);
        var group = type switch
        {
            0 => "h2h",
            1 => "1hm",
            2 => "2hm",
            3 or 4 => "1hp",
            5 or 7 => "2hr",
            6 => "2ha",
            8 => "2hh",
            9 => "2hl",
            10 or 13 => "1gt",
            11 => "1lm",
            12 => "1md",
            _ => throw new NotSupportedException($"WEAP animation type {type} is unbound.")
        };
        var multiplier = BinaryPrimitives.ReadSingleLittleEndian(data[4..]);
        if (multiplier == 0) multiplier = 1; // the gas that burns when lit is a weapon nobody holds
        if (!float.IsFinite(multiplier) || multiplier < 0) throw new InvalidDataException("WEAP animation multiplier is invalid.");
        var sightFov = BinaryPrimitives.ReadSingleLittleEndian(data[28..]);
        if (!float.IsFinite(sightFov) || sightFov < 0 || sightFov >= 180)
            throw new InvalidDataException("WEAP sight field of view is invalid.");
        var model = fields.SingleOrDefault(field => field.Signature == "WNAM").Data;
        var owner = weapon;
        if (firstPerson && !model.IsEmpty)
        {
            if (model.Length != 4) throw new InvalidDataException("WEAP first-person model FormID has an invalid extent.");
            var id = BinaryPrimitives.ReadUInt32LittleEndian(model.Span);
            if (id != 0)
            {
                owner = records.GetEffective(weapon.Plugin.AdjustFormId(id));
                if (owner.Signature != "STAT") throw new InvalidDataException("Player weapon model must resolve to STAT.");
            }
        }
        var itemData = fields.Single(field => field.Signature == "DATA").Data.Span;
        if (itemData.Length != 15) throw new NotSupportedException($"WEAP DATA extent {itemData.Length} is unbound.");
        var equipment = fields.Single(field => field.Signature == "ETYP").Data.Span;
        if (equipment.Length != sizeof(int)) throw new InvalidDataException("WEAP equipment type extent is invalid.");
        var equipmentType = BinaryPrimitives.ReadInt32LittleEndian(equipment);
        if (equipmentType is < -1 or > 13) throw new NotSupportedException($"WEAP equipment type {equipmentType} is unbound.");
        FalloutFormKey? Form(string signature)
        {
            var bytes = fields.SingleOrDefault(field => field.Signature == signature).Data;
            if (bytes.IsEmpty) return null;
            if (bytes.Length != 4) throw new InvalidDataException($"WEAP {signature} FormID extent is invalid.");
            var id = BinaryPrimitives.ReadUInt32LittleEndian(bytes.Span);
            return id == 0 ? null : weapon.Plugin.AdjustFormId(id);
        }
        var ammunition = new List<FalloutFormKey>();
        IReadOnlyList<FalloutFormKey>? currentAmmunition = null;
        var ammunitionSource = Form("NAM0");
        if (ammunitionSource is { } ammo)
        {
            var source = records.GetEffective(ammo);
            if (source.Signature == "AMMO") ammunition.Add(ammo);
            else if (source.Signature == "FLST")
            {
                if (formLists is not null)
                {
                    currentAmmunition = new FalloutTypedFormList(records, ammo, CanLoad, formLists);
                    _ = currentAmmunition.Count;
                }
                if (formLists is null)
                    foreach (var member in FalloutFormList.Read(records, ammo).Members)
                    {
                        if (member is not { } entry) throw new InvalidDataException("Weapon ammunition list has a null member.");
                        if (!CanLoad(records.GetEffective(entry).Signature)) throw new NotSupportedException("Weapon ammunition list contains a non-AMMO entry.");
                        ammunition.Add(entry);
                    }
                if (currentAmmunition is null && ammunition.Count == 0) throw new NotSupportedException("Weapon ammunition list has no source AMMO entries.");
            }
            else throw new NotSupportedException("WEAP ammunition is neither AMMO nor FLST.");
        }
        var sounds = new Dictionary<string, FalloutFormKey>();
        foreach (var (name, signature) in new[] { ("equip", "NAM9"), ("unequip", "NAM8"), ("empty", "TNAM"), ("shoot", "XNAM") })
            if (Form(signature) is { } sound)
            {
                if (records.GetEffective(sound).Signature != "SOUN") throw new InvalidDataException("Weapon sound is not SOUN.");
                sounds.Add(name, sound);
            }
        if (!firstPerson)
        {
            sounds.Remove("shoot");
            var spatial = fields.FirstOrDefault(field => field.Signature == "SNAM").Data;
            if (!spatial.IsEmpty)
            {
                if (spatial.Length != 4) throw new InvalidDataException("Weapon spatial shot sound extent is invalid.");
                if (weapon.Plugin.AdjustOptionalFormId(BinaryPrimitives.ReadUInt32LittleEndian(spatial.Span)) is { } sound)
                    sounds.Add("shoot", sound);
            }
        }
        var result = new FalloutWeaponPresentation(key, owner.ReadSubrecords().Any(field => field.Signature == "MODL")
            ? FalloutNpcAppearanceResolver.ReadModel(records, owner, "weapon", "MODL", "MODS", "MODD", 0, null) : null, group, multiplier, data[13])
        {
            StandaloneFallout3 = records.IsStandaloneFallout3,
            ClipSize = itemData[14],
            ConditionHealth = BinaryPrimitives.ReadInt32LittleEndian(itemData[4..]),
            AmmoUse = data[14],
            ReloadAnimation = data[15],
            AttackAnimation = data[41],
            AttackMultiplier = BinaryPrimitives.ReadSingleLittleEndian(data[60..]),
            Automatic = (data[12] & 2) != 0,
            Playable = (data[12] & 0x80) == 0,
            Embedded = (data[12] & 0x20) != 0,
            DefaultUnarmed = key == records.RuntimeFormKey(Definitions.FalloutEngineForms.DefaultUnarmedWeapon),
            EmbeddedNodeName = string.IsNullOrEmpty(embeddedNode) ? null : embeddedNode,
            SourceFireRate = BinaryPrimitives.ReadSingleLittleEndian(data[64..]),
            AttackShotsPerSecond = BinaryPrimitives.ReadSingleLittleEndian(data[64..]) * BinaryPrimitives.ReadSingleLittleEndian(data[60..]),
            NpcsUseAmmo = (BinaryPrimitives.ReadUInt32LittleEndian(data[56..]) & 2) != 0,
            AmmoRegenerationSeconds = data.Length >= 180 ? FalloutProjectile.Number(data, 176) : 0,
            SightFieldOfViewDegrees = sightFov,
            FirstPersonIronSightsAnimation = (data[12] & 0x40) == 0,
            ThirdPersonIronSightsAnimation = (BinaryPrimitives.ReadUInt32LittleEndian(data[56..]) & 0x100) == 0,
            EquipmentType = equipmentType,
            BipedList = Form("BIPL"),
            WeaponAnimationType = type,
            OnHitBehavior = BinaryPrimitives.ReadUInt32LittleEndian(data[52..]),
            Reach = FalloutProjectile.Number(data, 8),
            MaximumRange = FalloutProjectile.Number(data, 48),
            HasAmmunitionSource = ammunitionSource is not null,
            HasProjectile = BinaryPrimitives.ReadUInt32LittleEndian(data[36..]) != 0 || (currentAmmunition ?? ammunition).Any(round => records.GetEffective(round) is { Signature: "AMMO" } kind &&
                kind.ReadSubrecords().FirstOrDefault(field => field.Signature == "DAT2").Data is { Length: >= 8 } more && BinaryPrimitives.ReadUInt32LittleEndian(more.Span[4..]) != 0),
            Ammunition = currentAmmunition ?? ammunition,
            Sounds = sounds,
            ShellModel = FalloutNpcAppearanceResolver.PathField(weapon, "MOD2", "meshes", false, fields)
        };
        if (result.AmmoRegenerationSeconds < 0 || result.AmmoRegenerationSeconds > 0 &&
            (!result.HasAmmunitionSource || result.ClipSize <= 0))
            throw new InvalidDataException("Weapon regeneration has no positive magazine/ammunition source.");
        return FalloutWeaponModifications.Apply(records, result, weaponMods, firstPerson);
    }
}
