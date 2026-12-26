using System.Buffers.Binary;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>The sounds a recorded line is made of and when each begins, from the .lip file that lies beside the recording.</summary>
internal sealed class ClassicLipTrack
{
    private const int Version = 2, HeaderBytes = 44, MarkerBytes = 8;

    /// <summary>A sound number the second game's files are padded with. Nothing is said while it lasts.</summary>
    private const byte Padding = 0xcc;

    /// <summary>How long before its time a mouth starts to change, and how long after it is done.</summary>
    private const double Blend = .035;

    /// <summary>Which of the nine mouth pictures each of the 42 sounds is drawn with.</summary>
    private static readonly byte[] PictureOfSound =
    [
        0, 3, 1, 1, 3, 1, 1, 1, 7, 8, 7, 3, 1, 8, 1, 7, 7, 6, 6, 2, 2,
        2, 2, 4, 4, 5, 5, 2, 2, 2, 2, 2, 6, 2, 2, 5, 8, 2, 2, 2, 2, 8,
    ];

    private readonly byte[] _pictures;
    private readonly double[] _starts;

    private ClassicLipTrack(byte[] pictures, double[] starts, int audioBytes, int padded)
    {
        _pictures = pictures;
        _starts = starts;
        AudioBytes = audioBytes;
        Padded = padded;
    }

    internal int Sounds => _pictures.Length;
    internal double Seconds => _starts[^1];
    /// <summary>The length of the recording this was made for, once unpacked.</summary>
    internal int AudioBytes { get; }
    /// <summary>How many sounds are padding.</summary>
    internal int Padded { get; }

    internal static ClassicLipTrack Read(ReadOnlySpan<byte> file, int sampleRate)
    {
        ArgumentOutOfRangeException.ThrowIfNegativeOrZero(sampleRate);
        if (file.Length < HeaderBytes) throw new InvalidDataException("A lip file is shorter than its header.");
        if (Number(file, 0) != Version) throw new InvalidDataException($"Unknown lip file version {Number(file, 0)}.");
        var audioBytes = Number(file, 16);
        var sounds = Number(file, 20);
        var markers = Number(file, 28);
        if (sounds <= 0 || audioBytes <= 0 || markers != sounds + 1L || file.Length != HeaderBytes + sounds + (long)markers * MarkerBytes)
            throw new InvalidDataException("A lip file does not hold the sounds and markers it declares.");
        var pictures = new byte[sounds];
        var padded = 0;
        for (var sound = 0; sound < sounds; sound++)
        {
            var code = file[HeaderBytes + sound];
            if (code == Padding)
            {
                padded++;
                continue;
            }
            if (code >= PictureOfSound.Length) throw new InvalidDataException($"A lip file names the unknown sound {code}.");
            pictures[sound] = PictureOfSound[code];
        }
        return new(pictures, ReadStarts(file[(HeaderBytes + sounds)..], markers, sampleRate), audioBytes, padded);
    }

    /// <summary>When each sound begins, in seconds, and at the end when the last one is over. The file counts bytes of 16 bit sound.</summary>
    private static double[] ReadStarts(ReadOnlySpan<byte> table, int count, int sampleRate)
    {
        var starts = new double[count];
        var before = 0;
        for (var marker = 0; marker < count; marker++)
        {
            var position = Number(table, marker * MarkerBytes + 4);
            if (position < before) throw new InvalidDataException("The markers of a lip file are out of order.");
            before = position;
            starts[marker] = position / (sampleRate * 2.0);
        }
        return starts;
    }

    /// <summary>These mouth movements and then others that begin at a later moment, with the mouth at rest in between.</summary>
    internal ClassicLipTrack Then(ClassicLipTrack next, double from)
    {
        if (from < Seconds) throw new ArgumentOutOfRangeException(nameof(from), "The next movements begin before these are over.");
        return new([.. _pictures, 0, .. next._pictures], [.. _starts, .. next._starts.Select(start => from + start)],
            AudioBytes + next.AudioBytes, Padded + next.Padded);
    }

    private static int Number(ReadOnlySpan<byte> file, int offset) => BinaryPrimitives.ReadInt32BigEndian(file[offset..]);

    /// <summary>The mouth at a moment of the recording: every picture shown around then, each for its share of the time.</summary>
    internal ClassicMouth At(double seconds)
    {
        var (from, to) = (seconds - Blend, seconds + Blend);
        if (!double.IsFinite(seconds) || to <= _starts[0] || from >= Seconds) return default;
        var sound = Array.BinarySearch(_starts, from);
        sound = Math.Max(0, sound < 0 ? ~sound - 1 : sound);
        var mouth = default(ClassicMouth);
        for (; sound < _pictures.Length && _starts[sound] < to; sound++)
        {
            var shown = Math.Min(to, _starts[sound + 1]) - Math.Max(from, _starts[sound]);
            if (shown > 0) mouth += ClassicMouth.Picture(_pictures[sound]) * (float)(shown / (to - from));
        }
        return mouth;
    }
}
