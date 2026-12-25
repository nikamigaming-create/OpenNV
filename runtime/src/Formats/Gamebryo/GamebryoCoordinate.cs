using Godot;

namespace OpenNV.Runtime.Formats.Gamebryo;

internal static class GamebryoCoordinate
{
    internal const int SpatialDimensions = 3;

    internal static Vector3 ConvertVector(Vector3 source) =>
        new(source.X, source.Z, -source.Y);

    internal static Vector3 ReferenceEuler(Basis godot)
    {
        var axes = new Basis(Vector3.Right, Vector3.Forward, Vector3.Up);
        var source = axes.Transposed() * godot.Orthonormalized() * axes;
        var result = -source.GetEuler(EulerOrder.Xyz);
        if (!result.IsFinite()) throw new InvalidDataException("Player reference rotation is not finite.");
        return result;
    }

    internal static Basis ConvertReferenceEuler(Vector3 sourceRadians, float scale)
    {
        if (!sourceRadians.IsFinite() || !float.IsFinite(scale) || scale <= 0.0f)
            throw new InvalidOperationException("Gamebryo reference transform must be finite and positive.");
        var x = new Basis(Vector3.Right, -sourceRadians.X);
        var y = new Basis(Vector3.Up, -sourceRadians.Y);
        var z = new Basis(Vector3.Back, -sourceRadians.Z);
        // Placed-reference angles are clockwise XYZ, independent of the NIF
        // serialization convention. The column-vector transform is Rx * Ry * Rz;
        // changing only Z's sign works for upright props but tilts road pieces
        // and other references with mixed rotations away from their source join.
        var source = x * y * z;
        return ConvertBasis(
            [source.X.X, source.Y.X, source.Z.X,
             source.X.Y, source.Y.Y, source.Z.Y,
             source.X.Z, source.Y.Z, source.Z.Z],
            scale,
            "reference Euler transform");
    }

    internal static Basis ConvertCameraBasis(
        IReadOnlyList<float> gameRowMajor,
        string label)
    {
        RequireRotation(gameRowMajor, label);
        var forward = ConvertVector(new Vector3(
            gameRowMajor[0], gameRowMajor[SpatialDimensions],
            gameRowMajor[SpatialDimensions * 2]));
        var up = ConvertVector(new Vector3(
            gameRowMajor[1], gameRowMajor[SpatialDimensions + 1],
            gameRowMajor[SpatialDimensions * 2 + 1]));
        var right = ConvertVector(new Vector3(
            gameRowMajor[2], gameRowMajor[SpatialDimensions + 2],
            gameRowMajor[SpatialDimensions * 2 + 2]));
        // NiCamera local columns are Forward/Up/Right. Godot Camera3D local
        // columns are Right/Up/Back because it looks down -Z.
        return new Basis(right, up, -forward);
    }

    internal static Basis ConvertBasis(
        IReadOnlyList<float> gameRowMajor,
        float scale,
        string label)
    {
        RequireRotation(gameRowMajor, label);
        // The curve of something shrinking to nothing swings a hair past it.
        if (!float.IsFinite(scale) || scale < -.05f)
            throw new InvalidOperationException($"Gamebryo {label} has invalid scale {scale}.");
        // Effects start from nothing at all or shrink to it. A speck too small to see keeps the transform usable.
        if (scale <= 0) scale = 1e-5f;

        // Runtime NiTransform world/local composition is parent * child: the
        // observed matrix is already a column-vector transform. The NIF file
        // exporter has a separate row-vector serialization boundary and
        // performs its transpose there.
        // Godot's axes are the game's X, Z and turned Y, so its columns are those of the game in that order.
        Vector3 Column(int column) => ConvertVector(new(gameRowMajor[column], gameRowMajor[SpatialDimensions + column], gameRowMajor[SpatialDimensions * 2 + column]));
        return new Basis(Column(0) * scale, Column(2) * scale, -Column(1) * scale);
    }

    // Every moving part of the world comes through here in every frame.
    private static void RequireRotation(IReadOnlyList<float> gameRowMajor, string label)
    {
        var sound = gameRowMajor.Count == SpatialDimensions * SpatialDimensions;
        for (var index = 0; sound && index < gameRowMajor.Count; index++) sound = float.IsFinite(gameRowMajor[index]);
        if (!sound) throw new InvalidOperationException($"Gamebryo {label} must contain nine finite row-major values.");
    }
}
