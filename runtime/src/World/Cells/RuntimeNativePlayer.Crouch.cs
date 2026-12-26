using Godot;
using OpenNV.Runtime.World.Actors;

namespace OpenNV.Runtime.World.Cells;

/// <summary>Whoever sneaks is smaller: the view sinks and the body fits under what hangs low. Nobody stands up into a ceiling.</summary>
internal partial class RuntimeNativePlayer
{
    // The eye sinks by the share the original reckons with when others look out for a sneaker. How much the body gives way is our own measure.
    private const float CrouchedEye = .57f, CrouchedBody = .65f, SecondsDown = .25f;
    private NativeHumanoidMovementEnvelope? _upright;
    private float _sunk;

    internal bool Crouched => _upright is not null;
    private float UprightHeight => _upright?.OuterHeight ?? PhysicalHeight;
    private Vector3 EyeFromFeet
    {
        get
        {
            var eye = Vector3.Up * _configuration.Player.SpawnCenterHeightMeters + _configuration.Player.DesktopCameraOffsetMeters.Vector3();
            return eye with { Y = eye.Y * Mathf.Lerp(1, CrouchedEye, _sunk) };
        }
    }

    private void AdvanceCrouch(float delta)
    {
        var low = Activity.Sneaking && !Activity.Swimming && _furniturePhase == 0 && !ToddlerView;
        if (_sourceEnvelope is not null && low != Crouched && (low || RoomToStand())) Crouch(low);
        _sunk = Mathf.MoveToward(_sunk, Crouched ? 1 : 0, delta / SecondsDown);
    }

    private void Crouch(bool low)
    {
        if (low)
        {
            _upright = _sourceEnvelope;
            _sourceEnvelope = new(UnitsToMeters * _growthScale, CrouchedBody);
        }
        else
        {
            _sourceEnvelope = _upright;
            _upright = null;
        }
        _physicalShape.Shape = _sourceEnvelope!.CreateShape(_sourceScale);
        RetireSurvey();
    }

    // Only what the body gains by standing up needs to be free.
    private bool RoomToStand()
    {
        var gain = UprightHeight - PhysicalHeight;
        using var above = new CylinderShape3D { Radius = PhysicalRadius * .75f, Height = gain };
        using var query = new PhysicsShapeQueryParameters3D { Shape = above, Transform = new(Basis.Identity, GlobalPosition + Vector3.Up * (PhysicalHeight + gain / 2)), CollisionMask = CollisionMask, Exclude = SelfQueryBodies };
        return GetWorld3D().DirectSpaceState.IntersectShape(query, 1).Count == 0;
    }
}
