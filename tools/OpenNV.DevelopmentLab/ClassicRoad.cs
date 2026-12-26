using System.Collections.Concurrent;
using System.Text.Json;
using OpenNV.Runtime.Campaigns.Classic;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Fallout2.Native;
using OpenNV.Runtime.Content;

/// <summary>Sends many travellers across the world map: who they meet, whether that can be saved and left again, and what the days cost.</summary>
internal static class ClassicRoad
{
    internal static int Run(string install, string campaign, string contractPath, int trips)
    {
        using var document = JsonDocument.Parse(File.ReadAllBytes(contractPath));
        var contract = ClassicRetailRandomContract.Parse(document.RootElement);
        ClassicCombatContracts? rules = null;
        if (campaign == "fallout-2")
            using (var skill = JsonDocument.Parse(File.ReadAllBytes("runtime/config/classic-skill-fo2-1.02-v1.json")))
                rules = new(ClassicSkillContract.Parse(skill.RootElement));
        var faults = new ConcurrentDictionary<string, int>();
        var seen = new ConcurrentDictionary<string, int>();
        int gone = 0, met = 0, people = 0, fights = 0, noticed = 0;
        long pixels = 0;
        const int travellers = 12;
        Parallel.For(0, travellers, new ParallelOptions { MaxDegreeOfParallelism = travellers }, number =>
        {
            using IFalloutClassicOwnedSource source = campaign == "fallout-1" ? Fallout1OwnedContentSource.LoadInstall(install) : Fo2NativeOwnedSource.LoadInstall(install);
            using var catalog = new ClassicMapCatalog(source, campaign);
            var premade = ClassicPremadeReader.Load(campaign, path => catalog.Read(path, out var _))[0];
            var choice = new ClassicCharacterDraft(ClassicCharacterDraft.CurrentSchema, campaign, catalog.ProfileId, premade.Id, premade.GcdSha256, premade.BiographySha256, premade.PortraitSha256, premade.Character, null);
            var player = ClassicPlayerSession.Begin(catalog, choice, contract, combatContracts: rules);
            var where = new Random(number);
            var land = catalog.Overland;
            // The first game's vault would die of thirst halfway through the survey.
            if (campaign == "fallout-1") player.Doors.SetGlobal(101, 2);
            var file = Path.Combine(Path.GetTempPath(), $"opennv-road-{campaign}-{number}.json");
            try
            {
                for (var trip = 0; trip < trips; trip++)
                {
                    var from = player.WorldPosition ?? (0, 0);
                    int x = where.Next(land.Columns * ClassicOverland.Square), y = where.Next(land.Rows * ClassicOverland.Square);
                    // Every kind of traveller's level is wanted, not only a beginner's.
                    if (trip % 8 == 7) player.AwardCombatExperience(3000);
                    try
                    {
                        var journey = player.SetOff(x, y);
                        Interlocked.Increment(ref gone);
                        Interlocked.Add(ref pixels, Math.Max(Math.Abs(journey.End.X - from.X), Math.Abs(journey.End.Y - from.Y)));
                        if (player.WorldPosition != journey.End || journey.Meeting is null && !journey.Over && journey.End != (x, y)) throw new InvalidDataException("A journey ended somewhere else.");
                        if (journey.Meeting is not { } meeting) continue;
                        Interlocked.Increment(ref met);
                        if (meeting.Sight is not null) Interlocked.Increment(ref noticed);
                        var exit = player.Meet(meeting);
                        player.ChangeLevel(exit.MapPath, exit.Elevation, exit.Tile, exit.Rotation);
                        player.SettleConsequences();
                        var around = player.Level.Residents.Count(row => (row.Object.Flags & 1) == 0 && row.Object.Prototype.ObjectType == 1 && !player.Actors.Destroyed(player.MapPath, row.Object.Serial));
                        Interlocked.Add(ref people, around);
                        seen.AddOrUpdate($"{Path.GetFileNameWithoutExtension(exit.MapPath)}{(meeting.Event is { } scene ? " " + string.Join('+', scene.Groups.Select(group => group.Party)) : "")}", 1, (_, count) => count + 1);
                        if (around == 0 && campaign == "fallout-2" && meeting.Event is not { Special: true }) faults.AddOrUpdate("nobody there: " + exit.MapPath + " " + meeting.Event?.Key, 1, (_, count) => count + 1);
                        foreach (var name in player.Actors.Failures.Concat(player.CampaignEvents.Failures)) faults.AddOrUpdate("script: " + name, 1, (_, count) => count + 1);
                        player.Doors.Advance(.2);
                        if (player.Combat.Active != false)
                        {
                            Interlocked.Increment(ref fights);
                            player = Again();
                            continue;
                        }
                        player.Save(file);
                        var restored = ClassicPlayerSession.Restore(catalog, file, contract, combatContracts: rules);
                        if (restored.Level.Residents.Count != player.Level.Residents.Count || restored.MapPath != player.MapPath || restored.WorldPosition != player.WorldPosition) throw new InvalidDataException("A saved meeting came back different.");
                        player = restored;
                    }
                    catch (Exception error) when (error is InvalidDataException or InvalidOperationException or NotSupportedException or FileNotFoundException or ArgumentException or KeyNotFoundException or IndexOutOfRangeException or OverflowException or NullReferenceException)
                    {
                        faults.AddOrUpdate(error.GetType().Name + ": " + error.Message + " " + error.StackTrace?.Split('\n').FirstOrDefault()?.Trim(), 1, (_, count) => count + 1);
                        player = Again();
                    }
                }
            }
            finally { File.Delete(file); }
            ClassicPlayerSession Again()
            {
                var fresh = ClassicPlayerSession.Begin(catalog, choice, contract, combatContracts: rules);
                if (campaign == "fallout-1") fresh.Doors.SetGlobal(101, 2);
                return fresh;
            }
        });
        foreach (var row in seen.OrderByDescending(row => row.Value).Take(24)) Console.WriteLine($"  met {row.Value,4} {row.Key}");
        foreach (var row in faults.OrderByDescending(row => row.Value).Take(20)) Console.WriteLine($"  fault {row.Value,4} {(row.Key.Length > 260 ? row.Key[..260] : row.Key)}");
        if (campaign == "fallout-1") Days(install, contract);
        Console.WriteLine($"OPENNV_CLASSIC_ROAD campaign={campaign} trips={gone} pixels={pixels} meetings={met} noticed={noticed} people={people} fights={fights} places={seen.Count} faults={faults.Values.Sum()}");
        return faults.IsEmpty ? 0 : 1;
    }

    private static void Days(string install, ClassicRetailRandomContract contract)
    {
        using var source = Fallout1OwnedContentSource.LoadInstall(install);
        using var catalog = new ClassicMapCatalog(source, "fallout-1");
        var premade = ClassicPremadeReader.Load("fallout-1", path => catalog.Read(path, out var _))[0];
        var choice = new ClassicCharacterDraft(ClassicCharacterDraft.CurrentSchema, "fallout-1", catalog.ProfileId, premade.Id, premade.GcdSha256, premade.BiographySha256, premade.PortraitSha256, premade.Character, null);
        ClassicPlayerSession Begin() => ClassicPlayerSession.Begin(catalog, choice, contract);
        long Day(ClassicPlayerSession who) => (who.Doors.CurrentGameTime ?? 0) / 864000;
        var player = Begin();
        var home = player.WorldPosition!.Value;
        Console.WriteLine($"  start at {home}, water {player.Doors.Globals[10]}, towns: {string.Join(", ", player.KnownPlaces().Select(stop => stop.Area + "/" + stop.Name))}");
        player.WalkWorld(1275, 75);
        Console.WriteLine($"  vault 13 to vault 15: {(player.Doors.CurrentGameTime - 264600) / 864000.0:f1} days, water {player.Doors.Globals[10]}, towns: {string.Join(", ", player.KnownPlaces().Select(stop => stop.Area + "/" + stop.Name))}");
        for (var trip = 0; trip < 200 && !player.Finished; trip++) player.WalkWorld(trip % 2 == 0 ? 825 : 1275, 75);
        Console.WriteLine($"  water ran out on day {Day(player)}: finished={player.Finished} water={player.Doors.Globals[10]} said={string.Join(" | ", player.Doors.TakeMessages().Distinct())}");
        player = Begin();
        player.Doors.SetGlobal(101, 2);
        player.Doors.SetGlobal(147, (int)player.Doors.CurrentGameTime!.Value);
        player.WalkWorld(1000, 500);
        Console.WriteLine($"  base gone: blown={player.Doors.Globals[17]} quest={player.Doors.Globals[308]} renown={player.Doors.Globals[155]} home={player.PendingTravel}");
        player.Doors.SetGlobal(55, (int)player.Doors.CurrentGameTime!.Value);
        player.WalkWorld(900, 900);
        Console.WriteLine($"  cathedral gone: blown={player.Doors.Globals[18]} quest={player.Doors.Globals[309]} renown={player.Doors.Globals[155]} home={player.PendingTravel} at={player.WorldPosition}");
    }
}
