using System.Runtime.InteropServices;
using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.SharedContent;

namespace OpenNV.Runtime.Tools.SharedContent;

/// <summary>Raises the open land as the game does and writes it down.</summary>
internal static class WorldLandMaker
{
    private const uint Shown = ClassicWorldPreview.SharedLayer | ClassicWorldPreview.ModelView | ClassicWorldPreview.CaveCeilingLayer;
    private const string GrassRule =
        "In each square of Every metres there is one chance for a tuft, at a random spot in it: none within 6 m of a road, in the bed of a wash (Washes over 0.5), in water " +
        "or on a slope over 0.62. Otherwise smoothstep(0.38, 0.66, n - 0.07 + 0.3 (1.6 Washes + clamp(0.1 Hollow, -0.25, 0.25))) x (1 - 0.55 Rugged), and only 0.15 of that on " +
        "slopes over 0.5. n is soft noise between 0 and 1 of three octaves, the widest of 50 cells.";

    private const string PlotRule =
        "A point [x, y, z] of a map lies on the land at At[0] * East + At[1] * South + [x - Middle[0], z - Middle[2]] along X and Z, and at Level + Above + y - Middle[1] in height.";

    internal static void Make(WorldMaking making, ClassicMapCatalog catalog, SharedPart part)
    {
        var country = new ClassicCountry();
        making.Parent.AddChild(country);
        try
        {
            country.Configure(catalog, new ClassicArtCache(path => catalog.Read(path, out _)), making.Assets);
            country.Finish();
            using var book = new SceneBook(part, making.Stage, WorldParts.Land, Shown);
            part.Document(WorldParts.Land, Describe(making, catalog, country, part, book), SharedOrigin.Local);
        }
        finally
        {
            making.Parent.RemoveChild(country);
            country.Free();
        }
    }

    private static WorldLand Describe(WorldMaking making, ClassicMapCatalog catalog, ClassicCountry country, SharedPart part, SceneBook book)
    {
        foreach (var missing in country.Growth.Missing.Concat(country.Sites.Missing)) part.Unsupported(missing, "OpenNV itself could not put it up.");
        part.Unsupported("Towns seen from far away", "They are made of the maps themselves, which world holds one by one.");
        var map = country.Map;
        var look = book.Surfaces.Number(country.Land.Drift());
        var seen = Seen(country, book);
        var growth = Growth(country.Growth, book);
        using var air = ClassicCountrySky.Air();
        foreach (var reason in SharedAir.LeftOut(air)) part.Unsupported("air", reason);
        var models = growth.Select(kind => kind.Model).Concat(map.Sites.SelectMany(site => site.Things).Select(thing => thing.Model));
        return new(map.Width, map.Height, ClassicCountryMap.Metres, ClassicCountryMap.Sea, (ClassicCountryMap.East * ClassicCountryMap.Metres).Row(),
            (ClassicCountryMap.South * ClassicCountryMap.Metres).Row(), Cells(country.Map, WorldLandColours.FromAbove(country, country.Map, country.Land), book.Numbers), look, [.. map.Places.Select(place => Town(making.Game, catalog, place))],
            [.. map.Roads.Select(road => new WorldRoad([.. road.Select(at => at.Row())]))],
            [.. map.Sites.Select(site => new WorldSite(site.Recipe.Name, site.Recipe.Story, site.At.Row(), site.Yaw, site.Level, site.Recipe.Clear))], seen, growth, Grass(ClassicCountryKind.All),
            WorldWildlifeRules.Of(making.Game, catalog, map, part), Sun(), SharedAir.Read(air), book.Close(), [.. models.Distinct().Order(StringComparer.Ordinal)], Plot());
    }

    internal static SharedLight Sun()
    {
        var sun = ClassicCountrySky.Sun();
        try { return SharedLight.Read(sun, sun.Transform); }
        finally { sun.Free(); }
    }

    internal static WorldCells Cells(ClassicCountryTerrain map, byte[] colours, SharedArrays numbers) =>
        new(numbers.Add<float>(map.Heights), numbers.Add<float>(map.Road), numbers.Add(MemoryMarshal.Cast<bool, byte>(map.Water)), numbers.Add<float>(map.Washes),
            numbers.Add<float>(map.Hollow), numbers.Add<float>(map.Rugged), numbers.Add<byte>(colours, 3));

    private static WorldPlot Plot() => new(PlotRule, ClassicCountry.Middle.Row(), [ClassicCountryMap.HalfAcross, ClassicCountryMap.HalfAlong], ClassicCountry.MapAbove);

    private static WorldTown Town(string game, ClassicMapCatalog catalog, ClassicCountryPlace place) => new(place.Name, place.At.Row(), place.Level, place.Under, place.AtSea,
        [.. place.Ways.Select(way =>
        {
            var arrival = way.Resolve(catalog);
            return new WorldEntry(way.Name, new(arrival.Elevation, arrival.Tile, arrival.Rotation, SharedIdentity.Map(game, arrival.MapPath)), way.Known);
        })]);

    // Hand-made sites, boards at the roads and the ways into what lies under the ground. Growth has a list of its own.
    private static WorldSeen[] Seen(ClassicCountry country, SceneBook book)
    {
        var things = country.Sites.GetChildren().SelectMany(site => site.GetChildren()).Concat(country.Signs.GetChildren())
            .Concat(country.GetChildren().Where(node => node.Name.ToString().StartsWith("WayIn", StringComparison.Ordinal))).OfType<Node3D>();
        List<WorldSeen> seen = [];
        foreach (var thing in things)
            if (book.Shapes.Number(thing, _ => false) is { } shape)
                seen.Add(new(thing.HasMeta("source_site") ? thing.GetMeta("source_site").AsString() : thing.GetParent() == country.Signs ? "sign" : "way in",
                    shape, book.Shapes.Place(thing.Transform), Models: thing.HasMeta("source_model") ? [thing.GetMeta("source_model").AsString()] : null));
        return [.. seen];
    }

    internal static WorldGrowth[] Growth(ClassicCountryGrowth planted, SceneBook book)
    {
        var solid = ClassicCountryKind.All.ToLookup(kind => kind.Model, kind => kind.Solid);
        List<WorldGrowth> growth = [];
        foreach (var kind in planted.Standing().GroupBy(plant => (plant.Model, plant.Shape)))
        {
            Transform3D[] places = [.. kind.Select(plant => plant.Place)];
            if (book.Shapes.Number(kind.Key.Shape, places) is { } shape) growth.Add(new(kind.Key.Model, shape, places.Length, solid[kind.Key.Model].First()));
        }
        return [.. growth];
    }

    internal static WorldGrass Grass(IEnumerable<ClassicCountryKind> kinds) => new(GrassRule, [.. kinds.Where(kind => kind.Ground == ClassicCountryGround.Grass)
        .Select(kind => new WorldGrassKind($"meshes/{kind.Model}.nif", kind.Every, kind.Least, kind.Most))]);
}
