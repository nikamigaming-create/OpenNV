using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Play;

/// <summary>A door of a mission as people deal with it: it stands in the way while it is shut, and a locked one needs a key or a skilled hand.</summary>
/// <param name="slot">The number of its entity.</param>
/// <param name="tag">The name by which keys, switches and triggers know it. Empty when it has none.</param>
internal sealed class TacticsGate(int slot, string tag, TacticsBox box, bool seenThrough, int? difficulty)
{
    internal int Slot { get; } = slot;
    internal string Tag { get; } = tag;
    internal TacticsBox Box { get; } = box;
    internal bool SeenThrough { get; } = seenThrough;

    /// <summary>
    /// What its lock takes from the skill of whoever picks it, in percent. The easy lock of the first training mission has less than nothing.
    /// Null when no skill opens it: such doors wait for a key or a trigger.
    /// </summary>
    internal int? Difficulty { get; } = difficulty;
    /// <summary>What the names of its sounds begin with. Empty when it makes none.</summary>
    internal string Sound { get; init; } = "";
    internal bool IsOpen { get; set; }
    internal bool IsLocked { get; set; }

    internal static List<TacticsGate> All(TacticsInstall install, IEnumerable<TacticsEntity> entities)
    {
        var doors = entities.Where(entity => entity.Kind is "Door" or "RotatingDoor" && entity.Has("Sprite") && entity.Has("frame"));
        var gates = new List<TacticsGate>();
        foreach (var alike in doors.GroupBy(door => door.Text("Sprite"), StringComparer.OrdinalIgnoreCase))
        {
            var sprite = TacticsSprite.Read(new(install.Read(alike.Key), alike.Key));
            gates.AddRange(alike.Select(door => Hang(door, sprite)));
        }
        return gates;
    }

    private static TacticsGate Hang(TacticsEntity door, TacticsSprite sprite)
    {
        var tag = door.Has("Tag Name") ? door.Text("Tag Name") : "";
        // Nobody can look through a door that says nothing about it, except one made of wire.
        var sound = door.Has("Type of sounds") ? door.Text("Type of sounds") : "";
        var wire = sound.Contains("Wire", StringComparison.OrdinalIgnoreCase);
        var open = door.Has("sequenceIndex") && sprite.Sequences[door.Int("sequenceIndex")].Name.StartsWith("Opened", StringComparison.OrdinalIgnoreCase);
        return new(door.Slot, tag, BoxOf(door, sprite.Size), wire, door.Has("Chance to Unlock") ? door.Int("Chance to Unlock") : null)
        {
            Sound = sound,
            IsOpen = open,
            IsLocked = door.Values.Switch("Is Locked"),
        };
    }

    /// <summary>A door is kept by the middle of its box, which turns with it by quarters.</summary>
    private static TacticsBox BoxOf(TacticsEntity door, TacticsPoint size)
    {
        var place = TacticsSpot.OfMetres(door.Place);
        var turned = Math.Abs(door.Ahead.X) > Math.Abs(door.Ahead.Z);
        var (across, along) = turned ? (size.Z, size.X) : (size.X, size.Z);
        var half = new TacticsSpot(across / 2f, 0, along / 2f);
        return new(place - half, (place + half).Above(size.Y));
    }
}
