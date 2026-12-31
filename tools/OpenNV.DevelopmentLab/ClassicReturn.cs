using OpenNV.Runtime.Campaigns.Classic;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Fallout2.Native;
using OpenNV.Runtime.Content;

/// <summary>Continues a copy of a saved campaign and brings its player in by the entrance of the map they are on.</summary>
internal static class ClassicReturn
{
    internal static int Run(string install, string campaign, string contractPath, string save, string output)
    {
        using IFalloutClassicOwnedSource source = campaign == "fallout-1" ? Fallout1OwnedContentSource.LoadInstall(install) : Fo2NativeOwnedSource.LoadInstall(install);
        using var catalog = new ClassicMapCatalog(source, campaign);
        using var document = System.Text.Json.JsonDocument.Parse(File.ReadAllText(contractPath));
        var contract = ClassicRetailRandomContract.Parse(document.RootElement);
        var player = ClassicPlayerSession.Restore(catalog, save, contract);
        var map = catalog.Load(player.MapPath).Map;
        player.ChangeLevel(player.MapPath, map.EnteringElevation, map.EnteringTile, map.EnteringRotation);
        player.Save(output);
        Console.WriteLine($"{player.MapPath} floor={player.Elevation} hex={player.Tile} reach={player.Walkable.Count}");
        return 0;
    }
}
