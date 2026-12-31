using Godot;

namespace OpenNV.Runtime.Presentation.OpenXR;

// A shared admission test for spatial batches. The renderer still performs
// its exact per-eye cull. The mono display window is never used for an XR eye.
internal readonly record struct NativeXrFrustum(NativeXrFrustum.Eye Left, NativeXrFrustum.Eye Right)
{
    internal readonly record struct Eye
    {
        internal Vector3 Position { get; }
        private readonly Vector4 _left, _right, _bottom, _top, _near, _far;

        internal Eye(Transform3D pose, Projection projection, float near, float far)
        {
            if (!pose.IsFinite() || !projection.X.IsFinite() || !projection.Y.IsFinite() ||
                !projection.Z.IsFinite() || !projection.W.IsFinite() || !(near > 0 && far > near) ||
                MathF.Abs(projection.Determinant()) < 1e-10f)
                throw new InvalidDataException("Invalid OpenXR eye projection.");
            Position = pose.Origin;
            var clip = projection * new Projection(pose.AffineInverse());
            // World-space clip inequalities, retaining asymmetric principal
            // points and canted display rotations. Depth uses the camera's
            // actual distances independently of the GPU depth convention.
            var rows = new Projection(new(clip.X.X, clip.Y.X, clip.Z.X, clip.W.X),
                new(clip.X.Y, clip.Y.Y, clip.Z.Y, clip.W.Y), new(clip.X.Z, clip.Y.Z, clip.Z.Z, clip.W.Z),
                new(clip.X.W, clip.Y.W, clip.Z.W, clip.W.W));
            _left = rows.W + rows.X;
            _right = rows.W - rows.X;
            _bottom = rows.W + rows.Y;
            _top = rows.W - rows.Y;
            var forward = -pose.Basis.Z.Normalized();
            _near = new(forward.X, forward.Y, forward.Z, -forward.Dot(Position) - near);
            _far = new(-forward.X, -forward.Y, -forward.Z, forward.Dot(Position) + far);
        }

        private static bool Inside(Vector4 plane, Vector3 center, Vector3 radius) =>
            plane.X * center.X + plane.Y * center.Y + plane.Z * center.Z + plane.W +
            MathF.Abs(plane.X) * radius.X + MathF.Abs(plane.Y) * radius.Y + MathF.Abs(plane.Z) * radius.Z >= 0;

        internal bool Admits(Vector3 center, Vector3 radius, float range) =>
            Position.DistanceSquaredTo(center) <= Mathf.Pow(range + radius.Length(), 2) &&
            Inside(_near, center, radius) && Inside(_far, center, radius) &&
            Inside(_left, center, radius) && Inside(_right, center, radius) &&
            Inside(_bottom, center, radius) && Inside(_top, center, radius);
    }

    internal bool Admits(Vector3 center, Vector3 radius, float range) =>
        Left.Admits(center, radius, range) || Right.Admits(center, radius, range);

    internal static NativeXrFrustum Read(XRCamera3D camera)
    {
        var xr = XRServer.PrimaryInterface;
        if (camera.GetParent() is not XROrigin3D { Current: true } ||
            xr is null || !xr.IsInitialized() || xr.GetViewCount() != 2)
            throw new InvalidOperationException("No active stereo view family at the tracked camera.");
        var target = xr.GetRenderTargetSize();
        if (target.X <= 0 || target.Y <= 0)
            throw new InvalidOperationException("The runtime has no stereo render extent.");
        using var tracker = camera.Tracker;
        var offsets = xr.GetCameraOffsets(tracker);
        var projections = xr.GetCameraProjections(tracker, target.Aspect(), camera.Near, camera.Far);
        if (offsets.Count != 2 || projections.Count != 2)
            throw new InvalidOperationException("The active tracker did not publish two eye offsets and projections.");
        var head = camera.GlobalTransform;
        Eye ReadEye(int index) => new(head * offsets[index], projections[index], camera.Near, camera.Far);
        return new(ReadEye(0), ReadEye(1));
    }
}
