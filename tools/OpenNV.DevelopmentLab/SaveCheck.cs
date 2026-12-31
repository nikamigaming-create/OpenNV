using System.Diagnostics;
using System.Text.Json;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.World.Cells;

/// <summary>Writes a save anew and proves that nothing it held is lost by leaving unset fields out.</summary>
internal static class SaveCheck
{
    internal static int Run(string path)
    {
        var clock = Stopwatch.StartNew();
        double Took()
        {
            var ms = clock.Elapsed.TotalMilliseconds;
            clock.Restart();
            return ms;
        }
        FalloutNativeCampaignState state;
        using (var file = File.OpenRead(path)) state = JsonSerializer.Deserialize<FalloutNativeCampaignState>(file)!;
        var read = Took();
        var small = JsonSerializer.SerializeToUtf8Bytes(state, FalloutNativeCampaignSave.SaveJson);
        var wrote = Took();
        var again = JsonSerializer.Deserialize<FalloutNativeCampaignState>(small)!;
        var reread = Took();
        var whole = JsonSerializer.SerializeToUtf8Bytes(state);
        var same = whole.AsSpan().SequenceEqual(JsonSerializer.SerializeToUtf8Bytes(again));
        Console.WriteLine($"was={new FileInfo(path).Length / 1e6:f1}MB now={small.Length / 1e6:f1}MB same={same} readMs={read:f0} writeMs={wrote:f0} readAgainMs={reread:f0}");
        return same ? 0 : 1;
    }

    /// <summary>Has the loaded game take the people and things of a save back, as going on from it would.</summary>
    internal static int Restore(string root, string path)
    {
        // The files and add-ons an ordinary start of the game loads.
        RuntimeLiveContentSource.Configure(root, DevelopmentLabSource.Campaign(root), null, RuntimeLiveContentSource.ResolveVanillaPlugins(root), includeImplicitPlugins: false);
        using var records = FalloutPluginStack.Load(RuntimeLiveContentSource.Current!.PluginSources);
        FalloutNativeCampaignState state;
        using (var file = File.OpenRead(path)) state = JsonSerializer.Deserialize<FalloutNativeCampaignState>(file)!;
        using var world = new FalloutReferenceWorld(records);
        var clock = Stopwatch.StartNew();
        void Take(FalloutReferenceWorld into, IReadOnlyList<FalloutReferenceSnapshot> references)
        {
            into.RestorePlacedAtRuntime(state.PlacedAtRuntime);
            into.RuntimeReferences.Restore(state.RuntimeReferences, state.TransientExplosions);
            into.TransientExplosions.Restore(state.TransientExplosions);
            into.RestoreDynamicMines(state.DynamicMines);
            into.RestoreEncounterZones(state.EncounterZones);
            into.Restore(references);
        }
        Take(world, state.References ?? []);
        Console.WriteLine($"RESTORED things={world.InstanceCount} milliseconds={clock.Elapsed.TotalMilliseconds:f0}");
        return 0;
    }
}
