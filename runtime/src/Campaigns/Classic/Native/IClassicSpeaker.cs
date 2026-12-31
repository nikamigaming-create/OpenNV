using Godot;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>Somebody who talks, whatever body they have.</summary>
internal interface IClassicSpeaker
{
    /// <summary>What shows that this body is the one speaking: its face, its jaw, only its head, or nothing.</summary>
    string SpeaksWith { get; }
    Vector3 FacePosition { get; }
    /// <summary>Which way this body is turned in the world, level with the ground.</summary>
    Vector3 Facing { get; }
    /// <summary>What lights the portrait of this body.</summary>
    ClassicLamp[] Lamps { get; }
    ClassicFraming Framing => new();

    /// <summary>Keeps this body turned to whom it talks with for one more frame.</summary>
    void AttendTo(Vector3 target, double delta);
    /// <summary>The conversation is over, and the body goes back to what it did before.</summary>
    void TurnAway();
    void Feel(ClassicMood mood);
    /// <summary>How far a line of this length has been said, or nothing once it is over.</summary>
    void Say(double? seconds, double length);
    void Shape(ClassicMouth mouth);
}

/// <summary>A rig with the readable source performances of a classic dialogue head.</summary>
internal interface IClassicPortraitActor : IClassicSpeaker
{
    void BeginPortrait(Vector3 from, float size, ClassicFraming camera);
    void EndPortrait();
    ClassicPortraitStep PortraitStep { get; set; }
    ClassicMood PortraitMood { get; }
    int? MouthPicture { get; set; }
    Vector3 PortraitTravel => Vector3.Zero;
}
