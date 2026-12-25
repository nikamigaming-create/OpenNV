namespace OpenNV.Runtime.Campaigns.Classic;

/// <summary>A destination a script asked for. Travel happens once its event has committed.</summary>
internal sealed record ClassicIntTravelRequest(string? Map, int Index, int Parameter);

/// <summary>Town (0) or map entrance (1) knowledge written by a script.</summary>
internal sealed record ClassicIntAreaMark(int Kind, int Area, int State);

/// <summary>A new destination for every exit hex of one floor.</summary>
internal sealed record ClassicIntExitGrid(int Floor, int Map, int Elevation, int Tile, int Rotation);

/// <summary>A blast and the source event that set it off.</summary>
internal sealed record ClassicIntExplosion(int Tile, int Elevation, int Source, int Damage, int Minimum = 0);

/// <summary>Campaign changes of one unpublished event, beyond the objects it moves.</summary>
internal sealed record ClassicIntScriptEffects
{
    internal const int HitPoints = 35;
    internal const int Poison = 36;
    internal const int Radiation = 37;
    /// <summary>Critter trait slot holding whether a character is running from its fight.</summary>
    internal const int FleeTrait = 1001;
    /// <summary>Critter trait slot set once a script calls off its attack.</summary>
    internal const int TruceTrait = 1002;
    /// <summary>Item owner meaning the hex below the object that dropped it.</summary>
    internal const int Ground = -1;

    internal static ClassicIntScriptEffects Empty { get; } = new();

    /// <summary>New absolute values by character and stat.</summary>
    internal IReadOnlyDictionary<(int Object, int Stat), int> Stats { get; init; } = new Dictionary<(int, int), int>();
    /// <summary>Requested body animation of each character this event killed.</summary>
    internal IReadOnlyDictionary<int, int> Deaths { get; init; } = new Dictionary<int, int>();
    /// <summary>Damage taken, by character and source, in the order it happened.</summary>
    internal IReadOnlyList<(int Object, int Source, int Amount)> Wounds { get; init; } = [];
    internal IReadOnlyDictionary<int, int> SkillPoints { get; init; } = new Dictionary<int, int>();
    internal int Experience { get; init; }
    internal ClassicIntTravelRequest? Travel { get; init; }
    internal IReadOnlyList<ClassicIntAreaMark> Areas { get; init; } = [];
    internal IReadOnlyList<int> JammedLocks { get; init; } = [];
    internal bool? InterfaceDisabled { get; init; }
    internal IReadOnlyList<bool> Fades { get; init; } = [];
    internal bool CombatEnded { get; init; }
    internal bool WorldMap { get; init; }
    /// <summary>Drug, armor and quest perks added to or taken from the player.</summary>
    internal IReadOnlyDictionary<int, int> Perks { get; init; } = new Dictionary<int, int>();
    internal IReadOnlyList<ClassicIntExitGrid> ExitGrids { get; init; } = [];
    internal IReadOnlyDictionary<int, (int X, int Y)> AreaPositions { get; init; } = new Dictionary<int, (int, int)>();
    internal ClassicIntMapStartOverride? MapStart { get; init; }
    internal IReadOnlyDictionary<int, (int Intensity, int Distance)> Lights { get; init; } = new Dictionary<int, (int, int)>();
    /// <summary>The slides that tell how the campaign ended, and the film after them. Neither has a number of its own in the game.</summary>
    internal const int ClosingPictures = -1, ClosingFilm = -2;
    /// <summary>Films in the order a script asked for them.</summary>
    internal IReadOnlyList<int> Films { get; init; } = [];
    internal IReadOnlyDictionary<int, bool> Party { get; init; } = new Dictionary<int, bool>();
    internal int? BarterModifier { get; init; }
    internal bool Barter { get; init; }
    /// <summary>Things other than characters that a script turns.</summary>
    internal IReadOnlyList<(int Object, int Rotation)> Facings { get; init; } = [];
    /// <summary>Injuries the player suffers and recovers from.</summary>
    internal (int Hurt, int Healed) PlayerInjuries { get; init; }
    /// <summary>Characters that empty their pockets onto the floor.</summary>
    internal IReadOnlyList<int> Drops { get; init; } = [];
    /// <summary>The player is handed the car.</summary>
    internal bool CarGiven { get; init; }
    internal int? CarCargo { get; init; }
    /// <summary>The campaign is over and the main menu comes next.</summary>
    internal bool Finished { get; init; }
    /// <summary>World map squares a script reveals around a point.</summary>
    internal IReadOnlyList<(int X, int Y, int Radius)> Revealed { get; init; } = [];
    /// <summary>Hex the camera moves to.</summary>
    internal int? CameraTile { get; init; }
    internal IReadOnlyList<ClassicIntExplosion> Explosions { get; init; } = [];
    /// <summary>Fights this event starts, as attacker and victim.</summary>
    internal IReadOnlyList<(int Attacker, int Target)> Attacks { get; init; } = [];
    /// <summary>Items characters take in hand; zero puts the held one away.</summary>
    internal IReadOnlyDictionary<int, int> Wields { get; init; } = new Dictionary<int, int>();
    /// <summary>Items applied to an object, with the prototype known when the script asked.</summary>
    internal IReadOnlyList<(int Item, int Pid, int Target, int Source)> ItemUses { get; init; } = [];
}

/// <summary>Player progress a script can read.</summary>
internal sealed record ClassicIntPlayerProgress(int Experience, int UnspentSkillPoints)
{
    internal static int Level(int experience)
    {
        var level = 1;
        while (level < 99 && experience >= Threshold(level + 1)) level++;
        return level;
    }

    internal static int Threshold(int level) => level * (level - 1) / 2 * 1000;
}
