using Godot;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics;

/// <summary>The colour someone wears on one layer, and how strongly it dyes what is painted there.</summary>
internal readonly record struct TacticsDye(float Red, float Green, float Blue, float Strength)
{
    internal static readonly TacticsDye None = default;

    internal static TacticsDye Of(TacticsEntity entity, string layer)
    {
        if (!entity.Has(layer)) return None;
        var colour = new TacticsReader(entity.Values[layer], layer);
        return new(colour.Float(), colour.Float(), colour.Float(), colour.Float());
    }

    internal (byte Red, byte Green, byte Blue) On(byte red, byte green, byte blue) => (Dyed(red, Red), Dyed(green, Green), Dyed(blue, Blue));

    private byte Dyed(byte painted, float colour) => (byte)Math.Clamp(painted * (1 + (colour - 1) * Strength), 0, 255);
}

/// <summary>The colours somebody wears on all layers.</summary>
internal readonly record struct TacticsColours(TacticsDye Base, TacticsDye Skin, TacticsDye Hair, TacticsDye Team)
{
    internal static TacticsColours Of(TacticsEntity entity) => new(TacticsDye.Of(entity, "Base"), TacticsDye.Of(entity, "Skin"), TacticsDye.Of(entity, "Hair"), TacticsDye.Of(entity, "Team"));

    internal static TacticsColours Of(Content.TacticsDyes dyes) => new(One(dyes.Base), One(dyes.Skin), One(dyes.Hair), One(dyes.Team));

    private static TacticsDye One(Content.TacticsDyed? dye) => dye is null ? TacticsDye.None : new(dye.Colour.X, dye.Colour.Y, dye.Colour.Z, dye.First);

    internal TacticsDye[] Layers => [Base, Skin, Hair, Team];
}

/// <summary>Something that stands in a mission, shown for now by the pictures the game painted of it.</summary>
/// <param name="Slot">The number of its entity.</param>
/// <param name="Place">The middle of its box, on the ground.</param>
/// <param name="Ahead">Which way it looks.</param>
/// <param name="Size">The box it fills, in metres.</param>
internal sealed record TacticsFigure(int Slot, Vector3 Place, Vector3 Ahead, Vector3 Size, TacticsFigureSheet Sheet)
{
    private sealed record Look(string Sprite, int Sequence, TacticsColours Colours);

    internal static List<TacticsFigure> All(TacticsInstall install, IEnumerable<TacticsEntity> entities)
    {
        var looks = entities.Where(IsSeen).ToLookup(LookOf);
        return looks.GroupBy(row => row.Key.Sprite, StringComparer.OrdinalIgnoreCase).AsParallel().SelectMany(sprite => WithSprite(install, sprite)).ToList();
    }

    private static List<TacticsFigure> WithSprite(TacticsInstall install, IGrouping<string, IGrouping<Look, TacticsEntity>> looks)
    {
        var file = new TacticsReader(install.Read(looks.Key), looks.Key);
        var sprite = TacticsSprite.Read(file);
        var figures = new List<TacticsFigure>();
        foreach (var movement in looks.GroupBy(row => sprite.Sequences[row.Key.Sequence]))
        {
            var pictures = TacticsSprite.ReadPictures(file, sprite.Animations[movement.Key.Animation]);
            foreach (var look in movement)
            {
                var sheet = TacticsFigureSheet.Paint(sprite, movement.Key, pictures, look.Key.Colours);
                figures.AddRange(look.Select(entity => Stand(entity, sprite, sheet)));
            }
        }
        return figures;
    }

    private static TacticsFigure Stand(TacticsEntity entity, TacticsSprite sprite, TacticsFigureSheet sheet)
    {
        return new(entity.Slot, PlaceOf(entity), AheadOf(entity), SizeOf(sprite), sheet);
    }

    internal static Vector3 SizeOf(TacticsSprite sprite) => new Vector3(sprite.Size.X, sprite.Size.Y, sprite.Size.Z) * TacticsPoint.Metres;

    internal static Vector3 PlaceOf(TacticsEntity entity) => new(entity.Place.X, entity.Place.Y, -entity.Place.Z);
    internal static Vector3 AheadOf(TacticsEntity entity) => new(entity.Ahead.X, entity.Ahead.Y, -entity.Ahead.Z);

    /// <summary>People move and are shown elsewhere. Marks that only the makers of the missions saw, and traps nobody has found yet, stay away. Doors are solid and stand elsewhere.</summary>
    private static bool IsSeen(TacticsEntity entity) =>
        entity.Has("Sprite") && entity.Has("frame") && entity.Kind is not ("Actor" or "Light" or "WayPoint" or "SpawnPoint" or "Radiation" or "Trap" or "Alarm" or "Door" or "RotatingDoor");

    private static Look LookOf(TacticsEntity entity) => new(entity.Text("Sprite"), entity.Has("sequenceIndex") ? entity.Int("sequenceIndex") : 0, TacticsColours.Of(entity));
}
