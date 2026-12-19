using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>Current source floors and MAP collision flags. Scripted changes require their world owner.</summary>
internal sealed class ClassicMapNavigation
{
    internal IReadOnlySet<int> Walkable { get; }
    internal IReadOnlySet<int> Blocked { get; }
    internal IReadOnlySet<int> FloorBacked { get; }

    // The floor and source obstacles stay immutable between passage changes.
    // Only the small set of live critter hexes changes as they move.
    internal ClassicMapNavigation(ClassicMapNavigation passages, HashSet<int> occupied)
    {
        FloorBacked = passages.FloorBacked;
        var blocked = new HashSet<int>(passages.Blocked);
        blocked.UnionWith(occupied);
        Blocked = blocked;
        var legal = new HashSet<int>(passages.Walkable);
        legal.ExceptWith(occupied);
        Walkable = legal;
    }

    internal ClassicMapNavigation(Fallout1NativeMap map, Fallout1NativeObjectGraph graph, int elevation,
        Func<Fallout1NativeMapObject, bool?>? dynamicBlock = null,
        Func<Fallout1NativeMapObject, int>? currentTile = null)
    {
        var tiles = map.Elevations[elevation]; var blocked = new HashSet<int>();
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
        Blocked = blocked;
        FloorBacked = Enumerable.Range(0, ClassicHexGrid.Count)
            .Where(tile => (tiles[ClassicHexGrid.FloorIndex(tile)] & 0xfff) != 1).ToHashSet();
        Walkable = FloorBacked.Where(tile => !blocked.Contains(tile)).ToHashSet();
    }
}
