using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.SharedContent;

namespace OpenNV.Runtime.Tools.SharedContent;

/// <summary>Which packs of animals may live in which square of the open land.</summary>
internal static class WorldWildlifeRules
{
    internal static WorldWildlife Of(string game, ClassicMapCatalog catalog, ClassicCountryMap map, SharedPart part)
    {
        var recipe = ClassicWildlifeRecipe.Read(part.ReadRepository(SharedContentHost.Repository, $"runtime/{ClassicWildlifeRecipe.Path}"));
        var packs = new ClassicWildPacks(catalog, recipe);
        var known = new Numbered<WorldPack>();
        var choices = new Numbered<int[]>();
        int columns = map.Width / ClassicOverland.Square, rows = map.Height / ClassicOverland.Square;
        var squares = new int[columns * rows];
        for (var square = 0; square < squares.Length; square++)
        {
            var here = packs.Choices(square % columns * ClassicOverland.Square, square / columns * ClassicOverland.Square).Select(choice => known.Number(Pack(game, choice))).ToArray();
            squares[square] = choices.Number(here);
        }
        var rule = $"In {ClassicWildlife.Settled} of all squares where a pack may live, one does. It keeps {ClassicCountryWildlife.Clear} m away from towns, out of water and off slopes over 1.6.";
        return new(rule, ClassicOverland.Square, columns, squares, choices.All, known.All, [.. recipe.Beasts.Select(beast => new WorldBeast(SharedIdentity.Creature(game, beast.Art),
            beast.Walk, beast.Run, beast.Girth, beast.Timid, [.. (beast.Hunts ?? []).Select(prey => SharedIdentity.Creature(game, prey))]))]);
    }

    private static WorldPack Pack(string game, ClassicWildPacks.Choice choice) => new(choice.Chance, choice.Least, choice.Most,
        [.. choice.Kinds.Select(kind => new WorldPackKind(SharedIdentity.Creature(game, kind.Record.Kind.Art), kind.Share))]);

    /// <summary>Gives equal rows the same number.</summary>
    private sealed class Numbered<T>
    {
        private readonly Dictionary<string, int> _known = [];
        private readonly List<T> _rows = [];
        internal T[] All => [.. _rows];

        internal int Number(T row)
        {
            var text = System.Text.Json.JsonSerializer.Serialize(row);
            if (_known.TryGetValue(text, out var number)) return number;
            _rows.Add(row);
            return _known[text] = _rows.Count - 1;
        }
    }
}
