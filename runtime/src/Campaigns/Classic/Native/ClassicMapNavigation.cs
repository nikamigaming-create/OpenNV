using System.Runtime.CompilerServices;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>Current source floors and MAP collision flags. Scripted changes require their world owner.</summary>
internal sealed class ClassicMapNavigation
{
    internal ClassicHexSet Walkable { get; }
    internal ClassicHexSet Blocked { get; }
    internal ClassicHexSet FloorBacked { get; }

    // The floor plan of a loaded map never changes.
    private static readonly ConditionalWeakTable<object, ClassicHexSet> Floors = [];

    // The floor and source obstacles stay immutable between passage changes.
    // Only the small set of live critter hexes changes as they move.
    internal ClassicMapNavigation(ClassicMapNavigation passages, HashSet<int> occupied)
    {
        FloorBacked = passages.FloorBacked;
        var taken = new ClassicHexSet(occupied);
        Blocked = passages.Blocked.With(taken);
        Walkable = passages.Walkable.Without(taken);
    }

    internal ClassicMapNavigation(Fallout1NativeMap map, Fallout1NativeObjectGraph graph, int elevation,
        Func<Fallout1NativeMapObject, bool?>? dynamicBlock = null,
        Func<Fallout1NativeMapObject, int>? currentTile = null)
    {
        var tiles = map.Elevations[elevation];
        var blocked = new HashSet<int>();
        foreach (var placed in graph.TopLevelObjects.Where(row => row.Elevation == elevation && row.Tile >= 0))
        {
            // OBJECT_HIDDEN / OBJECT_NO_BLOCK do not collide. Item and misc art
            // do not become solid merely because their FRM has opaque pixels.
            if ((placed.Flags & 1) != 0 || placed.Prototype.ObjectType is not (1 or 2 or 3)) continue;
            if (!(dynamicBlock?.Invoke(placed) ?? ((placed.Flags & 0x10) == 0))) continue;
            var tile = currentTile?.Invoke(placed) ?? placed.Tile;
            blocked.Add(tile);
            if ((placed.Flags & 0x800) != 0) blocked.UnionWith(ClassicHexGrid.Neighbors(tile));
        }
        if (ClassicFinishedHall.Of(map.Name, elevation) is { } hall) blocked.UnionWith(Enumerable.Range(0, ClassicHexGrid.Count).Where(tile => hall.Shut(ClassicHexGrid.FloorIndex(tile))));
        blocked.UnionWith(ClassicOpenBacks.Of(map, graph, elevation).Hexes);
        Blocked = new(blocked);
        FloorBacked = Floors.GetValue(tiles, _ => new(Enumerable.Range(0, ClassicHexGrid.Count).Where(tile => (tiles[ClassicHexGrid.FloorIndex(tile)] & 0xfff) != 1)));
        Walkable = FloorBacked.Without(Blocked);
    }
}
