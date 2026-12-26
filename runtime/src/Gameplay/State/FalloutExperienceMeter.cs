namespace OpenNV.Runtime.Gameplay.State;

/// <summary>What the meter for experience shows now. In is how far it has slid onto the display, and Along how far the pointer stands between two levels.</summary>
internal readonly record struct FalloutExperienceShown(float In, float Along, int Amount, int LastLevel, int NextLevel, bool LevelUp);

/// <summary>
/// The meter that slides in when the player earns experience: two seconds to come, two to stay and two to go. The pointer glides over what was earned while the
/// meter stays, and a level that is due is announced once the pointer has reached the end of the scale.
/// </summary>
internal sealed class FalloutExperienceMeter(Func<int, int> threshold, Func<int> maximumLevel)
{
    internal const float Coming = 2, Staying = 2, Going = 2, Gliding = 1;
    private int _before, _after;
    private float _in, _stayed, _from;
    private bool _going;

    /// <summary>Whether anything is on the display or about to be.</summary>
    internal bool Busy { get; private set; }

    internal void Earned(int before, int after)
    {
        if (after <= before) return;
        // More that is earned meanwhile is added to what already stands there, and the pointer goes on from where it is.
        if (Busy && _after == before)
        {
            _from = Pointer;
            _after = after;
        }
        else
        {
            _before = before;
            _after = after;
            _from = Along(before);
            if (!Busy) _in = 0;
        }
        _stayed = 0;
        _going = false;
        Busy = true;
    }

    internal void Advance(float seconds)
    {
        if (!Busy || !(seconds > 0)) return;
        if (_going)
        {
            _in -= seconds / Going;
            if (_in <= 0) Clear();
            return;
        }
        if (_in < 1)
        {
            _in = MathF.Min(1, _in + seconds / Coming);
            return;
        }
        _stayed += seconds;
        if (_stayed >= Staying) _going = true;
    }

    internal void Clear()
    {
        Busy = false;
        _going = false;
        _in = _stayed = 0;
    }

    internal FalloutExperienceShown? Shown => !Busy ? null : new(_in, Pointer, _after - _before, Level, Level + 1, Due && _stayed >= Gliding);

    private float Pointer => _from + (Along(_after) - _from) * Math.Clamp(_stayed / Gliding, 0, 1);
    private bool Due => _after >= threshold(Level + 1) && Level < maximumLevel();
    // The scale is that of the level at which the first of it was earned, so whatever goes beyond stops at its end.
    private int Level => LevelAt(_before);
    private float Along(int points)
    {
        var from = threshold(Level);
        var to = threshold(Level + 1);
        return to <= from ? 1 : Math.Clamp((points - from) / (float)(to - from), 0, 1);
    }

    private int LevelAt(int points)
    {
        var level = 1;
        var most = Math.Max(1, maximumLevel());
        while (level < most && points >= threshold(level + 1)) level++;
        return level;
    }
}
