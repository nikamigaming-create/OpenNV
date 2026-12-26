using Godot;

namespace OpenNV.Runtime.Campaigns.Tactics;

/// <summary>The lamps of a mission. Those that flicker or pulse go on doing so.</summary>
internal sealed partial class TacticsLamps : Node3D
{
    // Lamps hang or stand a little above the ground they are placed on, or they would light nothing but it.
    private const float AboveGround = 1.2f;
    // Farther away a lamp fades out, because a mission may have some hundreds of them.
    private const float SeenFrom = 45, FadesOver = 15;

    private readonly List<(OmniLight3D Light, TacticsLamp Lamp, float Usual)> _restless = [];
    private double _seconds;

    internal TacticsLamps(IEnumerable<TacticsLamp> lamps)
    {
        Name = "Lamps";
        foreach (var lamp in lamps)
        {
            var strongest = Math.Max(lamp.Colour.R, Math.Max(lamp.Colour.G, lamp.Colour.B));
            if (strongest <= 0 || lamp.Radius <= 0) continue;
            var light = new OmniLight3D
            {
                Position = lamp.Place + Vector3.Up * AboveGround,
                LightColor = lamp.Colour / strongest,
                LightEnergy = strongest,
                OmniRange = lamp.Radius,
                DistanceFadeEnabled = true,
                DistanceFadeBegin = SeenFrom,
                DistanceFadeLength = FadesOver,
            };
            AddChild(light);
            if (lamp.Beat.Length > 1) _restless.Add((light, lamp, strongest));
            else light.LightEnergy *= lamp.Strength(0);
        }
        SetProcess(_restless.Count > 0);
    }

    public override void _Process(double delta)
    {
        _seconds += delta;
        foreach (var (light, lamp, usual) in _restless) light.LightEnergy = usual * lamp.Strength(_seconds);
    }
}
