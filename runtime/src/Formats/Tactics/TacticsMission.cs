using System.IO.Compression;

namespace OpenNV.Runtime.Formats.Tactics;

/// <summary>A part of a mission that has a name, so that triggers, people and sounds can speak of it.</summary>
/// <param name="Colour">In which colour the editor shows it.</param>
/// <param name="Sound">The number of what the zone does to sounds.</param>
internal sealed record TacticsZone(string Name, TacticsTriple From, TacticsTriple To, TacticsTriple Colour, int Sound)
{
    internal static TacticsZone Read(TacticsReader reader)
    {
        if (reader.Part("<world_zone>") != 2) throw reader.Wrong("the zone has an unknown version");
        var colour = reader.Triple();
        return new(reader.Text(), reader.Triple(), reader.Triple(), colour, reader.Byte());
    }
}

/// <summary>What a mark on the map of the Pip-Boy stands for.</summary>
internal enum TacticsMarkKind { Remark, Goal, Start }

/// <summary>A circle on the map of the Pip-Boy, with something to read about the place.</summary>
/// <param name="X">Its middle, in dots of the picture at the head of the mission.</param>
/// <param name="Size">Small, medium or large, from nothing to two.</param>
/// <param name="Number">Which goal it is.</param>
internal sealed record TacticsMark(int X, int Y, string Text, int Size, TacticsMarkKind Kind, int Number)
{
    private const int Sizes = 3;

    internal static TacticsMark Read(TacticsReader reader)
    {
        if (reader.Part("<mnob>") != 2) throw reader.Wrong("the mark has an unknown version");
        var mark = new TacticsMark(reader.Int(), reader.Int(), reader.Text(), reader.Int(), (TacticsMarkKind)reader.Int(), reader.Int());
        return mark.Size is >= 0 and < Sizes && Enum.IsDefined(mark.Kind) ? mark : throw reader.Wrong("the mark has an unknown size or kind");
    }
}

/// <summary>What holds for a mission as a whole.</summary>
/// <param name="FromHour">The hour at which it begins, when it does not go on with the hour of the world map.</param>
/// <param name="Stingers">Short pieces of music for special moments.</param>
/// <param name="ForgetsTriggers">Its triggers are gone once the squad leaves.</param>
internal sealed record TacticsRules(int? FromHour, IReadOnlyList<TacticsAmbience> Sounds, string Music, IReadOnlyList<string> Stingers, bool ForgetsTriggers, bool IsBunker, bool AllowsVehicles)
{
    internal static TacticsRules Read(TacticsReader reader, int version)
    {
        var forced = reader.Switch();
        var hour = reader.Int();
        if (hour is < -1 or > 23) throw reader.Wrong("the day has no such hour");
        var sounds = reader.List(16, () => TacticsAmbience.Read(reader));
        reader.Nothing(4);
        var music = reader.Text();
        var stingers = reader.List(4, reader.Text);
        var (forgets, bunker, vehicles) = (reader.Switch(), reader.Switch(), reader.Switch());
        reader.Nothing(8);
        // The two colours of the light once more.
        reader.Take(24);
        reader.Nothing(version == 68 ? 1 : 2);
        return new(forced ? hour : null, sounds, music, stingers, forgets, bunker, vehicles);
    }
}

/// <summary>A mission: the scenery and everything that lives, lies or happens in it.</summary>
internal sealed record TacticsMission(TacticsMap Map, IReadOnlyList<TacticsEntity> Entities)
{
    internal required TacticsHead Head { get; init; }

    /// <summary>The tiles the game tied together, which the placements refer to, and those tied together by hand.</summary>
    internal required (IReadOnlyList<TacticsGroup> Made, IReadOnlyList<TacticsGroup> ByHand) Groups { get; init; }

    internal required IReadOnlyList<TacticsZone> Zones { get; init; }
    internal required IReadOnlyList<TacticsPlayer> Players { get; init; }
    internal required IReadOnlyList<TacticsTeam> Teams { get; init; }
    internal required TacticsAlliances Alliances { get; init; }
    internal required IReadOnlyList<TacticsSpeech> Speeches { get; init; }
    internal required IReadOnlyList<TacticsMark> Marks { get; init; }
    internal required IReadOnlyList<TacticsTrigger> Triggers { get; init; }
    internal required TacticsRules Rules { get; init; }

    internal static TacticsMission Read(byte[] bytes, string name)
    {
        var (whole, version) = Unpack(bytes, name);
        var reader = new TacticsReader(whole, name);
        var head = TacticsHead.Read(reader);
        var map = TacticsMap.Read(reader);
        var groups = TacticsGroup.ReadAll(reader);
        var entities = TacticsEntity.ReadAll(reader);
        var zones = reader.List(13, () => TacticsZone.Read(reader));
        var players = new TacticsPlayer[reader.Count(9)];
        for (var number = 0; number < players.Length; number++) players[number] = TacticsPlayer.Read(reader, number);
        var teams = TacticsTeam.ReadAll(reader);
        ReadEmptyTables(reader);
        var alliances = TacticsAlliances.Read(reader);
        var speeches = TacticsSpeech.ReadAll(reader);
        // Kept twice, so that a running game could change one of them.
        if (!TacticsAlliances.Read(reader).IsSameAs(alliances)) throw reader.Wrong("the teams begin with other feelings than they have");
        var mission = new TacticsMission(map, entities)
        {
            Head = head,
            Groups = groups,
            Zones = zones,
            Players = players,
            Teams = teams,
            Alliances = alliances,
            Speeches = speeches,
            Marks = reader.List(20, () => TacticsMark.Read(reader)),
            Triggers = TacticsTrigger.ReadAll(reader),
            Rules = TacticsRules.Read(reader, version),
        };
        return reader.Left == 0 ? mission : throw reader.Wrong("something follows the mission");
    }

    /// <summary>Running timers and variables, which only a saved game has.</summary>
    private static void ReadEmptyTables(TacticsReader reader)
    {
        if (reader.Part("timerTableHeader") != 2) throw reader.Wrong("the timers have an unknown version");
        reader.Nothing(20);
        if (reader.Part("varTableHeader") != 1) throw reader.Wrong("the variables have an unknown version");
        reader.Nothing(8);
    }

    private static (byte[] Whole, int Version) Unpack(byte[] bytes, string name)
    {
        var reader = new TacticsReader(bytes, name);
        var version = reader.Part("<world>");
        if (version is not (68 or 69)) throw reader.Wrong($"missions of version {version} are unknown");
        var length = reader.Int();
        if (reader.Int() != length || length < 0) throw reader.Wrong("it does not know how long it is");
        using var packed = new ZLibStream(new MemoryStream(bytes, reader.Position, reader.Left), CompressionMode.Decompress);
        var whole = new byte[length];
        packed.ReadExactly(whole);
        return (whole, version);
    }
}
