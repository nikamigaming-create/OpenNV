using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;

namespace OpenNV.Runtime.World.Actors;

internal partial class RuntimeNativeNpc
{
    // The incomplete body is detached and has no gameplay/physics residency.
    // Advance performs one native part at a time, on the scene thread only.
    internal sealed class Assembly : IDisposable
    {
        private readonly FalloutNpcPreparedGeometry _prepared;
        private readonly RuntimeLiveContentSource _source;
        private readonly float _units;
        private readonly Func<FalloutNpcAppearance, FalloutNpcAppearancePart, FalloutNifFile, FalloutNifGeometry, Material?>? _materialOwner;
        private RuntimeNativeNpc? _actor;
        private readonly List<RuntimeNativeNifScene> _parts = [];
        private RuntimeNativeNifMeshBuilder.ActorPartAssembly? _partAssembly;
        private int _stage = -1;
        private bool _complete;
        internal string NextStage => _stage < 0 ? "skeleton" : _stage < _prepared.Parts.Count
            ? $"part:{_prepared.Parts[_stage].Part.Role}:{_prepared.Parts[_stage].Part.ModelPath}:{_partAssembly?.NextStage ?? "start"}" : "finalize";

        internal Assembly(FalloutNpcPreparedGeometry prepared, RuntimeLiveContentSource source, float units,
            Func<FalloutNpcAppearance, FalloutNpcAppearancePart, FalloutNifFile, FalloutNifGeometry, Material?>? materialOwner)
        {
            (_prepared, _source, _units, _materialOwner) = (prepared, source, units, materialOwner);
            var appearance = prepared.Appearance;
            _actor = new()
            {
                Name = appearance.Reference is { } reference ? $"Reference_{reference}" : $"Actor_{appearance.Npc}",
                Appearance = appearance,
            };
        }

        internal bool Advance()
        {
            var actor = _actor ?? throw new ObjectDisposedException(nameof(Assembly));
            if (_complete) return true;
            var appearance = _prepared.Appearance;
            if (_stage < 0)
            {
                actor.Skeleton = NativeNifMeshBuilder.BuildActorSkeleton(_prepared.Skeleton, _units);
                actor.Skeleton.Node.SetMeta("opennv_source_model", appearance.SkeletonPath);
                actor.AddChild(actor.Skeleton.Node);
                actor.Skeleton.Node.Scale = Vector3.One * appearance.Height;
                _stage = 0;
                return false;
            }
            if (_stage < _prepared.Parts.Count)
            {
                var prepared = _prepared.Parts[_stage];
                var part = prepared.Part;
                try
                {
                    _partAssembly ??= RuntimeNativeNifMeshBuilder.ActorPartAssembly.TryCreate(prepared.Model, actor.Skeleton,
                        _source, (nif, geometry) => _materialOwner?.Invoke(_prepared.Appearance, part, nif, geometry),
                        prepared.Geometry.Count == 0 ? null : (_, geometry, mesh) => prepared.Geometry.GetValueOrDefault(geometry.Block.Index, mesh),
                        FalloutNpcFaceAttachment.UsesHeadModelSpace(part.Role)
                            ? _prepared.HeadBinds ?? throw new NotSupportedException("Rigid FaceGen part has no source skinned head owner.") : null,
                        prepared.SelectedShape,
                        prepared.Morphs.Count == 0 ? null : (_, geometry, _) => prepared.Morphs[geometry.Block.Index],
                        part.Role is "armor" or "armor-addon" ? part.BipedSlots : 0);
                    RuntimeNativeNifScene scene;
                    if (_partAssembly is not null)
                    {
                        if (!_partAssembly.Advance()) return false;
                        scene = _partAssembly.Take();
                        _partAssembly.Dispose(); _partAssembly = null;
                        SetAppearancePartMetadata(scene, prepared);
                    }
                    else scene = BuildAppearancePart(prepared, _prepared, actor.Skeleton, _source, _materialOwner);
                    _parts.Add(scene);
                    _stage++;
                }
                catch (Exception error) when (error is InvalidDataException or NotSupportedException or FileNotFoundException)
                {
                    throw new NotSupportedException($"NPC {appearance.Npc} part {part.Role} ({part.ModelPath}): {error.Message}", error);
                }
                return false;
            }
            actor.Parts = _parts;
            actor.BindFaceTargets();
            if (appearance.Reference is { } key) actor.SetMeta("opennv_reference_form_key", key.ToString());
            actor.SetMeta("opennv_npc_form_key", appearance.Npc.ToString());
            actor.SetMeta("opennv_source_skeleton", appearance.SkeletonPath);
            actor.Skeleton.BindSoundSource(actor);
            return _complete = true;
        }

        internal RuntimeNativeNpc Take()
        {
            if (!_complete || _actor is null) throw new InvalidOperationException("NPC assembly is not complete.");
            var actor = _actor; _actor = null; return actor;
        }

        public void Dispose() { _partAssembly?.Dispose(); _partAssembly = null; _actor?.Free(); _actor = null; }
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
        var scene = NativeNifMeshBuilder.AddActorPart(prepared.Model, skeleton,
            materialOverride: (nif, geometry) => materialOwner?.Invoke(body.Appearance, part, nif, geometry),
            geometryOwner: prepared.Geometry.Count == 0 ? null : (_, geometry, mesh) => prepared.Geometry.GetValueOrDefault(geometry.Block.Index, mesh),
            rigidFaceBinds: FalloutNpcFaceAttachment.UsesHeadModelSpace(part.Role)
                ? body.HeadBinds ?? throw new NotSupportedException("Rigid FaceGen part has no source skinned head owner.") : null,
            selectedGeometryName: prepared.SelectedShape,
            morphOwner: prepared.Morphs.Count == 0 ? null : (_, geometry, _) => prepared.Morphs[geometry.Block.Index],
            contentSource: source, bipedSlots: part.Role is "armor" or "armor-addon" ? part.BipedSlots : 0,
            materialChannels: materialChannels);
        SetAppearancePartMetadata(scene, prepared);
        return scene;
    }

    private static void SetAppearancePartMetadata(RuntimeNativeNifScene scene, FalloutNpcPreparedPart prepared)
    {
        var part = prepared.Part;
        scene.Root.SetMeta("opennv_source_model", part.ModelPath!);
        scene.Root.SetMeta("opennv_source_part", part.Role);
        scene.Root.SetMeta("opennv_source_form", part.Source.ToString());
        if (prepared.IncompatibleMorph is { } mismatch)
        {
            scene.Root.SetMeta("opennv_incompatible_egm", mismatch);
            GD.PushWarning($"OPENNV_EQUIPMENT_MORPH_DIVERGENCE {part.Source}: {mismatch}");
        }
        if (prepared.MorphIdentity is { } identity) scene.Root.SetMeta("opennv_source_egm", identity);
    }
}
