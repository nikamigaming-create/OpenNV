using System.Globalization;
using System.Text;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>Chooses what is said over the player's grave.</summary>
internal static class ClassicDeaths
{
    private const string Picture = "death";

    internal static ClassicEnding Choose(ClassicPlayerSession player, Random chance)
    {
        var candidates = player.Choice.Campaign == "fallout-1" ? First(player) : Second(player);
        var roll = chance.Next(candidates.Sum(row => row.Weight));
        return new(Picture, candidates.First(row => (roll -= row.Weight) < 0).Narration);
    }

    // The first game keeps no table. These are its farewells that fit any death, and the one about the
    // vault that will die of thirst for as long as that is still to be feared.
    private static (string Narration, int Weight)[] First(ClassicPlayerSession player) =>
        player.VaultNeedsWater ? [("nar_3", 1), ("nar_4", 1), ("nar_5", 1), ("nar_6", 1)] : [("nar_4", 1), ("nar_5", 1), ("nar_6", 1)];

    // The second game lists them: variable, its least value, a place that must be known, one that must not be, least level, weight, narration.
    private static (string Narration, int Weight)[] Second(ClassicPlayerSession player)
    {
        const int any = -1;
        bool Known(int area) => player.AreaKnown(area);
        return [.. Encoding.Latin1.GetString(player.Catalog.Read("data/enddeath.txt", out _)).Split('\n')
            .Select(line => line.Split('#')[0].Trim()).Where(line => line.Length > 0)
            .Select(line => line.Split(',', StringSplitOptions.TrimEntries))
            .Select(row => (Limits: row[..6].Select(field => int.Parse(field, CultureInfo.InvariantCulture)).ToArray(), Narration: row[6]))
            .Where(row => row.Limits is [var variable, var least, var known, var unknown, var level, _]
                && (variable == any || player.Doors.Globals.GetValueOrDefault(variable) >= least)
                && (known == any || Known(known)) && (unknown == any || !Known(unknown)) && player.ExperienceLevel >= level)
            .Select(row => (row.Narration, row.Limits[5]))];
    }
}
