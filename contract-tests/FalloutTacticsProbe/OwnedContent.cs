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
        var content = new TacticsContent(install);
        TellRules(content);
        TellCampaign(content, missions);
        TellSpeeches(content, missions);
    }

    private static void TellRules(TacticsContent content)
    {
        var (tables, texts) = (content.Tables, content.Texts);
        Console.WriteLine($"rules: races={tables.Races.Count} playable={tables.Races.Count(race => race.CanBePlayed)} ranges={tables.Stats.Count} punches={tables.Punches.Count} kicks={tables.Kicks.Count} bodies={tables.HitPlaces.Count}"
            + $" natures={tables.Natures.Count} events={tables.Reactions.Count} skills={texts.Skills.Count} perks={texts.Perks.Count} traits={texts.Traits.Count} ranks={texts.Ranks.Count}"
            + $" text files={texts.Files.Count} texts={texts.Files.Values.Sum(file => file.Keys.Count())}");
        foreach (var file in texts.Files.Where(file => file.Value.NotUnderstood.Count > 0)) Console.WriteLine($"  not understood in {file.Key}.txt: {file.Value.NotUnderstood.Count} pieces");
        var sounds = content.Sounds;
        Console.WriteLine($"sounds: effects={sounds.Effects.Values.Sum(files => files.Count)} purposes={sounds.Effects.Count} ambience={sounds.Ambience.Count} music={sounds.Music.Count}");
    }

    private static void TellCampaign(TacticsContent content, TacticsMissionContent[] missions)
    {
        var (campaign, file) = (content.Campaign, content.Campaign.File);
        Console.WriteLine($"campaign: squares={file.Squares.Count} nodes={campaign.Nodes.Count} specials={campaign.Specials.Count} forces={file.Forces.Count} landscapes={file.Landscapes.Count} characters={file.Characters.Count}"
            + $" supplies={file.Supplies.Count} offers={file.Offers.Count} bytes not understood={file.Tail.Length}");
        foreach (var square in file.Squares)
            if (square.Forces.Count != file.Forces.Count || square.Specials.Count != file.Specials.Count || square.Landscapes.Count != file.Landscapes.Count) throw new InvalidDataException("A square counts other forces than the campaign.");
        CheckNeighbours(file);
        var named = campaign.Nodes.Concat(campaign.Specials).Select(node => node.File).Concat(file.Landscapes).Append(file.First).Concat(file.Forces.SelectMany(force => force.Members).Select(member => member.Entity))
            .Concat(file.Characters).Concat(file.Supplies.Select(supply => supply.Entity)).Concat(file.Offers.Select(offer => offer.Entity)).Distinct(StringComparer.OrdinalIgnoreCase);
        foreach (var name in named.Where(name => !content.Install.Has(name))) Console.WriteLine($"  the campaign names {name}, which the install does not have");
        var films = campaign.Films(content.Install, missions);
        Console.WriteLine($"films={films.Count} shown by triggers={films.Count(film => film.Shown.Count > 0)}: {string.Join(' ', films.Select(film => Path.GetFileNameWithoutExtension(film.File)))}");
    }

    /// <summary>What can be met in a square is much like what can be met in the next one, beside it and below it. Squares in a wrong order are not.</summary>
    private static void CheckNeighbours(TacticsCampaign file)
    {
        double Unlike(int across, int down) => Enumerable.Range(0, file.Rows - down).SelectMany(row => Enumerable.Range(0, file.Columns - across).Select(column => row * file.Columns + column))
            .Average(number => file.Squares[number].Forces.Zip(file.Squares[number + down * file.Columns + across].Forces, (here, there) => Math.Abs(here - there)).Average());
        var (beside, below, far) = (Unlike(1, 0), Unlike(0, 1), Unlike(file.Columns / 2, 0));
        Console.WriteLine($"forces of squares differ by: beside={beside:f2} below={below:f2} half the map away={far:f2}");
        if (Math.Max(beside, below) > far / 2) throw new InvalidDataException("Squares of the world map do not fit their neighbours.");
    }

    private static void TellSpeeches(TacticsContent content, TacticsMissionContent[] missions)
    {
        var heard = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        var (lines, silent, speechless, briefings, texts, pieces) = (0, 0, 0, 0, 0, 0);
        foreach (var mission in missions.Where(mission => mission.File.Head.HasTexts))
        {
            if (!content.Install.Has(mission.File.Head.Texts))
            {
                Console.WriteLine($"  {mission.Name} names {mission.File.Head.Texts}, which the install does not have");
                continue;
            }
            var voices = content.Voices(mission);
            texts += voices.Texts.Keys.Count();
            pieces += voices.Texts.NotUnderstood.Count;
            speechless += voices.Speeches.Count(speech => speech.Speakers.Count == 0);
            var all = voices.Speeches.SelectMany(speech => speech.Lines).ToArray();
            lines += all.Length;
            silent += all.Count(line => line.Text is null);
            briefings += voices.Briefing is null ? 0 : 1;
            heard.UnionWith(all.Append(voices.Briefing).Concat(voices.Reports).Select(line => line?.Voice).OfType<string>());
        }
        var recorded = content.Install.Files(".mp3").Count(name => name.StartsWith("locale/", StringComparison.OrdinalIgnoreCase));
        Console.WriteLine($"speeches: lines={lines} without text={silent} speeches of nobody={speechless} briefings={briefings} texts of missions={texts} pieces not understood={pieces} voices={recorded} with a text={heard.Count}");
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
        Console.WriteLine($"{name}: missions={missions.Length} entities={Sum(mission => mission.File.Entities.Count)} actors={Sum(mission => mission.Actors.Count)} items={Sum(mission => mission.Items.Count)} hidden={Sum(mission => mission.Hidden.Count)}"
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
