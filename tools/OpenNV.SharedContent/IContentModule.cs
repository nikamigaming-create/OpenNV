namespace OpenNV.SharedContent;

/// <summary>One kind of content. It is made in parts, each of which can be made alone and is made again only when something it came from has changed.</summary>
internal interface IContentModule
{
    /// <summary>The module's folder in the export.</summary>
    string Name { get; }

    /// <summary>Raised whenever the same games and the same configuration would give other files than before.</summary>
    int Version { get; }

    /// <summary>The names of all parts this game has.</summary>
    IReadOnlyList<string> Parts(ExportJob job);

    /// <summary>Makes the parts asked for. Each opens its folder with <see cref="ExportJob.Begin"/> and finishes it.</summary>
    void Write(ExportJob job, IReadOnlyList<string> parts);
}
