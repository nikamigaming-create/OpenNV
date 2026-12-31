using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Fallout2.Native;
using OpenNV.Runtime.Content;

/// <summary>Lists every elevator of an installation with the floors it serves.</summary>
internal static class ClassicElevatorSites
{
    internal static int Run(string install, string campaign)
    {
        using IFalloutClassicOwnedSource source = campaign == "fallout-1" ? Fallout1OwnedContentSource.LoadInstall(install) : Fo2NativeOwnedSource.LoadInstall(install);
        using var catalog = new ClassicMapCatalog(source, campaign);
        foreach (var line in catalog.Elevators.Stops.GroupBy(row => row.Type).OrderBy(row => row.Key))
            Console.WriteLine($"elevator {line.Key} {catalog.Elevators.Panel(line.Key)}: {string.Join(" -> ", line.OrderBy(row => row.Floor).Select(row => $"{row.Floor}={row.Map}/{row.Elevation}@{row.Tile}->{row.Arrival}"))}");
        return 0;
    }
}
