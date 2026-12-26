using System.Diagnostics;
using Godot;
using OpenNV.Runtime.Formats.Interplay;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Films;

/// <summary>Plays a film's sound as it comes and tells how far it has been heard. The pictures follow it. A silent film follows the clock.</summary>
internal sealed partial class ClassicFilmSound : Node
{
    private const float SecondsHeld = 1;

    private InterplaySoundFormat? _format;
    private AudioStreamPlayer? _player;
    private AudioStreamGeneratorPlayback? _playback;
    private long _started;
    private TimeSpan _heard;

    internal static ClassicFilmSound Create(InterplaySoundFormat? format, float decibels)
    {
        var sound = new ClassicFilmSound { Name = "FilmSound", _format = format };
        if (format is null) return sound;
        sound._player = new AudioStreamPlayer
        {
            VolumeDb = decibels,
            Stream = NativeHold.Keep(new AudioStreamGenerator
            {
                MixRateMode = AudioStreamGenerator.AudioStreamGeneratorMixRate.Custom,
                MixRate = format.SampleRate,
                BufferLength = SecondsHeld,
            }),
        };
        sound.AddChild(sound._player);
        return sound;
    }

    internal float Loudness { set => _player?.VolumeDb = value; }

    internal void Start()
    {
        _started = Stopwatch.GetTimestamp();
        if (_player is null) return;
        _player.Play();
        _playback = _player.GetStreamPlayback() as AudioStreamGeneratorPlayback
            ?? throw new InvalidOperationException("The film's sound could not be started.");
    }

    /// <summary>Queues the sound of one picture. False while there is no room for it.</summary>
    internal bool TryPlay(short[] samples)
    {
        if (_format is null) return true;
        var playback = _playback ?? throw new InvalidOperationException("The film's sound has not been started.");
        var moments = new Vector2[samples.Length / _format.Channels];
        if (!playback.CanPushBuffer(moments.Length)) return false;
        for (var moment = 0; moment < moments.Length; moment++)
        {
            var left = samples[moment * _format.Channels] / 32768f;
            moments[moment] = new(left, _format.Channels == 1 ? left : samples[moment * _format.Channels + 1] / 32768f);
        }
        return playback.PushBuffer(moments);
    }

    /// <summary>How much of the film has reached the player's ears. It never goes back.</summary>
    internal TimeSpan Heard()
    {
        // The mixer reports in blocks. The time since the last one lies between them.
        var now = _player is null
            ? Stopwatch.GetElapsedTime(_started)
            : TimeSpan.FromSeconds(Math.Max(0, _player.GetPlaybackPosition() + AudioServer.GetTimeSinceLastMix() - AudioServer.GetOutputLatency()));
        return _heard = now > _heard ? now : _heard;
    }
}
