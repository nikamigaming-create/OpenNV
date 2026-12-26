using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Fallout2.Native;
using OpenNV.Runtime.Content;

/// <summary>Lists the stairs and ladders of an installation, whether a script answers for them, and where they lead.</summary>
internal static class ClassicStairways
{
    internal static int Run(string install, string campaign)
    {
        using IFalloutClassicOwnedSource source = campaign == "fallout-1" ? Fallout1OwnedContentSource.LoadInstall(install) : Fo2NativeOwnedSource.LoadInstall(install);
        using var catalog = new ClassicMapCatalog(source, campaign);
        int plain = 0, scripted = 0;
        foreach (var path in catalog.Maps)
        {
            ClassicMapLevel level;
            try
            {
                level = catalog.Load(path);
            }
            catch (Exception error) when (error is InvalidDataException or FileNotFoundException or NotSupportedException)
            {
                Console.WriteLine($"unread {path}: {error.Message}");
                continue;
            }
            foreach (var row in level.Objects.TopLevelObjects.Where(row => row.Prototype is { ObjectType: 2, Subtype: 1 or 3 or 4 }))
            {
                var own = row.ScriptId != uint.MaxValue;
                if (own) scripted++; else plain++;
                Console.WriteLine($"{path} v{level.Map.Version} serial={row.Serial} pid={row.Pid:x} kind={row.Prototype.Subtype} at={row.Elevation}/{row.Tile} scripted={own} program={(own ? string.Join('/', level.BoundScripts.Where(slot => slot.ScriptId == row.ScriptId).Select(slot => catalog.ScriptNames[slot.ScriptProgramIndex])) : "-")} values={string.Join(',', row.InstanceValues.Select(value => $"{value:x}"))}");
            }
        }
        Console.WriteLine($"stairs campaign={campaign} plain={plain} scripted={scripted}");
        return 0;
    }
}
