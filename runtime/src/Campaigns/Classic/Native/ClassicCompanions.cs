using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>A companion's arrival on another map: whom it copies and under which number it now stands there.</summary>
internal sealed record ClassicResidentMove(string FromMap, string FromSha256, int FromSerial, int Pid, int Serial, int Tile, int Elevation);

internal sealed partial class ClassicPlayerSession
{
    // Everybody in the party walks out with the player, on this map's other floors and on every other map.
    private void BringCompanions(string from)
    {
        if (Progress.Party.Length == 0) return;
        var free = Walkable.Where(tile => tile != Tile).OrderBy(tile => ClassicHexGrid.Distance(tile, Tile)).Take(40).ToList();
        foreach (var id in Progress.Party)
        {
            if (!id.StartsWith(from + ":", StringComparison.Ordinal)) continue;
            var serial = int.Parse(id[(from.Length + 1)..], System.Globalization.CultureInfo.InvariantCulture);
            if (Combat.Dead(from, serial) || Actors.Destroyed(from, serial)) continue;
            var tile = free.Count == 0 ? Tile : free[0];
            if (free.Count != 0) free.RemoveAt(0);
            if (from == MapPath)
            {
                var here = _level.Objects.TopLevelObjects.Single(row => row.Serial == serial);
                Actors.PreparePlacement(here, new(serial + 1, here.Pid, tile, Elevation, (here.Flags & 1) == 0))();
                continue;
            }
            // Whoever has been here before takes up the same place in the world again.
            var chain = Progress.PartyTrail.FirstOrDefault(row => row.Contains(id)) ?? [id];
            var known = chain.FirstOrDefault(row => row.StartsWith(MapPath + ":", StringComparison.Ordinal));
            var arrived = known is null ? Residents.Follow(from, serial, MapPath, tile, Elevation) : int.Parse(known[(MapPath.Length + 1)..], System.Globalization.CultureInfo.InvariantCulture);
            RefreshResidents();
            Actors.Succeed(from, serial, MapPath, arrived, tile, Elevation);
            Combat.Succeed(from, serial, MapPath, arrived);
            Inventory.Succeed(from, serial, MapPath, arrived);
            var name = $"{MapPath}:{arrived}";
            Progress = Progress with
            {
                Party = [.. Progress.Party.Select(row => row == id ? name : row)],
                PartyTrail = [.. Progress.PartyTrail.Where(row => !row.Contains(id)), known is null ? [.. chain, name] : chain],
            };
        }
        RefreshResidents();
    }
}
