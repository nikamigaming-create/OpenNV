using OpenNV.Runtime.Tools.SharedContent;

namespace OpenNV.SharedContent;

/// <summary>The films that are staged in 3D. The running game plays them and writes down what is seen.</summary>
internal sealed class FilmModule : IContentModule
{
    public string Name => FilmParts.Module;

    public int Version => 1;

    public IReadOnlyList<string> Parts(ExportJob job) => FilmParts.Names(job.Game);

    public void Write(ExportJob job, IReadOnlyList<string> parts) => GodotParts.Write(job, this, parts);
}
