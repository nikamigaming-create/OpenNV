using Godot;
using OpenNV.Runtime.World.Actors;
using OpenNV.Runtime.Presentation.Ui;

namespace OpenNV.Runtime.World.Cells;

internal sealed record NativeHexAction(Node3D Root, NativeHudTarget Prompt, bool Hostile, bool OpenDoor = false)
{
    internal bool Present => GodotObject.IsInstanceValid(Root) && Root.IsInsideTree() &&
        !Root.IsQueuedForDeletion() && Root.IsVisibleInTree();
}

internal partial class RuntimeNativePlayer
{
    internal Func<Node, NativeHexAction?>? HexAction { get; set; }
    internal RuntimeNativeNpc? SpeakingBody => _furniturePhase >= 2 ? _furnitureBody : _thirdPerson?.Actor;
    internal float HexReach => _configuration.Player.ActivationDistanceMeters;
    internal bool FaceHexTarget(Vector3 point, bool turnOnly = false)
    {
        if (!HexViewActive || !SourceControls.Looking) return false;
        var direction = point - ActivationOrigin;
        var range = direction.Length();
        if (!float.IsFinite(range) || range < .001f) return false;
        if (direction.X * direction.X + direction.Z * direction.Z > .00001f)
            Rotation = new(0, Mathf.Atan2(-direction.X, -direction.Z), 0);
        if (!turnOnly)
        {
            var limit = _configuration.Player.VerticalLookLimitRadians;
            _pitchRadians = Math.Clamp(Mathf.Asin(Math.Clamp(direction.Y / range, -1, 1)), -limit, limit);
        }
        PublishThirdPersonCamera();
        return true;
    }

    internal bool ActivateHexTarget(NativeHexAction selected, Vector3 point)
    {
        if (!HexViewActive || !selected.Present || !HexCanActivate || !FaceHexTarget(point)) return false;
        if (selected.Hostile)
        {
            if (!HexCanTarget) return false;
            // The player still chooses body part and confirms the attack.
            OpenVats();
            return VatsMenuActive;
        }
        // Re-run the exact same eye-level trace as an activate keypress. A
        // moving NPC, closed door or different collider must never be used
        // instead of the selected reference.
        var collider = ActivationObject();
        if (collider is null || HexAction?.Invoke(collider) is not { } live ||
            live.Root != selected.Root || live.Hostile) return false;
        return ActivateReference?.Invoke(collider) == true;
    }
}
