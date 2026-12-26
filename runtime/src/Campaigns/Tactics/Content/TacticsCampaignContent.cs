using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Content;

/// <summary>A place on the world map that leads into a mission.</summary>
/// <param name="Name">The key of its name in the text of the interface.</param>
/// <param name="Place">Nothing for special missions, which have no place of their own until the squad comes upon them.</param>
/// <param name="Radius">In dots of the map.</param>
/// <param name="State">Visited, uncovered or covered. Nothing means covered.</param>
/// <param name="StaysOnMap">Once found it keeps its place on the map.</param>
internal sealed record TacticsNode(string? Name, string File, TacticsPlaceOnMap? Place, int Radius, string? State, bool IsBunker, bool StaysOnMap, IReadOnlyList<string> NotUnderstood)
{
    internal static TacticsNode Read(TacticsFields fields)
    {
        var form = new TacticsForm(fields);
        // The colour of the circle around it.
        form.Pass("Color");
        var place = form.Whole("Loc x") is { } x && form.Whole("Loc y") is { } y ? new TacticsPlaceOnMap(x, y) : (TacticsPlaceOnMap?)null;
        var file = form.Text("MissionFile") ?? throw new InvalidDataException("A place on the world map leads nowhere.");
        var node = new TacticsNode(form.Text("Name"), file, place, form.Whole("Radius") ?? 0, form.Text("State"), form.Switch("Is Bunker") ?? false, form.Switch("Should Morph") ?? false, []);
        return node with { NotUnderstood = form.NotUnderstood() };
    }
}

/// <summary>A film and where it is shown.</summary>
/// <param name="Title">The key of its name in the archive of films, for those that are kept there.</param>
/// <param name="Shown">The missions and triggers that show it. Empty for those the program shows itself.</param>
internal sealed record TacticsFilm(string File, string? Title, IReadOnlyList<string> Shown);

/// <summary>The story from its first mission on.</summary>
/// <param name="Nodes">The missions in the order of the campaign, among them the bunkers.</param>
/// <param name="Specials">Missions the squad comes upon by chance, in the order the squares of the map count them.</param>
/// <param name="Stages">Which part of the story a mission or a film belongs to: A to F.</param>
internal sealed record TacticsCampaignContent(TacticsCampaign File, IReadOnlyList<TacticsNode> Nodes, IReadOnlyList<TacticsNode> Specials, IReadOnlyDictionary<string, string> Stages)
{
    private const string Name = "campaigns/bos.cam", StagesName = "campaigns/mission_to_cd.txt";

    internal static TacticsCampaignContent Read(TacticsInstall install)
    {
        var campaign = TacticsCampaign.Read(new(install.Read(Name), Name));
        var stages = TacticsTexts.Read(install.Read(StagesName), StagesName);
        return new(campaign, [.. campaign.Missions.Select(TacticsNode.Read)], [.. campaign.Specials.Select(TacticsNode.Read)],
            stages.Keys.ToDictionary(key => key, key => stages[key]!, StringComparer.OrdinalIgnoreCase));
    }

    /// <summary>The square of the map that a place lies in.</summary>
    internal TacticsSquare SquareAt(TacticsPlaceOnMap place)
    {
        var column = Math.Clamp((int)(place.X / File.SquareSide), 0, File.Columns - 1);
        var row = Math.Clamp((int)(place.Y / File.SquareSide), 0, File.Rows - 1);
        return File.Squares[row * File.Columns + column];
    }

    /// <summary>All films of the install: first those that the program shows itself, then the others in the order of the missions that show them.</summary>
    internal IReadOnlyList<TacticsFilm> Films(TacticsInstall install, IReadOnlyList<TacticsMissionContent> missions)
    {
        var story = Nodes.Select(node => node.File.ToUpperInvariant()).ToList();
        var shown = new List<(string File, string? Title, string By)>();
        foreach (var mission in missions.OrderBy(mission => story.IndexOf(mission.Name.ToUpperInvariant())).ThenBy(mission => mission.Name, StringComparer.OrdinalIgnoreCase))
            foreach (var rule in mission.Rules)
                foreach (var film in rule.Actions.OfType<TacticsAction.PlayFilm>())
                    shown.AddRange(film.Files.Select(file => (file.ToLowerInvariant(), film.Title, $"{mission.Name}: {rule.Name}")));
        var byFile = shown.ToLookup(film => film.File, StringComparer.OrdinalIgnoreCase);
        var order = shown.Select(film => film.File).ToList();
        return
        [
            .. install.Files(".bik").Select(name => name.ToLowerInvariant()).OrderBy(order.IndexOf).ThenBy(name => name, StringComparer.Ordinal)
                .Select(name => new TacticsFilm(name, byFile[name].Select(film => film.Title).FirstOrDefault(title => title is not null), [.. byFile[name].Select(film => film.By)])),
        ];
    }
}
