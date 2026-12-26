using OpenNV.Runtime.SceneGraph;
using Godot;

namespace OpenNV.Runtime.World.Cells;

internal partial class RuntimeNativePlayer
{
    private Func<Vector3>? _dialogueViewTarget;
    private Vector3? _dialogueViewPoint;
    private float _dialogueTurnRadians;
    internal Vector3 ConversationLookPoint => HexWorldView && SpeakingBody is { } body &&
        IsInstanceValid(body) && body.IsInsideTree() && body.HeadTargetPoint is { } head ? head : _camera.GlobalPosition;
    internal object DialogueViewState => new
    {
        active = _dialogueViewTarget is not null,
        target = _dialogueViewPoint is { } point ? new[] { point.X, point.Y, point.Z } : null,
        projection = HexWorldView ? "overhead-speaker-and-player" : _xr is null ? "flat-speaker-focus;zoom-unbound" : "OpenXR-tracked",
    };

    internal Action AcquireDialogueView(Func<Vector3> target, float turnDegreesPerSecond = 0)
    {
        // A dialogue target never rotates or translates a tracked headset.
        if (_xr is not null) return () => { };
        if (_dialogueViewTarget is not null) throw new InvalidOperationException("Dialogue view already has an owner.");
        if (!float.IsFinite(turnDegreesPerSecond) || turnDegreesPerSecond < 0)
            throw new InvalidDataException("Dialogue turn speed is invalid.");
        _dialogueTurnRadians = Mathf.DegToRad(turnDegreesPerSecond);
        _dialogueViewTarget = target;
        try { PublishDialogueView(); }
        catch
        {
            _dialogueViewTarget = null;
            _dialogueViewPoint = null;
            throw;
        }
        var released = false;
        return () =>
        {
            if (released) return;
            released = true;
            _dialogueViewTarget = null;
            _dialogueViewPoint = null;
            if (!IsInstanceValid(this) || !IsInsideTree() || !IsInstanceValid(_camera)) return;
            if (_sourceCamera is { } source) ApplySourceCamera(source);
            else PublishThirdPersonCamera();
        };
    }

    private float ChooseConversationSide(float yaw, Vector3 center, float distance, float pitch, float panelOffset)
    {
        // Test the unobstructed segment between each body and the overhead
        // cut plane. The ceiling is absent from this projection, so testing
        // from the camera itself would always reject both angles indoors.
        if (!IsInsideTree()) return yaw;
        var space = GetWorld3D().DirectSpaceState;
        var offsets = new[] { 0f, .45f, -.45f, Mathf.Pi, Mathf.Pi - .45f, Mathf.Pi + .45f };
        var best = yaw;
        float bestScore = float.NegativeInfinity;
        using var ray = NativeRays.Between(Vector3.Zero, Vector3.Up, CollisionMask, SelfQueryBodies);
        ray.HitBackFaces = false;
        foreach (float offset in offsets)
        {
            float angle = yaw + offset;
            var basis = new Basis(Vector3.Up, angle) * new Basis(Vector3.Right, -pitch);
            var eye = center + (basis.Z - basis.Y * panelOffset) * distance;
            float score = -Math.Abs(offset) * .11f;
            foreach (var body in new[] { GlobalPosition, _talkPoint })
            {
                foreach (float height in new[] { .48f, 1.14f })
                {
                    var target = new Vector3(body.X, GlobalPosition.Y + height, body.Z);
                    var direction = (target - eye).Normalized();
                    ray.From = eye.Y > CutHeight && direction.Y < -.01f
                        ? eye + direction * ((CutHeight - eye.Y) / direction.Y) : eye;
                    ray.To = target;
                    using var hit = space.IntersectRay(ray);
                    if (!hit.TryGetValue("position", out var point) || point.AsVector3().DistanceSquaredTo(target) < .28f)
                        score += height > 1 ? 2 : 1;
                }
            }
            if (score <= bestScore) continue;
            best = angle;
            bestScore = score;
            if (score == 6) break;
        }
        return best;
    }

    internal void PublishDialogueView(double delta = 0)
    {
        if (_dialogueViewTarget is null || _xr is not null) return;
        var target = _dialogueViewTarget();
        if (HexWorldView)
        {
            if (!target.IsFinite()) throw new InvalidDataException("Speaker has no finite position.");
            _dialogueViewPoint = target;
            // An unsolicited greeting has no preceding activation turn. Keep
            // the overhead orbit independent from the avatar's body heading.
            if (delta > 0 && _dialogueTurnRadians > 0 && !FurnitureActive && _sourceCamera is null)
            {
                var toward = target - GlobalPosition;
                if (toward.X * toward.X + toward.Z * toward.Z > .00001f)
                {
                    var heading = Mathf.Atan2(-toward.X, -toward.Z);
                    var limit = _dialogueTurnRadians * (float)delta;
                    var yaw = Rotation.Y;
                    var remaining = Mathf.AngleDifference(yaw, heading);
                    if (Math.Abs(remaining) > .001f)
                        Rotation = new(0, yaw + Math.Clamp(remaining, -limit, limit), 0);
                }
            }
            return;
        }
        var direction = target - _camera.GlobalPosition;
        if (!target.IsFinite() || !direction.IsFinite() || direction.LengthSquared() <= .000001f ||
            direction.Normalized().Cross(Vector3.Up).LengthSquared() <= .000001f)
            throw new NotSupportedException("Dialogue focus has no finite nondegenerate source target.");
        // The ordinary player/furniture owner retains the camera origin and
        // projection. Only dialogue aim replaces the previous activation angle.
        _camera.LookAt(target, Vector3.Up);
        _dialogueViewPoint = target;
    }
}
