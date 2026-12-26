using OpenNV.Runtime.Campaigns.Tactics.Content;
using OpenNV.Runtime.Formats.Tactics;
using OpenNV.Runtime.SharedContent;

namespace OpenNV.SharedContent.Missions;

/// <summary>Writes one mission.</summary>
internal sealed class MissionWriter(TacticsContent content, SharedPart part, string file)
{
    internal MissionDocument Write(string name)
    {
        var id = SharedIdentity.Mission(TacticsSource.Game, file);
        var mission = content.Mission(file);
        var (head, rules) = (mission.File.Head, mission.File.Rules);
        var things = new ThingWriter(content, part, file);
        var steps = new StepWriter(content.Install);
        var voices = content.Voices(mission);
        var document = new MissionDocument(id, file, head.Game, head.MostPlayers, rules.IsBunker, rules.AllowsVehicles, rules.ForgetsTriggers, Light(mission.File.Map.Shine), Scenery(name, mission.File.Map),
            Teams(mission.File), [.. mission.File.Players.Select(player => new MissionPlayer(player.Number, player.Name, player.Control, player.Team))], [.. head.Seats],
            [.. mission.File.Zones.Select(zone => new MissionZone(zone.Name, ThingWriter.Position(zone.From), ThingWriter.Position(zone.To), zone.Sound))],
            [.. mission.Actors.Select(things.Person)], [.. mission.Items.Select(things.Item)], [.. mission.Hidden.Select(things.Item)], [.. mission.Fixtures.Select(things.Fixture)], [.. mission.Orders.Select(things.Orders)],
            [.. mission.Rules.Select(steps.Write)], [.. voices.Speeches.Select(Speech)], [.. voices.Reports.Select(Spoken)],
            [.. mission.File.Marks.Select(mark => new MapMark(mark.X, mark.Y, mark.Text, mark.Size, StepWriter.Spell(mark.Kind.ToString()), mark.Number))], [.. rules.Sounds.Select(Sound)], [.. rules.Stingers],
            NullIfEmpty(head.Name), voices.Briefing is { } briefing ? Spoken(briefing) : null, NullIfEmpty(rules.Music), rules.FromHour);
        things.NameLooseEnds();
        var strange = document.Scenery.Tiles.Count(tile => tile.Kind is null || tile.Matter is null);
        if (strange > 0) part.Unsupported(id, $"The files of {strange} tiles hold numbers for their kind or matter that stand for nothing.");
        var silent = document.Speeches.SelectMany(speech => speech.Lines).Count(line => line is { Key: not null, Text: null });
        if (silent > 0) part.Unsupported(id, $"{silent} lines have keys for which the game has no text.");
        foreach (var (what, times) in mission.NotUnderstood) part.Unsupported(id, $"Not understood: {what}, {times} times.");
        return document;
    }

    private static MissionLight Light(TacticsShine shine) => new(ThingWriter.Numbers(shine.First), ThingWriter.Numbers(shine.Second), ThingWriter.Position(shine.Along));

    private MissionScenery Scenery(string name, TacticsMap map)
    {
        var places = map.Placements;
        var (from, to) = (new float[places.Count * 3], new float[places.Count * 3]);
        for (var number = 0; number < places.Count; number++)
        {
            var place = places[number];
            // The third axis runs the other way in the export, and so its two ends change places.
            Put(from, number, place.From.X, place.From.Y, -place.To.Z);
            Put(to, number, place.To.X, place.To.Y, -place.From.Z);
        }
        using var lists = part.Arrays(name, SharedOrigin.Local);
        return new([.. map.Names.Zip(map.Shapes, Tile)], lists.Add<int>([.. places.Select(place => place.Tile)]), lists.Add<float>(from, 3), lists.Add<float>(to, 3),
            lists.Add<ushort>([.. places.Select(place => (ushort)place.Traits)]), lists.Add<ushort>([.. places.Select(place => place.Group)]));
    }

    private static void Put(float[] list, int number, int x, int y, int z)
    {
        list[number * 3] = x * TacticsPoint.Metres;
        list[number * 3 + 1] = y * TacticsPoint.Metres;
        list[number * 3 + 2] = z * TacticsPoint.Metres;
    }

    private static SceneryTile Tile(string name, TacticsTileShape shape) => new(name, [shape.Size.X * TacticsPoint.Metres, shape.Size.Y * TacticsPoint.Metres, shape.Size.Z * TacticsPoint.Metres], Known(shape.Kind), Known(shape.Matter));

    private static T? Known<T>(T value)
        where T : struct, Enum => Enum.IsDefined(value) ? value : null;

    private static MissionTeam[] Teams(TacticsMission mission) =>
        [.. mission.Teams.Select(team => new MissionTeam(team.Number, team.Name, team.Enabled, [.. mission.Teams.Select(other => mission.Alliances[team.Number, other.Number])]))];

    private static MissionSpeech Speech(TacticsSpokenSpeech speech) =>
        new(speech.Speech.Name, speech.Speech.InWindow, [.. speech.Lines.Select(Spoken)], [.. speech.Speakers], NullIfEmpty(speech.Speech.Event));

    private static SpokenText Spoken(TacticsSpokenLine line) => new(NullIfEmpty(line.Key), line.Text, line.Voice, NullIfEmpty(line.Event));

    private static MissionSound Sound(TacticsAmbience sound)
    {
        var written = new MissionSound(sound.Name, [.. sound.Files], sound.Shuffled, sound.Volume, sound.VolumeSpread, sound.PitchSpread, sound.Looping, sound.Least, sound.Most, sound.Time, sound.Except,
            [.. sound.Silent], NullIfEmpty(sound.Zone));
        var place = sound.Place;
        return sound.InRadius ? written with { Position = [place.X * TacticsPoint.Metres, place.Y * TacticsPoint.Metres, -place.Z * TacticsPoint.Metres], Near = sound.Near, Far = sound.Far } : written;
    }

    private static string? NullIfEmpty(string text) => text.Length > 0 ? text : null;
}
