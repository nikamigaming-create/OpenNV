using System.Buffers.Binary;

namespace OpenNV.Runtime.Formats.Tactics;

/// <summary>One square of the world map: what can happen to the squad there, each with its chance.</summary>
/// <param name="Forces">For each of the campaign's forces how likely it is met.</param>
/// <param name="Specials">For each of the special missions how likely it is found.</param>
/// <param name="Landscapes">For each landscape how likely it is the place of the meeting.</param>
/// <param name="PictureAt">Where in the file its picture begins.</param>
internal sealed record TacticsSquare(IReadOnlyList<int> Forces, IReadOnlyList<int> Specials, IReadOnlyList<int> Landscapes, int PictureAt)
{
    internal static TacticsSquare Read(TacticsReader reader)
    {
        if (reader.Part("<campaign_tile>") != 2) throw reader.Wrong("the square has an unknown version");
        var forces = reader.List(4, reader.Int);
        var specials = reader.List(4, reader.Int);
        var landscapes = reader.List(4, reader.Int);
        if (reader.Byte() != 1) throw reader.Wrong("the square has no picture");
        var at = reader.Position;
        TacticsPicture.Skip(reader);
        return new(forces, specials, landscapes, at);
    }
}

/// <summary>One kind of person or animal in a force.</summary>
internal sealed record TacticsRecruit(string Entity, int Level, int Chance);

/// <summary>A band that the squad can meet on the way.</summary>
/// <param name="Feeling">What they think of the squad.</param>
/// <param name="Stage">From which part of the story on they are met.</param>
internal sealed record TacticsForce(string Name, string Feeling, int Least, int Most, bool Enabled, IReadOnlyList<TacticsRecruit> Members, string Stage)
{
    internal static TacticsForce Read(TacticsReader reader)
    {
        if (reader.Part("<random_force>") != 2) throw reader.Wrong("the force has an unknown version");
        var (name, feeling, least, most, enabled) = (reader.Text(), reader.Text(), reader.Int(), reader.Int(), reader.Switch());
        var entities = reader.List(4, reader.Text);
        var levels = reader.List(4, reader.Int);
        var chances = reader.List(4, reader.Int);
        if (levels.Length != entities.Length || chances.Length != entities.Length) throw reader.Wrong("not everybody in the force has a level and a chance");
        var members = entities.Select((entity, number) => new TacticsRecruit(entity, levels[number], chances[number])).ToArray();
        return new(name, feeling, least, most, enabled, members, reader.Text());
    }
}

/// <summary>What the quartermaster gets once the triggers name the tag. A count below zero takes things away.</summary>
internal sealed record TacticsSupply(string Tag, string Entity, int Count);

/// <summary>Who can be recruited once the triggers name the tag.</summary>
internal sealed record TacticsOffer(string Tag, string Entity, string Operation);

/// <summary>A campaign: its world map, its missions and everybody and everything that joins it on the way.</summary>
/// <param name="Squares">The squares of the map, row by row from its upper left corner.</param>
/// <param name="GroundAt">Where in the file the grey picture of the map begins, whose shades are not understood yet.</param>
/// <param name="First">The mission it begins with.</param>
/// <param name="Start">Two places on the map at the beginning: that of the view and that of the squad.</param>
/// <param name="Missions">The missions of the story, and the bunkers. Which values there are is known by the reader of the content.</param>
/// <param name="Tail">The last bytes, which are not understood.</param>
internal sealed record TacticsCampaign(int Columns, int Rows, int SquareSide, IReadOnlyList<TacticsSquare> Squares, int GroundAt, string First, (TacticsPlaceOnMap View, TacticsPlaceOnMap Squad) Start,
    IReadOnlyList<TacticsFields> Missions, IReadOnlyList<TacticsFields> Specials, IReadOnlyList<TacticsForce> Forces, IReadOnlyList<string> Landscapes, IReadOnlyList<string> Characters,
    IReadOnlyList<TacticsSupply> Supplies, IReadOnlyList<TacticsOffer> Offers, byte[] Tail)
{
    private const int TailLength = 132;

    internal static TacticsCampaign Read(TacticsReader reader)
    {
        if (reader.Part("<campaign>") != 19) throw reader.Wrong("the campaign has an unknown version");
        reader.Nothing(1);
        var (columns, rows, side) = (reader.Int(), reader.Int(), reader.Int());
        if (columns is <= 0 or > 1000 || rows is <= 0 or > 1000) throw reader.Wrong("the world map has no sensible size");
        var squares = new TacticsSquare[columns * rows];
        // The file goes down each column before it goes on to the next.
        for (var column = 0; column < columns; column++)
            for (var row = 0; row < rows; row++)
                squares[row * columns + column] = TacticsSquare.Read(reader);
        if (reader.Byte() != 1) throw reader.Wrong("the world map has no ground");
        var ground = reader.Position;
        SkipGround(reader);
        if (reader.Int() != columns || reader.Int() != rows) throw reader.Wrong("the world map has two sizes");
        // Which squares the squad has seen: none.
        reader.Nothing(squares.Length * sizeof(int));
        var first = reader.Text();
        reader.Nothing(16);
        if (reader.Part("varTableHeader") != 1) throw reader.Wrong("the variables have an unknown version");
        reader.Nothing(8);
        var start = (new TacticsPlaceOnMap(reader.Float(), reader.Float()), new TacticsPlaceOnMap(reader.Float(), reader.Float()));
        var missions = reader.List(11, () => TacticsFields.Read(reader));
        var specials = reader.List(11, () => TacticsFields.Read(reader));
        var forces = reader.List(16, () => TacticsForce.Read(reader));
        var landscapes = reader.List(4, reader.Text);
        var characters = reader.List(4, reader.Text);
        var supplies = reader.List(12, () => new TacticsSupply(reader.Text(), reader.Text(), reader.Int()));
        reader.Nothing(8);
        var offers = reader.List(12, () => new TacticsOffer(reader.Text(), reader.Text(), reader.Text()));
        if (reader.Left != TailLength) throw reader.Wrong("the campaign ends in an unknown way");
        return new(columns, rows, side, squares, ground, first, start, missions, specials, forces, landscapes, characters, supplies, offers, reader.Take(TailLength).ToArray());
    }

    /// <summary>A common picture file of one byte for each dot, in rows of whole fours of bytes.</summary>
    private static void SkipGround(TacticsReader reader)
    {
        const int HeaderLength = 54;
        var header = reader.Take(HeaderLength);
        if (!header.StartsWith("BM"u8) || header[28] != 8) throw reader.Wrong("the ground is no picture of one byte for each dot");
        var dotsAt = BinaryPrimitives.ReadInt32LittleEndian(header[10..]);
        var (width, height) = (BinaryPrimitives.ReadInt32LittleEndian(header[18..]), BinaryPrimitives.ReadInt32LittleEndian(header[22..]));
        reader.Take(dotsAt - HeaderLength);
        reader.Take(checked((width + 3) / 4 * 4 * height));
    }
}

/// <summary>A place on the world map in dots from its upper left corner.</summary>
internal readonly record struct TacticsPlaceOnMap(float X, float Y);
