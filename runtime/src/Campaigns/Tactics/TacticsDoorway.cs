using Godot;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics;

/// <summary>A door of a mission: where it hangs, which way it faces, and how it looks when it is shut.</summary>
/// <param name="Place">The middle of the panel, on the ground. The game keeps every door by the middle of its box.</param>
/// <param name="Slides">Whether it goes into the wall instead of turning.</param>
/// <param name="Tile">The number its panel goes by among the pictures of the world.</param>
internal sealed record TacticsDoorway(Vector3 Place, Vector3 Ahead, bool Slides, bool Locked, bool Open, int Tile, TacticsTile Panel, TacticsSheetPlace Picture)
{
    // Half a metre, as thick as the sliding doors that have a box of their own shape.
    private const int Thin = 2;

    internal static List<TacticsDoorway> All(TacticsInstall install, TacticsMission mission)
    {
        var doors = mission.Entities.Where(entity => entity.Kind is "Door" or "RotatingDoor" && entity.Has("Sprite") && entity.Has("frame")).ToArray();
        var doorways = new List<TacticsDoorway>(doors.Length);
        foreach (var alike in doors.GroupBy(entity => entity.Text("Sprite"), StringComparer.OrdinalIgnoreCase))
        {
            var file = new TacticsReader(install.Read(alike.Key), alike.Key);
            var sprite = TacticsSprite.Read(file);
            // The scenery counts its tiles upwards from one.
            var (tile, panel) = (-1 - doorways.Count, ReadPanel(sprite, file));
            doorways.AddRange(alike.Select(door => Hang(door, sprite, tile, panel)));
        }
        return doorways;
    }

    private static TacticsDoorway Hang(TacticsEntity door, TacticsSprite sprite, int tile, TacticsTile panel)
    {
        var (place, ahead) = (door.Place, door.Ahead);
        var open = door.Has("sequenceIndex") && sprite.Sequences[door.Int("sequenceIndex")].Name.StartsWith("Opened", StringComparison.OrdinalIgnoreCase);
        var locked = door.Has("Is Locked") && door.Values["Is Locked"][0] != 0;
        return new(new(place.X, place.Y, -place.Z), new(ahead.X, ahead.Y, -ahead.Z), door.Kind == "Door", locked, open, tile, panel, default);
    }

    /// <summary>
    /// A shut door that is not turned is painted just like a piece of wall, from the nearest lower corner of its box. A sliding door may
    /// have a box as deep as it is wide, so that it can stand both ways. Its panel is a thin one in the middle of that.
    /// </summary>
    private static TacticsTile ReadPanel(TacticsSprite sprite, TacticsReader file)
    {
        var size = sprite.Size;
        var deep = size.X == size.Z && size.X > Thin;
        var panel = deep ? size with { Z = Thin } : size;
        var shut = sprite.Sequences.FirstOrDefault(sequence => sequence.Name.Equals("Closed", StringComparison.OrdinalIgnoreCase)) ?? sprite.Sequences[0];
        var animation = sprite.Animations[shut.Animation];
        var painted = TacticsFigureSheet.Paint(sprite, TacticsSprite.ReadPictures(file, animation)[shut.Frames[0] * animation.Directions]);
        var (right, down) = TacticsCamera.Dot(0, 0, (size.Z - panel.Z) / 2f);
        var (left, top) = (painted.FootX + (int)MathF.Round(right), painted.FootY + (int)MathF.Round(down));
        var shape = new TacticsTileShape(panel, left, top, painted.Width, painted.Height, TacticsTileKind.Wall, TacticsMatter.Wood, default);
        return new(shape, new(painted.Width, painted.Height, painted.Rgba));
    }
}
