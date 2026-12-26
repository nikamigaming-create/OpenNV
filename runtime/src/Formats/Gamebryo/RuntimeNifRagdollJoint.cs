using Godot;

namespace OpenNV.Runtime.Formats.Gamebryo;

/// <summary>Two loose bodies of one model held at a point, free to turn inside the cone, plane and twist limits of their record.</summary>
internal sealed partial class RuntimeNifRagdollJoint : Node
{
    private PhysicsBody3D _first = null!, _second = null!;
    private FalloutNifRagdollConstraint _source = null!;
    private float _units;
    private Rid _joint;

    internal void Configure(FalloutNifRagdollConstraint source, PhysicsBody3D first, PhysicsBody3D second, float unitsToMetres)
    {
        Name = $"NifRagdollJoint{source.Header.Block.Index}";
        _source = source;
        _first = first;
        _second = second;
        _units = unitsToMetres;
        SetMeta("opennv_nif_constraint", source.Header.Block.Index);
    }

    private Transform3D Frame(PhysicsBody3D body, FalloutNifVector3 twist, FalloutNifVector3 plane, FalloutNifVector3 pivot)
    {
        static Vector3 Convert(FalloutNifVector3 value) => GamebryoCoordinate.ConvertVector(new(value.X, value.Y, value.Z));
        var x = Convert(twist).Normalized();
        var y = Convert(plane);
        y = (y - x * x.Dot(y)).Normalized();
        return new(new Basis(x, y, x.Cross(y)), Convert(pivot) * (7 * _units * body.GlobalBasis.Scale.X));
    }

    public override void _Ready()
    {
        _joint = PhysicsServer3D.JointCreate();
        PhysicsServer3D.JointMakeGeneric6Dof(_joint, _first.GetRid(), Frame(_first, _source.TwistA, _source.PlaneA, _source.PivotA),
            _second.GetRid(), Frame(_second, _source.TwistB, _source.PlaneB, _source.PivotB));
        PhysicsServer3D.JointDisableCollisionsBetweenBodies(_joint, true);
        for (var axis = 0; axis < 3; axis++)
        {
            var index = (Vector3.Axis)axis;
            PhysicsServer3D.Generic6DofJointSetFlag(_joint, index, PhysicsServer3D.G6DofJointAxisFlag.EnableLinearLimit, true);
            PhysicsServer3D.Generic6DofJointSetParam(_joint, index, PhysicsServer3D.G6DofJointAxisParam.LinearLowerLimit, 0);
            PhysicsServer3D.Generic6DofJointSetParam(_joint, index, PhysicsServer3D.G6DofJointAxisParam.LinearUpperLimit, 0);
            PhysicsServer3D.Generic6DofJointSetFlag(_joint, index, PhysicsServer3D.G6DofJointAxisFlag.EnableAngularLimit, true);
            PhysicsServer3D.Generic6DofJointSetParam(_joint, index, PhysicsServer3D.G6DofJointAxisParam.AngularLowerLimit,
                axis == 0 ? _source.TwistMinimum : axis == 1 ? _source.PlaneMinimum : -_source.Cone);
            PhysicsServer3D.Generic6DofJointSetParam(_joint, index, PhysicsServer3D.G6DofJointAxisParam.AngularUpperLimit,
                axis == 0 ? _source.TwistMaximum : axis == 1 ? _source.PlaneMaximum : _source.Cone);
        }
    }

    public override void _ExitTree()
    {
        if (_joint.IsValid) PhysicsServer3D.FreeRid(_joint);
        _joint = default;
        RequestReady();
    }
}
