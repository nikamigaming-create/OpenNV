namespace OpenNV.Runtime.Formats.Gamebryo;

internal sealed partial class FalloutNifFile
{
    internal FalloutNifRagdollConstraint ReadRagdollConstraint(int blockIndex)
    {
        var source = ReadObject(blockIndex);
        // A plain hinge (a turret's neck) turns freely about its one axis and gives no other way.
        if (source is FalloutNifHingeConstraint hinge)
            return new(hinge.Header, hinge.AxisA, hinge.PerpendicularA1, hinge.PerpendicularA2, hinge.PivotA,
                hinge.AxisB, hinge.PerpendicularB1, hinge.PerpendicularB2, hinge.PivotB,
                0, 0, 0, hinge.Minimum ?? -MathF.PI, hinge.Maximum ?? MathF.PI, hinge.Friction, 1)
            { VectorPadding = hinge.VectorPadding };
        var declaration = source as FalloutNifRagdollConstraint ??
            throw new NotSupportedException("Wrapped actor constraint is not a limited hinge or ragdoll joint.");
        if (declaration.Motor is not FalloutNifPositionConstraintMotor) RequireNativeMotor(declaration);
        return declaration;
    }
}
