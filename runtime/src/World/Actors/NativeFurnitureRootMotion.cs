using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;

namespace OpenNV.Runtime.World.Actors;

/// <summary>Transfers authored furniture accumulation through the marker's approach frame.</summary>
internal sealed record NativeFurnitureRootMotion(Transform3D Anchor, Vector3 ReferenceRoot)
{
    internal static Transform3D Occupied(FalloutFormKey reference, Transform3D placement,
        FalloutFurnitureSeat seat, float units, Vector3 scale)
    {
        var offset = seat.Marker.Offset;
        return GamebryoPackagePlacement.FromFurnitureMarker(reference.ToString(), placement,
            GamebryoCoordinate.ConvertVector(new(offset.X, offset.Y, offset.Z)) * units,
            new Quaternion(Vector3.Up, -seat.Marker.Orientation / 1000f),
            GamebryoCoordinate.ConvertVector(new(seat.PlacementOffset[0], seat.PlacementOffset[1], seat.PlacementOffset[2])) * units,
            new Quaternion(Vector3.Up, -seat.HeadingDelta), scale).SourceTransform;
    }

    internal static NativeFurnitureRootMotion Enter(Transform3D occupied, float headingDelta, Vector3 terminalRoot)
        => Create(occupied, headingDelta, terminalRoot);

    internal static NativeFurnitureRootMotion Exit(Transform3D occupied, float headingDelta, Vector3 initialRoot)
        => Create(occupied, headingDelta, initialRoot);

    private static NativeFurnitureRootMotion Create(Transform3D occupied, float headingDelta, Vector3 referenceRoot)
    {
        if (!occupied.IsFinite() || occupied.Basis.Determinant() <= 0 ||
            !float.IsFinite(headingDelta) || !referenceRoot.IsFinite())
            throw new InvalidDataException("Furniture accumulation frame is invalid.");
        return new(new(occupied.Basis * new Basis(Vector3.Up, headingDelta), occupied.Origin), referenceRoot);
    }

    internal Transform3D Sample(Vector3 sourceRoot)
    {
        if (!sourceRoot.IsFinite()) throw new InvalidDataException("Furniture accumulation sample is not finite.");
        return new(Anchor.Basis, Anchor * (sourceRoot - ReferenceRoot));
    }
}
