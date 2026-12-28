using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Tactics.Content;
using OpenNV.Runtime.Campaigns.Tactics.Country;
using OpenNV.Runtime.Campaigns.Tactics.Scenery;
using OpenNV.Runtime.Formats.Tactics;
using OpenNV.Runtime.SharedContent;

namespace OpenNV.Runtime.Tools.SharedContent;

/// <summary>Makes the module world of Tactics: where every place lies, what its stuffs are, and each built piece of the land.</summary>
internal sealed class CountryParts : IPartMaker
{
    internal const string Game = "fallout-tactics";
    private const string Province = "province", Stuffs = "stuffs";

    private readonly string _game;
    private readonly TacticsInstall _install;
    private readonly ClassicOwnedWorldAssets _assets;
    private readonly StageFiles _stage;
    private readonly Node _parent;

    internal CountryParts(SharedRequest request, Node parent)
    {
        (_game, _parent, _install, _assets) = (request.Game, parent, new(request.Install), new(request.Stage));
        _stage = new(request.Stage, _assets);
    }

    internal static IReadOnlyList<string> Names { get; } = [Province, Stuffs, .. TacticsStretch.Built.Select(PartOf)];

    /// <summary>The part that a piece of the land is.</summary>
    internal static string PartOf(TacticsStretch stretch) => stretch.Title.Replace(".", "").Replace(' ', '_');

    /// <summary>The document it is written to, by its name in the module.</summary>
    internal static string LandOf(TacticsStretch stretch) => "lands/" + PartOf(stretch);

    public void Make(string name, SharedPart part)
    {
        var table = TacticsSceneryTable.Read(part.ReadRepository(SharedContentHost.Repository, $"runtime/{TacticsSceneryTable.Path}"));
        if (name == Stuffs)
        {
            part.Document(Stuffs, WorldStuffs.Of(table), SharedOrigin.Authored);
            return;
        }
        _install.Observer = (path, data) => Note(part, path, data);
        try
        {
            var content = new TacticsContent(_install);
            var roads = new TacticsRoads(TacticsProvince.Read(_install, content.Campaign));
            if (name == Province) part.Document(Province, new ProvinceWriter(_game, content, roads).Write(), SharedOrigin.Local);
            else
            {
                var stretch = TacticsStretch.Built.Single(stretch => PartOf(stretch) == name);
                CountryLandMaker.Make(new(_parent, _game, _assets, _stage), TacticsCountryside.Read(content, roads, stretch, table), roads, LandOf(stretch), part);
            }
        }
        finally { _install.Observer = null; }
    }

    // Files are read by several threads at once.
    private static void Note(SharedPart part, string path, byte[]? data)
    {
        path = path.Replace('\\', '/').ToLowerInvariant();
        lock (part)
        {
            if (data is null) part.MadeFrom(SharedStore.Game, path, (string?)null);
            else part.MadeFrom(SharedStore.Game, path, data);
        }
    }

    public void Dispose()
    {
        _install.Dispose();
        _assets.Dispose();
    }
}
