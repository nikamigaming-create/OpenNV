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
        _rules = campaign == "fallout-2" ? new(Rules("classic-skill", ClassicSkillContract.Parse)) : null;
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
            {
                var watch = System.Diagnostics.Stopwatch.StartNew();
                foreach (var stop in Visit(catalog, choice, contract, map, seconds)) stops.Add(stop);
                _times[map] = watch.Elapsed.TotalSeconds;
            }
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
        Console.WriteLine($"  fights={_fights.Count} longest={_fights.Values.DefaultIfEmpty().Max()} maps={string.Join(" ", _fights.OrderBy(row => row.Key, StringComparer.Ordinal).Take(40).Select(row => Path.GetFileNameWithoutExtension(row.Key) + ":" + row.Value))}");
        Console.WriteLine($"  slowest={string.Join(" ", _times.OrderByDescending(row => row.Value).Take(8).Select(row => $"{Path.GetFileNameWithoutExtension(row.Key)}:{row.Value:0.0}s"))}");
        Console.WriteLine($"  created items whose own program does not run: {_silent.Count} ({string.Join(' ', _silent.Keys.Order().Take(20))})");
        // The shipped data itself names programs and shared variables that no file provides.
        var faults = stops.Where(row => row.Message.Contains("source contains scripts", StringComparison.Ordinal) ||
            row.Message.Contains("-external-variable:", StringComparison.Ordinal)).Select(row => row.Map).Distinct()
            .Where(map => stops.Where(row => row.Map == map && !row.Message.Contains("remains failed", StringComparison.Ordinal))
                .All(row => row.Message.Contains("source contains scripts", StringComparison.Ordinal) || row.Message.Contains("-external-variable:", StringComparison.Ordinal))).ToArray();
        Console.WriteLine($"  maps stopped only by files or variables the installed game lacks: {faults.Length} ({string.Join(' ', faults.Select(Path.GetFileNameWithoutExtension).Order(StringComparer.Ordinal))})");
        var affected = stops.Select(row => row.Map).Distinct().Count();
        Console.WriteLine($"OPENNV_CLASSIC_SCRIPT_SURVEY campaign={campaign} maps={maps.Length} clean={maps.Length - affected} affected={affected} stops={stops.Count} seconds={seconds} opening={string.Join(',', opening.Keys)} placed=true");
        return affected == 0 ? 0 : 2;
    }

    private static ClassicCombatContracts? _rules;
    private static T Rules<T>(string name, Func<JsonElement, T> parse)
    {
        using var document = JsonDocument.Parse(File.ReadAllBytes($"runtime/config/{name}-fo2-1.02-v1.json"));
        return parse(document.RootElement);
    }

    private static IEnumerable<Stop> Visit(ClassicMapCatalog catalog, ClassicCharacterDraft choice,
        ClassicRetailRandomContract contract, string map, int seconds)
    {
        ClassicPlayerSession player;
        try
        {
            player = ClassicPlayerSession.Begin(catalog, choice, contract, combatContracts: _rules);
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
                Step(player);
            }
            // A fight that broke out is played to its end with ordinary commands.
            var fought = 0;
            for (; player.Combat.Active == true && player.Combat.Phase != ClassicCombatPhase.Defeated && fought < 12000; fought++) Step(player);
            if (player.Combat.Active == true && player.Combat.Phase != ClassicCombatPhase.Defeated)
                stops.Add(new(map, "fight", $"The fight did not end after {player.Combat.Round} rounds."));
        }
        catch (Exception error) when (Expected(error)) { stops.Add(new(map, "advance", error.Message)); }
        // A scripted walk of the player ends before anyone can save.
        for (var wait = 0; player.Moving && wait < 600; wait++) Step(player);
        foreach (var pid in player.Inventory.SilentItems) _silent.TryAdd(pid, 0);
        // Whatever the scripts changed must survive a save. A second save of the
        // restored session has to hold the same values.
        var path = Path.Combine(Path.GetTempPath(), "opennv-script-survey-" + Guid.NewGuid().ToString("N") + ".json");
        try
        {
            // Whoever was killed on arrival has nothing to save.
            if (!player.Dead)
            {
                player.Save(path);
                using var first = JsonDocument.Parse(File.ReadAllBytes(path));
                ClassicPlayerSession.Restore(catalog, path, contract).Save(path);
                using var second = JsonDocument.Parse(File.ReadAllBytes(path));
                if (Difference(first.RootElement, second.RootElement, "") is { } difference)
                    stops.Add(new(map, "save", "Restored session saves a different " + difference));
            }
        }
        catch (Exception error) when (Expected(error)) { stops.Add(new(map, "save", error.Message)); }
        finally { File.Delete(path); }
        void Add(string lane, IEnumerable<string> failures) => stops.AddRange(failures.Select(row => new Stop(map, lane, row)));
        Add("door/clock", player.Doors.Failures);
        Add("actor", player.Actors.Failures);
        Add("walk", player.ActorMotion.Failures);
        Add("scenery", player.Animations.Failures);
        Add("map", player.CampaignEvents.Failures);
        Add("spatial", player.Spatial.Failures);
        return stops;
    }

    private static void Step(ClassicPlayerSession player)
    {
        if (player.Combat.Phase == ClassicCombatPhase.PlayerTurn && player.Combat.PendingStrike is null)
        {
            _fights[player.MapPath] = player.Combat.Round;
            var before = player.Combat.PlayerActionPoints;
            var enemy = player.Combat.Members.Where(row => row.Target == ClassicCombatEncounter.PlayerHandle && player.Combat.IsLivingTarget(row.Handle - 1)).Select(row => row.Handle - 1).FirstOrDefault(-1);
            if (enemy >= 0 && player.Combat.PlayerActionPoints > 0)
                try { player.Combat.RequestPlayerAttack(enemy); } catch (InvalidOperationException) { }
            if (player.Combat.Phase == ClassicCombatPhase.PlayerTurn && player.Combat.PlayerActionPoints == before) player.Combat.EndTurn();
        }
        player.Advance(.25);
        player.Doors.Advance(.1);
        player.ActorMotion.Advance(.1);
        player.Animations.Advance(.1);
        player.Combat.AdvanceAction(.1);
    }

    private static readonly ConcurrentDictionary<int, byte> _silent = [];
    private static readonly ConcurrentDictionary<string, double> _times = new(StringComparer.Ordinal);
    private static readonly ConcurrentDictionary<string, int> _fights = new(StringComparer.Ordinal);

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
