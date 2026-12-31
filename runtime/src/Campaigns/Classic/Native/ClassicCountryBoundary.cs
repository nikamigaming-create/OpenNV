using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>Identify the invisible MAP edge immediately beyond a world travel trigger.
/// Only the overland side can use it. Static and dynamic MAP pathfinding stay unchanged.</summary>
internal static class ClassicCountryBoundary
{
    internal static HashSet<int> Find(ClassicMapCatalog catalog, ClassicMapLevel level, int elevation, ClassicMapNavigation navigation, IReadOnlySet<int> reachable)
    {
        var rows = level.Objects.TopLevelObjects.Where(o => o.Elevation == elevation && o.Tile >= 0 && (o.Flags & 1) == 0).ToArray();
        var exits = rows.Where(o => reachable.Contains(o.Tile) && Fallout1NativeObjectGraphReader.IsExitGrid(o.Prototype) &&
            o.InstanceValues.FirstOrDefault() == ClassicMapCatalog.WorldExitIndex).Select(o => o.Tile).ToHashSet();
        if (exits.Count == 0) return [];
        var blocked = navigation.Blocked;
        var exterior = new HashSet<int>();
        var pending = new Queue<int>();
        foreach (var i in Enumerable.Range(0, ClassicHexGrid.Count).Where(ClassicHexGrid.Outermost))
            if (!blocked.Contains(i) && exterior.Add(i)) pending.Enqueue(i);
        while (pending.TryDequeue(out var t))
        {
            if (reachable.Contains(t)) return [];
            foreach (var n in ClassicHexGrid.Neighbors(t))
                if (!blocked.Contains(n) && exterior.Add(n)) pending.Enqueue(n);
        }
        // A real fence, a door, a resident or a second obstacle still closes the edge.
        var at = rows.ToLookup(o => o.Tile);
        var confirmed = new Dictionary<(uint, int, int), bool>();
        var markers = new HashSet<int>();
        foreach (var tile in exits.SelectMany(ClassicHexGrid.Neighbors).Distinct().Where(blocked.Contains))
        {
            if (!ClassicHexGrid.Neighbors(tile).Any(exterior.Contains)) continue;
            var objects = at[tile].Where(row => row.Prototype.ObjectType is 1 or 2 or 3).ToArray();
            if (objects.Length != 1 || objects[0] is not { Prototype: { ObjectType: 2, Subtype: 5 } } o || (o.Flags & 0x810) != 0 ||
                ClassicHexGrid.Neighbors(tile).SelectMany(n => at[n]).Any(n => (n.Flags & 0x810) == 0x800 && n.Prototype.ObjectType is 1 or 2 or 3)) continue;
            var key = (o.Fid, o.Rotation, o.Frame);
            if (!confirmed.TryGetValue(key, out var empty))
            {
                var path = Fallout1NativePrototypeReader.ResolveArt(catalog, o.Fid);
                confirmed[key] = empty = string.Equals(Path.GetFileName(path.Replace('\\', '/')), "block.frm", StringComparison.OrdinalIgnoreCase) &&
                    !Fallout1NativeFrmReader.ReadFrame(catalog.Read(path, out _), o.Rotation, o.Frame).PaletteIndexes.Any(v => v != 0);
            }
            if (empty) markers.Add(tile);
        }
        return markers;
    }
}
