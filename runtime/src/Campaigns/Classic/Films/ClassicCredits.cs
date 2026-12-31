namespace OpenNV.Runtime.Campaigns.Classic.Films;

internal enum ClassicCreditKind { Name, Role, Part }

/// <summary>One line of the closing credits. An empty name is a gap.</summary>
internal sealed record ClassicCredit(ClassicCreditKind Kind, string Text)
{
    /// <summary>Reads the installed game's list, where a mark in front of a line makes it the title of a part or of a role.</summary>
    internal static ClassicCredit[] Read(string list) =>
        [.. list.ReplaceLineEndings("\n").TrimEnd().Split('\n').Select(line => line.TrimEnd()).Select(line => line switch
        {
            ['#', .. var part] => new ClassicCredit(ClassicCreditKind.Part, part.Trim()),
            ['@', .. var role] => new ClassicCredit(ClassicCreditKind.Role, role.Trim()),
            _ => new ClassicCredit(ClassicCreditKind.Name, line),
        })];
}
