using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;

namespace OpenNV.Runtime.World.Actors;

internal partial class RuntimeNativeNpc
{
    /// <summary>The person's body, on whatever thread asks for it. It has no behaviour yet.</summary>
    internal static RuntimeNativeNpc Build(FalloutNpcPreparedGeometry prepared, RuntimeLiveContentSource source, float units,
        Func<FalloutNpcAppearance, FalloutNpcAppearancePart, FalloutNifFile, FalloutNifGeometry, Material?>? materialOwner)
    {
        var appearance = prepared.Appearance;
        var actor = new RuntimeNativeNpc
        {
            Name = appearance.Reference is { } reference ? $"Reference_{reference}" : $"Actor_{appearance.Npc}",
            Appearance = appearance,
        };
        try
        {
            actor.Skeleton = NativeNifMeshBuilder.BuildActorSkeleton(prepared.Skeleton, units);
            actor.Skeleton.Node.SetMeta("opennv_source_model", appearance.SkeletonPath);
            actor.Skeleton.Node.Scale = Vector3.One * appearance.Height;
            actor.AddChild(actor.Skeleton.Node);
            actor.Parts = prepared.Parts.Select(part => BuildAppearancePart(part, prepared, actor.Skeleton, source, materialOwner)).ToArray();
            actor.BindFaceTargets();
            if (appearance.Reference is { } key) actor.SetMeta("opennv_reference_form_key", key.ToString());
            actor.SetMeta("opennv_npc_form_key", appearance.Npc.ToString());
            actor.SetMeta("opennv_source_skeleton", appearance.SkeletonPath);
            actor.Skeleton.BindSoundSource(actor);
            NativeNifMaterialEnvironment.RetainActor(actor);
            return actor;
        }
        catch
        {
            actor.Free();
            throw;
        }
    }

    internal void BindSourceBehavior(FalloutPluginStack stack, FalloutActorTemplateSelection? selection)
    {
        _templates = selection;
        ConfigureFaceAnimation(stack);
    }

    private static RuntimeNativeNifScene BuildAppearancePart(FalloutNpcPreparedPart prepared, FalloutNpcPreparedGeometry body,
        RuntimeNativeNifSkeleton skeleton, RuntimeLiveContentSource source,
        Func<FalloutNpcAppearance, FalloutNpcAppearancePart, FalloutNifFile, FalloutNifGeometry, Material?>? materialOwner,
        RuntimeNativeNifMaterialChannels? materialChannels = null)
    {
        var part = prepared.Part;
        try
        {
            var scene = NativeNifMeshBuilder.AddActorPart(prepared.Model, skeleton,
                materialOverride: (nif, geometry) => materialOwner?.Invoke(body.Appearance, part, nif, geometry),
                geometryOwner: prepared.Geometry.Count == 0 ? null : (_, geometry, mesh) => prepared.Geometry.GetValueOrDefault(geometry.Block.Index, mesh),
                rigidFaceBinds: FalloutNpcFaceAttachment.UsesHeadModelSpace(part.Role)
                    ? body.HeadBinds ?? throw new NotSupportedException("Rigid FaceGen part has no source skinned head owner.") : null,
                selectedGeometryName: prepared.SelectedShape,
                morphOwner: prepared.Morphs.Count == 0 ? null : (_, geometry, _) => prepared.Morphs[geometry.Block.Index],
                contentSource: source, bipedSlots: part.Role is "armor" or "armor-addon" ? part.BipedSlots : 0,
                materialChannels: materialChannels);
            scene.Root.SetMeta("opennv_source_model", part.ModelPath!);
            scene.Root.SetMeta("opennv_source_part", part.Role);
            scene.Root.SetMeta("opennv_source_form", part.Source.ToString());
            if (prepared.IncompatibleMorph is { } mismatch)
            {
                scene.Root.SetMeta("opennv_incompatible_egm", mismatch);
                Console.WriteLine($"OPENNV_EQUIPMENT_MORPH_DIVERGENCE {part.Source}: {mismatch}");
            }
            if (prepared.MorphIdentity is { } identity) scene.Root.SetMeta("opennv_source_egm", identity);
            return scene;
        }
        catch (Exception error) when (error is InvalidDataException or NotSupportedException or FileNotFoundException)
        {
            throw new NotSupportedException($"NPC {body.Appearance.Npc} part {part.Role} ({part.ModelPath}): {error.Message}", error);
        }
    }
}
