using Godot;
using static OpenNV.Runtime.Campaigns.Classic.Films.ClassicFilmLight;

namespace OpenNV.Runtime.Campaigns.Classic.Films;

/// <summary>The round port in her side, into which the rig puts its probe like a key and turns it.</summary>
internal sealed partial class ClassicTankerFilm
{
    /// <summary>When the probe stands before the port, when it goes in, and when it begins to turn, in seconds of the shot.</summary>
    private const float Before = 6.4f, Enters = 7.6f, Home = 8.8f, Turns = 9.6f, Turned = 12.8f;
    /// <summary>How far the probe's tip is from the middle of the port when it is first seen, when it waits, and when it is home.</summary>
    private const float Afar = 8.5f, Waits = 1.3f, Within = -.44f;

    private readonly SpotLight3D _lamp = Beam(new(-2.6f, 3.4f, 4.4f), new(.1f, -.1f, .3f), new Color("d6f5e6"), energy: 0, angle: 28, haze: .4f);
    private Node3D _probe = null!, _disc = null!;

    private void Porthole()
    {
        var air = Indoors(new Color("5f7a80"), .10f);
        var scene = Place(Side, air);
        var port = Stand(scene, "film_port", Vector3.Zero, turn: 0);
        (_probe, _disc) = (port.GetNode<Node3D>("probe"), port.GetNode<Node3D>("disc"));
        scene.AddChild(_lamp);
        // Rust glows where a work lamp far below reaches it.
        scene.AddChild(Beam(new(3.4f, -3.2f, 3), new(1.8f, -1.6f, 0), new Color("ff9a3c"), energy: 3.2f, angle: 34, haze: .2f));
        // From behind the camera, for the stripes of the probe.
        scene.AddChild(Beam(new(3.2f, 2.2f, 5.4f), new(.3f, 0, 1.6f), new Color("ffe2a8"), energy: 1.6f, angle: 24, haze: 0));
        scene.AddChild(Motes(new(.6f, .2f, 2), new(2, 1.4f, 1.4f)));
    }

    /// <summary>The probe comes out of the dark, waits, goes in with a jolt, and turns the lock with it.</summary>
    private void Join(float since)
    {
        _lamp.LightEnergy = since < 0 ? 0 : 2.2f + 5 * Mathf.SmoothStep(0, 1, (since - 3.6f) / 1.2f);
        var comes = Mathf.SmoothStep(0, 1, (since - 2.4f) / (Before - 2.4f));
        var enters = Mathf.SmoothStep(0, 1, (since - Enters) / (Home - Enters));
        var jolt = since < Home ? 0 : .012f * MathF.Exp(-(since - Home) * 5) * Mathf.Sin((since - Home) * 46);
        _probe.Position = new(0, jolt, Mathf.Lerp(Mathf.Lerp(Afar, Waits, comes), Within, enters));
        // The head fits at every third of a turn. It turns by one.
        var turn = Mathf.Tau / 3 * Mathf.SmoothStep(0, 1, (since - Turns) / (Turned - Turns));
        (_probe.Rotation, _disc.Rotation) = (new(0, 0, turn), new(0, 0, turn));
    }
}
