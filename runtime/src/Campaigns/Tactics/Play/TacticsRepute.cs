namespace OpenNV.Runtime.Campaigns.Tactics.Play;

/// <summary>What people call the squad for what it has done. The names are the game's own keys, from the best to the worst.</summary>
internal static class TacticsRepute
{
    // The missions give or take this much at a time. That each time is one step is our own reading: no file says it.
    private const int EachStep = 100;
    private const int Usual = 4;

    private static readonly string[] Names =
    [
        "SaviorOfTheWasteland", "GuardianOfTheWastes", "ShieldOfHope", "Defender", "Warrior", "Betrayer", "SwordOfDespair", "ScourgeOfTheWastes", "DemonSpawn",
    ];

    internal static string Of(int points) => Names[Math.Clamp(Usual - points / EachStep, 0, Names.Length - 1)];
}
