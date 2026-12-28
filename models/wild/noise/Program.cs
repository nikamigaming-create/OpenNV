using OpenNV.Runtime.Campaigns.Fallout1; using OpenNV.Runtime.Campaigns.Fallout2.Native; using OpenNV.Runtime.Campaigns.Classic; using OpenNV.Runtime.Campaigns.Classic.Native; using OpenNV.Runtime.Content;
foreach (var game in new[] { 1, 2 })
{
    IFalloutClassicOwnedSource source = game == 1 ? Fallout1OwnedContentSource.LoadInstall("D:/SteamLibrary/steamapps/common/Fallout") : Fo2NativeOwnedSource.LoadInstall("D:/SteamLibrary/steamapps/common/Fallout 2");
    var catalog = new ClassicMapCatalog(source, "fallout-" + game);
    foreach (var map in catalog.Destinations.Select(stop => stop.MapPath).Concat(["maps/desert1.map", "maps/desert2.map", "maps/desert3.map", "maps/desert4.map", "maps/desrt1.map", "maps/desert5.map", "maps/mountn1.map"]).Distinct())
        try { var sounds = catalog.Sounds(map); if (sounds.Around.Count > 0 || map.Contains("des")) Console.WriteLine($"{game} {map} music={sounds.Music} {string.Join(' ', sounds.Around.Select(row => row.Effect + ":" + row.Share))}"); } catch (Exception error) { Console.WriteLine($"{game} {map} {error.Message}"); }
}
