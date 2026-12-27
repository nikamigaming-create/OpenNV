namespace OpenNV.Runtime.Campaigns.Tactics.Country;

/// <summary>A part of the land that is built, so that one can walk through it from one place to the next.</summary>
/// <param name="Towns">The places that stand in it with their houses. They are named as in the survey.</param>
/// <param name="Doors">The places that lie under it. One goes in by a door in the hills.</param>
internal sealed record TacticsStretch(string Name, IReadOnlyList<string> Towns, IReadOnlyList<string> Doors)
{
    /// <summary>What the names of these begin with where a save counts them among the missions.</summary>
    private const string Prefix = "country/";

    internal static IReadOnlyList<TacticsStretch> Built { get; } =
    [
        new(Prefix + "st. louis", ["mission09", "mission07"], ["bunker03"]),
        // Where the campaign begins, with the bunker that takes its recruits in.
        new(Prefix + "brahmin wood", ["mission01"], ["bunker01"]),
    ];

    /// <summary>Its name alone.</summary>
    internal string Title => Name[Prefix.Length..];

    internal static TacticsStretch? Named(string name) => Built.FirstOrDefault(stretch => stretch.Name.Equals(name, StringComparison.OrdinalIgnoreCase));

    /// <summary>The stretch a mission lies in, if there is one.</summary>
    internal static TacticsStretch? With(string file) => Built.FirstOrDefault(stretch => stretch.HasTown(file) || stretch.HasDoor(file));

    internal bool HasTown(string file) => Towns.Contains(Path.GetFileNameWithoutExtension(file), StringComparer.OrdinalIgnoreCase);

    internal bool HasDoor(string file) => Doors.Contains(Path.GetFileNameWithoutExtension(file), StringComparer.OrdinalIgnoreCase);
}
