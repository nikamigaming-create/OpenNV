namespace OpenNV.Runtime.Presentation.Rendering;

/// <summary>
/// How much of its allowance loading may use. A picture that takes clearly longer than usual halves it, and every picture in time gives a little
/// back. What is usual is learned from the machine itself: a slow one would otherwise never be allowed to load at full pace.
/// </summary>
internal struct LoadingPace()
{
    private const double Late = 1.5, Regained = 1 / 16.0, Least = 1 / 16.0, Learned = 1 / 32.0;
    private double _usual;

    internal double Share { get; private set; } = 1;

    internal void Picture(double milliseconds)
    {
        if (_usual == 0) _usual = milliseconds;
        Share = milliseconds > _usual * Late ? Math.Max(Least, Share / 2) : Math.Min(1, Share + Regained);
        // One stall says little about the machine, so it counts for no more than a late picture.
        _usual += (Math.Min(milliseconds, _usual * Late) - _usual) * Learned;
    }
}
