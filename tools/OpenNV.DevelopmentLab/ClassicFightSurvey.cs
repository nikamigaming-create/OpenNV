using System.Collections.Concurrent;
using System.Text.Json;
using System.Text.RegularExpressions;
using OpenNV.Runtime.Campaigns.Classic;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Fallout2.Native;
using OpenNV.Runtime.Content;

/// <summary>
/// Picks a fight with one of every kind of person and creature on every map: once well armed and armored, once with bare hands.
/// The player is placed beside them and handed the gear; from the first blow on, only ordinary commands are used.
/// A clean run shows that every fight can be played to its end. It says nothing about reaching that fight in play.
/// </summary>
internal static partial class ClassicFightSurvey
{
    private const int LeatherArmor = 1, MetalArmor = 2, CombatArmor = 17;
    private const int MostRounds = 150, LongestChase = 60, MostTicksOfATurn = 6000, Farthest = 6;
    private const double Tick = .1, HexesPerTick = .25;

    private sealed record Kit(string Name, int Armor, int Weapon, int Ammunition, int Amount);

    private static readonly Kit[] Kits =
    [
        new("pistol", LeatherArmor, 8, 29, 240), new("rifle", MetalArmor, 10, 34, 200), new("shotgun", CombatArmor, 94, 95, 200),
        new("machine-pistol", CombatArmor, 9, 29, 400), new("minigun", CombatArmor, 12, 35, 1200), new("flamer", CombatArmor, 11, 32, 200),
        new("grenades", MetalArmor, 25, 0, 40), new("spear", LeatherArmor, 7, 0, 1), new("sledge", MetalArmor, 6, 0, 1), new("laser", CombatArmor, 16, 38, 400),
    ];

    private static readonly ConcurrentDictionary<string, (int Count, string Example)> Faults = new(StringComparer.Ordinal);
    private static readonly ConcurrentDictionary<string, int> Endings = new(StringComparer.Ordinal);
    private static readonly ConcurrentDictionary<string, byte> Met = new(StringComparer.Ordinal);

    internal static int Run(string install, string campaign, string contractPath, string[] only)
    {
        using var document = JsonDocument.Parse(File.ReadAllBytes(contractPath));
        var contract = ClassicRetailRandomContract.Parse(document.RootElement);
        ClassicCombatContracts? rules = null;
        if (campaign == "fallout-2")
            using (var skill = JsonDocument.Parse(File.ReadAllBytes("runtime/config/classic-skill-fo2-1.02-v1.json")))
                rules = new(ClassicSkillContract.Parse(skill.RootElement));
        string[] maps;
        using (var source = Open(install, campaign)) using (var catalog = new ClassicMapCatalog(source, campaign))
            maps = [.. catalog.Maps.Where(map => only.Length == 0 || only.Contains(Path.GetFileNameWithoutExtension(map)))];
        var pending = new ConcurrentQueue<string>(maps);
        Task.WaitAll(Enumerable.Range(0, Math.Clamp(Environment.ProcessorCount / 2, 1, 6)).Select(_ => Task.Factory.StartNew(() =>
        {
            using var source = Open(install, campaign);
            using var catalog = new ClassicMapCatalog(source, campaign);
            var premade = ClassicPremadeReader.Load(campaign, path => catalog.Read(path, out var _))[0];
            var choice = new ClassicCharacterDraft(ClassicCharacterDraft.CurrentSchema, campaign, catalog.ProfileId,
                premade.Id, premade.GcdSha256, premade.BiographySha256, premade.PortraitSha256, premade.Character, null);
            var trial = new Trial(catalog, choice, contract, rules);
            while (pending.TryDequeue(out var map)) trial.Visit(map);
        }, TaskCreationOptions.LongRunning)).ToArray());
        foreach (var (shape, (count, example)) in Faults.OrderByDescending(row => row.Value.Count))
            Console.WriteLine($"{count,5} {shape} :: {example}");
        Console.WriteLine("  endings " + string.Join(" ", Endings.OrderBy(row => row.Key, StringComparer.Ordinal).Select(row => row.Key + "=" + row.Value)));
        Console.WriteLine($"OPENNV_CLASSIC_FIGHT_SURVEY campaign={campaign} maps={maps.Length} kinds={Met.Count} fights={Endings.Values.Sum()} faults={Faults.Values.Sum(row => row.Count)} placed=true gearGiven=true");
        return Faults.IsEmpty ? 0 : 2;
    }

    private sealed class Trial(ClassicMapCatalog catalog, ClassicCharacterDraft choice, ClassicRetailRandomContract contract, ClassicCombatContracts? rules)
    {
        internal void Visit(string map)
        {
            foreach (var foe in catalog.Load(map).Objects.TopLevelObjects.Where(row => row.Prototype.ObjectType == 1 && (row.Flags & 1) == 0))
            {
                var armed = foe.Inventory.FirstOrDefault(row => (row.Flags & 0x03000000) != 0)?.Pid ?? 0;
                var kind = $"{foe.Pid:x}/{armed}/{ClassicCritterInstance.Read(foe).AiPacket}";
                if (ClassicCritterInstance.Read(foe).Dead || !Met.TryAdd(kind, 0)) continue;
                Fight(map, foe.Serial, Kits[(foe.Pid & 0xffff) % Kits.Length]);
                Fight(map, foe.Serial, null);
            }
        }

        private void Fight(string map, int serial, Kit? kit)
        {
            var place = $"{map}:{serial} {kit?.Name ?? "bare"}";
            ClassicPlayerSession player;
            try
            {
                if (Beside(map, serial, kit) is not { } ready)
                {
                    Ended("unplaced");
                    return;
                }
                player = ready;
            }
            catch (Exception error) when (Expected(error))
            {
                Fault("entry", place, error.Message + Where(error));
                return;
            }
            try
            {
                var before = player.Experience;
                player = Play(player, serial, place, out var rounds);
                if (player.Combat.Phase == ClassicCombatPhase.Defeated) Ended(kit is null ? "lost-bare" : "lost-armed");
                else if (rounds >= MostRounds && player.Combat.Active == true) Ended("endless");
                else if (player.Combat.Dead(serial))
                {
                    Ended(kit is null ? "won-bare" : "won-armed");
                    if (player.Experience <= before && new ClassicFighter(player, serial + 1).Experience > 0) Fault("reward", place, "A won fight gave no experience.");
                }
                else Ended("parted");
                foreach (var failure in player.Actors.Failures) Fault("script", place, failure);
            }
            catch (Exception error) when (Expected(error)) { Fault("fight", place, error.Message + Where(error)); }
        }

        private ClassicPlayerSession? Beside(string map, int serial, Kit? kit)
        {
            var player = ClassicPlayerSession.Begin(catalog, choice, contract, combatContracts: rules);
            var foe = player.Residents.Load(map).Objects.TopLevelObjects.Single(row => row.Serial == serial);
            IReadOnlySet<int> floor = new ClassicMapNavigation(player.Residents.Load(map).Map, player.Residents.Load(map).Objects, foe.Elevation).Walkable;
            if (kit is not null)
            {
                // Grown up, so that the armed half of the fights is mostly won.
                player.AwardCombatExperience(60000);
                player.SetCombatHealth(int.MaxValue);
                player.Inventory.Equip(player.Inventory.Give(kit.Armor, 1), "armor");
                player.Inventory.Equip(player.Inventory.Give(kit.Weapon, kit.Weapon == 25 ? kit.Amount : 1), "right");
                if (kit.Ammunition != 0) player.Inventory.Give(kit.Ammunition, kit.Amount);
            }
            // Arriving can move people: a map's own program puts them where they are at this hour.
            var there = foe.Tile;
            for (var arrival = 0; arrival < 2; arrival++)
            {
                if (Near(there, ClassicActorMotion.Breadth(foe), floor) is not { } spot) return null;
                player.ChangeLevel(map, foe.Elevation, spot, foe.Rotation);
                player.SettleConsequences();
                if (player.Combat.Active == true) break;
                if (!player.Combat.IsLivingTarget(serial)) return null;
                there = player.ActorMotion.CurrentTile(player.Level.Objects.TopLevelObjects.Single(row => row.Serial == serial));
                if (ClassicHexGrid.Distance(player.Tile, there) <= Farthest) break;
                floor = player.Walkable;
            }
            return player.Combat.IsLivingTarget(serial) ? player : null;
        }

        // The nearest hex a few steps away with a way on foot up to them, past the hexes they take up themselves.
        private static int? Near(int there, int breadth, IReadOnlySet<int> floor)
        {
            var beside = ClassicHexGrid.Ring(there, 1 + breadth).FirstOrDefault(floor.Contains, -1);
            return beside < 0 ? null : floor.Where(tile => ClassicHexGrid.Distance(tile, there) - breadth is >= 2 and <= Farthest && ClassicHexGrid.Path(tile, beside, floor).Length > 0)
                .OrderBy(tile => ClassicHexGrid.Distance(tile, there)).ThenBy(tile => tile).Cast<int?>().FirstOrDefault();
        }

        private ClassicPlayerSession Play(ClassicPlayerSession player, int serial, string place, out int rounds)
        {
            rounds = 0;
            var (saved, begun) = (false, false);
            var refused = "";
            for (var turn = 0; turn < MostRounds; turn++)
            {
                Settle(player);
                if (player.Combat.Phase == ClassicCombatPhase.Defeated || turn > 0 && player.Combat.Active != true) return player;
                rounds = turn + 1;
                if (!saved && player.Combat.Round >= 2 && player.Combat.Phase == ClassicCombatPhase.PlayerTurn)
                {
                    saved = true;
                    player = Reloaded(player, place);
                }
                // Whoever is hurt and runs is let go in the end, as a person would.
                var foe = begun ? turn < LongestChase ? Nearest(player) : Nearest(player, within: 1) : serial;
                while (foe >= 0 && Act(player, foe, ref refused))
                {
                    begun |= player.Combat.PendingStrike is not null || player.Combat.Active == true;
                    Settle(player);
                    if (!player.Combat.IsLivingTarget(foe) || begun && player.Combat.Active != true) break;
                }
                Settle(player);
                if (!begun) throw new InvalidOperationException($"The first attack never began: {refused} player={player.Tile} foe={player.ActorMotion.CurrentTile(player.Level.Objects.TopLevelObjects.Single(row => row.Serial == serial))}");
                if (player.Combat.Phase == ClassicCombatPhase.PlayerTurn) player.Combat.EndTurn();
            }
            Fault("endless", place, $"The fight did not end: {refused}" + Standoff(player));
            return player;
        }

        private static int Nearest(ClassicPlayerSession player, int within = int.MaxValue) => player.Combat.Members.Where(row => row.Handle != ClassicFighter.Player && player.Combat.IsLivingTarget(row.Handle - 1))
            .Select(row => new ClassicFighter(player, row.Handle)).Where(row => row.Team != 0 && row.Apart(new(player, ClassicFighter.Player)) <= within)
            .OrderBy(row => row.Apart(new(player, ClassicFighter.Player))).Select(row => row.Handle - 1).FirstOrDefault(-1);

        // One deed of a turn: load, strike, or walk closer. False when the turn holds nothing more.
        private static bool Act(ClassicPlayerSession player, int foe, ref string refused)
        {
            var held = player.Inventory.Held;
            if (held?.Definition.Weapon is { Capacity: > 0 } && held.Object.InstanceValues[0] == 0)
            {
                if (!player.Inventory.Carried.Any(row => held.Definition.Weapon.Takes(row.Definition.Ammo)))
                {
                    player.Inventory.Equip(null, "right");
                    return true;
                }
                if (!player.Combat.Pay(2)) return false;
                player.Inventory.Reload(held.Id);
                return true;
            }
            refused = player.Combat.RequestPlayerAttack(foe);
            if (player.Combat.PendingStrike is not null) return true;
            var way = player.ActorMotion.Beside(player.Level.Objects.TopLevelObjects.Single(row => row.Serial == foe)).Where(player.Walkable.Contains).Select(tile => ClassicHexGrid.Path(player.Tile, tile, player.Walkable))
                .Where(path => path.Length > 0).OrderBy(path => path.Length).FirstOrDefault();
            if (way is null || player.Combat.StepsLeft == 0) return false;
            var from = player.Tile;
            if (!player.RequestMove(way[0])) return false;
            for (var tick = 0; player.Moving && tick < MostTicksOfATurn; tick++) player.Advance(HexesPerTick);
            return player.Tile != from;
        }

        private static void Settle(ClassicPlayerSession player)
        {
            for (var tick = 0; player.Combat.Phase is ClassicCombatPhase.AttackPending or ClassicCombatPhase.ActorTurn; tick++)
            {
                if (tick > MostTicksOfATurn) throw new InvalidOperationException($"A turn never ended: phase={player.Combat.Phase} round={player.Combat.Round} turn={player.Combat.TurnHandle}.");
                player.Doors.Advance(Tick);
                player.ActorMotion.Advance(Tick);
                player.Animations.Advance(Tick);
                player.Combat.AdvanceAction(Tick);
            }
        }

        // A fight can be saved on the player's turn and must go on exactly where it was.
        private ClassicPlayerSession Reloaded(ClassicPlayerSession player, string place)
        {
            var path = Path.Combine(Path.GetTempPath(), "opennv-fight-survey-" + Guid.NewGuid().ToString("N") + ".json");
            try
            {
                player.Save(path);
                var restored = ClassicPlayerSession.Restore(catalog, path, contract, combatContracts: rules);
                if (JsonSerializer.Serialize(restored.Combat.Save()) != JsonSerializer.Serialize(player.Combat.Save())) Fault("save", place, "A reloaded fight is different.");
                return restored;
            }
            catch (Exception error) when (Expected(error))
            {
                Fault("save", place, error.Message + Where(error));
                return player;
            }
            finally { File.Delete(path); }
        }
    }

    // Who is still at it, how far from the player, and how healthy.
    private static string Standoff(ClassicPlayerSession player) => $" player={player.Tile}:{player.HitPoints}:{player.Combat.PlayerResults:x}" + string.Concat(player.Combat.Members
        .Where(row => row.Handle != ClassicFighter.Player && player.Combat.IsLivingTarget(row.Handle - 1)).Select(row => new ClassicFighter(player, row.Handle))
        .Select(row => $" {row.Handle - 1}@{row.Tile}{row.HitPoints}:{row.Results:x} away={row.Apart(new(player, ClassicFighter.Player))} mind={row.AiPacket} team={row.Team}"));

    private static void Ended(string how) => Endings.AddOrUpdate(how, 1, (_, count) => count + 1);
    private static void Fault(string lane, string place, string message) =>
        Faults.AddOrUpdate($"[{lane}] {Numbers().Replace(message, "#")}", (1, place + " " + message), (_, row) => (row.Count + 1, row.Example));
    private static string Where(Exception error) => " at " + string.Join(" < ", (error.StackTrace ?? "").Split('\n').Where(line => line.Contains("Classic", StringComparison.Ordinal))
        .Take(5).Select(line => line.Trim().Split('(')[0].Split('.')[^1]));
    private static bool Expected(Exception error) => error is InvalidDataException or InvalidOperationException or NotSupportedException or
        FileNotFoundException or OverflowException or KeyNotFoundException or ArgumentException or NullReferenceException or IndexOutOfRangeException;
    private static IFalloutClassicOwnedSource Open(string install, string campaign) => campaign == "fallout-1"
        ? Fallout1OwnedContentSource.LoadInstall(install) : Fo2NativeOwnedSource.LoadInstall(install);
    [GeneratedRegex(@"-?\d+")] private static partial Regex Numbers();
}
