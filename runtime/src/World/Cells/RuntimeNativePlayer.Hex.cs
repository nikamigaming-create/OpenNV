using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Fallout1;

namespace OpenNV.Runtime.World.Cells;

internal partial class RuntimeNativePlayer
{
    internal bool HexPresentation { get; init; }
    private Camera3D? _hexCamera;
    private readonly MeshInstance3D[] _hexRings = new MeshInstance3D[7];
    private Vector3? _hexTarget;
    private float _hexDistance = 7;
    private bool _hexSuspended;
    private float _hexBestDistance;
    private float _hexStalled;
    internal bool HexViewActive => HexPresentation && !_hexSuspended && _xr is null && _movementEnabled &&
        SourceControls.PointOfView && _sourceCamera is null && _furniturePhase == 0 && !_modalInput &&
        !VatsMenuActive && !VatsExecuting && !FatigueOwnsPose && !_aiming && IsDefeated?.Invoke() != true;

    // A world-aligned one-metre lattice. These are input targets only. The live
    // capsule, slope, streaming and step owners decide where the player arrives.
    private static Vector3 HexOffset(int side) =>
        Vector3.Forward.Rotated(Vector3.Up, side * Mathf.Tau / 6) * Fo1HexMath.FlatToFlatMeters;

    private float HorizontalDistance(Vector3 target) =>
        new Vector2(target.X - GlobalPosition.X, target.Z - GlobalPosition.Z).Length();

    private Vector2? _hexClick;
    private bool _hexPointerVisible;

    // A click selects one of the visible neighbours. Aiming or suspending the
    // overhead view returns the pointer and trigger to the ordinary eye.
    private bool HexPointerInput(InputEvent input)
    {
        if (!HexViewActive || input is not InputEventMouseButton { ButtonIndex: MouseButton.Left } mouse ||
            _weaponTriggerHeld || _hexCamera?.Current != true)
            return false;
        if (mouse.Pressed && _hexTarget is null) _hexClick = mouse.Position;
        return true;
    }

    private Vector3? PickHexNeighbour(Vector2 pointer)
    {
        if (_hexCamera?.Current != true) return null;
        var origin = _hexCamera.ProjectRayOrigin(pointer);
        var direction = _hexCamera.ProjectRayNormal(pointer);
        using var query = PhysicsRayQueryParameters3D.Create(origin, origin + direction * (_hexDistance + 4), CollisionMask);
        query.Exclude = SelfQueryBodies;
        using var hit = GetWorld3D().DirectSpaceState.IntersectRay(query);
        if (!hit.TryGetValue("position", out var point) || hit["normal"].AsVector3().Y < Mathf.Cos(FloorMaxAngle))
            return null;
        for (var i = 1; i < _hexRings.Length; i++)
        {
            var ring = _hexRings[i];
            if (!ring.Visible) continue;
            var local = ring.ToLocal(point.AsVector3());
            // Flat-top regular hexagon, including the sloping outside edges.
            var z = Math.Abs(local.Z);
            if (Math.Abs(local.Y) <= 0.08f && z <= Fo1HexMath.FlatToFlatMeters * 0.5f &&
                Math.Abs(local.X) * Mathf.Sqrt(3) + z <= Fo1HexMath.FlatToFlatMeters)
                return GlobalPosition + HexOffset(i - 1);
        }
        return null;
    }

    private Vector3 HexDirection(Vector3 input, bool allowed, float delta)
    {
        var click = _hexClick;
        _hexClick = null;
        if (!allowed || !HexViewActive || !IsOnFloor())
        {
            _hexTarget = null;
            return allowed ? input : Vector3.Zero;
        }
        if (_hexTarget is { } previous)
        {
            var remaining = HorizontalDistance(previous);
            if (remaining < _hexBestDistance - 0.001f)
            {
                _hexBestDistance = remaining;
                _hexStalled = 0;
            }
            else _hexStalled += delta;
            if (remaining <= 0.01f || remaining > 1.1f || _hexStalled > 0.25f || !CollisionResident)
                _hexTarget = null;
        }
        if (_hexTarget is null)
        {
            if (input != Vector3.Zero)
            {
                var sector = Mathf.RoundToInt(Mathf.Atan2(-input.X, -input.Z) * 6 / Mathf.Tau);
                _hexTarget = GlobalPosition + HexOffset(sector);
            }
            else if (click is { } pointer) _hexTarget = PickHexNeighbour(pointer);
            _hexBestDistance = Fo1HexMath.FlatToFlatMeters;
            _hexStalled = 0;
        }
        if (_hexTarget is not { } target) return Vector3.Zero;
        var direction = target - GlobalPosition;
        direction.Y = 0;
        return direction.Normalized();
    }

    internal void UpdateHexView()
    {
        if (!HexViewActive)
        {
            _hexTarget = null;
            _hexClick = null;
            if (_hexPointerVisible && !_modalInput && !VatsMenuActive && _movementEnabled && _sourceCamera is null)
            {
                if (DisplayServer.GetName() != "headless") Input.MouseMode = Input.MouseModeEnum.Captured;
                _hexPointerVisible = false;
            }
            if (_hexCamera is not null)
            {
                if (_hexCamera.Current) _camera.MakeCurrent();
                foreach (var ring in _hexRings) ring.Visible = false;
            }
            return;
        }
        if (DisplayServer.GetName() != "headless" && Input.MouseMode != Input.MouseModeEnum.Visible)
            Input.MouseMode = Input.MouseModeEnum.Visible;
        _hexPointerVisible = true;
        if (_hexCamera is null)
        {
            _hexCamera = new Camera3D
            {
                Name = "HexCamera",
                Fov = 52,
                Far = _camera.Far,
                Near = _camera.Near,
                CullMask = _selfCameraSourceMask
            };
            AddChild(_hexCamera);
            var mesh = ClassicHexBlockout.HexRing(0.98f, 0.94f);
            var material = new StandardMaterial3D
            {
                AlbedoColor = new Color(0.55f, 1, 0.68f, 0.62f),
                Transparency = BaseMaterial3D.TransparencyEnum.Alpha,
                ShadingMode = BaseMaterial3D.ShadingModeEnum.Unshaded,
                CullMode = BaseMaterial3D.CullModeEnum.Disabled
            };
            for (var i = 0; i < _hexRings.Length; i++)
            {
                var ring = new MeshInstance3D
                {
                    Mesh = mesh,
                    MaterialOverride = material,
                    TopLevel = true,
                    CastShadow = GeometryInstance3D.ShadowCastingSetting.Off
                };
                AddChild(ring);
                _hexRings[i] = ring;
            }
        }
        // Keep gameplay aiming, sound and interaction range at the normal eye.
        var pivot = GlobalPosition + Vector3.Up * PhysicalCenterHeight;
        var basis = GlobalBasis.Orthonormalized() * new Basis(Vector3.Right, -0.92f);
        var distance = _hexDistance;
        using var query = PhysicsRayQueryParameters3D.Create(pivot, pivot + basis.Z * distance, CollisionMask);
        query.Exclude = SelfQueryBodies;
        var space = GetWorld3D().DirectSpaceState;
        using var hit = space.IntersectRay(query);
        if (hit.TryGetValue("position", out var point))
            distance = Math.Max(0, pivot.DistanceTo(point.AsVector3()) - 0.15f);
        _hexCamera.GlobalTransform = new(basis, pivot + basis.Z * distance);
        if (_camera.Current) _hexCamera.MakeCurrent();
        var center = _hexTarget ?? GlobalPosition;
        for (var i = 0; i < _hexRings.Length; i++)
        {
            var ring = _hexRings[i];
            var position = center + (i == 0 ? Vector3.Zero : HexOffset(i - 1));
            query.From = position + Vector3.Up * PhysicalStepHeight;
            query.To = position - Vector3.Up * (PhysicalStepHeight + FloorSnapLength);
            using var floor = space.IntersectRay(query);
            ring.Visible = floor.TryGetValue("position", out var surface) &&
                floor["normal"].AsVector3().Y >= Mathf.Cos(FloorMaxAngle);
            if (ring.Visible)
            {
                var normal = floor["normal"].AsVector3();
                ring.GlobalTransform = new(new Basis(new Quaternion(Vector3.Up, normal)), surface.AsVector3() + normal * 0.018f);
            }
        }
    }
}
