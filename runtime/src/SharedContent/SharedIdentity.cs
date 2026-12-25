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

    /// <summary>The name of a map without its folder and ending, the way the export spells it.</summary>
    internal static string MapName(string mapPath) => Path.GetFileNameWithoutExtension(mapPath).ToLowerInvariant();
}
