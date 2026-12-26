using OpenNV.Runtime.Campaigns.Tactics.Scenery;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Tactics;

/// <summary>Goes through every tile that stands in a mission and says what it is made of in three dimensions. Fails for files that a row names and nobody has.</summary>
internal static class OwnedScenery
{
    // The missions whose tiles must all have a row.
    private static readonly string[] Finished = ["core/mission01.mis", "core/bunker01.mis", "tutorials/tut1.mis"];
    private const int Shown = 25;

    internal static void Check(TacticsInstall install, string? newVegas)
    {
        var root = OwnedLooks.Repository();
        var table = TacticsSceneryTable.Read(File.ReadAllBytes(Path.Combine(root, "runtime", TacticsSceneryTable.Path)));
        CheckStuffs(table.Rows);
        if (newVegas is not null) CheckFiles(table.Rows, root, newVegas);
        var missions = install.Files(".mis").AsParallel().Select(name => (Name: name, Tiles: TilesOf(install, name))).ToArray();
        Tell(table, "all missions", missions.SelectMany(mission => mission.Tiles));
        foreach (var name in Finished)
        {
            var mission = missions.Single(mission => mission.Name.Replace('\\', '/').EndsWith(name, StringComparison.OrdinalIgnoreCase));
            Tell(table, mission.Name, mission.Tiles);
        }
    }

    private static string[] TilesOf(TacticsInstall install, string name)
    {
        var map = TacticsMission.Read(install.Read(name), name).Map;
        return [.. map.Placements.Where(placed => !placed.Traits.HasFlag(TacticsTraits.Invisible)).Select(placed => map.Names[placed.Tile])];
    }

    private static void Tell(TacticsSceneryTable table, string where, IEnumerable<string> tiles)
    {
        var kinds = tiles.GroupBy(tile => tile).Select(kind => (Tile: kind.Key, Count: kind.Count(), Row: table.Of(kind.Key))).ToArray();
        Console.WriteLine($"scenery of {where}: {string.Join(' ', kinds.GroupBy(kind => Word(kind.Row)).Select(row => $"{row.Key}={row.Sum(kind => kind.Count)}").Order(StringComparer.Ordinal))}");
        foreach (var missing in kinds.Where(kind => kind.Row is TacticsMissingRow).GroupBy(kind => ((TacticsMissingRow)kind.Row!).What).OrderByDescending(missing => missing.Sum(kind => kind.Count)))
            Console.WriteLine($"  stays painted: {missing.Key} x{missing.Sum(kind => kind.Count)}");
        foreach (var kind in kinds.Where(kind => kind.Row is null).OrderByDescending(kind => kind.Count).Take(Shown)) Console.WriteLine($"  no row: {kind.Tile} x{kind.Count}");
    }

    private static string Word(object? row) => row switch
    {
        TacticsGroundRow => "land",
        TacticsSolidRow => "solid",
        TacticsThingRow => "thing",
        TacticsWallPaintRow => "wall paint",
        TacticsMissingRow => "missing",
        null => "unknown",
        _ => "hidden",
    };

    private static void CheckStuffs(TacticsSceneryRows rows)
    {
        var named = rows.Grounds.SelectMany(row => row.Stuffs.Append(row.Cliff)).Concat(rows.Solids.SelectMany(row => new[] { row.Face, row.Core ?? row.Face })).Concat([rows.Rooms.Ceiling, rows.Rooms.Beam]);
        var absent = named.Where(stuff => !rows.Stuffs.ContainsKey(stuff)).Distinct().ToArray();
        if (absent.Length > 0) throw new InvalidDataException($"Nobody has said what {string.Join(' ', absent)} is made of.");
    }

    private static void CheckFiles(TacticsSceneryRows rows, string root, string data)
    {
        const string Ours = "own:";
        var models = rows.Things.SelectMany(row => row.Models).Concat(rows.Grounds.SelectMany(row => row.Growth?.Models ?? [])).Append(rows.Rooms.Lamp).Distinct().ToLookup(model => model.StartsWith(Ours, StringComparison.Ordinal));
        var absent = models[true].Where(model => !File.Exists(Path.Combine(root, "runtime", "assets", "classic", "props", model[Ours.Length..] + ".glb"))).ToList();
        // A bush is written with its leaves and its number behind the name of the file it grows from.
        var files = models[false].Select(model => model.Contains('#') ? model[..model.IndexOf('#')] + ".spt" : model).Concat(rows.Stuffs.Values.Select(stuff => stuff.Picture)).Select(file => file.Replace('\\', '/')).ToArray();
        var archives = Directory.GetFiles(data, "*.bsa").Select(file => new FalloutBsaArchive(file)).ToArray();
        try
        {
            absent.AddRange(files.Where(file => !archives.Any(archive => archive.Contains(file))));
        }
        finally
        {
            foreach (var archive in archives) archive.Dispose();
        }
        if (absent.Count > 0) throw new FileNotFoundException($"Nobody has {string.Join(' ', absent)}.");
        Console.WriteLine($"models and pictures of the scenery={models[true].Count() + files.Length}, of them our own={models[true].Count()}");
    }
}
