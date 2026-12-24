using System.Diagnostics;
using System.Text.Json;
using OpenNV.Runtime.Gameplay.State;

/// <summary>Writes a save anew and proves that nothing it held is lost by leaving unset fields out.</summary>
internal static class SaveCheck
{
    internal static int Run(string path)
    {
        var clock = Stopwatch.StartNew(); double Took() { var ms = clock.Elapsed.TotalMilliseconds; clock.Restart(); return ms; }
        FalloutNativeCampaignState state; using (var file = File.OpenRead(path)) state = JsonSerializer.Deserialize<FalloutNativeCampaignState>(file)!;
        var read = Took(); var small = JsonSerializer.SerializeToUtf8Bytes(state, FalloutNativeCampaignSave.SaveJson); var wrote = Took();
        var again = JsonSerializer.Deserialize<FalloutNativeCampaignState>(small)!; var reread = Took();
        var whole = JsonSerializer.SerializeToUtf8Bytes(state); var same = whole.AsSpan().SequenceEqual(JsonSerializer.SerializeToUtf8Bytes(again));
        Console.WriteLine($"was={new FileInfo(path).Length / 1e6:f1}MB now={small.Length / 1e6:f1}MB same={same} readMs={read:f0} writeMs={wrote:f0} readAgainMs={reread:f0}");
        return same ? 0 : 1;
    }
}
