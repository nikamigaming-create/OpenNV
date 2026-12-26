using System.Buffers.Binary;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.World.Actors;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime.Campaigns.NewVegas.Opening;

internal partial class RuntimeNativeOpeningStageDriver
{
    // What the player wears and always has is read by the shared owner of protection. What a perk, an illness, something taken or a
    // condition that holds just now adds comes on top.
    private FalloutActorDefense ReadSharedPlayerDefense()
    {
        _incomingDefense ??= new(_pluginStack);
        var armor = _inventory.Equipped.Select(_pluginStack.RuntimeFormKey)
            .Where(key => _pluginStack.GetEffective(key).Signature == "ARMO").ToArray();
        var worn = _incomingDefense.Read(_raceSexContract.Player, _inventory, armor);
        var own = OwnedDefenseSpells();
        return worn with { Threshold = worn.Threshold + More(76), Resistance = worn.Resistance + More(18) };
        float More(int value) => new[] { FalloutActorValuePool.Permanent, FalloutActorValuePool.Temporary, FalloutActorValuePool.Damage }
            .SelectMany(pool => _playerSkills.Modifiers(value, pool)).Where(effect => effect.Conditions.Count != 0 || !own.Contains(effect.Spell)).Sum(effect => effect.Amount);
    }

    internal FalloutActorDefense PlayerInventoryDefense() => ReadSharedPlayerDefense();

    private HashSet<FalloutFormKey> OwnedDefenseSpells()
    {
        var owned = new HashSet<FalloutFormKey>();
        var source = FalloutActorTemplateOwner.Resolve(_pluginStack, _pluginStack.GetEffective(_raceSexContract.Player), 8);
        foreach (var (record, fieldName) in new[] { (source, "SPLO") }.Concat(_inventory.Equipped
            .Select(_pluginStack.RuntimeFormKey).Select(_pluginStack.GetEffective)
            .Where(record => record.Signature == "ARMO").Select(record => (record, "EITM"))))
            foreach (var field in record.ReadSubrecords().Where(field => field.Signature == fieldName))
            {
                if (field.Data.Length != 4) throw new InvalidDataException("Defense source spell identity has invalid extent.");
                if (record.Plugin.AdjustOptionalFormId(BinaryPrimitives.ReadUInt32LittleEndian(field.Data.Span)) is { } spell) owned.Add(spell);
            }
        return owned;
    }

    internal bool InventoryHardcore => _scripts.Session.Hardcore;
}
