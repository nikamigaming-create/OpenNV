using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Play;

/// <summary>Short questions to what an entity knows. The game leaves out every value that is the usual one, so each question brings its answer for that.</summary>
internal static class TacticsValues
{
    internal static string Word(this TacticsFields values, string name, string usual = "") => values.Text(name) is { Length: > 0 } word ? word : usual;

    /// <summary>The slot of another entity, or null when it names none.</summary>
    internal static int? LinkedSlot(this TacticsFields values, string name) => values.Link(name) is { Slot: > 0 } link ? link.Slot : null;

    /// <summary>A value that is itself a list of values. Empty when it is not there or is kept packed.</summary>
    internal static TacticsFields Inner(this TacticsFields values, string name) => values.Table(name) ?? TacticsFields.None;
}
