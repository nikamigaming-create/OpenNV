namespace OpenNV.Runtime.Campaigns.Classic.Films;

/// <summary>The films of both classic campaigns under the numbers their scripts call them by.</summary>
internal static class ClassicFilms
{
    // The last one was never shipped.
    private static readonly string[] First =
    [
        "iplogo", "mplogo", "intro", "vexpld", "cathexp", "ovrintro", "boil3",
        "ovrrun", "walkm", "walkw", "dipedv", "boil1", "boil2", "raekills",
    ];

    // Neither were the fifth, sixth, seventh and tenth of these.
    private static readonly string[] Second =
    [
        "iplogo", "intro", "elder", "vsuit", "afailed", "adestroy", "car", "cartucci", "timeout",
        "tanker", "enclave", "derrick", "artimer1", "artimer2", "artimer3", "artimer4", "credits",
    ];

    internal static string Name(string campaign, int number)
    {
        var names = campaign == "fallout-1" ? First : Second;
        return number >= 0 && number < names.Length ? names[number]
            : throw new NotSupportedException($"The campaign has no film number {number}.");
    }

    /// <summary>What plays before the menu.</summary>
    internal static IReadOnlyList<string> Opening(string campaign) =>
        campaign == "fallout-1" ? ["iplogo", "mplogo", "intro"] : ["iplogo", "intro", "credits"];

    /// <summary>The song over the closing credits. It has begun in the first game's last film, which has no sound of its own.</summary>
    internal static string ClosingSong(string campaign) => campaign == "fallout-1" ? "maybe" : "akiss";

    /// <summary>What a new character is told before the first map.</summary>
    internal static string NewGame(string campaign) => campaign == "fallout-1" ? "ovrintro" : "elder";
}
