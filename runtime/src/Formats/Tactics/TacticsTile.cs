namespace OpenNV.Runtime.Formats.Tactics;

/// <summary>What a tile serves as. A few carry other numbers, which mean nothing.</summary>
internal enum TacticsTileKind : byte { Wall, Floor, Object, Stair, Roof }

/// <summary>What the ground is made of. A few more numbers belong to walls and things.</summary>
internal enum TacticsMatter : byte { Stone, Earth, Metal, Wood, Liquid, Snow }

/// <summary>How a tile behaves. Every tile standing in a mission has its own, which may differ from what is usual for it.</summary>
[Flags]
internal enum TacticsTraits : ushort
{
    /// <summary>The black nothing that lies over and around the rooms of a bunker.</summary>
    Nothing = 1 << 0,
    /// <summary>Solid, but one can look and shoot through it: a window or a fence.</summary>
    Window = 1 << 2,
    /// <summary>Seen but not solid.</summary>
    Ethereal = 1 << 3,
    Climbable = 1 << 4,
    /// <summary>Solid but never seen.</summary>
    Invisible = 1 << 7,
    /// <summary>Whoever steps here leaves the mission. Only tiles that stand in a mission have it.</summary>
    Exit = 1 << 8,
    /// <summary>Hides some of whoever stands behind it, though one can see or walk through it.</summary>
    Cover = 1 << 11,
}

/// <summary>What a tile is: the box it fills, and where its picture lies round the dot at which the box's nearest corner is drawn.</summary>
internal readonly record struct TacticsTileShape(TacticsPoint Size, int Left, int Top, int Width, int Height, TacticsTileKind Kind, TacticsMatter Matter, TacticsTraits Traits)
{
    /// <summary>Older versions say the same and add bytes that later ones dropped.</summary>
    internal static TacticsTileShape Read(TacticsReader reader)
    {
        var version = reader.Part("<tile>");
        var dropped = version switch { 6 => 3, 7 => 2, 8 => 1, 9 or 10 => 0, _ => throw reader.Wrong($"tiles of version {version} are unknown") };
        var size = new TacticsPoint(reader.Byte(), reader.Byte(), reader.Byte());
        var (left, top, width, height) = (reader.Int(), reader.Int(), reader.Int(), reader.Int());
        var (kind, matter) = ((TacticsTileKind)reader.Byte(), (TacticsMatter)reader.Byte());
        if (dropped > 0) reader.Take(dropped);
        var traits = (TacticsTraits)(reader.Byte() | (version == 10 ? reader.Byte() << 8 : 0));
        return new(size, left, top, width, height, kind, matter, traits);
    }
}

/// <summary>One piece of the game's scenery with its picture.</summary>
internal sealed record TacticsTile(TacticsTileShape Shape, TacticsPicture Picture)
{
    internal static TacticsTile Read(byte[] bytes, string name, bool shadows = true)
    {
        var reader = new TacticsReader(bytes, name);
        var shape = TacticsTileShape.Read(reader);
        reader.Part("<tiledata>");
        if (reader.Int() < 1) throw reader.Wrong("the tile has no picture");
        return new(shape, TacticsPicture.Read(reader, shadows));
    }
}
