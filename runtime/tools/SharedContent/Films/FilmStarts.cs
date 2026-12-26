namespace OpenNV.Runtime.Tools.SharedContent;

/// <summary>What makes the game show each film. A program shows one by its number; the other films follow from the state of the game.</summary>
internal static class FilmStarts
{
    internal static string[] Of(string game, string film) => (game, film) switch
    {
        (_, "iplogo") => ["The game is started, before the menu."],
        ("fallout-1", "mplogo") => ["After iplogo, before the menu."],
        ("fallout-1", "intro") => ["After mplogo, before the menu."],
        ("fallout-2", "intro") => ["After iplogo, before the menu."],
        ("fallout-2", "credits") => ["After intro, before the menu."],
        ("fallout-1", "ovrintro") => ["A new character has been made, before the first map."],
        ("fallout-2", "elder") => ["A new character has been made, before the first map."],
        ("fallout-1", "boil1") => ["VAULT_WATER falls to 100 days."],
        ("fallout-1", "boil2") => ["VAULT_WATER falls to 50 days."],
        ("fallout-1", "boil3") => ["VAULT_WATER falls to 0 days. The game is lost."],
        ("fallout-1", "vexpld") => ["The player is on the road and the vats' self-destruction, VATS_COUNTDOWN, has run out."],
        ("fallout-1", "cathexp") => ["The player is on the road and the bomb under the cathedral, COUNTDOWN_TO_DESTRUCTION, has run out."],
        ("fallout-1", "walkm") => ["The endings have been told and the character is a man."],
        ("fallout-1", "walkw") => ["The endings have been told and the character is a woman."],
        ("fallout-2", "artimer1" or "artimer2" or "artimer3") => [$"{90 * (film[^1] - '0')} days have gone by, and the village is still there."],
        ("fallout-2", "artimer4") => ["360 days have gone by, or the player goes out on the road while FALLOUT_2 is 3 or more. The village is taken."],
        ("fallout-2", "afailed") => ["ENEMY_ARROYO is set and a day goes by or the player goes out on the road. The game is lost."],
        ("fallout-2", "timeout") => ["4748 days have gone by. The game is lost."],
        _ => ["A program of the game shows it."],
    };
}
