using System.Collections.Concurrent;
using System.Text.Json;
using System.Text.RegularExpressions;
using OpenNV.Runtime.Campaigns.Classic;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Fallout2.Native;
using OpenNV.Runtime.Content;

/// <summary>Visits every MAP on its own fresh session and lets the source clock run. Ranks the script stops.</summary>
internal static partial class ClassicScriptSurvey
{
    private sealed record Stop(string Map, string Lane, string Message);

    // The destination is placed by the survey, so a clean row is evidence
    // about scripts on that MAP and never about reaching it in play.
    internal static int Run(string install, string campaign, string contractPath, int seconds, string[] only)
    {
        using var contractDocument = JsonDocument.Parse(File.ReadAllBytes(contractPath));
        var contract = ClassicRetailRandomContract.Parse(contractDocument.RootElement);
        contract.RequireCampaign(campaign);
        string[] maps;
        using (var source = Open(install, campaign)) using (var catalog = new ClassicMapCatalog(source, campaign))
            maps = catalog.Maps.Where(map => only.Length == 0 || only.Contains(Path.GetFileNameWithoutExtension(map))).ToArray();
        var stops = new ConcurrentBag<Stop>();
        var opening = new ConcurrentDictionary<string, byte>();
        var pending = new ConcurrentQueue<string>(maps);
        var workers = Enumerable.Range(0, Math.Clamp(Environment.ProcessorCount / 2, 1, 6)).Select(_ => Task.Run(() =>
        {
            using var source = Open(install, campaign);
            using var catalog = new ClassicMapCatalog(source, campaign);
            var premade = ClassicPremadeReader.Load(campaign, path => catalog.Read(path, out _))[0];
            var choice = new ClassicCharacterDraft(ClassicCharacterDraft.CurrentSchema, campaign, catalog.ProfileId,
                premade.Id, premade.GcdSha256, premade.BiographySha256, premade.PortraitSha256, premade.Character, null);
            // Saves are bound to this identity. A change here orphans them.
            if (ClassicPlayerSession.Begin(catalog, choice, contract).Initialization is { } start) opening[start.Identity[..16]] = 0;
            while (pending.TryDequeue(out var map))
                foreach (var stop in Visit(catalog, choice, contract, map, seconds)) stops.Add(stop);
        })).ToArray();
        Task.WaitAll(workers);
        foreach (var group in stops.GroupBy(row => (row.Lane, Shape: Shape(row.Message)))
            .OrderByDescending(group => group.Select(row => row.Map).Distinct().Count()).ThenBy(group => group.Key.Shape, StringComparer.Ordinal))
            Console.WriteLine($"{group.Select(row => row.Map).Distinct().Count(),4} maps {group.Count(),5} stops [{group.Key.Lane}] {group.Key.Shape} :: " +
                string.Join(" ", group.Select(row => Path.GetFileNameWithoutExtension(row.Map)).Distinct().Order(StringComparer.Ordinal).Take(6)));
        if (only.Length != 0)
            foreach (var row in stops.OrderBy(row => row.Map, StringComparer.Ordinal)) Console.WriteLine($"{row.Map} [{row.Lane}] {row.Message}");
        foreach (var group in stops.Select(row => Creation().Match(row.Message)).Where(match => match.Success)
            .GroupBy(match => (Type: uint.Parse(match.Groups[2].Value) >> 24, Script: match.Groups[5].Value == "-1" ? "none" : "scripted",
                Place: match.Groups[3].Value == "0" ? "held" : "placed", Event: match.Groups[1].Value)).OrderByDescending(group => group.Count()))
            Console.WriteLine($"  creation {group.Key} count={group.Count()} pids={string.Join(",", group.Select(match => match.Groups[2].Value).Distinct().Take(8))}");
        var affected = stops.Select(row => row.Map).Distinct().Count();
        Console.WriteLine($"OPENNV_CLASSIC_SCRIPT_SURVEY campaign={campaign} maps={maps.Length} clean={maps.Length - affected} affected={affected} stops={stops.Count} seconds={seconds} opening={string.Join(',', opening.Keys)} placed=true");
        return affected == 0 ? 0 : 2;
    }

    private static IEnumerable<Stop> Visit(ClassicMapCatalog catalog, ClassicCharacterDraft choice,
        ClassicRetailRandomContract contract, string map, int seconds)
    {
        ClassicPlayerSession player;
        try
        {
            player = ClassicPlayerSession.Begin(catalog, choice, contract);
            if (map != player.MapPath)
            {
                var level = player.Residents.Load(map).Map;
                player.ChangeLevel(map, level.EnteringElevation, level.EnteringTile, level.EnteringRotation);
            }
        }
        catch (Exception error) when (Expected(error)) { return [new(map, "entry", error.Message)]; }
        var stops = new List<Stop>();
        try
        {
            for (var tick = 0; tick < seconds * 10; tick++)
            {
                player.Doors.Advance(.1); player.ActorMotion.Advance(.1); player.Animations.Advance(.1);
            }
        }
        catch (Exception error) when (Expected(error)) { stops.Add(new(map, "advance", error.Message)); }
        // Whatever the scripts changed must survive a save. A second save of the
        // restored session has to hold the same values.
        var path = Path.Combine(Path.GetTempPath(), "opennv-script-survey-" + Guid.NewGuid().ToString("N") + ".json");
        try
        {
            player.Save(path); using var first = JsonDocument.Parse(File.ReadAllBytes(path));
            ClassicPlayerSession.Restore(catalog, path, contract).Save(path);
            using var second = JsonDocument.Parse(File.ReadAllBytes(path));
            if (Difference(first.RootElement, second.RootElement, "") is { } difference)
                stops.Add(new(map, "save", "Restored session saves a different " + difference));
        }
        catch (Exception error) when (Expected(error)) { stops.Add(new(map, "save", error.Message)); }
        finally { File.Delete(path); }
        void Add(string lane, IEnumerable<string> failures) => stops.AddRange(failures.Select(row => new Stop(map, lane, row)));
        Add("door/clock", player.Doors.Failures); Add("actor", player.Actors.Failures);
        Add("walk", player.ActorMotion.Failures); Add("scenery", player.Animations.Failures);
        Add("map", player.CampaignEvents.Failures); Add("spatial", player.Spatial.Failures);
        return stops;
    }

    private static string? Difference(JsonElement left, JsonElement right, string at)
    {
        if (at == "/CampaignRandom") return null; // loading reseeds the source stream
        if (left.ValueKind != right.ValueKind) return at;
        if (left.ValueKind == JsonValueKind.Object)
        {
            var other = right.EnumerateObject().ToDictionary(row => row.Name, row => row.Value);
            foreach (var row in left.EnumerateObject())
                if (!other.Remove(row.Name, out var value)) return at + "/" + row.Name;
                else if (Difference(row.Value, value, at + "/" + row.Name) is { } nested) return nested;
            return other.Count == 0 ? null : at + "/" + other.Keys.First();
        }
        if (left.ValueKind != JsonValueKind.Array) return left.GetRawText() == right.GetRawText() ? null : at + " " + left.GetRawText() + " => " + right.GetRawText();
        if (left.GetArrayLength() != right.GetArrayLength()) return at + " length";
        return left.EnumerateArray().Zip(right.EnumerateArray()).Select((pair, index) => Difference(pair.First, pair.Second, at + "/" + index)).FirstOrDefault(row => row is not null);
    }

    private static bool Expected(Exception error) => error is InvalidDataException or InvalidOperationException or
        NotSupportedException or FileNotFoundException or OverflowException;
    private static IFalloutClassicOwnedSource Open(string install, string campaign) => campaign == "fallout-1"
        ? Fallout1OwnedContentSource.LoadInstall(install) : Fo2NativeOwnedSource.LoadInstall(install);
    // Offsets differ per program; the reason after them, with its opcode, is the engine gap.
    private static string Shape(string message) => Reason().Match(message) is { Success: true } reason
        ? reason.Groups[1].Value : Numbers().Replace(Names().Replace(message, "*"), "#");
    [GeneratedRegex(@"failed: .*:0x[0-9a-fA-F]+:(.+?)\.?$")] private static partial Regex Reason();
    [GeneratedRegex(@"Procedure = (\w+), .*Pid = (\d+), Tile = (-?\d+), Elevation = (-?\d+), ScriptId = (-?\d+)")] private static partial Regex Creation();
    [GeneratedRegex(@"maps/\w+\.map|scripts/\w+\.int")] private static partial Regex Names();
    [GeneratedRegex(@"-?\d+")] private static partial Regex Numbers();
}
