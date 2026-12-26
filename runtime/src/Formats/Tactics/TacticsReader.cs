using System.Buffers.Binary;
using System.Text;

namespace OpenNV.Runtime.Formats.Tactics;

/// <summary>Goes through the bytes of a Fallout Tactics file from front to back. Every part names itself and its version.</summary>
internal sealed class TacticsReader(byte[] bytes, string name)
{
    internal int Position { get; set; }
    internal int Left => bytes.Length - Position;

    internal byte Byte() => Take(1)[0];
    internal int Int() => BinaryPrimitives.ReadInt32LittleEndian(Take(4));
    internal ushort Short() => BinaryPrimitives.ReadUInt16LittleEndian(Take(2));
    internal float Float() => BinaryPrimitives.ReadSingleLittleEndian(Take(4));
    internal TacticsPoint Point() => new(Int(), Int(), Int());

    /// <summary>A number of things that follow, each at least so many bytes long.</summary>
    internal int Count(int each)
    {
        var count = Int();
        if (count < 0 || (long)count * each > Left) throw Wrong($"{count} things do not fit into the rest");
        return count;
    }

    /// <summary>One byte for each letter, or two when the highest bit of the length says so.</summary>
    internal string Text()
    {
        const int Wide = int.MinValue;
        var length = Int();
        return (length & Wide) == 0 ? Encoding.Latin1.GetString(Take(length)) : Encoding.Unicode.GetString(Take(checked((length & ~Wide) * 2)));
    }

    internal ReadOnlySpan<byte> Take(int count)
    {
        if (count < 0 || count > Left) throw Wrong("it ends too early");
        var part = bytes.AsSpan(Position, count);
        Position += count;
        return part;
    }

    /// <summary>The version of the part that begins here, which has to be the named one.</summary>
    internal int Part(string label)
    {
        var found = Word();
        if (found != label) throw Wrong($"{label} is missing");
        return int.TryParse(Word(), out var version) ? version : throw Wrong($"{label} has no version");
    }

    /// <summary>Moves on to where a part begins.</summary>
    internal void Find(string label)
    {
        var at = bytes.AsSpan(Position).IndexOf(Encoding.Latin1.GetBytes(label + "\0"));
        if (at < 0) throw Wrong($"{label} is missing");
        Position += at;
    }

    internal InvalidDataException Wrong(string what) => new($"{name} cannot be read at {Position}: {what}.");

    private string Word()
    {
        var length = bytes.AsSpan(Position).IndexOf((byte)0);
        if (length < 0) throw Wrong("a name does not end");
        var word = Encoding.Latin1.GetString(bytes, Position, length);
        Position += length + 1;
        return word;
    }
}

/// <summary>A place or a size in the game's own units of 25 centimetres. Y points up.</summary>
internal readonly record struct TacticsPoint(int X, int Y, int Z)
{
    internal const float Metres = .25f;
    public static TacticsPoint operator +(TacticsPoint a, TacticsPoint b) => new(a.X + b.X, a.Y + b.Y, a.Z + b.Z);
    public static TacticsPoint operator -(TacticsPoint a, TacticsPoint b) => new(a.X - b.X, a.Y - b.Y, a.Z - b.Z);
}
