namespace OpenNV.Runtime.SharedContent;

/// <summary>Whether content was made by us and may be passed on, or was made from the player's own games and stays with them.</summary>
internal enum SharedOrigin { Authored, Local }

/// <summary>Where something that content was made from is kept.</summary>
internal enum SharedStore
{
    /// <summary>The owned Fallout game that is exported. The path is the one inside the game.</summary>
    Game,

    /// <summary>A file beside that game's archives, such as its program. The path starts at the installation.</summary>
    Installation,

    /// <summary>The owned New Vegas data that dresses the old games.</summary>
    Stage,

    /// <summary>This repository. The path starts at its root.</summary>
    Repository,

    /// <summary>The player's own additions that are kept outside the repository.</summary>
    Overlay,
}

/// <summary>One thing that content was made from. Without a hash it was looked for and is not there.</summary>
internal sealed record SharedInput(SharedStore Store, string Path, string? Sha256 = null);

/// <summary>A file in the folder of its part. The path is the one it will have in the export.</summary>
internal sealed record SharedFile(string Path, SharedOrigin Origin, string? Schema = null);

/// <summary>Something the export cannot say, or that OpenNV itself cannot do yet.</summary>
internal sealed record SharedUnsupported(string Subject, string Reason);

/// <summary>What the maker of a part leaves in its folder, so that whoever collects the files knows what they are.</summary>
internal sealed record SharedHandover(SharedFile[] Files, string[] Models, SharedInput[] MadeFrom, SharedUnsupported[] Unsupported);

/// <summary>What Godot is started to do: parts of one module, each into a folder of its own below Folder.</summary>
internal sealed record SharedRequest(string Game, string Install, string Stage, string Module, string[] Parts, string Folder);
