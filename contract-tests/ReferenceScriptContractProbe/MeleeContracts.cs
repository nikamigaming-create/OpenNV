using System.Buffers.Binary;
using System.Text;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;

/// <summary>Heavy blows, warding them off, what a fighting style says of both, and finding the movement for a weapon.</summary>
internal static class MeleeContracts
{
    internal static void Run()
    {
        var directory = Path.Combine(Path.GetTempPath(), "opennv-melee-" + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(directory);
        try
        {
            uint next = 0x800;
            byte[] Setting(string name, float value) => Record("GMST", next++, Field("EDID", Encoding.ASCII.GetBytes(name + '\0')), Field("DATA", BitConverter.GetBytes(value)));
            var simple = new byte[64];
            BinaryPrimitives.WriteSingleLittleEndian(simple.AsSpan(32), 3);
            BinaryPrimitives.WriteSingleLittleEndian(simple.AsSpan(44), 1);
            var decisions = new byte[92];
            decisions[36] = 30;
            decisions[52] = 25;
            File.WriteAllBytes(Path.Combine(directory, "Melee.esm"), [.. Record("TES4", 0, Field("HEDR", [.. BitConverter.GetBytes(1.34f), .. new byte[8]])),
                .. Setting("fDamagePowerAttackStandBonus", 3), .. Setting("fDamagePowerAttackForwardBonus", 2), .. Setting("fDamagePowerAttackBackBonus", 1.5f), .. Setting("fDamagePowerAttackSideBonus", 1.25f),
                .. Setting("fBlockSkillBase", 5), .. Setting("fBlockSkillMult", .3f), .. Setting("fBlockAmountWeaponMult", 1), .. Setting("fBlockAmountHandToHandMult", .5f), .. Setting("fBlockMax", .2f),
                .. Record("CSTY", 0x900, Field("CSTD", decisions), Field("CSSD", simple)), .. Record("CSTY", 0x901, Field("CSSD", new byte[64]))]);
            using var records = FalloutPluginStack.Load(directory, ["Melee.esm"]);
            foreach (var (right, ahead, way, share) in new[] { (0f, 0f, "", 3f), (0, 5, "forward", 2), (1, 5, "forward", 2), (0, -5, "back", 1.5f), (-5, 1, "left", 1.25f), (5, -1, "right", 1.25f) })
            {
                Require(FalloutMeleeRules.Direction(right, ahead) == way, $"Going {right}/{ahead} is not a blow {way}.");
                Require(FalloutMeleeRules.Heavy(records, way) == share, $"A heavy blow {way} is not worth {share}.");
            }
            Require(MathF.Abs(FalloutMeleeRules.Warded(records, 0, false) - .05f) < 1e-5f && MathF.Abs(FalloutMeleeRules.Warded(records, 50, true) - .1f) < 1e-5f &&
                FalloutMeleeRules.Warded(records, 100, false) == .2f, "A block does not follow the skill, the bare hands or its limit.");
            var style = FalloutCombatStyle.Read(records.GetEffective(new("Melee.esm", 0x900)));
            Require(style is { BlockChance: 30, HeavyBlowChance: 25, MinimumRangeMultiplier: 1, MaximumRangeMultiplier: 3 }, "A fighting style lost its blocks, its heavy blows or the order of its ranges.");
            Require(FalloutCombatStyle.Read(records.GetEffective(new("Melee.esm", 0x901))) is { BlockChance: 0, HeavyBlowChance: 0 }, "A style that says nothing of blows made some up.");
        }
        finally { Directory.Delete(directory, recursive: true); }
        // One file with one movement under another name serves; a listed file that was never shipped is passed over.
        var files = new HashSet<string>(StringComparer.OrdinalIgnoreCase) { "meshes/a/2haattack.kf", "meshes/a/specialanims/1hpattackright.kf" };
        var found = new FalloutActorAnimationResources(files.Contains, folder => [.. files.Where(path => path.StartsWith(folder, StringComparison.OrdinalIgnoreCase))], path => path.EndsWith("2haattack.kf", StringComparison.OrdinalIgnoreCase) ? ["AttackLoop"] : ["AttackRight"]);
        Require(found.Variants("meshes/a", "2haattack").Count == 1 && found.SelectedGroup("meshes/a/2haattack.kf") == "AttackLoop", "A lone movement was not taken for the one its file is named after.");
        Require(found.Variants("meshes/a", "1hpattackright", ["meshes/a/specialanims/1hpattackright.kf"]).Count == 1 &&
            found.Variants("meshes/a", "2hlattackright", ["meshes/a/specialanims/2hlattackright.kf"]).Count == 0, "A movement that was never shipped is not passed over.");
        Console.WriteLine("OPENNV_MELEE_CONTRACT_PASS directions shares block-skill block-limit style-odds range-order lone-movement missing-movement");
    }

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
        byte[] data = [.. fields.SelectMany(field => field)];
        var result = new byte[24 + data.Length];
        Encoding.ASCII.GetBytes(signature, result);
        BinaryPrimitives.WriteInt32LittleEndian(result.AsSpan(4), data.Length);
        BinaryPrimitives.WriteUInt32LittleEndian(result.AsSpan(12), id);
        data.CopyTo(result, 24);
        return result;
    }

    private static void Require(bool condition, string message)
    {
        if (!condition) throw new InvalidDataException(message);
    }
}
