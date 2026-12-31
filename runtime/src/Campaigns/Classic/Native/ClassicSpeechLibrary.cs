using System.Buffers.Binary;
using OpenNV.Runtime.Presentation.Speech;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>A recording, and the mouth movements that were made for it if there are any.</summary>
internal sealed record ClassicRecordedLine(string Path, int SampleRate, byte[] Pcm, ClassicLipTrack? Lip)
{
    private const double Breath = .25;
    private sealed record Piece(int Start, int Length, ClassicLipTrack? Track)
    {
        internal SpeechEnvelope? Envelope { get; set; }
    }

    private Piece[] Pieces { get; init; } = [new(0, Pcm.Length, Lip?.ForPlayback(Pcm, SampleRate))];
    internal int Retimed => Lip is not null && Pieces.Length == 1 && !ReferenceEquals(Pieces[0].Track, Lip) ? 1 : 0;
    internal int Tracked => Pieces.Count(part => part.Track is not null);
    internal int Clips => Pieces.Length;

    internal double Seconds => Pcm.Length / (SampleRate * 2.0);

    internal int? PictureAt(double seconds)
    {
        if (!double.IsFinite(seconds) || seconds < 0 || seconds >= Seconds) return null;
        var position = seconds * SampleRate * 2;
        foreach (var piece in Pieces)
            if (position >= piece.Start && position < piece.Start + piece.Length)
                return piece.Track?.PictureAt((position - piece.Start) / (SampleRate * 2.0));
        return null;
    }

    /// <summary>Each cue keeps its own sample clock. Only an untracked cue uses its voice as a guide.</summary>
    internal ClassicMouth MouthAt(double seconds)
    {
        if (!double.IsFinite(seconds) || seconds < 0 || seconds >= Seconds) return default;
        var position = seconds * SampleRate * 2;
        foreach (var piece in Pieces)
        {
            if (position < piece.Start) return default;
            if (position >= piece.Start + piece.Length) continue;
            var local = (position - piece.Start) / (SampleRate * 2.0);
            if (piece.Track is { } track) return track.At(local);
            if (piece.Envelope is null)
            {
                piece.Envelope = new(SampleRate);
                piece.Envelope.Append(Pcm.AsSpan(piece.Start, piece.Length));
            }
            return piece.Envelope.At(local).Mouth();
        }
        return default;
    }

    /// <summary>This recording and then another, with a breath between them.</summary>
    internal ClassicRecordedLine Then(ClassicRecordedLine next)
    {
        if (next.SampleRate != SampleRate) throw new InvalidDataException("Recordings of one line were made at different speeds.");
        var pause = new byte[(int)(Breath * SampleRate) * 2];
        var start = Pcm.Length + pause.Length;
        return this with
        {
            Pcm = [.. Pcm, .. pause, .. next.Pcm],
            Lip = null,
            Pieces = [.. Pieces, .. next.Pieces.Select(piece => piece with { Start = start + piece.Start })],
        };
    }
}

/// <summary>Speech bytes always come from the winning install layer. Never guess a head or substitute a similar clip.</summary>
internal sealed class ClassicSpeechLibrary(IFalloutClassicOwnedSource source)
{
    private readonly Lazy<ILookup<string, string>> _files = new(() => Index(source.EffectiveLogicalPaths("sound/speech/", ".acm")));
    private readonly Lazy<HashSet<string>> _lips = new(() => source.EffectiveLogicalPaths("sound/speech/", ".lip")
        .Select(ClassicMapCatalog.Canonical).ToHashSet(StringComparer.OrdinalIgnoreCase));

    internal static ILookup<string, string> Index(IEnumerable<string> paths) =>
        paths.Select(ClassicMapCatalog.Canonical).Distinct(StringComparer.OrdinalIgnoreCase)
            .ToLookup(path => Path.GetFileNameWithoutExtension(path), StringComparer.OrdinalIgnoreCase);

    internal static string? Resolve(ILookup<string, string> files, string? cue)
    {
        if (string.IsNullOrWhiteSpace(cue)) return null;
        var matches = files[cue].ToArray();
        return matches.Length switch
        {
            1 => matches[0],
            0 => throw new FileNotFoundException($"Missing classic speech cue {cue}."),
            _ => throw new InvalidDataException($"Ambiguous classic speech cue {cue} in {matches.Length} directories.")
        };
    }

    internal bool Has(string cue) => _files.Value.Contains(cue);
    internal string? Resolve(string? cue) => cue is null ? null : Resolve(_files.Value, cue);

    /// <summary>Everything that is heard of a line, or null when none of it was recorded.</summary>
    internal ClassicRecordedLine? Decode(ClassicMessageLine line) =>
        line.VoiceCue is not { } first || !line.LaterCues.Prepend(first).All(Has) ? null : line.LaterCues.Aggregate(Decode(first), (said, cue) => said.Then(Decode(cue)));

    internal ClassicRecordedLine Decode(string cue)
    {
        var path = Resolve(cue) ?? throw new InvalidDataException("A recorded line requires a voice cue.");
        var decoder = new ClassicAcmDecoder(source.Read(path, out _));
        var header = decoder.Header;
        if (header.Channels is not (1 or 2) || header.Samples <= 0)
            throw new InvalidDataException($"Unsupported speech layout for {cue}.");
        // Speech is one signed sample per tick. The ACM channel field is
        // commonly 2 even for odd counts. LIP byte clocks cover the entire
        // scalar buffer. Pairing samples would halve the line and double pitch.
        var bytes = new byte[checked(header.Samples * 2)];
        var buffer = new short[4096];
        var offset = 0;
        for (var count = decoder.Read(buffer); count > 0; count = decoder.Read(buffer))
            for (var i = 0; i < count; i++, offset += 2)
                BinaryPrimitives.WriteInt16LittleEndian(bytes.AsSpan(offset), buffer[i]);
        if (offset != bytes.Length) throw new InvalidDataException($"Incomplete source speech {cue}.");
        return new(path, header.SampleRate, bytes, Lip(path, header.SampleRate));
    }

    private ClassicLipTrack? Lip(string recording, int sampleRate)
    {
        var path = Path.ChangeExtension(recording, ".lip");
        return _lips.Value.Contains(path) ? ClassicLipTrack.Read(source.Read(path, out _), sampleRate) : null;
    }
}
