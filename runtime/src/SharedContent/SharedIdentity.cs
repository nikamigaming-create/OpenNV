namespace OpenNV.Runtime.SharedContent;

/// <summary>
/// The names under which content is known outside OpenNV, as docs/shared-content.md lays them down. A name that has been
/// published once never changes and is never given to anything else.
/// </summary>
internal static class SharedIdentity
{
    internal static string Person(string game, string key) => $"{game}/person/{key}";

    internal static string Placed(string game, string mapPath, int floor, int serial) => $"{game}/placed/{MapName(mapPath)}/{floor}/{serial}";

    internal static string Item(string game, int pid) => $"{game}/item/{pid}";

    internal static string Creature(string game, string art) => $"{game}/creature/{art}";

    internal static string Critter(string game, int pid) => $"{game}/critter/{pid & 0xffffff}";

    internal static string Map(string game, string mapPath) => $"{game}/map/{MapName(mapPath)}";

    internal static string Talk(string game, string script) => $"{game}/talk/{script}";

    internal static string Film(string game, string name) => $"{game}/film/{name}";

    internal static string Mission(string game, string missionPath) => $"{game}/mission/{MapName(missionPath).Replace(' ', '_')}";

    /// <summary>Somebody or something in a mission, by the number they have there.</summary>
    internal static string InMission(string game, string missionPath, int slot) => $"{Mission(game, missionPath)}/{slot}";

    /// <summary>A kind of person or thing in a mission, by the file that describes it. The path starts below the folder of all entities.</summary>
    internal static string Entity(string game, string path) => $"{game}/entity/{path.ToLowerInvariant().Replace(' ', '_')}";

    /// <summary>The name of a map without its folder and ending, the way the export spells it.</summary>
    internal static string MapName(string mapPath) => Path.GetFileNameWithoutExtension(mapPath).ToLowerInvariant();
}
