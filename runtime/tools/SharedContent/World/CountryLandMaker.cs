using System.Runtime.InteropServices;
using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Tactics.Content;
using OpenNV.Runtime.Campaigns.Tactics.Country;
using OpenNV.Runtime.SharedContent;

namespace OpenNV.Runtime.Tools.SharedContent;

/// <summary>What the pieces of the land of Tactics have in common while they are written down.</summary>
internal sealed record CountryMaking(Node Parent, string Game, ClassicOwnedWorldAssets Assets, StageFiles Stage);

/// <summary>Raises a piece of the land of Tactics as the game does and writes it down as those of Fallout and Fallout 2 are.</summary>
internal static class CountryLandMaker
{
    private const uint Shown = ClassicWorldPreview.SharedLayer | ClassicWorldPreview.ModelView;

    internal static void Make(CountryMaking making, TacticsCountryside side, TacticsRoads roads, string name, SharedPart part)
    {
        var country = new TacticsCountryView(side);
        making.Parent.AddChild(country);
        try
        {
            foreach (var step in country.Raise(making.Assets)) step();
            country.StandAt(null);
            using var book = new SceneBook(part, making.Stage, name, Shown);
            part.Document(name, Describe(making, country, new(making.Game, side, roads), part, book), SharedOrigin.Local);
        }
        finally
        {
            making.Parent.RemoveChild(country);
            country.Free();
        }
    }

    private static WorldLand Describe(CountryMaking making, TacticsCountryView country, CountryRoads roads, SharedPart part, SceneBook book)
    {
        var (side, ground) = (country.Side, country.Side.Ground);
        foreach (var missing in country.Growth.Missing) part.Unsupported(missing, "OpenNV itself could not put it up.");
        part.Unsupported("Animals", "None live in the open land of Tactics yet.");
        part.Unsupported("The country beyond the edge", "This is a piece of a larger land. OpenNV draws bare hills beyond it.");
        part.Unsupported("Walkable tiles", "Tactics has none. Whatever is Solid and not too steep can be walked on.");
        var look = book.Surfaces.Number(country.Land.Drift());
        var growth = WorldLandMaker.Growth(country.Growth, book);
        using var air = ClassicCountrySky.Air();
        foreach (var reason in SharedAir.LeftOut(air)) part.Unsupported("air", reason);
        return new(ground.Width, ground.Height, ClassicCountryTerrain.Metres, ClassicCountryTerrain.Sea, (ClassicCountryTerrain.East * ClassicCountryTerrain.Metres).Row(),
            (ClassicCountryTerrain.South * ClassicCountryTerrain.Metres).Row(), Cells(country, book.Numbers), look,
            [.. side.Towns.Select(town => Town(making.Game, side, town, book)), .. side.Doors.Select(door => Beneath(making.Game, door.District, door.Place))],
            roads.Roads, Sites: [.. side.Stretch.Lots.Select(lot => Site(ground, lot))], Doors(country, book), growth, WorldLandMaker.Grass(TacticsCountryView.Kinds), NoAnimals, WorldLandMaker.Sun(), SharedAir.Read(air), book.Close(),
            [.. growth.Select(kind => kind.Model).Distinct().Order(StringComparer.Ordinal)], Passages: roads.Passages, Corner: [ground.Corner.X, ground.Corner.Y]);
    }

    private static WorldSite Site(TacticsCountryGround ground, TacticsLot lot)
    {
        var at = new Vector2(lot.Dot.X, lot.Dot.Y) - ground.Corner;
        return new(lot.Name, $"Level and free on a square of {lot.Side:0} metres along x and z. Nothing stands there yet.", at.Row(), 0, ground.HeightAt(at), lot.Side / 2);
    }

    private static WorldWildlife NoAnimals { get; } = new("No animals live here yet.", TacticsCountryside.Side, 1, [0], [[]], [], []);

    private static WorldCells Cells(TacticsCountryView country, SharedArrays numbers)
    {
        var ground = country.Side.Ground;
        var walked = new float[ground.Heights.Length];
        Parallel.For(0, walked.Length, cell => walked[cell] = ground.HeightAt(new(cell % ground.Width, cell / ground.Width)));
        return WorldLandMaker.Cells(ground, WorldLandColours.FromAbove(country, ground, country.Land), numbers) with
        {
            Heights = numbers.Add<float>(walked),
            Covered = numbers.Add(MemoryMarshal.Cast<bool, byte>(ground.Covered)),
        };
    }

    private static WorldTown Town(string game, TacticsCountryside side, TacticsTown town, SceneBook book)
    {
        var mission = SharedIdentity.Mission(game, town.District.Node.File);
        var name = mission.Split('/')[^1];
        var land = town.Setup.World.Scenery!.Land;
        var strip = new DistrictGeometry(book, town.Setup.World.Sheets);
        strip.Land(side.Seams[town]);
        var from = town.Field.Position - new Vector2(town.Metres.X, town.Metres.Z);
        return new(name, side.Ground.Dot(town.District.Centre).Row(), town.District.Level - TacticsCountryGround.Lowered, Under: false, AtSea: false, Entries: [],
            new(mission, $"{DistrictParts.Module}/{name}.json", town.Metres.Row(), from.Row(), (from + town.Field.Size).Row(), TacticsCountryGround.Seam, [.. land.Stuffs], strip.Meshes.Single()));
    }

    private static WorldTown Beneath(string game, TacticsDistrict district, ClassicCountryPlace place) =>
        new(SharedIdentity.Mission(game, district.Node.File).Split('/')[^1], place.At.Row(), place.Level, Under: true, AtSea: false, Entries: []);

    private static WorldSeen[] Doors(TacticsCountryView country, SceneBook book) =>
        [.. from door in country.Doors let shape = book.Shapes.Number(door, _ => false) where shape is not null select new WorldSeen("way in", shape.Value, book.Shapes.Place(door.Transform))];
}
