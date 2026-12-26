namespace OpenNV.Runtime.Content;

internal sealed partial class NativeOwnedMusicPlayer
{
    /// <summary>Whether a script has made the music wait.</summary>
    internal bool Held => _active && _voice?.StreamPaused == true;

    /// <summary>Makes the music wait where it is, or lets it go on from there.</summary>
    internal void Hold(bool held)
    {
        if (_active && _voice is { } voice) voice.StreamPaused = held;
    }

    /// <summary>Ends the music for good.</summary>
    internal void End()
    {
        _voice?.Stop();
        _active = false;
    }
}
