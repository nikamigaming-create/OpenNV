using System.Buffers.Binary;
using System.Text;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.World.Cells;

/// <summary>What a blow does in both later games: criticals, ammunition, resistances, limbs, blasts, armour that wears and a weapon that falls.</summary>
internal static class BlowContracts
{
    private const uint Rifle = 0x10, Laser = 0x11, Flamer = 0x12, Suit = 0x20, Cap = 0x21, Claw = 0x91, Man = 0x92;

    internal static void Run()
    {
        Fates();
        foreach (var name in new[] { "FalloutNV.esm", "Fallout3.esm" })
        {
            var directory = Path.Combine(Path.GetTempPath(), "opennv-blow-" + Guid.NewGuid().ToString("N"));
            Directory.CreateDirectory(directory);
            try
            {
                File.WriteAllBytes(Path.Combine(directory, name), Fixture());
                using var records = FalloutPluginStack.Load(directory, [name]);
                Exercise(records, id => new(name, id), name == "FalloutNV.esm");
            }
            finally { Directory.Delete(directory, recursive: true); }
        }
        Console.WriteLine("OPENNV_BLOW_CONTRACT_PASS limb-fates bloody-mess critical-pellets ammunition resistances claws arm-condition armor-condition difficulty armor-wear blast-shares player-body let-go throw");
    }

    private static void Fates()
    {
        FalloutBodyPart Of(byte type, byte flags, byte bursts = 0) => new(type, "", "", "", flags, 1, 25, 25, 0, bursts, 0, None, None, default, default, null, 1, "");
        var arm = Of(5, 9);
        var head = Of(1, 9);
        var trunk = Of(0, 8, 100);
        var body = new FalloutBodyPartData(new("a", 1), [trunk, head, arm]);
        var lump = new FalloutBodyPartData(new("a", 2), [trunk]);
        FalloutLimbFate Fate(uint behavior, FalloutBodyPart part, float roll, FalloutBloodyMess? mess = null, bool blast = false, FalloutBodyPartData? of = null) =>
            FalloutWeaponOnHitRules.Fate(behavior, of ?? body, part, 75, 50, mess, blast, () => roll);
        Require(Fate(0, arm, .52f) == FalloutLimbFate.Bursts && Fate(0, arm, .53f) == FalloutLimbFate.ComesOff && Fate(0, arm, .749f) == FalloutLimbFate.ComesOff && Fate(0, arm, .75f) == FalloutLimbFate.Stays,
            "An ordinary killing hit does not take three limbs of four, seven of ten of them in pieces.");
        Require(Fate(1, arm, .1f) == FalloutLimbFate.ComesOff && Fate(2, arm, .74f) == FalloutLimbFate.Bursts && Fate(3, arm, 0) == FalloutLimbFate.Stays, "A weapon did another kind of harm than its own.");
        Require(Fate(0, Of(5, 1), .1f) == FalloutLimbFate.ComesOff && Fate(0, Of(5, 8), .74f) == FalloutLimbFate.Bursts && Fate(0, Of(5, 0), 0) == FalloutLimbFate.Stays, "A limb went a way that its body does not allow.");
        Require(Fate(0, trunk, 0) == FalloutLimbFate.Stays && Fate(0, trunk, 0, blast: true) == FalloutLimbFate.Bursts && Fate(0, trunk, .99f, of: lump) == FalloutLimbFate.Bursts, "A trunk burst of a bullet, or stayed whole where its body says otherwise.");
        FalloutBloodyMess whole = new(false, false, 25, 25, 15), hurt = new(true, true, 25, 25, 15);
        Require(Fate(0, head, .99f, whole) == FalloutLimbFate.ComesOff && Fate(1, head, .99f, whole) == FalloutLimbFate.ComesOff && Fate(3, head, .49f, whole) != FalloutLimbFate.Stays && Fate(3, head, .5f, whole) == FalloutLimbFate.Stays,
            "A bloody mess did not take the head, or a sparing weapon more than half of the time.");
        Require(Fate(0, trunk, .19f, whole) == FalloutLimbFate.Bursts && Fate(0, trunk, .2f, whole) == FalloutLimbFate.Stays && Fate(0, trunk, .79f, hurt) == FalloutLimbFate.Bursts && Fate(0, trunk, .8f, hurt) == FalloutLimbFate.Stays &&
            Fate(3, trunk, .39f, hurt) == FalloutLimbFate.Bursts && Fate(3, trunk, .4f, hurt) == FalloutLimbFate.Stays, "A bloody mess burst the trunk at other odds.");
        Require(Fate(1, arm, .89f, whole) == FalloutLimbFate.ComesOff && Fate(1, arm, .9f, whole) == FalloutLimbFate.Stays && Fate(1, arm, .99f, hurt) == FalloutLimbFate.ComesOff, "A bloody mess did not add its own to a limb's odds.");
        Require(FalloutHitRules.Throw(0, 2) == .5f && FalloutHitRules.Throw(1, 2) == .75f && FalloutHitRules.Throw(3, 2) == 1 && FalloutHitRules.Throw(0, 0) == 1, "A throw does not follow its wind-up.");
    }

    private static void Exercise(FalloutPluginStack records, Func<uint, FalloutFormKey> key, bool newVegas)
    {
        var player = records.RuntimeFormKey(0x14);
        var roll = 0f;
        var values = new Dictionary<int, float> { [14] = 5 };
        using var world = new FalloutReferenceWorld(records)
        { ActorEffectCondition = (_, _) => 1, HitRoll = () => roll, PlayerPerkEntries = () => [], PlayerValue = value => values.GetValueOrDefault(value), PlayerSneaking = () => true };
        world.LoadCell(FalloutCellSceneReader.Read(records, key(0x80)));
        var claw = key(Claw);
        var man = key(Man);
        FalloutAmmoEffect stronger = new(key(0x30), FalloutAmmoEffect.Damage, 1, 1.5f);

        // Every pellet that hits badly brings all of it, and what ammunition does to a shot it does to that as well.
        var pellet = new FalloutWeaponDamage(6, 1, 50, 1);
        Require(world.Strike(pellet, player, man, key(Rifle), false, false).Amount == 26 && world.Strike(pellet with { AmmoEffects = [stronger] }, player, man, key(Rifle), false, false).Amount == 36,
            "A critical was shared among pellets or left out by the ammunition.");
        var sneaking = world.Strike(pellet, player, man, key(Flamer), false, true);
        Require(!sneaking.Critical && sneaking.Amount == 12, "A weapon that never hits badly did so from hiding.");
        var clawed = world.Strike(pellet, claw, man, null, false, false);
        roll = .99f;
        Require(clawed.Critical && clawed.Amount == 6 + 2 * 9 && !world.Strike(pellet, claw, man, null, false, false).Critical && !world.Strike(pellet, man, claw, null, false, false).Critical,
            "Claws do not hit badly for twice their worth.");

        // Armour always lets a fifth through, of the blow before the ammunition had its say.
        if (newVegas) Require(Near(new FalloutActorDefense(100, 0).Absorb(records, 30, [stronger]), 4) && Near(new FalloutActorDefense(100, 0).Absorb(records, 30), 6), "The least that gets through armour is taken of the wrong blow.");

        // What a weapon does it with is withstood by the value that it names, and by nothing else.
        values[60] = 40;
        Require(Near(world.Withstood(50, player, key(Laser), 1, null), 30) && world.Withstood(50, player, key(Rifle), 1, null) == 50 && world.Withstood(50, player, null, 1, null) == 50, "The player does not withstand energy, or withstands bullets.");
        values[60] = 130;
        Require(world.Withstood(50, player, key(Laser), 1, null) == 0, "Whoever withstands everything was hurt.");
        Require(Near(world.Withstood(50, claw, key(Laser), 1, null), 37.5f) && world.Withstood(50, man, key(Laser), 1, null) == 50, "A creature's own nature does not stand against energy.");

        // The harder the game, the less of the player's blows arrives and the more of those against them. What others do to each other stays the same.
        values[60] = 40;
        records.Difficulty.Level = FalloutDifficultyLevel.VeryHard;
        var (gives, takes) = (records.Difficulty.ByPlayer, records.Difficulty.ToPlayer);
        float Arrives(FalloutFormKey? from, FalloutFormKey to, uint? with = Rifle, bool blast = false) => world.Arrives(50, from, to, with is { } held ? key(held) : null, blast, 1, null);
        Require(gives < 1 && takes > 1 && Near(Arrives(player, man), 50 * gives) && Near(Arrives(player, claw, null), 50 * gives) && Near(Arrives(player, claw, Laser), 37.5f * gives) && Near(Arrives(player, man, null, true), 50 * gives),
            "A blow of the player's lands as in an ordinary game.");
        Require(Near(Arrives(claw, player, null), 50 * takes) && Near(Arrives(man, player, Laser), 30 * takes) && Near(Arrives(man, player, null, true), 50 * takes) && Near(Arrives(null, player, null, true), 50 * takes),
            "The player suffers as in an ordinary game.");
        Require(Arrives(claw, man, null) == 50 && Arrives(man, claw) == 50 && Arrives(player, player, null, true) == 50, "A blow that is not between the player and somebody else changed.");
        records.Difficulty.Level = FalloutDifficultyLevel.Normal;
        Require(Arrives(player, man) == 50 && Arrives(man, player) == 50, "An ordinary game changed a blow.");

        // What there is to strike with.
        Require(Near(world.StrikingValue(man, 17), 3) && Near(world.StrikingValue(man, 56), 2.5f) && world.StrikingValue(man, 28) == 100 && Near(FalloutHitRules.Arm(records, 0), .2f) && Near(FalloutHitRules.Arm(records, 50), .6f), "Strength, fists or a hurt arm count for something else.");

        // Armour.
        float Worth(float condition) => FalloutArmorDefense.ConditionShare(records, condition);
        Require(newVegas ? Worth(1) == 1 && Worth(.5f) == 1 && Near(Worth(.25f), .8f) && Near(Worth(0), .6f) : Worth(1) == 1 && Near(Worth(.5f), .6f) && Near(Worth(0), .2f), "Worn armour is worth something else in this game.");
        var pockets = new FalloutPlayerInventory();
        pockets.Add(records, key(Suit), 1, 1, true);
        pockets.Add(records, key(Cap), 1, 1, true);
        FalloutFormKey[] worn = [key(Suit), key(Cap)];
        var suit = FalloutArmorWear.Struck(records, pockets, worn, 0, 8);
        Require(suit?.FormKey == key(Suit) && Near(FalloutWeaponCondition.SelectedCondition(suit), 1 - .35f * 8 / 100) &&
            Near(FalloutWeaponCondition.SelectedCondition(FalloutArmorWear.Struck(records, pockets, worn, 5, 500)!), 1 - .35f * (newVegas ? 10 : 20) / 100), "The suit does not wear by what it met, up to its own strength.");
        Require(FalloutArmorWear.Struck(records, pockets, worn, 1, 8)?.FormKey == key(Cap) && FalloutArmorWear.Struck(records, pockets, [key(Suit)], 1, 8) is null, "A blow to the head wore something that does not cover it.");
        world.WearArmor(man, 0, 8, 1, null);
        Require(Near(FalloutWeaponCondition.SelectedCondition(world.Inventory(man, 1).Contents.Item(key(Suit))!), 1 - .35f * 8 / 100), "Somebody else's suit does not wear.");

        // A blast takes the body as a whole.
        var body = world.BodyParts(man);
        var before = world.Health(man).Current;
        var blast = world.DamageActor(man, claw, 0, 30, 1, 1, wholeBody: true);
        var limbs = world.Get(man).Injury!.LimbDamage;
        Require(blast.HealthAfter == before - 30 && Near(limbs[0], 1) && Near(limbs[7], 3.6f) && Near(limbs[10], 3.6f) && !limbs.ContainsKey(1) && !limbs.ContainsKey(5), "A blast did not hurt trunk and legs by their shares alone.");
        var hit = FalloutHitRules.PlayerSuffers(records, body, 10, 1, 1.5f);
        var blown = FalloutHitRules.PlayerSuffers(records, body, 30, null, 1);
        Require(hit.Health == 20 && hit.Limbs.Count == 1 && Near(hit.Limbs[1], 7.5f) && blown.Health == 30 && Near(blown.Limbs[7], 1.8f) && !blown.Limbs.ContainsKey(1), "The player's head or limbs bear something else.");
        var vitals = new GameplayVitals(1, 100, 100, 50, 50, 0, 200).Damage(hit.Health, hit.Limbs);
        Require(vitals.ExactHitPoints == 80 && Near(vitals.LimbDamage![1], 7.5f), "The player's losses were not kept.");

        // A weapon that somebody lets go of lies in the world.
        var place = new FalloutReferencePlacement(key(0x80), [1, 2, 3], [0, 0, 0]);
        Require(world.LetGo(man, key(Rifle), place, 1, null) && world.Inventory(man, 1).Contents.Item(key(Rifle)) is null && world.DroppedItems is [{ } lying] && lying.Base == key(Rifle) && lying.Placement.Position[2] == 3 && !world.LetGo(man, key(Rifle), place, 1, null),
            "A dropped weapon stayed in the hand, never reached the ground or fell twice.");
    }

    private static readonly FalloutBodyPartGore None = new(0, null, null, 1, null, 0);

    private static byte[] Fixture()
    {
        uint next = 0x800;
        byte[] Setting(string name, float value) => Record("GMST", next++, Field("EDID", Text(name)), Field("DATA", BitConverter.GetBytes(value)));
        byte[] Entry(uint form)
        {
            var data = new byte[8];
            UInt(data, 0, form);
            UInt(data, 4, 1);
            return Field("CNTO", data);
        }
        var creature = new byte[17];
        creature[1] = 30;
        BinaryPrimitives.WriteInt16LittleEndian(creature.AsSpan(4), 200);
        BinaryPrimitives.WriteInt16LittleEndian(creature.AsSpan(8), 9);
        creature.AsSpan(10).Fill(5);
        var man = new byte[11];
        BinaryPrimitives.WriteInt32LittleEndian(man, 100);
        man.AsSpan(4).Fill(6);
        var skills = new byte[28];
        skills.AsSpan(0, 14).Fill(15);
        skills.AsSpan(14).Fill(25);
        var config = new byte[24];
        config[8] = 1;
        var references = Join(Record("ACRE", Claw, Field("NAME", BitConverter.GetBytes(1u)), Field("DATA", new byte[24])), Record("ACHR", Man, Field("NAME", BitConverter.GetBytes(2u)), Field("DATA", new byte[24])));
        var group = new byte[24 + references.Length];
        Encoding.ASCII.GetBytes("GRUP").CopyTo(group, 0);
        UInt(group, 4, (uint)group.Length);
        UInt(group, 8, 0x80);
        UInt(group, 12, 6);
        references.CopyTo(group, 24);
        var nature = new byte[16];
        UInt(nature, 0, 4);
        var effect = new byte[72];
        UInt(effect, 0, 2);
        BinaryPrimitives.WriteInt32LittleEndian(effect.AsSpan(68), 60);
        var item = new byte[20];
        UInt(item, 0, 25);
        BinaryPrimitives.WriteInt32LittleEndian(item.AsSpan(16), 60);
        return Join(Record("TES4", 0, Field("HEDR", [.. BitConverter.GetBytes(1.34f), .. new byte[8]])),
            Setting("fDamageArmConditionBase", .2f), Setting("fDamageArmConditionMult", .8f), Setting("fArmorRatingBase", .2f), Setting("fArmorRatingMax", 1), Setting("fMaxArmorRating", 85), Setting("fMinDamMultiplier", .2f),
            Setting("fDamageToArmorPercentage", .35f), Setting("fCombatPlayerLimbDamageMult", .5f), Setting("fAVDMeleeDamageStrengthOffset", 0), Setting("fAVDMeleeDamageStrengthMult", .5f), Setting("fAVDUnarmedDamageBase", .5f),
            Setting("fDiffMultHPByPCN", 1), Setting("fDiffMultHPToPCN", 1), Setting("fDiffMultHPByPCVH", .5f), Setting("fDiffMultHPToPCVH", 2),
            Setting("fAVDUnarmedDamageMult", .05f), Setting("fAVDCritLuckBase", 0), Setting("fAVDCritLuckMult", 1), Setting("fCombatDamageBonusSneakingMult", 2), Setting("fCombatDamageBonusMeleeSneakingMult", 5),
            Setting("fAVDNPCHealthEnduranceOffset", 0), Setting("fAVDNPCHealthEnduranceMult", 0), Setting("fAVDNPCHealthLevelMult", 0),
            Record("BPTD", 0x1d, Part(0, 1, 26), Part(1, 2, 25), Part(5, 1, 28), Part(7, 1, 29), Part(10, 1, 30)),
            Record("MGEF", 0x40, Field("EDID", Text("Nature")), Field("DATA", effect)),
            Record("SPEL", 0x41, Field("EDID", Text("Hide")), Field("SPIT", nature), Field("EFID", BitConverter.GetBytes(0x40u)), Field("EFIT", item)),
            Record("CREA", 1, Field("EDID", Text("Claw")), Field("ACBS", config), Field("SPLO", BitConverter.GetBytes(0x41u)), Field("DATA", creature), Field("PNAM", BitConverter.GetBytes(0x1du)), Field("NAM4", BitConverter.GetBytes(0u))),
            Record("NPC_", 2, Field("EDID", Text("Man")), Field("ACBS", config), Entry(Rifle), Entry(Suit), Field("DATA", man), Field("DNAM", skills), Field("NAM4", BitConverter.GetBytes(0u))),
            Weapon(Rifle, 20, 100, -1), Weapon(Laser, 20, 100, 60), Weapon(Flamer, 20, 0, -1), Armor(Suit, 4, 2000, 10), Armor(Cap, 2, 1000, 3),
            Record("CELL", 0x80, Field("EDID", Text("Somewhere")), Field("DATA", [1])), group);
    }

    private static byte[] Weapon(uint id, ushort critical, float often, int resisted)
    {
        var stats = new byte[204];
        UInt(stats, 0, 5);
        UInt(stats, 104, 41);
        BinaryPrimitives.WriteInt32LittleEndian(stats.AsSpan(120), resisted);
        BinaryPrimitives.WriteSingleLittleEndian(stats.AsSpan(116), 1);
        var badly = new byte[16];
        BinaryPrimitives.WriteUInt16LittleEndian(badly, critical);
        BinaryPrimitives.WriteSingleLittleEndian(badly.AsSpan(4), often);
        var worth = new byte[15];
        BinaryPrimitives.WriteInt32LittleEndian(worth.AsSpan(4), 100);
        return Record("WEAP", id, Field("EDID", Text("Weapon" + id)), Field("MODL", Text("a.nif")), Field("DATA", worth), Field("DNAM", stats), Field("CRDT", badly));
    }

    private static byte[] Armor(uint id, uint slots, short resistance, float threshold)
    {
        var data = new byte[12];
        BinaryPrimitives.WriteInt32LittleEndian(data.AsSpan(4), 100);
        var defense = new byte[12];
        BinaryPrimitives.WriteInt16LittleEndian(defense, resistance);
        BinaryPrimitives.WriteSingleLittleEndian(defense.AsSpan(4), threshold);
        var places = new byte[8];
        UInt(places, 0, slots);
        return Record("ARMO", id, Field("EDID", Text("Armor" + id)), Field("BMDT", places), Field("DATA", data), Field("DNAM", defense));
    }

    private static byte[] Part(byte type, float multiplier, byte value)
    {
        var data = new byte[84];
        BinaryPrimitives.WriteSingleLittleEndian(data, multiplier);
        data[4] = 9;
        data[5] = type;
        data[6] = 25;
        data[7] = value;
        foreach (var at in new[] { 24, 40, 80 }) BinaryPrimitives.WriteSingleLittleEndian(data.AsSpan(at), 1);
        return Join(Field("BPNN", Text("Bone" + type)), Field("BPNT", Text("Bone" + type)), Field("BPND", data), Field("NAM1", Text("")), Field("NAM4", Text("Bone" + type)));
    }

    private static bool Near(float value, float wanted) => MathF.Abs(value - wanted) < .0005f;
    private static byte[] Text(string value) => Encoding.ASCII.GetBytes(value + '\0');
    private static byte[] Join(params byte[][] parts) => [.. parts.SelectMany(part => part)];
    private static void UInt(byte[] bytes, int offset, uint value) => BinaryPrimitives.WriteUInt32LittleEndian(bytes.AsSpan(offset), value);
    private static byte[] Field(string signature, byte[] data)
    {
        var result = new byte[6 + data.Length];
        Encoding.ASCII.GetBytes(signature, result);
        BinaryPrimitives.WriteUInt16LittleEndian(result.AsSpan(4), checked((ushort)data.Length));
        data.CopyTo(result, 6);
        return result;
    }
    private static byte[] Record(string signature, uint id, params byte[][] fields)
    {
        var data = Join(fields);
        var result = new byte[24 + data.Length];
        Encoding.ASCII.GetBytes(signature, result);
        UInt(result, 4, (uint)data.Length);
        UInt(result, 12, id);
        data.CopyTo(result, 24);
        return result;
    }
    private static void Require(bool condition, string message)
    {
        if (!condition) throw new InvalidDataException(message);
    }
}
