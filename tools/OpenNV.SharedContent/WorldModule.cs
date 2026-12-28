using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Tools.SharedContent;

namespace OpenNV.SharedContent;

/// <summary>Maps, the open land, how a larger land is laid out, and what they are made of. The running game builds them.</summary>
internal sealed class WorldModule : IContentModule
{
    public string Name => WorldParts.Module;

    // Physical-size shells replace full sculpt meshes on instanced gravel.
    // Older scenes can expand to hundreds of millions of native triangles.
    public int Version => 5;

    public IReadOnlyList<string> Parts(ExportJob job)
    {
        if (job.Game == CountryParts.Game) return CountryParts.Names;
        using var catalog = new ClassicMapCatalog(job.Owned, job.Game);
        return WorldParts.Names(catalog);
    }

    public void Write(ExportJob job, IReadOnlyList<string> parts) => GodotParts.Write(job, this, parts);
}
