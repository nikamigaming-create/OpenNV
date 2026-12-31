using OpenNV.Runtime.Campaigns.Classic.Films;

namespace OpenNV.Runtime.Tools.SharedContent;

/// <summary>Runs an original film beside its staged scene without a screen: the scene hears its sound as far ahead as it does in play.</summary>
internal sealed class FilmReelSound(ClassicFilm film, ClassicStagedFilm scene) : IDisposable
{
    private readonly ClassicFilmReel _reel = new(film);
    private readonly Queue<(int Number, TimeSpan Ends)> _ahead = new();
    private (int Number, TimeSpan Ends) _now;

    /// <summary>How long the film is. Known once it is over.</summary>
    internal TimeSpan? Ends { get; private set; }

    /// <summary>What lies over the picture of this moment.</summary>
    internal ClassicFilmShade Shade => film.Fades.At(_now.Number);

    /// <summary>Goes on to a moment. Returns false where the film is over by then.</summary>
    internal bool Reach(TimeSpan at)
    {
        while (true)
        {
            while (_ahead.Count < ClassicFilmReel.PicturesAhead && Read()) { }
            if (_now.Number > 0 && at < _now.Ends) return true;
            if (!_ahead.TryDequeue(out var next)) break;
            _now = next;
        }
        Ends = _now.Ends;
        return false;
    }

    private bool Read()
    {
        while (true)
        {
            if (_reel.Next() is { } picture)
            {
                using (picture)
                {
                    if (_reel.SoundFormat is { } format) scene.Hear(picture.Sound, format);
                    _ahead.Enqueue((picture.Number, picture.Ends));
                }
                return true;
            }
            if (_reel.Ended) return false;
            // The film is unwound on a thread of its own.
            Thread.Sleep(1);
        }
    }

    public void Dispose() => _reel.Dispose();
}
