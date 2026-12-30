using Godot;

namespace OpenNV.Runtime.Formats.Gamebryo;

internal static partial class RuntimeNativeNifMeshBuilder
{
    private sealed partial class BuildState
    {
        private readonly Dictionary<int, FalloutNifMultiTargetTransformController> _managerTargets = [];

        private void ValidateNodeController(FalloutNifNode owner, Node3D node)
        {
            // Validate the entire original linked list before publishing any
            // controller. A dormant controller still owns its real suffix.
            var chain = FalloutNifNodeControllerChain.Read(_source, owner);
            foreach (var controller in chain) _ = Part("controller", controller.Block.Index, () => BindNodeController(owner, node, controller));
            if (chain.Count != 0)
                node.SetMeta("opennv_nif_node_controller_chain", chain.Select(value => value.Block.Index).ToArray());
        }

        private void BindNodeController(FalloutNifNode owner, Node3D node, FalloutNifObject controller)
        {
            {
                if (controller is FalloutNifBlendController blend)
                {
                    FalloutNifNodeControllerChain.RequireDormantBlend(_source, owner, blend);
                    node.SetMeta($"opennv_nif_blend_controller_{blend.Block.Index}", blend.Keys);
                    node.SetMeta("opennv_nif_blend_controller", blend.Block.Index);
                    node.SetMeta("opennv_nif_blend_controller_next", blend.Time.NextController);
                    node.SetMeta("opennv_nif_blend_controller_source_dormant", true);
                    return;
                }
                if (controller is FalloutNifVisibilityController visibility)
                {
                    if (visibility.Time.Flags == DormantManagerFlags &&
                        new FalloutNifBoolAnimation(_source, visibility.Interpolator).ConstantValue is { } constantVisible)
                    {
                        node.Visible = constantVisible;
                        node.SetMeta("opennv_nif_constant_visibility_controller", visibility.Block.Index);
                    }
                    else if (ExternalTransformTargets?.Contains(owner.Name) == true &&
                        (visibility.Time.Flags & 0x0040) != 0)
                    {
                        // The original range can include export preroll. The
                        // selected KF later supplies this node's external clock.
                        node.Visible = new FalloutNifBoolAnimation(_source, visibility.Interpolator)
                            .Sample((float)FalloutNifControllerClock.Resolve(visibility.Time, 0));
                        node.SetMeta("opennv_nif_external_visibility_controller", visibility.Block.Index);
                    }
                    else if ((visibility.Time.Flags & 0x20) == 0)
                        BuildDirectVisibilityController(visibility, node);
                    return;
                }
                if (controller is FalloutNifBoneLodController boneLod)
                {
                    ValidateBoneLodController(owner, node, boneLod);
                    return;
                }
                if (controller is FalloutNifTransformController direct)
                {
                    if (ExternalTransformTargets?.Contains(owner.Name) == true &&
                        (direct.Time.Flags & 0x0040) != 0)
                    {
                        node.SetMeta("opennv_nif_external_transform_controller", direct.Block.Index);
                        return;
                    }
                    if (TryPreserveConstantBindTransform(owner, node, direct) ||
                        TryApplyStaticTransformController(owner, node, direct) ||
                        TryBuildDirectTransformController(owner, node, direct))
                        return;
                    // Without a curve a controller moves nothing, whatever its clock says. The manager's clips drive the node instead.
                    if (direct.Interpolator != -1 && direct.Time.StopTime > direct.Time.StartTime)
                        throw new NotSupportedException(
                            $"NIF node {owner.Block.Index} has an unsupported direct transform controller " +
                            $"block={direct.Block.Index} next={direct.Time.NextController} " +
                            $"flags=0x{direct.Time.Flags:x4} frequency={direct.Time.Frequency:R} " +
                            $"phase={direct.Time.Phase:R} start={direct.Time.StartTime:R} " +
                            $"stop={direct.Time.StopTime:R} target={direct.Time.Target} " +
                            $"interpolator={direct.Interpolator}.");
                    node.SetMeta("opennv_nif_dormant_transform_controller", direct.Block.Index);
                    node.SetMeta("opennv_nif_dormant_transform_next", direct.Time.NextController);
                    return;
                }
                if (controller is FalloutNifControllerManager manager)
                {
                    ValidateNodeControllerManager(owner, node, manager);
                    return;
                }
                // A number kept for scripts to read (how far a glove is worn, say) moves nothing on the model.
                if (controller is FalloutNifFloatExtraDataController number)
                {
                    node.SetMeta($"opennv_nif_float_channel_{number.Block.Index}", number.Block.Index);
                    return;
                }
                // A manager's transform companion can follow another typed
                // controller. That intervening controller keeps its own owner;
                // only the resolved companion is consumed by the manager.
                if (controller is FalloutNifMultiTargetTransformController companion &&
                    _managerTargets.Values.Any(value => value.Block.Index == companion.Block.Index))
                    return;
                throw new NotSupportedException(
                    $"NIF node {owner.Block.Index} ({owner.Name}) controller {controller.Block.Index} " +
                    $"{controller.Block.TypeName} has no native node channel owner.");
            }
        }

        private void ValidateNodeControllerManager(FalloutNifNode owner, Node3D node, FalloutNifControllerManager manager)
        {
            // Its clips keep their own time; the manager's clock is never read.
            if (manager.Time.Target != owner.Block.Index ||
                manager.Sequences.Length == 0 ||
                manager.ObjectPalette == -1)
                throw new NotSupportedException(
                    $"NIF node {owner.Block.Index} ({owner.Name}) has an unsupported active controller manager contract: {manager}.");
            var chain = FalloutNifNodeControllerChain.Read(_source, owner);
            var suffix = chain.SkipWhile(value => value.Block.Index != manager.Block.Index).Skip(1)
                .TakeWhile(value => value is not FalloutNifControllerManager).ToArray();
            // The companion only reserves blend slots. A manager that moves no node has none.
            if (suffix.OfType<FalloutNifMultiTargetTransformController>().FirstOrDefault() is { } multi) _managerTargets.Add(manager.Block.Index, multi);
            if (_source.ReadObject(manager.ObjectPalette) is not FalloutNifDefaultAvObjectPalette palette ||
                palette.Objects.Length == 0)
                throw new NotSupportedException(
                    $"NIF controller manager {manager.Block.Index} has an unsupported object palette.");
            _controllerManagers.Add(manager);
            node.SetMeta("opennv_nif_dormant_controller_manager", manager.Block.Index);
        }
    }
}
