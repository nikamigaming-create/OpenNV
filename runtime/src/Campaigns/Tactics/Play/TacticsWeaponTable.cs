namespace OpenNV.Runtime.Campaigns.Tactics.Play;

/// <summary>What the install only names about weapons and rounds, and keeps the numbers of inside its program. These numbers are our own.</summary>
internal static class TacticsWeaponTable
{
    internal const string UsualCalibre = "2mm EC", UsualVariant = "Full Metal Jacket";
    // Whoever strikes with a hand or a club has to stand beside the other.
    internal const float ArmsLengthMetres = 1.5f;

    /// <summary>The manual says that most actions take from one to four points, and names no weapon. A dear attack takes one more than a usual one, a cheap one less.</summary>
    internal static int ActionPoints(string kind) => kind switch
    {
        "H2H (Punch)" or "Melee Cheap" or "Ranged Single Cheap" => 3,
        "" or "Ranged Single" or "Melee" or "Throw" or "H2H (Kick)" or "H2H (Side Kick)" or "H2H Expensive (Punch)" => 4,
        "Ranged Burst" or "Ranged Single Expensive" or "Melee Expensive" or "Throw Expensive" or "H2H Expensive (Side Kick)" => 5,
        _ when kind.Contains("Cheap", StringComparison.Ordinal) => 3,
        _ when kind.Contains("Expensive", StringComparison.Ordinal) || kind.Contains("Burst", StringComparison.Ordinal) => 5,
        _ => 4,
    };

    /// <summary>The files put every way of shooting into a class. Fallout 2 has the same three, and there each point of perception is worth so many fields, which are a metre wide.</summary>
    internal static int MetresEachPerception(string rangeClass) => rangeClass switch
    {
        "Long" => 4,
        "Scoped" => 5,
        _ => 2,
    };

    /// <summary>How rounds deal with armour: what share of it still counts, and how much harm they do to what is left bare.</summary>
    internal static (float Armour, float Harm) Rounds(string variant) => variant switch
    {
        "Armour Piercing" or "Composite" => (.6f, .85f),
        "Depleted Uranuim" => (.4f, 1.1f),
        "Jacketed Hollow Point" => (1.4f, 1.3f),
        "Non-Lethal" => (1.5f, .3f),
        _ => (1, 1),
    };
}
