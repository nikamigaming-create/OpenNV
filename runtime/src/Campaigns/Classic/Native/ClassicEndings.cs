using System.Globalization;
using System.Text;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>One picture of the closing slide show, who tells it, and which way it drifts.</summary>
internal sealed record ClassicEnding(string Picture, string Narration, int Pan = 0);

/// <summary>Chooses the closing slides from what the campaign's variables say happened.</summary>
internal static class ClassicEndings
{
    private const string Desert = "dp";

    internal static ClassicEnding[] Choose(ClassicPlayerSession player)
    {
        var globals = player.Doors.Globals;
        return player.Choice.Campaign == "fallout-1" ? First(variable => globals.GetValueOrDefault(variable), player.MapPath) : Second(player.Catalog, variable => globals.GetValueOrDefault(variable));
    }

    // The second campaign lists its slides in a table.
    internal static ClassicEnding[] Second(ClassicMapCatalog catalog, Func<int, int> variable)
    {
        var pictures = catalog.Interface();
        return [.. Encoding.Latin1.GetString(catalog.Read("data/endgame.txt", out _)).Split('\n').Select(line => line.Split('#')[0].Trim()).Where(line => line.Length > 0)
            .Select(line => line.Split(',').Select(field => field.Trim()).ToArray())
            .Where(row => row.Length >= 4 && variable(Number(row[0])) == Number(row[1]))
            .Select(row => new ClassicEnding(Path.GetFileNameWithoutExtension(pictures[Number(row[2])]), row[3], row.Length > 4 ? Number(row[4]) : 0))];
    }
    private static int Number(string text) => int.Parse(text, CultureInfo.InvariantCulture);

    // The first campaign has no such table; every town ends in one of a few ways.
    internal static ClassicEnding[] First(Func<int, int> variable, string map)
    {
        const int followersInvaded = 7, shadyInvaded = 12, necropolisInvaded = 13, hubInvaded = 14, junktownInvaded = 15, brotherhoodInvaded = 16, tandiStatus = 26, tandiDead = 27,
            chipTaken = 30, pumpFixed = 31, killianDead = 37, gizmoDead = 38, stealthHelp = 62, machoHelp = 63, garlDead = 114, raiders = 115, trainedFollowers = 132, foundAgent = 133,
            aradesh = 604, rhombus = 605, kindToHarold = 606;
        bool Is(int name) => variable(name) != 0;
        var slides = new List<ClassicEnding> { new(Desert, "nar_40", 1), new(Desert, Path.GetFileName(map).StartsWith("mb", StringComparison.OrdinalIgnoreCase) ? "nar_10" : "nar_11", -1) };
        if (Is(necropolisInvaded)) slides.Add(new("seq2ad", "nar_15"));
        else if (Is(pumpFixed)) slides.Add(new("seq2b", "nar_13"));
        else if (Is(chipTaken)) slides.Add(new("seq2ad", "nar_12"));
        if (Is(followersInvaded)) slides.Add(new("seq3c", "nar_18"));
        else if (Is(stealthHelp) || Is(machoHelp) || Is(trainedFollowers) || Is(foundAgent)) slides.Add(new("seq3a", "nar_16"));
        var daughterLost = Is(tandiDead) || variable(tandiStatus) == 1;
        slides.Add(Is(shadyInvaded) ? new("seq4de", "nar_23") : (Is(aradesh), daughterLost) switch
        {
            (false, false) => new("seq4abc", "nar_19"),
            (false, true) => new("seq4abc", "nar_20"),
            (true, false) => new("seq4abc", "nar_21"),
            _ => new("seq4de", "nar_22"),
        });
        if (Is(junktownInvaded)) slides.Add(new("seq5d", "nar_27"));
        else if (Is(killianDead)) slides.Add(new("seq5b", "nar_25"));
        else if (Is(gizmoDead)) slides.Add(new("seq5a", "nar_24"));
        slides.Add(Is(brotherhoodInvaded) ? new("seq6b", "nar_31") : Is(rhombus) ? new("seq6b", "nar_29") : new("seq6a", "nar_28"));
        if (Is(hubInvaded)) slides.Add(new("seq7c", "nar_34"));
        else if (Is(kindToHarold)) slides.Add(new("seq7a", "nar_32"));
        slides.Add(new("seq8abc", Is(garlDead) && variable(raiders) < 8 ? "nar_35" : Is(garlDead) || variable(raiders) < 8 ? "nar_36" : "nar_37"));
        return [.. slides];
    }

    internal static string[] Subtitles(ClassicMapCatalog catalog, string narration)
    {
        try
        {
            return [.. Encoding.Latin1.GetString(catalog.Read($"text/english/cuts/{narration}.txt", out _)).Split('\n').Select(line => line.Trim()).Where(line => line.Length > 0)
                .Select(line => line.IndexOf(':') is > 0 and < 6 and var mark ? line[(mark + 1)..].Trim() : line)];
        }
        catch (FileNotFoundException) { return []; }
    }
}
