using System.Text.Json;
using System.Text.Json.Serialization;

namespace OpenNV.Runtime.Campaigns.Tactics.Bodies;

/// <summary>Where the body of something comes from.</summary>
internal enum TacticsOrigin { Own, OwnedGame, Missing, Invisible }

/// <summary>What everything that can stand, lie or be held in a mission looks like in three dimensions, by the sprite it was painted as.</summary>
internal sealed class TacticsLooks
{
    internal const string Path = "config/tactics-looks-v1.json";

    private const string Schema = "opennv-tactics-looks/v1";
    private const string OwnedFolder = "meshes/";

    private static readonly JsonSerializerOptions Words = new() { Converters = { new JsonStringEnumConverter() }, UnmappedMemberHandling = JsonUnmappedMemberHandling.Disallow };

    private readonly Dictionary<string, object> _looks = [];
    private readonly Dictionary<string, TacticsArmourLook> _armours = [];
    private readonly HashSet<string> _armoured = [];

    internal TacticsLookRows Rows { get; }

    private TacticsLooks(TacticsLookRows rows)
    {
        Rows = rows;
        foreach (var row in rows.People) Know(row.Sprites, row);
        foreach (var row in rows.Beasts) Know(row.Sprites, row);
        foreach (var row in rows.Rigs ?? throw new InvalidDataException("Tactics is missing its rig list."))
        {
            if (!row.Model.StartsWith("res://assets/tactics/", StringComparison.Ordinal) || !row.Model.EndsWith(".glb", StringComparison.Ordinal) ||
                row.Model.Contains("..", StringComparison.Ordinal) || row.Sprites.Length == 0 || !Enum.IsDefined(row.Rig) || row.Scale <= 0 || !float.IsFinite(row.Scale))
                throw new InvalidDataException($"Tactics rig {row.Model} is invalid.");
            Know(row.Sprites, row);
        }
        foreach (var row in rows.Things) Know(row.Sprites, row);
        foreach (var row in rows.Arms) Know(row.Sprites, row);
        foreach (var row in rows.Missing) Know(row.Sprites, row);
        Know(rows.Invisible, TacticsOrigin.Invisible);
        foreach (var row in rows.Armours)
        {
            foreach (var item in row.Items) _armours.Add(item, row);
            _armoured.Add(row.Male);
            _armoured.Add(row.Female ?? row.Male);
        }
    }

    internal static TacticsLooks Read(ReadOnlySpan<byte> bytes) => JsonSerializer.Deserialize<TacticsLookRows>(bytes, Words) is { Schema: Schema } rows
        ? new(rows) : throw new InvalidDataException("The looks of Fallout Tactics are absent or unsupported.");

    /// <summary>The missions write the same sprite in many ways.</summary>
    internal static string Plain(string sprite)
    {
        const string Folder = "sprites/";
        var name = sprite.Replace('\\', '/').ToLowerInvariant();
        return name.StartsWith(Folder, StringComparison.Ordinal) ? name[Folder.Length..] : name;
    }

    /// <summary>One of the rows, whichever kind it is. Null for a sprite nobody has written down.</summary>
    internal object? Of(string sprite) => _looks.GetValueOrDefault(Plain(sprite));

    internal TacticsOrigin? OriginOf(string sprite) => Of(sprite) switch
    {
        null => null,
        TacticsOrigin origin => origin,
        TacticsMissingLook => TacticsOrigin.Missing,
        TacticsRigLook => TacticsOrigin.Own,
        TacticsThingLook thing => OriginOfModel(thing.Model),
        TacticsArmsLook arms => OriginOfModel(arms.Model),
        // The bodies are those of the owned game, whatever they wear.
        _ => TacticsOrigin.OwnedGame,
    };

    internal string? RemainingOf(string sprite) => Of(sprite) switch
    {
        TacticsPeopleLook look => look.Remaining,
        TacticsBeastLook look => look.Remaining,
        TacticsRigLook look => look.Remaining,
        TacticsThingLook look => look.Remaining,
        TacticsArmsLook look => look.Remaining,
        _ => null,
    };

    /// <summary>What somebody looks like in this armour, or without any.</summary>
    /// <param name="own">The sprite they were painted as, and <paramref name="ownArmour"/> the armour they had on then.</param>
    internal (string Sprite, TacticsArmourLook? Armour) Dressed(string own, string? ownArmour, string? armour, bool female)
    {
        var (sprite, had, has) = (Plain(own), ownArmour is null ? null : Plain(ownArmour), armour is null ? null : Plain(armour));
        if (has is null) return (had is not null && _armoured.Contains(sprite) ? female ? Rows.Unarmoured.Female : Rows.Unarmoured.Male : sprite, null);
        if (!_armours.TryGetValue(has, out var look)) return (sprite, null);
        return (has == had ? sprite : female ? look.Female ?? look.Male : look.Male, look);
    }

    /// <summary>A sealed suit has a whole body and its own motion table. An ordinary outfit still needs the wearer's body.</summary>
    internal string? SealedSuit(string? item, bool female)
    {
        if (item is null || !_armours.TryGetValue(Plain(item), out var worn)) return null;
        var sprite = female ? worn.Female ?? worn.Male : worn.Male;
        return Of(sprite) is TacticsRigLook { Rig: TacticsRig.Suit } ? sprite : null;
    }

    private static TacticsOrigin OriginOfModel(string model) => model.StartsWith(OwnedFolder, StringComparison.Ordinal) ? TacticsOrigin.OwnedGame : TacticsOrigin.Own;

    private void Know(string[] sprites, object look)
    {
        foreach (var sprite in sprites)
            if (!_looks.TryAdd(sprite, look)) throw new InvalidDataException($"{sprite} is said to look two ways.");
    }
}
