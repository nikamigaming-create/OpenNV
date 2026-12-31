using Godot;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>The mood of somebody in conversation, and what their head does because of it: a nod at what they like to hear, a shake
/// at what they do not, and the small movements that go with speech.</summary>
internal sealed class ClassicDemeanour
{
    private const double NodSeconds = .9, ShakeSeconds = 1.1, SettleSeconds = .4;
    private const float NodDepth = .15f, ShakeWidth = .13f, SpeechDepth = .025f;

    private bool _met;
    private bool _pleased;
    private double _clock, _sinceReaction = double.MaxValue;
    private float _emphasis;

    internal ClassicMood Mood { get; private set; } = ClassicMood.Neutral;
    internal bool Speaking { get; set; }

    /// <summary>Takes on a mood. True when it changed during the conversation, and shows.</summary>
    internal bool Feel(ClassicMood mood)
    {
        var changed = _met && mood != Mood;
        if (changed)
        {
            _pleased = mood < Mood;
            _sinceReaction = 0;
        }
        _met = true;
        Mood = mood;
        return changed;
    }

    internal void Forget()
    {
        _met = Speaking = false;
        Mood = ClassicMood.Neutral;
        _sinceReaction = double.MaxValue;
    }

    internal void Advance(double delta)
    {
        _clock += delta;
        if (_sinceReaction < double.MaxValue) _sinceReaction += delta;
        var step = (float)(delta / SettleSeconds);
        _emphasis = Speaking ? Math.Min(1, _emphasis + step) : Math.Max(0, _emphasis - step);
    }

    /// <summary>Where a head at one place points to when it looks at another, its nods and sways included.</summary>
    internal Vector3 LookingFrom(Vector3 head, Vector3 target)
    {
        var way = target - head;
        var (right, up) = Sway;
        return target + (way.Cross(Vector3.Up).Normalized() * right + Vector3.Up * up) * way.Length();
    }

    /// <summary>How far to the right and up of the listener the head points, as a share of the distance to them.</summary>
    private (float Right, float Up) Sway
    {
        get
        {
            var right = _emphasis * SpeechDepth * MathF.Sin((float)_clock * 1.9f);
            var up = _emphasis * SpeechDepth * (MathF.Sin((float)_clock * 4.3f) + MathF.Sin((float)_clock * 2.7f)) / 2;
            if (_pleased && _sinceReaction < NodSeconds)
            {
                // Twice down and up again.
                var dip = MathF.Sin(MathF.Tau * (float)(_sinceReaction / NodSeconds));
                up -= NodDepth * dip * dip;
            }
            else if (!_pleased && _sinceReaction < ShakeSeconds)
            {
                var through = (float)(_sinceReaction / ShakeSeconds);
                right += ShakeWidth * MathF.Sin(2 * MathF.Tau * through) * (1 - through);
            }
            return (right, up);
        }
    }
}
