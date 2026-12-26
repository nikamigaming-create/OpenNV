using System.Runtime.InteropServices;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Formats.Interplay;
using OpenNV.Runtime.Presentation.Speech;

namespace OpenNV.Runtime.Campaigns.Classic.Films;

/// <summary>What the mouth of a film's speaker does, taken from how the film sounds.</summary>
internal sealed class ClassicFilmVoice
{
    private SpeechEnvelope? _envelope;

    internal void Hear(ReadOnlySpan<short> sound, InterplaySoundFormat format)
    {
        _envelope ??= new(format.SampleRate);
        var mono = new short[sound.Length / format.Channels];
        for (var at = 0; at < mono.Length; at++)
        {
            var sum = 0;
            foreach (var sample in sound.Slice(at * format.Channels, format.Channels)) sum += sample;
            mono[at] = (short)(sum / format.Channels);
        }
        _envelope.Append(MemoryMarshal.AsBytes(mono.AsSpan()));
    }

    /// <summary>How loud the film is at a moment, from 0 to 1.</summary>
    internal float Loudness(TimeSpan at)
    {
        var shape = _envelope?.At(at.TotalSeconds) ?? default;
        return shape.Open + shape.Friction;
    }

    internal ClassicMouth At(TimeSpan at) => _envelope is null ? default : _envelope.At(at.TotalSeconds).Mouth();
}
