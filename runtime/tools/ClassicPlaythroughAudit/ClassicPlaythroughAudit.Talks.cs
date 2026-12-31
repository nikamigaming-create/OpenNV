using System.Text.Json;
using OpenNV.Runtime.Campaigns.Classic;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Tools;

public sealed partial class ClassicPlaythroughAudit
{
    private const int MostTalks = 45, Nearest = 4, Farthest = 9;

    // Holds each conversation again and again until every answer that comes up was given. The road to these people is long, so a saved game
    // is prepared that begins a few steps away from each. Everything after that is done with the mouse and the keys.
    private async Task Talks(string folder, string slot, IEnumerable<string> speakers)
    {
        var failed = new List<string>();
        foreach (var speaker in speakers)
        {
            if (speaker.Split(':') is not [var map, var number, .. var given]) throw new ArgumentException($"{speaker} is not a map and a serial.");
            var serial = int.Parse(number);
            var ready = Path.Combine(folder, "talk.json");
            var (talks, spoken, fights, idle) = (0, 0, 0, 0);
            _hands.BeginTalks();
            try
            {
                PrepareTalk($"maps/{map}.map", serial, given, ready);
                // An answer can depend on what was said before it or on luck, so one talk without anything new is not the end yet.
                for (; talks < MostTalks && idle < (_hands.AnswersLeft > 0 ? 8 : 2); talks++)
                {
                    var known = _hands.AnswersGiven;
                    await _hands.GoOnFrom(ready, slot);
                    if (await _hands.Converse(serial)) spoken++;
                    idle = _hands.AnswersGiven == known ? idle + 1 : 0;
                    if (_hands.Fighting) fights++;
                }
                if (spoken == 0) throw new InvalidDataException("They said nothing at all.");
                ClassicHands.Say($"OPENNV_CLASSIC_TALK_PASS speaker={speaker} talks={talks} spoke={spoken} answers={_hands.AnswersGiven} left={_hands.AnswersLeft} endedInFight={fights} finished={_hands.Finished} arrival=diagnostic-setup input=pointer+keys");
            }
            catch (Exception error)
            {
                failed.Add(speaker);
                ClassicHands.Say($"OPENNV_CLASSIC_TALK_FAILED speaker={speaker} talks={talks} spoke={spoken} why={error.Message}");
            }
        }
        if (failed.Count > 0) throw new InvalidDataException($"Conversations that failed: {string.Join(", ", failed)}.");
    }

    // A new game whose player stands a few steps away from somebody, saved as any other. What is given is an item to carry,
    // as +55, or something that has happened, as 17=1.
    private void PrepareTalk(string map, int serial, string[] given, string path)
    {
        var campaign = Player.Choice.Campaign;
        JsonDocument Config(string name) => JsonDocument.Parse(Godot.FileAccess.GetFileAsString("res://config/" + name));
        using var chances = Config(campaign == "fallout-1" ? "classic-retail-random-fo1-v1.json" : "classic-retail-random-fo2-1.02-v1.json");
        using var skill = Config("classic-skill-fo2-1.02-v1.json");
        var rules = campaign == "fallout-1" ? null : new ClassicCombatContracts(ClassicSkillContract.Parse(skill.RootElement));
        // Most is said to somebody clever.
        var catalog = Player.Catalog;
        var premade = ClassicPremadeReader.Load(campaign, name => catalog.Read(name, out _)).MaxBy(row => row.Character.Special[4])!;
        var choice = new ClassicCharacterDraft(ClassicCharacterDraft.CurrentSchema, campaign, catalog.ProfileId,
            premade.Id, premade.GcdSha256, premade.BiographySha256, premade.PortraitSha256, premade.Character, null);
        var player = ClassicPlayerSession.Begin(catalog, choice, ClassicRetailRandomContract.Parse(chances.RootElement), combatContracts: rules);
        foreach (var gift in given)
            if (gift.StartsWith('+')) player.Inventory.Give(int.Parse(gift), 1);
            else if (gift.Split('=') is [var fact, var value]) player.Doors.SetGlobal(int.Parse(fact), int.Parse(value));
            else throw new ArgumentException($"{gift} is neither an item nor a fact.");
        // Arriving can move people: a map's own program puts them where they are at this hour.
        for (var arrival = 0; arrival < 2; arrival++)
        {
            var level = player.Residents.Load(map);
            var speaker = level.Objects.TopLevelObjects.Single(row => row.Serial == serial);
            var there = player.ActorMotion.Tile(level.Path, speaker);
            var open = new ClassicMapNavigation(level.Map, level.Objects, speaker.Elevation, null, row => player.ActorMotion.Tile(level.Path, row)).Walkable;
            var beside = ClassicHexGrid.Ring(there, 1 + ClassicActorMotion.Breadth(speaker)).Where(open.Contains).ToArray();
            var from = open.Where(tile => ClassicHexGrid.Distance(tile, there) is >= Nearest and <= Farthest)
                .OrderBy(tile => Math.Abs(ClassicHexGrid.Distance(tile, there) - 6)).ThenBy(tile => tile)
                .FirstOrDefault(tile => beside.Any(goal => ClassicHexGrid.Path(tile, goal, open).Length > 0), -1);
            if (from < 0) throw new InvalidDataException($"Nobody can walk up to {serial} on {map}.");
            player.ChangeLevel(map, speaker.Elevation, from, 0);
            player.SettleConsequences();
        }
        player.Save(path);
    }
}
