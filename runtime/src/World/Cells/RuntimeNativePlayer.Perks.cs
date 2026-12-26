using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;

namespace OpenNV.Runtime.World.Cells;

internal sealed partial class RuntimeNativePlayer
{
    /// <summary>What the player's perks make of a number, for a weapon and against somebody.</summary>
    internal float PerkValue(FalloutPerkPoint point, float value, FalloutFormKey? weapon = null, FalloutFormKey? other = null) =>
        _hitReferences is { } world && _presentationRecords is { } records ? world.Perks.Apply(point, value, records.RuntimeFormKey(0x14), weapon, other) : value;

    /// <summary>Whether the player is out in the open, and how much light falls there out of a hundred.</summary>
    internal Func<bool>? StandsOutdoors { get; set; }
    internal Func<float>? LightThere { get; set; }
    internal bool Outdoors => StandsOutdoors?.Invoke() ?? false;
    internal float LightOnPlayer => Math.Clamp(LightThere?.Invoke() ?? 25, 0, 100);
    internal FalloutPlayerInventory? Worn => _presentationInventory;
    internal float SneakSkill => _combatActorValue?.Invoke(42) ?? 0;
    internal bool RunsSilently => PerkValue(FalloutPerkPoint.IgnoreRunning, 0) > 0;

    /// <summary>Told when a run of aimed shots is over, with whoever the last of them was meant for.</summary>
    internal Action<FalloutFormKey>? AimedShotsDone { get; set; }

    internal FalloutExplosion Widened(FalloutExplosion explosion)
    {
        var radius = PerkValue(FalloutPerkPoint.BlastRadius, explosion.Radius);
        return radius == explosion.Radius ? explosion : explosion with { Radius = radius };
    }

    // Each shot already meant for a part of somebody steadies the next one at it.
    private IReadOnlyList<FalloutVatsSession.Target> Steadied(IReadOnlyList<FalloutVatsSession.Target> targets)
    {
        if (_vats is not { Queue.Count: > 0 } session || PerkValue(FalloutPerkPoint.ConcentratedFire, 0) <= 0) return targets;
        var each = FalloutGameSettingIntegers.Read(_presentationRecords!, "iVATSConcentratedFireBonus");
        return [.. targets.Select(target => target with
        { Chance = Math.Min(100, target.Chance + each * session.Queue.Count(attack => attack.Target.Reference == target.Reference && attack.Target.Part == target.Part)) })];
    }

    /// <summary>What the player holds and why it does not go off, for tools.</summary>
    internal string HandState => $"weapon={_firstPerson?.Weapon?.Form} drawn={_weaponHandling?.Drawn} fighting={SourceControls.Fighting} modal={_modalInput} moving={_movementEnabled} action={_weaponAction} shown={_presentationError} " +
        $"refused={_weaponActionError} prepared={_firePreparationError} trigger={_weaponTriggerHeld} furniture={_furniturePhase} camera={_sourceCamera is not null} tired={FatigueKnockoutActive} xr={_xr is not null}";

    /// <summary>Turns the player's eyes to a spot.</summary>
    internal void LookToward(Vector3 spot)
    {
        var way = spot - _camera.GlobalPosition;
        if (way.LengthSquared() < .0001f) return;
        Rotation = new(0, MathF.Atan2(-way.X, -way.Z), 0);
        _pitchRadians = Math.Clamp(MathF.Atan2(way.Y, new Vector2(way.X, way.Z).Length()), -_configuration.Player.VerticalLookLimitRadians, _configuration.Player.VerticalLookLimitRadians);
        if (_xr is null) _camera.Rotation = new(_pitchRadians, 0, 0);
    }
}
