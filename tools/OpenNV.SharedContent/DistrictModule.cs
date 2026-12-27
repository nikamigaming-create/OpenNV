using OpenNV.Runtime.SharedContent;
using OpenNV.Runtime.Tools.SharedContent;

namespace OpenNV.SharedContent;

/// <summary>Optional measured mission geometry, using the same installed scenery as the interactive game.</summary>
internal sealed class DistrictModule : IContentModule
{
    public string Name => DistrictParts.Module;
    public int Version => 1;

    public IReadOnlyList<string> Parts(ExportJob job) =>
        [.. job.Tactics.Content.Install.Files(".mis").Select(file => SharedIdentity.Mission(job.Game, file).Split('/')[^1]).Order(StringComparer.Ordinal)];

    public void Write(ExportJob job, IReadOnlyList<string> parts) => GodotParts.Write(job, this, parts);
}
