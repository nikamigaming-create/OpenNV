using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Tactics.Content;
using OpenNV.Runtime.Campaigns.Tactics.Play;
using OpenNV.Runtime.Campaigns.Tactics.Scenery;
using OpenNV.Runtime.Campaigns.Tactics.Screens;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Country;

/// <summary>A stretch of the land as people know it who walk through it: its ground, the towns in it and the doors to what lies below.</summary>
internal sealed class TacticsCountryside
{
    /// <summary>How many dots of the world map it goes on, to the east and to the south.</summary>
    internal const int Side = 512;
    // Nobody can go nearer to where the drawn land ends, in cells of it.
    private const float Margin = 6;
    // So many metres from the place of a door one is in it, and so many before it the squad stands when it comes out.
    private const float Doorstep = 7, Forecourt = 15;
    // How thick the ground is and how high what stands on it, in units, for those who look over it or walk there.
    private const int Thick = 40, Tall = 6;

    internal TacticsStretch Stretch { get; }
    internal TacticsCountryGround Ground { get; }
    internal IReadOnlyList<TacticsTown> Towns { get; }

    /// <summary>What lies between each of the towns and the open land.</summary>
    internal IReadOnlyDictionary<TacticsTown, TacticsLandFabric> Seams { get; }

    /// <summary>The places that lie under the land, and where their doors are.</summary>
    internal IReadOnlyList<(TacticsDistrict District, ClassicCountryPlace Place)> Doors { get; }

    /// <summary>Says whether something that grows or lies about there stands at a spot of the ground, for somebody so wide in metres.</summary>
    internal Func<Vector2, float, bool> Blocks { get; set; } = (_, _) => false;

    private TacticsCountryside(TacticsStretch stretch, TacticsCountryGround ground, IReadOnlyList<TacticsTown> towns, IEnumerable<TacticsDistrict> doors) =>
        (Stretch, Ground, Towns, Doors, Seams) = (stretch, ground, towns, [.. doors.Zip(ground.Places)], towns.AsParallel().ToDictionary(town => town, town => TacticsSeam.Of(ground, town)));

    /// <summary>The same with the colours of the painted map. It can be done away from the main thread.</summary>
    internal static TacticsCountryside Read(TacticsContent content, TacticsRoads roads, TacticsStretch stretch, TacticsSceneryTable scenery)
    {
        using var painting = TacticsAtlas.Paint(content.Install, content.Campaign.File);
        return Read(content, roads, stretch, scenery, (corner, length) =>
        {
            using var piece = painting.GetRegion(new(corner, Vector2I.One * length));
            return piece.GetData();
        });
    }

    /// <param name="painted">Cuts a piece out of the painted world map: from which dot on, and how many to the east and to the south.</param>
    internal static TacticsCountryside Read(TacticsContent content, TacticsRoads roads, TacticsStretch stretch, TacticsSceneryTable scenery, Func<Vector2I, int, byte[]> painted)
    {
        var districts = roads.Country.Places;
        var standing = districts.Where(district => stretch.HasTown(district.Node.File)).ToArray();
        var beneath = districts.Where(district => stretch.HasDoor(district.Node.File)).ToArray();
        if (standing.Length != stretch.Towns.Count || beneath.Length != stretch.Doors.Count) throw new InvalidDataException($"Not every place of {stretch.Name} is on the world map.");
        var corner = CornerOf(roads.Country, stretch);
        var beginning = TacticsProvince.ToScene(new System.Numerics.Vector2(corner.X, corner.Y) * TacticsProvince.Scale);
        var towns = standing.AsParallel().AsOrdered()
            .Select(district => TacticsTown.Of(district, TacticsMissionSetup.Read(content, district.Node.File, [], scenery, standsInLand: true), new(beginning.X, beginning.Y))).ToArray();
        return new(stretch, new(roads, corner, Side, painted(corner, Side), towns, beneath, stretch.Lots), towns, beneath);
    }

    /// <summary>The dot of the map at which the land of a stretch begins, so that its places lie around its middle.</summary>
    internal static Vector2I CornerOf(TacticsProvince country, TacticsStretch stretch)
    {
        var dots = country.Places.Where(place => stretch.HasTown(place.Node.File) || stretch.HasDoor(place.Node.File)).Select(place => new Vector2(place.Survey.Place.X, place.Survey.Place.Y)).ToArray();
        var middle = (dots.Aggregate((one, other) => one.Min(other)) + dots.Aggregate((one, other) => one.Max(other))) / 2;
        return (Vector2I)middle.Round() - Vector2I.One * (Side / 2);
    }

    /// <summary>Where people can go in the land, and in the towns as they stand now.</summary>
    internal TacticsBoard Board() => new(new TacticsOpenLand(ColumnAt, [.. Towns.Select(town => town.Solids)]));

    private TacticsSpan? ColumnAt(int x, int z)
    {
        var ground = OnGround(new(x + .5f, 0, z + .5f));
        var at = ClassicCountryTerrain.Map(ground);
        if (IsBeyond(at) || !Ground.Dry(at)) return null;
        var top = (int)MathF.Round(Ground.HeightOn(ground) / TacticsPoint.Metres);
        // Somebody's body reaches one unit to each side of its middle, and the board looks at all columns it touches.
        return new((short)(top - Thick), (short)(Blocks(at, TacticsPoint.Metres / 2) ? top + Tall : top), SeenThrough: false);
    }

    private static Vector2 OnGround(TacticsSpot spot)
    {
        var place = spot.Metres();
        return new(place.X, place.Z);
    }

    private static bool IsBeyond(Vector2 at) => at.X < Margin || at.Y < Margin || at.X > Side - Margin || at.Y > Side - Margin;

    /// <summary>Whether somebody has come so far that only the world map leads on.</summary>
    internal static bool IsAtEnd(TacticsSpot spot)
    {
        const float Last = Margin + 2;
        var at = ClassicCountryTerrain.Map(OnGround(spot));
        return at.X < Last || at.Y < Last || at.X > Side - Last || at.Y > Side - Last;
    }

    /// <summary>Where on the world map somebody stands.</summary>
    internal TacticsPlaceOnMap Located(TacticsSpot spot) => Ground.Located(OnGround(spot));

    /// <summary>The place under the land whose door somebody stands in.</summary>
    internal TacticsDistrict? DoorAt(TacticsSpot spot)
    {
        foreach (var (district, place) in Doors)
            if (ClassicCountryTerrain.Ground(place.At).DistanceTo(OnGround(spot)) < Doorstep) return district;
        return null;
    }

    /// <summary>Where those stand who have just come out of a door.</summary>
    internal TacticsSpot Before(string mission)
    {
        var place = DoorOf(mission);
        var ground = ClassicCountryTerrain.Ground(place.At) + place.Opens * Forecourt;
        return new Vector3(ground.X, Ground.HeightOn(ground), ground.Y).Units();
    }

    /// <summary>Which way those look who have just come out of it.</summary>
    internal TacticsSpot AwayFrom(string mission)
    {
        var opens = DoorOf(mission).Opens;
        return new Vector3(opens.X, 0, opens.Y).Way();
    }

    private ClassicCountryPlace DoorOf(string mission) => Doors.Single(door => door.District.Node.File.Equals(mission, StringComparison.OrdinalIgnoreCase)).Place;

    /// <summary>Where somebody stands whom nothing has led here.</summary>
    internal TacticsSpot Start => Before(Doors[0].District.Node.File);

    internal TacticsTown? TownOf(string mission) => Towns.FirstOrDefault(town => town.District.Node.File.Equals(mission, StringComparison.OrdinalIgnoreCase));
}
