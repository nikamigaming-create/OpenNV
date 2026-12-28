using Godot;
using OpenNV.Runtime.Content;

public partial class NativePipBoyAudit
{
    // The page may leave out a figure that nobody works out yet. Anything else
    // that goes wrong with one weapon closes the whole page for its owner.
    private static void InspectWeaponDamage(string data)
    {
        RuntimeLiveContentSource.Configure(data, RuntimeLiveContentSource.FalloutNewVegasGame);
        using var records = FalloutPluginStack.Load(RuntimeLiveContentSource.Current!.PluginSources);
        var shown = 0;
        var leftOut = 0;
        var closing = new List<string>();
        foreach (var weapon in records.EffectiveRecords("WEAP"))
        {
            try
            {
                _ = FalloutInventoryItemStatistics.WholeHit(records, weapon.FormKey,
                    FalloutInventoryItemStatistics.DefaultAmmunition(records, weapon.FormKey, null));
                shown++;
            }
            catch (NotSupportedException) { leftOut++; }
            catch (Exception error) { closing.Add($"{weapon.FormKey}: {error.Message}"); }
        }
        GD.Print($"OPENNV_WEAPON_DAMAGE shown={shown} left-out={leftOut} closing={closing.Count}");
        if (closing.Count != 0) throw new InvalidDataException("Weapons that close the page that lists them: " + string.Join("; ", closing));
    }
}
