using OpenNV.Runtime.Campaigns.Tactics.Content;
using OpenNV.Runtime.Formats.Tactics;

/// <summary>Reads everything in the missions and files of an installed game, and says how much there was and what was not understood.</summary>
internal static class OwnedContent
{
    internal static void Check(TacticsInstall install)
    {
        var missions = install.Files(".mis").AsParallel().Select(name => TacticsMissionContent.Read(TacticsMission.Read(install.Read(name), name), name)).ToArray();
        foreach (var kind in missions.GroupBy(mission => ClassOf(mission.Name)).OrderBy(kind => kind.Key, StringComparer.Ordinal)) Tell(kind.Key, [.. kind]);
        Tell("all", missions);
        Tell("missions", missions.SelectMany(mission => mission.NotUnderstood));
        CheckFiles(install);
    }

    private static string ClassOf(string mission)
    {
        var name = Path.GetFileNameWithoutExtension(mission).ToLowerInvariant();
        return name switch
        {
            _ when name.StartsWith("bunker") => "bunkers",
            _ when name.StartsWith("missiony") => "random landscapes",
            _ when name.StartsWith("missionz") => "special encounters",
            _ when name.StartsWith("missiont") => "traders",
            _ when name.StartsWith("mission") => "story missions",
            _ when name.StartsWith("tut") => "tutorials",
            _ => "others",
        };
    }

    private static void Tell(string name, TacticsMissionContent[] missions)
    {
        int Sum(Func<TacticsMissionContent, int> count) => missions.Sum(count);
        Console.WriteLine($"{name}: missions={missions.Length} entities={Sum(mission => mission.File.Entities.Count)} actors={Sum(mission => mission.Actors.Count)} items={Sum(mission => mission.Items.Count)}"
            + $" fixtures={Sum(mission => mission.Fixtures.Count)} orders={Sum(mission => mission.Orders.Count)} players={Sum(mission => mission.File.Players.Count)} zones={Sum(mission => mission.File.Zones.Count)}"
            + $" speeches={Sum(mission => mission.File.Speeches.Count)} marks={Sum(mission => mission.File.Marks.Count)} sounds={Sum(mission => mission.File.Rules.Sounds.Count)} triggers={Sum(mission => mission.Rules.Count)}"
            + $" conditions={Sum(mission => mission.Rules.Sum(rule => rule.Conditions.Count))} actions={Sum(mission => mission.Rules.Sum(rule => rule.Actions.Count))}");
    }

    private static void Tell(string where, IEnumerable<KeyValuePair<string, int>> notUnderstood)
    {
        foreach (var kind in notUnderstood.GroupBy(pair => pair.Key, pair => pair.Value).OrderBy(kind => kind.Key, StringComparer.Ordinal))
            Console.WriteLine($"  not understood in {where}: {kind.Key} x{kind.Sum()}");
    }

    private static void CheckFiles(TacticsInstall install)
    {
        var others = new TacticsEntityReader(new Dictionary<int, TacticsEntity>());
        var unknown = new TacticsUnknowns();
        var kinds = new SortedDictionary<string, int>(StringComparer.Ordinal);
        foreach (var name in install.Files(".ent").Concat(install.Files(".chr")))
        {
            var entity = TacticsEntity.ReadFile(install.Read(name), name);
            kinds[entity.Kind] = kinds.GetValueOrDefault(entity.Kind) + 1;
            if (entity.Kind == "Actor") unknown.Add(TacticsActor.Read(entity, others));
            else if (TacticsItem.Kinds.Contains(entity.Kind)) unknown.Add(TacticsItem.Read(entity, others));
            else unknown.Add(TacticsFixture.Read(entity, others));
        }
        unknown.Add("", others.NotUnderstood);
        Console.WriteLine($"entity files={kinds.Values.Sum()}: {string.Join(' ', kinds.Select(kind => $"{kind.Key}={kind.Value}"))}");
        Tell("entity files", unknown.Counts);
    }
}
