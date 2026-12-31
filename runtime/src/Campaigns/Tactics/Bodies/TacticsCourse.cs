using OpenNV.Runtime.Campaigns.Tactics.Play;

namespace OpenNV.Runtime.Campaigns.Tactics.Bodies;

/// <summary>What a body is in the middle of: the posture it has or takes, the deed it does, and whether it is dead. It takes as long over everything as the painted one.</summary>
internal sealed class TacticsCourse(TacticsMotions motions)
{
    private const double Usual = .5, UsualChange = .4, UsualDeath = 1;

    private TacticsMotion? _motion;
    private double _elapsed;

    internal TacticsStance Stance { get; private set; }

    /// <summary>What it does. Somebody knocked down keeps lying until told to do something else.</summary>
    internal TacticsDeed? Deed { get; private set; }
    internal TacticsDeath? Death { get; private set; }

    /// <summary>How long the deed or the death takes, in seconds, and how much of it is done.</summary>
    internal double Length { get; private set; }
    internal double Share => Length <= 0 ? 1 : Math.Min(1, _elapsed / Length);

    /// <summary>What the game calls the movement it makes. Null while it only stands or goes.</summary>
    internal string? Motion => _motion?.Name;

    /// <summary>Takes another posture, and says how long that takes.</summary>
    internal double Take(TacticsStance stance, bool atOnce)
    {
        if (Death is not null || stance == Stance) return 0;
        var seconds = atOnce ? 0 : SecondsBetween(Stance, stance);
        Stance = stance;
        return seconds;
    }

    // Nobody goes straight from their feet onto their belly.
    private double SecondsBetween(TacticsStance from, TacticsStance to) => Math.Abs(from - to) > 1
        ? SecondsBetween(from, TacticsStance.Crouch) + SecondsBetween(TacticsStance.Crouch, to)
        : motions.Find($"{from}{to}")?.Seconds ?? UsualChange;

    /// <summary>Does something, whatever it did before, and says how long that takes. The dead do nothing.</summary>
    /// <param name="family">The kind of weapon in its hand.</param>
    internal double Do(TacticsDeed deed, string family)
    {
        if (Death is not null) return 0;
        Deed = deed;
        return Begin(motions.Find(TacticsMotionNames.Of(deed, Stance, family)), Usual);
    }

    internal double Die(TacticsDeath how, bool atOnce)
    {
        if (Death is not null) return 0;
        (Death, Deed) = (how, null);
        var seconds = Begin(motions.Find(TacticsMotionNames.Of(how, Stance)), UsualDeath);
        if (!atOnce) return seconds;
        _elapsed = Length;
        return 0;
    }

    /// <summary>Alive, upright and idle again.</summary>
    internal void Reset() => (Stance, Deed, Death, _motion, _elapsed, Length) = (TacticsStance.Stand, null, null, null, 0, 0);

    /// <summary>Lets time pass and tells what happens in it.</summary>
    internal void Advance(double seconds, Action<TacticsMoment> tell)
    {
        if (Deed is null && Death is null) return;
        var from = _elapsed;
        _elapsed += seconds;
        if (_motion is not null)
            foreach (var (at, what) in _motion.Moments)
                if (at >= from && at < _elapsed) tell(what);
        if (_elapsed >= Length && Deed is { } done && !Lasts(done)) (Deed, _motion) = (null, null);
    }

    private static bool Lasts(TacticsDeed deed) => deed is TacticsDeed.FallForward or TacticsDeed.FallBack;

    private double Begin(TacticsMotion? motion, double usual)
    {
        (_motion, _elapsed) = (motion, 0);
        return Length = motion?.Seconds ?? usual;
    }
}
