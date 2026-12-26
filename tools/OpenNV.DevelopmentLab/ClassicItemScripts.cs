using OpenNV.Runtime.Campaigns.Classic;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Fallout2.Native;
using OpenNV.Runtime.Content;

/// <summary>Lists every item that carries its own program and the events that program answers.</summary>
internal static class ClassicItemScripts
{
    internal static int Run(string install, string campaign)
    {
        using IFalloutClassicOwnedSource source = campaign == "fallout-1" ? Fallout1OwnedContentSource.LoadInstall(install) : Fo2NativeOwnedSource.LoadInstall(install);
        using var catalog = new ClassicMapCatalog(source, campaign);
        var definitions = new ClassicItemDefinitions(catalog);
        string Shown(int script)
        {
            if (script < 0 || script >= catalog.ScriptNames.Count) return $"script {script} outside scripts.lst";
            try
            {
                var program = catalog.Script(catalog.ScriptPath(script)).Program;
                return program.Identity + ": " + string.Join(' ', Enumerable.Range(1, 23).Where(action => action != 1 && ClassicIntEvents.HasHandler(program, campaign, action)).Select(action => ClassicIntEvents.Name(campaign, action)));
            }
            catch (Exception error) when (error is FileNotFoundException or InvalidDataException or NotSupportedException) { return error.Message; }
        }
        for (var pid = 1; pid <= Fallout1NativeLists.Read(catalog.Read("proto/items/items.lst", out _)).Count; pid++)
            if (definitions.Read(pid) is { Script: not -1 } item) Console.WriteLine($"prototype {pid} {item.Name}: {item.Script:x8} {Shown(item.Script & 0xffffff)}");
        foreach (var map in catalog.Maps)
        {
            var level = catalog.Load(map);
            var scripts = level.BoundScripts.GroupBy(row => row.ScriptId).ToDictionary(row => row.Key, row => row.First().ScriptProgramIndex);
            void Walk(IEnumerable<Fallout1NativeMapObject> rows, string place)
            {
                foreach (var row in rows)
                {
                    if (row.Prototype.ObjectType == 0 && row.ScriptId != uint.MaxValue && (row.Prototype.Subtype != 1 || place != "ground"))
                        Console.WriteLine($"{map} {place} {row.Pid} {definitions.Read(row.Pid).Name}: {(scripts.TryGetValue(row.ScriptId, out var index) ? Shown(index) : "no script slot")}");
                    Walk(row.Inventory, "in " + row.Pid);
                }
            }
            Walk(level.Objects.TopLevelObjects, "ground");
        }
        return 0;
    }
}
