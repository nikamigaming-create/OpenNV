using System.IO.Compression;

namespace OpenNV.Runtime.Formats.Tactics;

/// <summary>What a sprite does under one name, such as "StandBreathe": the frames it shows one after another.</summary>
/// <param name="Animation">The number of the painted movement the frames are taken from.</param>
internal sealed record TacticsSequence(string Name, IReadOnlyList<int> Frames, int Animation)
{
    /// <summary>The frames once more, with the signs that stand between them. A sign is below nothing and takes no time.</summary>
    internal IReadOnlyList<int> Steps { get; init; } = Frames;

    /// <summary>How far it brings whoever does it, in metres.</summary>
    internal float Metres { get; init; }
}

/// <summary>A painted movement. Every frame is there once for each direction, all directions of one frame together.</summary>
/// <param name="Outlines">Where each picture lies on the sprite's canvas.</param>
/// <param name="At">Where in the file its pictures begin.</param>
internal sealed record TacticsAnimation(string Name, int Frames, int Directions, IReadOnlyList<TacticsOutline> Outlines, int At);

/// <summary>The dots from the first to the one after the last.</summary>
internal readonly record struct TacticsOutline(int Left, int Top, int Right, int Bottom);

/// <summary>One layer of a picture and where it lies on the sprite's canvas.</summary>
internal readonly record struct TacticsLayer(int Left, int Top, TacticsPicture Picture);

/// <summary>
/// A person or a thing that moves: what it can do, and its pictures. Every picture has up to four layers, which each person wears in
/// colours of their own. The pictures are large, so they are only unpacked for the movement someone asks for.
/// </summary>
/// <param name="Size">The box it fills.</param>
/// <param name="FootX">The dot of the canvas that lies on the place where the sprite stands.</param>
internal sealed record TacticsSprite(TacticsPoint Size, int FootX, int FootY, IReadOnlyList<TacticsSequence> Sequences, IReadOnlyList<TacticsAnimation> Animations)
{
    /// <summary>The layers from the lowest to the highest, by the name under which an entity keeps its colour for them.</summary>
    internal static readonly string[] Layers = ["Base", "Skin", "Hair", "Team"];

    internal static TacticsSprite Read(TacticsReader reader)
    {
        var (size, footX, footY) = ReadStand(reader);
        var sequences = ReadSequences(reader);
        var animations = new TacticsAnimation[reader.Count(16)];
        for (var number = 0; number < animations.Length; number++) animations[number] = ReadAnimation(reader);
        if (sequences.Any(sequence => sequence.Animation >= animations.Length)) throw reader.Wrong("a sequence shows an unknown animation");
        return new(size, footX, footY, sequences, animations);
    }

    /// <summary>Only the box it fills and what it can do. Both stand before all of the pictures.</summary>
    internal static TacticsSprite ReadBeginning(TacticsReader reader)
    {
        var (size, footX, footY) = ReadStand(reader);
        return new(size, footX, footY, ReadSequences(reader), []);
    }

    private static (TacticsPoint Size, int FootX, int FootY) ReadStand(TacticsReader reader)
    {
        if (reader.Part("<sprite>") != 4) throw reader.Wrong("the sprite has an unknown version");
        var size = new TacticsPoint(reader.Byte(), reader.Byte(), reader.Byte());
        var (footX, footY) = (reader.Int(), reader.Int());
        // Two settings that hardly ever differ between sprites.
        reader.Take(3);
        return (size, footX, footY);
    }

    private static TacticsSequence[] ReadSequences(TacticsReader reader)
    {
        var sequences = new TacticsSequence[reader.Count(10)];
        for (var number = 0; number < sequences.Length; number++) sequences[number] = ReadSequence(reader);
        return sequences;
    }

    /// <summary>All pictures of an animation, one after another, each with the layers it has.</summary>
    internal static TacticsLayer?[][] ReadPictures(TacticsReader file, TacticsAnimation animation)
    {
        file.Position = animation.At;
        var version = file.Part("<spranim_img>");
        var reader = version switch { 1 => file, 2 => Unpack(file), _ => throw file.Wrong("the pictures have an unknown version") };
        var colours = new byte[Layers.Length][];
        for (var layer = 0; layer < colours.Length; layer++) colours[layer] = reader.Take(reader.Count(4) * 4).ToArray();
        var pictures = new TacticsLayer?[animation.Frames * animation.Directions][];
        for (var number = 0; number < pictures.Length; number++) pictures[number] = new TacticsLayer?[Layers.Length];
        foreach (var (number, layer) in version == 1 ? PictureByPicture(animation) : LayerByLayer(animation))
        {
            if (reader.Byte() == 0) continue;
            var outline = animation.Outlines[number];
            var painted = new TacticsLayer(outline.Left + reader.Int(), outline.Top + reader.Int(), TacticsPicture.ReadLayer(reader, colours[layer]));
            if (painted.Left + painted.Picture.Width > outline.Right || painted.Top + painted.Picture.Height > outline.Bottom) throw reader.Wrong("a layer reaches out of its picture");
            pictures[number][layer] = painted;
        }
        if (version == 2 && reader.Left != 0) throw reader.Wrong("something follows the last picture");
        return pictures;
    }

    private static IEnumerable<(int Number, int Layer)> PictureByPicture(TacticsAnimation animation)
    {
        for (var number = 0; number < animation.Frames * animation.Directions; number++)
            for (var layer = 0; layer < Layers.Length; layer++) yield return (number, layer);
    }

    /// <summary>Within a layer, all frames of one direction stand together, so that like follows like and packs well.</summary>
    private static IEnumerable<(int Number, int Layer)> LayerByLayer(TacticsAnimation animation)
    {
        for (var layer = 0; layer < Layers.Length; layer++)
            for (var direction = 0; direction < animation.Directions; direction++)
                for (var frame = 0; frame < animation.Frames; frame++) yield return (frame * animation.Directions + direction, layer);
    }

    private static TacticsReader Unpack(TacticsReader file)
    {
        var bytes = new byte[file.Int()];
        using var packed = new MemoryStream(file.Take(file.Left).ToArray());
        using var stream = new ZLibStream(packed, CompressionMode.Decompress);
        stream.ReadExactly(bytes);
        return new(bytes, "the unpacked pictures");
    }

    private static TacticsSequence ReadSequence(TacticsReader reader)
    {
        var steps = new int[reader.Count(6)];
        for (var step = 0; step < steps.Length; step++) steps[step] = (short)reader.Short();
        var metres = 0f;
        for (var step = 0; step < steps.Length; step++) metres += reader.Float();
        // Below nothing stand signs instead of frames, such as the moment a weapon fires.
        return new(reader.Text(), steps.Where(step => step >= 0).ToArray(), reader.Short()) { Steps = steps, Metres = metres };
    }

    private static TacticsAnimation ReadAnimation(TacticsReader reader)
    {
        if (reader.Part("<spranim>") != 1) throw reader.Wrong("the animation has an unknown version");
        var (at, name, frames, directions) = (reader.Int(), reader.Text(), reader.Int(), reader.Int());
        if (frames < 0 || directions < 0 || (long)frames * directions * 16 > reader.Left) throw reader.Wrong("the animation has more pictures than the file");
        var outlines = new TacticsOutline[frames * directions];
        for (var number = 0; number < outlines.Length; number++) outlines[number] = new(reader.Int(), reader.Int(), reader.Int(), reader.Int());
        return new(name, frames, directions, outlines, at);
    }
}
