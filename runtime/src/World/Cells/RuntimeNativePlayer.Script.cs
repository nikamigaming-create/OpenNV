using Godot;
using OpenNV.Runtime.Gameplay.State;

namespace OpenNV.Runtime.World.Cells;

// What scripts ask of the player's own body, and do to it.
internal partial class RuntimeNativePlayer
{
    internal Node? GrabbedNode => GodotObject.IsInstanceValid(_grabbedBody) ? _grabbedBody : null;

    // As for everybody else: attacking is 2, reloading 9, nothing -1.
    internal int ScriptAnimationAction => _weaponAction is not { } action ? -1 : action.StartsWith("reload", StringComparison.OrdinalIgnoreCase) ? 9 :
        action.StartsWith("attack", StringComparison.OrdinalIgnoreCase) ? 2 : -1;

    /// <summary>Whether the blow being dealt is a heavy one.</summary>
    internal bool StrikesHeavily => _weaponAction?.Contains("power", StringComparison.OrdinalIgnoreCase) == true;

    /// <summary>Puts the light of the Pip-Boy on or out, or changes it over, where the player wears one.</summary>
    internal void SetPipBoyLight(bool? on)
    {
        if (_pipBoyLightSource is null || !PipBoyLightAvailable || on == _pipBoyLight.Enabled) return;
        _pipBoyLight.Restore(new(!_pipBoyLight.Enabled, ""), "");
    }

    /// <summary>Whether the player is seen from outside.</summary>
    internal bool ThirdPersonActive => _thirdPersonMode;

    /// <summary>Whether every control asked about, one bit each, has been taken away: moving, the Pip-Boy, fighting, looking, looking over the shoulder, talking, sneaking.</summary>
    internal bool ControlsDisabled(int asked)
    {
        var state = SourceControls;
        bool[] on = [state.Movement, state.PipBoy, state.Fighting, state.PointOfView, state.Looking, state.RolloverText, state.Sneaking];
        for (var index = 0; index < on.Length; index++) if ((asked & 1 << index) != 0 && on[index]) return false;
        return true;
    }

    /// <summary>Throws the player back from a point.</summary>
    internal void ShoveAway(Vector3 from, float force)
    {
        if (!float.IsFinite(force) || force < 0) throw new InvalidDataException("A shove has no force.");
        if (IsDefeated?.Invoke() == true || _knockbackNotPushable || force == 0) return;
        const float Seconds = .5f;
        var way = GlobalPosition - from;
        way = (way with { Y = Math.Max(way.Y, .2f) }).Normalized();
        // The velocity fades away over its half second, so the push covers a quarter of what it starts at.
        var rate = way * (Math.Min(force, 20) / Seconds);
        _hitKnockback = new FalloutHitKnockback(rate.X, rate.Y, rate.Z, Seconds);
    }
}
