using System.Text.Json;
using OpenNV.Runtime.Campaigns.Classic;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Fallout2.Native;
using OpenNV.Runtime.Content;

/// <summary>Lets the days go by in a new campaign and lists the films they bring, and what is said over a player who dies.</summary>
internal static class ClassicFilmDays
{
    private const int Day = 864000;
    // Longer than the second game lets anybody live. The first sets no such limit once its water is safe.
    private const int LongestLife = 14 * 365;

    internal static int Run(string install, string campaign, string contractPath)
    {
        using var document = JsonDocument.Parse(File.ReadAllBytes(contractPath));
        var contract = ClassicRetailRandomContract.Parse(document.RootElement);
        using IFalloutClassicOwnedSource source = campaign == "fallout-1" ? Fallout1OwnedContentSource.LoadInstall(install) : Fo2NativeOwnedSource.LoadInstall(install);
        using var catalog = new ClassicMapCatalog(source, campaign);
        var premade = ClassicPremadeReader.Load(campaign, path => catalog.Read(path, out _))[0];
        var choice = new ClassicCharacterDraft(ClassicCharacterDraft.CurrentSchema, campaign, catalog.ProfileId, premade.Id, premade.GcdSha256,
            premade.BiographySha256, premade.PortraitSha256, premade.Character, null);
        ClassicPlayerSession Begin(params (int Variable, int Value)[] facts)
        {
            var player = ClassicPlayerSession.Begin(catalog, choice, contract);
            foreach (var (variable, value) in facts) player.Doors.SetGlobal(variable, value);
            return player;
        }

        Live("left alone", Begin());
        if (campaign == "fallout-2")
        {
            const int enemyOfTheVillage = 7, story = 494;
            Live("Vault 13 found", Begin((story, 3)));
            Live("enemy of the village", Begin((enemyOfTheVillage, 1)));
        }
        var dead = Begin();
        Console.WriteLine("  over the dead: " + string.Join(", ", Enumerable.Range(0, 1000).Select(roll => ClassicDeaths.Choose(dead, new Random(roll)).Narration)
            .CountBy(name => name).OrderBy(row => row.Key).Select(row => $"{row.Key}={row.Value}")));
        Console.WriteLine($"OPENNV_CLASSIC_FILM_DAYS campaign={campaign}");
        return 0;
    }

    private static void Live(string story, ClassicPlayerSession player)
    {
        Console.WriteLine($"  {story}:");
        for (var day = 1; day <= LongestLife && !player.Finished; day++)
        {
            player.Road(Day);
            foreach (var film in player.TakeFilms()) Console.WriteLine($"    day {day}: {film}");
        }
        Console.WriteLine($"    over={player.Finished}");
    }
}
