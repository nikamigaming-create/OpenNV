using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.Presentation.Rendering;

namespace OpenNV.Runtime.World.Cells;

/// <summary>The player in water: wading, swimming, holding their breath and drowning.</summary>
internal partial class RuntimeNativePlayer
{
    // Parts of a body's height: how deep the water is where the feet leave the ground, how shallow where they find it again, and how high the mouth is.
    private const float SwimsFrom = .75f, WadesAgain = .7f, Mouth = .9f;
    private const int EnduranceValue = 7, WaterBreathing = 53;
    private readonly FalloutBreath _breath = new();
    private readonly Dictionary<FalloutFormKey, float> _waterRads = [];
    private (float Level, FalloutFormKey Kind)? _inWater;
    private string? _waterError;

    /// <summary>What drowning takes, as a part of the player's whole health.</summary>
    internal Action<float>? Drown { get; set; }
    /// <summary>What is left of the breath, or null above the water.</summary>
    internal float? BreathLeft => _breath.Left;

    private void AdvanceWater(double delta)
    {
        try
        {
            var over = RuntimeNativeWater.Over(this, GlobalPosition, CollisionMask);
            _inWater = over is { } water && water.Level > GlobalPosition.Y ? water : null;
            var depth = _inWater is { } deep ? deep.Level - GlobalPosition.Y : 0;
            Activity.SetSwimming(_furniturePhase == 0 && depth >= UprightHeight * (Activity.Swimming ? WadesAgain : SwimsFrom));
            if (IsDefeated?.Invoke() == true || _combatActorValue is not { } value) return;
            var under = depth > UprightHeight * Mouth && value(WaterBreathing) <= 0;
            var lost = _breath.Advance(_presentationRecords!.NumericSettings, delta, under, value(EnduranceValue));
            if (lost > 0) Drown?.Invoke(lost);
            _waterError = null;
        }
        catch (Exception error) when (error is InvalidDataException or NotSupportedException or InvalidOperationException)
        {
            _inWater = null;
            Activity.SetSwimming(false);
            if (_waterError != error.Message) GD.PushError($"OPENNV_PLAYER_WATER_UNBOUND {error.Message}");
            _waterError = error.Message;
        }
    }

    private float RadiationInTheWater()
    {
        if (_inWater is not { } water) return 0;
        if (!_waterRads.TryGetValue(water.Kind, out var rads))
        {
            try { rads = FalloutWaterDrink.Of(_presentationRecords!, water.Kind).Rads; }
            catch (Exception error) when (error is InvalidDataException or NotSupportedException)
            {
                GD.PushError($"OPENNV_WATER_DRINK_UNBOUND water={water.Kind} {error.Message}");
            }
            _waterRads.Add(water.Kind, rads);
        }
        return rads <= 0 ? 0 : FalloutRadiationAround.Water(_presentationRecords!.NumericSettings, rads, Activity.Swimming);
    }

    // Swimmers go where they look, but no higher than their head out of the water. Seen from above there is nowhere to look, so they stay on top.
    private Vector3 SwimVelocity(Vector3 direction, Vector2 movement, Basis look, float speed, float delta, bool rises)
    {
        var pace = _presentationRecords!.NumericSettings.Float(Running ? "fMoveSwimRunBase" : "fMoveSwimWalkBase");
        var velocity = HexPresentation ? direction * speed * pace : (look.X * movement.X - look.Z * movement.Y) * speed * pace;
        if (rises || HexPresentation) velocity.Y = Math.Max(velocity.Y, PredictMovementSpeedMeters(false) * pace);
        if (_inWater is not { } water || delta <= 0) return velocity;
        var room = water.Level - UprightHeight * SwimsFrom - GlobalPosition.Y;
        velocity.Y = Math.Min(velocity.Y, Math.Max(room / delta, -1));
        return velocity;
    }
}
