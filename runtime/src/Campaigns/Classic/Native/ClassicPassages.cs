using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>Stairs and ladders, which keep where they lead with them.</summary>
internal static class ClassicPassages
{
    private const int Scenery = 2, Stairs = 1, LadderUp = 3, LadderDown = 4;
    private const int LastFloor = 2, Directions = 6;

    internal static bool Is(Fallout1NativeMapObject way) => way.Prototype is { ObjectType: Scenery, Subtype: Stairs or LadderUp or LadderDown };

    /// <summary>Where unscripted stairs or a ladder lead: the hex, facing and floor stored with them, on another map or this one.</summary>
    internal static ClassicMapExit? Through(ClassicMapCatalog catalog, ClassicMapLevel level, Fallout1NativeMapObject way)
    {
        if (!Is(way)) return null;
        var (place, map) = (way.Prototype.Subtype, way.InstanceValues) switch
        {
            (Stairs, [var stairs, var beyond]) => (stairs, beyond),
            (_, [var ladder]) => (ladder, 0),
            (_, [var beyond, var ladder]) => (ladder, beyond),
            _ => throw new InvalidDataException("Stairs or a ladder have no stored destination."),
        };
        var tile = place & 0x3ffffff;
        if (place is -1 or 0 || tile >= ClassicHexGrid.Count) return null;
        int rotation = place >> 26 & 7, floor = place >> 29 & 7;
        if (map <= 0) return level.Map.Elevations.ContainsKey(floor) ? new(level.Path, floor, tile, rotation) : null;
        var path = catalog.ResolveMap(map);
        if (floor <= LastFloor && rotation < Directions) return new(path, floor, tile, rotation);
        // A floor or facing no map can have leaves the player at that map's own entrance.
        var arrival = catalog.Load(path).Map;
        return new(path, arrival.EnteringElevation, arrival.EnteringTile, arrival.EnteringRotation);
    }
}
