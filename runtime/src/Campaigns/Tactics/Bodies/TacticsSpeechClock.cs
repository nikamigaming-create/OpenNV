using System.Buffers.Binary;
using System.Numerics;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Presentation.Speech;

namespace OpenNV.Runtime.Campaigns.Tactics.Bodies;

/// <summary>One recorded line at a time. Playback is the timekeeper even while a speech window stops the mission.</summary>
internal sealed class TacticsSpeechClock
{
    private Action<double?, double, ClassicMouth>? _pose;
    private SpeechEnvelope? _speech;
    private double _length, _time;

    internal int Version { get; private set; }
    internal int? Speaker { get; private set; }

    internal void Hush()
    {
        Version++;
        var pose = _pose;
        _pose = null;
        _speech = null;
        Speaker = null;
        pose?.Invoke(null, 0, default);
    }

    internal void Begin(int version, int speaker, double length, SpeechEnvelope? speech, Action<double?, double, ClassicMouth> pose)
    {
        if (version != Version || !double.IsFinite(length) || length <= 0 || Speaker is not null) return;
        Speaker = speaker;
        (_length, _time, _pose, _speech) = (length, 0, pose, speech);
    }

    internal void Advance(double mixed, double sinceMix, double latency)
    {
        if (_pose is null) return;
        // The position returned by the audio device steps in buffers. Compensate for the buffer
        // still in flight and prevent a late mixer reading from running a gesture backwards.
        var heard = mixed + sinceMix - latency;
        if (!double.IsFinite(heard) || heard < 0) return;
        if (heard >= _length)
        {
            Hush();
            return;
        }
        _time = Math.Max(_time, heard);
        _pose(_time, _length, _speech is null ? default : _speech.At(_time).Mouth());
    }

    /// <summary>
    /// A single hinge opens along the same axis as the authored bite. Subtract
    /// the widest idle pose so that speech cannot add a second full opening.
    /// The returned vector encodes signed degrees along the local hinge axis.
    /// </summary>
    internal static Vector3 JawTravel(Quaternion rest, IEnumerable<Quaternion> idle, IEnumerable<Quaternion> bite)
    {
        static Quaternion Unit(Quaternion q) => q.LengthSquared() is > 0 and < float.PositiveInfinity
            ? Quaternion.Normalize(q) : throw new InvalidDataException("The jaw has an invalid rotation.");
        var inverse = Quaternion.Conjugate(Unit(rest));
        Vector3 Turn(Quaternion key)
        {
            var q = inverse * Unit(key);
            var vector = new Vector3(q.X, q.Y, q.Z);
            var sine = vector.Length();
            if (sine < 1e-7f) return Vector3.Zero;
            var angle = 2 * MathF.Atan2(sine, Math.Abs(q.W)) * (180 / MathF.PI);
            return vector * (MathF.CopySign(angle, q.W) / sine);
        }
        var open = bite.Select(Turn).ToArray();
        var closed = idle.Select(Turn).ToArray();
        if (open.Length == 0 || closed.Length == 0)
            throw new InvalidDataException("A speaking jaw needs both idle and bite keys.");
        var widest = open.MaxBy(turn => turn.LengthSquared());
        var maximum = widest.Length();
        if (maximum <= 0) throw new InvalidDataException("No opening in a jaw track.");
        var axis = widest / maximum;
        // A second axis or a reverse swing calls for a different articulation.
        foreach (var turn in closed.Concat(open))
            if (Vector3.Cross(axis, turn).Length() > .05f || Vector3.Dot(axis, turn) < -.05f)
                throw new InvalidDataException("The jaw keys do not describe one hinge.");
        var remaining = maximum - closed.Max(turn => Vector3.Dot(axis, turn));
        if (remaining <= 0) throw new InvalidDataException("The idle jaw uses all of its opening.");
        return axis * remaining;
    }

    /// <summary>Use the same mouth cues as the classic films. Only the small envelope outlives this call.</summary>
    internal static SpeechEnvelope Analyse(int rate, int channels, ReadOnlySpan<float> samples)
    {
        if (rate <= 0 || channels is not (1 or 2) || samples.Length == 0 || samples.Length % channels != 0)
            throw new InvalidDataException("Invalid Tactics speech samples.");
        var speech = new SpeechEnvelope(rate);
        Span<byte> mono = stackalloc byte[2048];
        for (var at = 0; at < samples.Length;)
        {
            var count = Math.Min(mono.Length / 2, (samples.Length - at) / channels);
            for (var frame = 0; frame < count; frame++, at += channels)
            {
                var level = channels == 1 ? samples[at] : (samples[at] + samples[at + 1]) * .5f;
                var sample = (short)Math.Clamp(level * 32768f, short.MinValue, short.MaxValue);
                BinaryPrimitives.WriteInt16LittleEndian(mono[(frame * 2)..], sample);
            }
            speech.Append(mono[..(count * 2)]);
        }
        return speech;
    }
}
