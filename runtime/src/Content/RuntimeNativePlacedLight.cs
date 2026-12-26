using Godot;
using OpenNV.Runtime.Presentation.Rendering;
using OpenNV.Runtime.Formats.Gamebryo;

namespace OpenNV.Runtime.Content;

internal sealed partial class RuntimeNativePlacedLight : OmniLight3D
{
    // The hour changes the colour of a region so slowly that nobody sees steps of this length, in seconds.
    private const double ColorStep = .25;
    private static readonly HashSet<FalloutFormKey> NearBy = [];
    private Func<float[]>? _regionColor;
    private float[]? _lastColor;
    private double _untilColor;
    internal void ConfigureRegionColor(Func<float[]> color) => _regionColor = color;
    private FalloutLightFlicker? _flicker;
    private FalloutLightPulse? _pulse;
    private Transform3D _placement;
    private float _units, _sourceIntensity, _energyScale, _minimumEnergy;

    internal void ConfigureAnimation(FalloutPlacedLight source, float units, float movement,
        float energyScale, float minimumEnergy)
    {
        if (_flicker is not null || _pulse is not null) throw new InvalidOperationException("Placed-light animation is already bound.");
        // Either source flicker flag has precedence over both pulse flags.
        if ((source.AnimationFlags & FalloutLightFlicker.Flags) != 0)
            _flicker = new(source.AnimationFlags & FalloutLightFlicker.Flags, movement,
                static () => FalloutSharedUnsignedRandom.Process.NextBounded(uint.MaxValue));
        else _pulse = new(source.AnimationFlags, source.Intensity);
        _placement = Transform;
        _units = units;
        _sourceIntensity = source.Intensity;
        _energyScale = energyScale;
        _minimumEnergy = minimumEnergy;
        SetMeta("opennv_ligh_animation_flags", source.AnimationFlags);
        SetMeta("opennv_ligh_animation_owner", _flicker is not null ? "point-light-lifetime;shared-process-unsigned-rng" : "point-light-lifetime;source-frame-step;pulse-no-rng");
    }

    /// <summary>The reference that a lamp of the full world belongs to; nothing for one that stands in for it far off.</summary>
    internal FalloutFormKey? Reference { get; init; }
    /// <summary>A lamp of the full world has come, or is gone.</summary>
    internal static event Action<FalloutFormKey>? CameOrWent;
    internal static bool IsNear(FalloutFormKey reference) => NearBy.Contains(reference);

    public override void _EnterTree()
    {
        if (Reference is { } own && NearBy.Add(own)) CameOrWent?.Invoke(own);
    }

    public override void _ExitTree()
    {
        if (Reference is { } own && NearBy.Remove(own)) CameOrWent?.Invoke(own);
    }

    // Most lamps burn steadily, and a country has thousands of them.
    public override void _Ready() => SetProcess(_regionColor is not null || _flicker is not null || _pulse is not null);

    public override void _Process(double delta)
    {
        try
        {
            if (_flicker is not null)
            {
                var sample = _flicker.Advance(delta);
                var offset = GamebryoCoordinate.ConvertVector(new Vector3(sample.X, sample.Y, sample.Z)) * _units;
                Position = _placement.Origin + _placement.Basis * offset;
                LightEnergy = MathF.Max(_minimumEnergy, _sourceIntensity * sample.Intensity * _energyScale);
            }
            if (_pulse is not null)
                LightEnergy = MathF.Max(_minimumEnergy, _pulse.Advance(delta) * _energyScale);
            if (_regionColor is not null && (_untilColor -= delta) <= 0)
            {
                _untilColor = ColorStep;
                var color = _regionColor();
                if (_lastColor is null || !_lastColor.SequenceEqual(color))
                {
                    LightColor = RetailLighting.GodotLightColor(new(color[0], color[1], color[2]));
                    SetMeta("opennv_ligh_shader_rgb", color);
                    _lastColor = color;
                }
            }
        }
        catch (Exception error)
        {
            SetMeta("opennv_ligh_error", error.Message);
            SetProcess(false);
            GetTree().Paused = true;
            GD.PushError($"OPENNV_LIGHT_ANIMATION_UNBOUND {Name}: {error.Message}");
        }
    }
}
