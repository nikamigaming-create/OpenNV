using System.Buffers;
using System.Threading.Channels;
using OpenNV.Runtime.Formats.Interplay;

namespace OpenNV.Runtime.Campaigns.Classic.Films;

/// <summary>One picture of a film in full colour, and the sound that belongs under it. Give it back once it is shown.</summary>
internal sealed record ClassicFilmPicture(int Number, TimeSpan Begins, TimeSpan Ends, int Width, int Height, byte[] Pixels, short[] Sound) : IDisposable
{
    internal const int BytesPerPixel = 4;

    internal ReadOnlySpan<byte> Rgba => Pixels.AsSpan(0, Width * Height * BytesPerPixel);

    public void Dispose() => ArrayPool<byte>.Shared.Return(Pixels);
}

/// <summary>Unwinds a film on a thread of its own, a few pictures ahead of the screen and never more.</summary>
internal sealed class ClassicFilmReel : IDisposable
{
    internal const int PicturesAhead = 4;

    private readonly Channel<ClassicFilmPicture> _ahead = Channel.CreateBounded<ClassicFilmPicture>(PicturesAhead);
    private readonly CancellationTokenSource _stop = new();
    private readonly InterplayMovie _movie;
    private readonly ClassicAcmDecoder? _music;
    private readonly Task _work;

    internal ClassicFilmReel(ClassicFilm film)
    {
        _movie = new(film.File);
        _music = film.Music is { } music ? new(music) : null;
        _work = Task.Run(Unwind);
    }

    /// <summary>Known once the first picture is there. Null for a film without any sound.</summary>
    internal InterplaySoundFormat? SoundFormat =>
        _music is { Header: var header } ? new(header.Channels, header.SampleRate) : _movie.SoundFormat;

    /// <summary>True once every picture has been taken. A film that cannot be read any further throws here.</summary>
    internal bool Ended
    {
        get
        {
            if (!_ahead.Reader.Completion.IsCompleted) return false;
            _ahead.Reader.Completion.GetAwaiter().GetResult();
            return true;
        }
    }

    internal ClassicFilmPicture? Next() => _ahead.Reader.TryRead(out var picture) ? picture : null;

    public void Dispose()
    {
        _stop.Cancel();
        _work.GetAwaiter().GetResult();
        while (_ahead.Reader.TryRead(out var picture)) picture.Dispose();
        _movie.Dispose();
        _stop.Dispose();
    }

    private async Task Unwind()
    {
        try
        {
            var begins = TimeSpan.Zero;
            while (_movie.NextPicture())
            {
                var ends = begins + _movie.PictureTime;
                var sound = _music is null ? _movie.Sound : TakeMusic(_music, begins, ends);
                await _ahead.Writer.WriteAsync(new(_movie.PictureCount, begins, ends, _movie.Width, _movie.Height, Paint(), sound), _stop.Token);
                begins = ends;
            }
            _ahead.Writer.Complete();
        }
        catch (OperationCanceledException) { _ahead.Writer.Complete(); }
        catch (Exception error) { _ahead.Writer.Complete(error); }
    }

    private byte[] Paint()
    {
        var picture = _movie.Picture;
        var palette = _movie.Palette;
        var pixels = ArrayPool<byte>.Shared.Rent(picture.Length * ClassicFilmPicture.BytesPerPixel);
        for (var index = 0; index < picture.Length; index++)
        {
            var color = palette.Slice(picture[index] * 3, 3);
            var pixel = pixels.AsSpan(index * ClassicFilmPicture.BytesPerPixel, ClassicFilmPicture.BytesPerPixel);
            for (var channel = 0; channel < 3; channel++) pixel[channel] = Brighten(color[channel]);
            pixel[3] = byte.MaxValue;
        }
        return pixels;
    }

    // From the original screen's 64 levels to 256, so that the brightest stays the brightest.
    private static byte Brighten(byte level) => (byte)(level << 2 | level >> 4);

    // A song that is over before the film leaves the rest of it silent.
    private static short[] TakeMusic(ClassicAcmDecoder music, TimeSpan begins, TimeSpan ends)
    {
        long SamplesBy(TimeSpan time) => time.Ticks * music.Header.SampleRate / TimeSpan.TicksPerSecond;
        var sound = new short[(SamplesBy(ends) - SamplesBy(begins)) * music.Header.Channels];
        for (var filled = 0; filled < sound.Length;)
        {
            var count = music.Read(sound.AsSpan(filled));
            if (count == 0) break;
            filled += count;
        }
        return sound;
    }
}
