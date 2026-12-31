using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.SharedContent;

namespace OpenNV.Runtime.Tools.SharedContent;

/// <summary>Makes the parts of the module world: the grid, the kinds of surface, the open land and every map.</summary>
internal sealed class WorldParts : IPartMaker
{
    internal const string Module = "world", Grid = "grid", Surfaces = "surfaces", Land = "land";

    private readonly IFalloutClassicOwnedSource _game;
    private readonly ClassicMapCatalog _common;
    private readonly ClassicOwnedWorldAssets _assets;
    private readonly WorldMaking _making;

    internal WorldParts(SharedRequest request, Node parent)
    {
        _game = NotedGameSource.Open(request.Game, request.Install);
        _common = new(_game, request.Game);
        _assets = new(request.Stage);
        _making = new(parent, request.Game, _assets, new(request.Stage, _assets), new(() => _common.Elevators.Stops));
    }

    /// <summary>The names of all parts that a game has.</summary>
    internal static IReadOnlyList<string> Names(ClassicMapCatalog catalog) => [Grid, Surfaces, Land, .. catalog.Maps.Select(SharedIdentity.MapName)];

    public void Make(string name, SharedPart part)
    {
        switch (name)
        {
            case Grid:
                part.Document(Grid, WorldGrid.Make(), SharedOrigin.Authored);
                break;
            case Surfaces:
                part.Document(Surfaces, SharedSurfaceKinds.Read(), SharedOrigin.Authored);
                break;
            case Land:
                using (var catalog = Open(part)) WorldLandMaker.Make(_making, catalog, part);
                break;
            default:
                using (var catalog = Open(part)) WorldMapMaker.Make(_making, catalog, _common.Maps.Single(path => SharedIdentity.MapName(path) == name), part);
                break;
        }
    }

    // What a catalog keeps in mind is not read again and would not be noted for the next part.
    private ClassicMapCatalog Open(SharedPart part) => new(new NotedGameSource(_game, part), _making.Game);

    public void Dispose()
    {
        _assets.Dispose();
        _common.Dispose();
        _game.Dispose();
    }
}
