using System.Buffers.Binary;

namespace OpenNV.Runtime.Formats.Interplay;

internal enum InterplayOpcodeKind
{
    EndOfStream = 0x00,
    EndOfChunk = 0x01,
    CreateTimer = 0x02,
    StartSoundTrack = 0x03,
    ToggleSound = 0x04,
    StartPictures = 0x05,
    ShowPicture = 0x07,
    Sound = 0x08,
    Silence = 0x09,
    VideoMode = 0x0a,
    Palette = 0x0c,
    BlockMap = 0x0f,
    Blocks = 0x11,
    UnusedTable = 0x13,
    UnusedWord = 0x15,
}

/// <summary>One instruction of an Interplay MVE film, in the order the file plays them.</summary>
internal readonly record struct InterplayOpcode(InterplayOpcodeKind Kind, int Version, ReadOnlyMemory<byte> Payload)
{
    private const int FileHeaderBytes = 26;
    private const int HeaderBytes = 4;
    private static ReadOnlySpan<byte> Signature => "Interplay MVE File\u001a\0"u8;

    /// <summary>Walks a film from its first instruction to its last. Nothing is copied.</summary>
    internal static IEnumerable<InterplayOpcode> Read(ReadOnlyMemory<byte> film)
    {
        if (film.Length < FileHeaderBytes || !film.Span.StartsWith(Signature))
            throw new InvalidDataException("The film has no Interplay MVE signature.");
        var chunk = FileHeaderBytes;
        while (chunk < film.Length)
        {
            var chunkBytes = Length(film, chunk, film.Length);
            var next = chunk + HeaderBytes;
            var chunkEnd = next + chunkBytes;
            while (next < chunkEnd)
            {
                var payloadBytes = Length(film, next, chunkEnd);
                var kind = (InterplayOpcodeKind)film.Span[next + 2];
                if (!Enum.IsDefined(kind))
                    throw new NotSupportedException($"Interplay MVE instruction 0x{(int)kind:x2} is not known.");
                yield return new(kind, film.Span[next + 3], film.Slice(next + HeaderBytes, payloadBytes));
                if (kind == InterplayOpcodeKind.EndOfStream) yield break;
                next += HeaderBytes + payloadBytes;
            }
            chunk = chunkEnd;
        }
        throw new InvalidDataException("The film stops before its end mark.");
    }

    internal int Word(int index)
    {
        if (Payload.Length < (index + 1) * sizeof(ushort))
            throw new InvalidDataException($"The film's {Kind} instruction is cut short.");
        return BinaryPrimitives.ReadUInt16LittleEndian(Payload.Span[(index * sizeof(ushort))..]);
    }

    // Chunks and instructions both begin with the number of bytes that follow their four byte header.
    private static int Length(ReadOnlyMemory<byte> film, int at, int end)
    {
        if (at + HeaderBytes > end) throw new InvalidDataException("The film is cut short inside a header.");
        var length = BinaryPrimitives.ReadUInt16LittleEndian(film.Span[at..]);
        return at + HeaderBytes + length <= end ? length : throw new InvalidDataException("The film is cut short inside its data.");
    }
}
