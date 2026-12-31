using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Tactics.Play;

namespace OpenNV.Runtime.Campaigns.Tactics.Bodies;

/// <summary>
/// The body of somebody in a mission, for whoever moves them: from above, at eye level or in a headset. It stands on its own origin and
/// looks along -Z. Where it is and which way it goes is not its business, but everything it does with itself is.
/// </summary>
internal interface ITacticsBody : IClassicSpeaker
{
    Node3D Node { get; }

    /// <summary>What nobody has made a model of yet, in words. Null for a body that is all there.</summary>
    string? Missing { get; }

    TacticsStance Stance { get; }

    /// <summary>Whether it is in the middle of a deed, a fall or a change of posture that has to be seen to its end.</summary>
    bool IsBusy { get; }

    /// <summary>From where its shots leave.</summary>
    Vector3 Muzzle { get; }

    /// <summary>A foot comes down, a shot leaves, a blow lands.</summary>
    event Action<TacticsMoment>? Moment;

    /// <summary>Shows the body as it is now.</summary>
    /// <param name="facing">Which way it looks.</param>
    /// <param name="metresPerSecond">How fast somebody moves it.</param>
    void Publish(Vector3 facing, float metresPerSecond, double delta);

    /// <summary>Time goes by for a body that nobody can see.</summary>
    void Wait(double delta);

    /// <summary>Takes another posture, and says how many seconds that takes.</summary>
    double Take(TacticsStance stance, bool atOnce = false);

    /// <summary>Does something, and says how many seconds that takes.</summary>
    double Do(TacticsDeed deed);

    /// <summary>Puts something into its hands. Null empties them.</summary>
    void Hold(TacticsGear? gear);

    /// <summary>Puts armour on. Null takes it off. This takes longer than one picture.</summary>
    void Wear(TacticsGear? armour);

    /// <summary>Falls dead, and says how many seconds that takes.</summary>
    double Die(TacticsDeath how, bool atOnce = false);

    /// <summary>Alive, upright and idle again.</summary>
    void Reset();
}
