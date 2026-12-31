using System.Globalization;
using System.Text;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>One journal entry: the campaign variable it follows, and the values from which it is shown and struck out.</summary>
internal sealed record ClassicQuest(string Name, int Variable, int Shown, int Done, int Area = 0);

/// <summary>The quest list of each classic campaign.</summary>
internal static class ClassicJournal
{
    // The first campaign keeps its journal in the program, up to nine for each town: title, variable, and two means finished.
    private static readonly (int Title, int Variable)[] First =
    [
        (701, 238), (702, 309), (703, 308), (704, 101), (705, 188),
        (721, 239), (722, 240), (723, 103), (724, 43),
        (731, 144), (732, 105), (733, 143), (734, 145), (735, 104), (736, 555),
        (751, 29), (752, 31),
        (761, 100), (762, 112), (763, 111), (764, 106), (765, 107),
        (771, 108), (772, 109),
        (791, 140), (792, 139),
        (801, 135), (802, 127), (803, 129), (804, 133), (805, 138), (806, 130), (807, 128),
    ];

    internal static ClassicQuest[] Read(ClassicMapCatalog catalog)
    {
        if (catalog.Campaign == "fallout-1")
        {
            var titles = ClassicItemDefinitions.Messages(catalog.Read("text/english/game/pipboy.msg", out _));
            return [.. First.Select(row => new ClassicQuest(titles[row.Title], row.Variable, 1, 2, row.Title / 10))];
        }
        var names = ClassicItemDefinitions.Messages(catalog.Read("text/english/game/quests.msg", out _));
        return [.. Encoding.Latin1.GetString(catalog.Read("data/quests.txt", out _)).Split('\n').Select(line => line.Split('#')[0].Trim()).Where(line => line.Length > 0)
            .Select(line => line.Split(',').Select(value => int.Parse(value.Trim(), CultureInfo.InvariantCulture)).ToArray())
            .Select(row => new ClassicQuest(names.GetValueOrDefault(row[1], "quest " + row[1]), row[2], row[3], row[4], row[0]))];
    }
}
