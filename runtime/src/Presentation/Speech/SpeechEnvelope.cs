using System.Buffers.Binary;

namespace OpenNV.Runtime.Presentation.Speech;

/// <summary>A simple presentation cue when there is no matching morph animation.
/// This is energy and spectral balance, not a source phoneme decoder.</summary>
internal readonly record struct SpeechShape(float Open, float Round, float Wide, float Friction);

internal sealed class SpeechEnvelope(int rate)
{
    private readonly List<SpeechShape> _shapes = [];
    private readonly int _step = Math.Max(1, rate / 50);
    private readonly float _bassSlope = 1 - MathF.Exp(-MathF.Tau * 420 / rate);
    private readonly float _lowSlope = 1 - MathF.Exp(-MathF.Tau * 2700 / rate);
    private float _bass, _low, _energy, _round, _friction;
    private int _count;

    internal void Append(ReadOnlySpan<byte> mono)
    {
        for (var offset = 0; offset < mono.Length; offset += 2)
        {
            var sample = BinaryPrimitives.ReadInt16LittleEndian(mono[offset..]) / 32768f;
            _bass += (sample - _bass) * _bassSlope;
            _low += (sample - _low) * _lowSlope;
            var high = sample - _low;
            _energy += sample * sample;
            _round += _bass * _bass;
            _friction += high * high;
            if (++_count < _step) continue;
            var level = Math.Clamp((MathF.Sqrt(_energy / _step) - .006f) * 10, 0, 1);
            var round = Math.Clamp(_round / (_energy + .0001f), 0, 1);
            var hiss = Math.Clamp(_friction / (_energy + .0001f) * 2f, 0, 1);
            var vowel = level * (1 - hiss);
            _shapes.Add(new(vowel, vowel * round, vowel * (1 - round), level * hiss));
            _count = 0;
            _energy = _round = _friction = 0;
        }
    }

    internal SpeechShape At(double seconds)
    {
        if (!double.IsFinite(seconds) || seconds < 0) return default;
        var index = (int)(seconds * rate / _step);
        if (index < 0 || index >= _shapes.Count) return default;
        var a = _shapes[Math.Max(0, index - 1)];
        var b = _shapes[index];
        var c = _shapes[Math.Min(_shapes.Count - 1, index + 1)];
        return new((a.Open + 2 * b.Open + c.Open) * .25f, (a.Round + 2 * b.Round + c.Round) * .25f,
            (a.Wide + 2 * b.Wide + c.Wide) * .25f, (a.Friction + 2 * b.Friction + c.Friction) * .25f);
    }
}
