namespace OpenNV.Runtime.World.Actors;

/// <summary>What a script means by the name of a movement, when it asks about a person or a creature.</summary>
internal static class NativeActorAnimationGroups
{
    // How somebody holds themself and what they hold comes first in the name of a movement's file.
    private static readonly string[] Bearing = ["sneak", "swim", "mt", "h2h", "1hp", "1hm", "1md", "1gt", "1lm", "2hm", "2hr", "2ha", "2hh", "2hl"];

    /// <summary>A gesture, not something belonging to standing, walking or fighting.</summary>
    internal static bool IsGesture(string group) => group.Equals("SpecialIdle", StringComparison.OrdinalIgnoreCase) || group.Equals("DynamicIdle", StringComparison.OrdinalIgnoreCase);

    /// <summary>Whether the movement in this file is of the asked kind: "2hrattackright" is an AttackRight, "sneakmtforward" a Forward.</summary>
    internal static bool Belongs(string? file, string group)
    {
        if (string.IsNullOrEmpty(file)) return false;
        var name = file[(file.LastIndexOfAny(['/', '\\']) + 1)..];
        if (name.LastIndexOf('.') is > 0 and var end) name = name[..end];
        while (!name.Equals(group, StringComparison.OrdinalIgnoreCase))
        {
            if (Array.Find(Bearing, word => name.Length > word.Length && name.StartsWith(word, StringComparison.OrdinalIgnoreCase)) is not { } word) return false;
            name = name[word.Length..].TrimStart('_');
        }
        return true;
    }

    /// <summary>Without a name the question is whether a gesture runs; standing and walking never end and would always answer yes.</summary>
    internal static bool Answers(string? group, bool gesture, IEnumerable<string?> moving) =>
        group is null || IsGesture(group) ? gesture : moving.Any(file => Belongs(file, group));
}
