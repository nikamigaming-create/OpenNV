namespace OpenNV.Runtime.Formats.Interplay;

/// <summary>
/// Plays an Interplay MVE film one picture at a time, each with the piece of sound that belongs under it.
/// Only the latest two pictures and the sound read ahead by the film itself are held.
/// </summary>
internal sealed class InterplayMovie : IDisposable
{
    private const int PaletteColors = 256;
    private const int PaletteHeaderBytes = 4;
    private const int BlockPixels = 8;

    private readonly IEnumerator<InterplayOpcode> _instructions;
    private readonly byte[] _palette = new byte[PaletteColors * 3];
    private readonly Queue<short[]> _soundAhead = new();
    private InterplayPictureDecoder? _pictures;
    private ReadOnlyMemory<byte> _blockMap;
    private int _usedOfFirstPiece;
    private long _samplesGiven;

    internal InterplayMovie(ReadOnlyMemory<byte> film) => _instructions = InterplayOpcode.Read(film).GetEnumerator();

    internal int Width { get; private set; }
    internal int Height { get; private set; }

    /// <summary>How many pictures have been shown, the current one included.</summary>
    internal int PictureCount { get; private set; }

    /// <summary>How long each picture stays.</summary>
    internal TimeSpan PictureTime { get; private set; }

    /// <summary>One palette number for each pixel of the current picture.</summary>
    internal ReadOnlySpan<byte> Picture => (_pictures ?? throw new InvalidOperationException("The film has not shown a picture yet.")).Picture;

    /// <summary>256 colours of red, green and blue, each from 0 to 63 as the original screen took them.</summary>
    internal ReadOnlySpan<byte> Palette => _palette;

    /// <summary>Null for a film without sound.</summary>
    internal InterplaySoundFormat? SoundFormat { get; private set; }

    /// <summary>The samples that belong under the current picture, channel by channel.</summary>
    internal short[] Sound { get; private set; } = [];

    /// <summary>Goes to the next picture. False at the end of the film.</summary>
    internal bool NextPicture()
    {
        while (_instructions.MoveNext())
        {
            var instruction = _instructions.Current;
            switch (instruction.Kind)
            {
                case InterplayOpcodeKind.CreateTimer:
                    SetPictureTime(instruction);
                    break;
                case InterplayOpcodeKind.StartPictures:
                    StartPictures(instruction);
                    break;
                case InterplayOpcodeKind.StartSoundTrack:
                    StartSound(instruction);
                    break;
                case InterplayOpcodeKind.Palette:
                    ChangePalette(instruction);
                    break;
                case InterplayOpcodeKind.BlockMap:
                    _blockMap = instruction.Payload;
                    break;
                case InterplayOpcodeKind.Blocks:
                    Started(_pictures).Draw(_blockMap.Span, instruction);
                    break;
                case InterplayOpcodeKind.Sound or InterplayOpcodeKind.Silence:
                    HearAhead(instruction);
                    break;
                case InterplayOpcodeKind.ShowPicture:
                    ShowPicture();
                    return true;
            }
        }
        return false;
    }

    public void Dispose() => _instructions.Dispose();

    private void SetPictureTime(InterplayOpcode timer)
    {
        var microseconds = (timer.Word(0) + 65536L * timer.Word(1)) * timer.Word(2);
        if (microseconds == 0) throw new InvalidDataException("The film gives its pictures no time.");
        PictureTime = TimeSpan.FromMicroseconds(microseconds);
    }

    private void StartPictures(InterplayOpcode start)
    {
        const int trueColorWord = 3;
        if (start.Version != 2 || start.Word(trueColorWord) != 0)
            throw new NotSupportedException("Only Interplay MVE films with a palette are known.");
        (Width, Height) = (start.Word(0) * BlockPixels, start.Word(1) * BlockPixels);
        _pictures = new(Width, Height);
    }

    // A film may begin its sound again half way. What was still waiting is then cut off, as the pictures have moved on.
    private void StartSound(InterplayOpcode start)
    {
        var format = InterplaySoundFormat.Read(start);
        if (SoundFormat is not null && SoundFormat != format) throw new NotSupportedException("The film changes the form of its sound.");
        SoundFormat = format;
        _soundAhead.Clear();
        _usedOfFirstPiece = 0;
    }

    private void ChangePalette(InterplayOpcode change)
    {
        var (first, count) = (change.Word(0), change.Word(1));
        // Some palettes carry one byte of padding.
        if (first + count > PaletteColors || change.Payload.Length < PaletteHeaderBytes + count * 3)
            throw new InvalidDataException("The film's palette does not fit its 256 colours.");
        change.Payload.Span.Slice(PaletteHeaderBytes, count * 3).CopyTo(_palette.AsSpan(first * 3));
    }

    private void HearAhead(InterplayOpcode piece)
    {
        if (InterplaySoundDecoder.IsOnFirstTrack(piece))
            _soundAhead.Enqueue(InterplaySoundDecoder.Decode(piece, Started(SoundFormat).Channels));
    }

    private void ShowPicture()
    {
        if (_pictures is null || PictureTime == TimeSpan.Zero) throw new InvalidDataException("The film shows a picture before it has begun.");
        PictureCount++;
        Sound = SoundFormat is null ? [] : TakeSound(SoundFormat);
    }

    // Pieces of sound are not cut to pictures, so the count runs from the start of the film and never drifts.
    private short[] TakeSound(InterplaySoundFormat format)
    {
        var samplesDue = PictureCount * PictureTime.Ticks * format.SampleRate / TimeSpan.TicksPerSecond;
        var sound = new short[(samplesDue - _samplesGiven) * format.Channels];
        _samplesGiven = samplesDue;
        var filled = 0;
        while (filled < sound.Length && _soundAhead.TryPeek(out var piece))
        {
            var count = Math.Min(sound.Length - filled, piece.Length - _usedOfFirstPiece);
            piece.AsSpan(_usedOfFirstPiece, count).CopyTo(sound.AsSpan(filled));
            filled += count;
            _usedOfFirstPiece += count;
            if (_usedOfFirstPiece < piece.Length) break;
            _soundAhead.Dequeue();
            _usedOfFirstPiece = 0;
        }
        return sound;
    }

    private static T Started<T>(T? part) where T : class =>
        part ?? throw new InvalidDataException("The film uses its pictures or sound before they have begun.");
}
