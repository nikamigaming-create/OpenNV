using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;

namespace OpenNV.Runtime.World.Actors;

internal sealed partial class RuntimeNativeCreature
{
    /// <summary>How a creature stands when nothing else moves it, and the bones and parts that clip moves.</summary>
    internal sealed record IdleClip(string Path, FalloutNifFile Source, FalloutNifControllerSequence Sequence, IReadOnlySet<string> ControlledNodes)
    {
        internal static IdleClip Read(FalloutCreatureAppearance appearance, FalloutNifFile skeleton, RuntimeLiveContentSource content)
        {
            var directory = appearance.SkeletonPath[..appearance.SkeletonPath.LastIndexOf('/')];
            var ordinary = new[] { directory + "/mtidle.kf", directory + "/locomotion/mtidle.kf" }.Where(path =>
                content.TryResolve(path, null, out _) || appearance.AnimationFiles.Contains(path, StringComparer.OrdinalIgnoreCase)).ToArray();
            var idle = ordinary.Length != 0 ? FalloutCreatureAppearanceResolver.SelectIdle(appearance, ordinary) :
                appearance.AnimationFiles.Append(directory + "/idle.kf").FirstOrDefault(path => content.TryResolve(path, null, out _));
            // Nothing moves it at all: it holds the shape it was made in.
            if (idle is null)
                return new(appearance.SkeletonPath, skeleton,
                    new FalloutNifControllerSequence(skeleton.Blocks[0], "Idle", [], 1, -1, 0, 1, 0, 1, -1, "", -1, null), new HashSet<string>());
            if (!content.TryRead(idle, null, out var bytes, out _)) throw new FileNotFoundException(idle);
            var animation = FalloutNifFile.Read(bytes);
            var sequences = animation.Roots.Select(animation.ReadObject).OfType<FalloutNifControllerSequence>().ToArray();
            if (sequences.Length != 1) throw new NotSupportedException("CREA movement idle requires a unique source KF sequence.");
            return new(idle, animation, sequences[0], sequences[0].ControlledBlocks
                .Where(link => link.ControllerType is "NiTransformController" or "NiVisController")
                .Select(link => link.NodeName).ToHashSet(StringComparer.Ordinal));
        }
    }

    /// <summary>A creature's body before anybody owns it: no behaviour, no clock, not in the world.</summary>
    internal sealed class Body(FalloutCreatureAppearance appearance, IdleClip idle, RuntimeNativeNifSkeleton skeleton,
        IReadOnlyList<RuntimeNativeNifScene> parts) : IDisposable
    {
        internal FalloutCreatureAppearance Appearance { get; } = appearance;
        internal IdleClip Idle { get; } = idle;
        internal RuntimeNativeNifSkeleton Skeleton { get; } = skeleton;
        internal IReadOnlyList<RuntimeNativeNifScene> Parts { get; } = parts;
        internal IReadOnlyDictionary<string, Node3D?> AttachmentTargets { get; } = IndexAttachmentTargets(skeleton.Node, includeRoot: true);
        private bool _adopted;

        internal void Adopt(Node owner)
        {
            owner.AddChild(Skeleton.Node);
            _adopted = true;
        }
        public void Dispose()
        {
            if (!_adopted && GodotObject.IsInstanceValid(Skeleton.Node)) Skeleton.Node.Free();
        }
    }

    /// <summary>The creature's body, on whatever thread asks for it.</summary>
    internal static Body Build(FalloutCreatureAppearance appearance, RuntimeLiveContentSource content, float unitsToMetres)
    {
        var bones = NativeOwnedNifCache.Read(content, appearance.SkeletonPath, out _);
        var idle = IdleClip.Read(appearance, bones, content);
        var skeleton = NativeNifMeshBuilder.BuildActorSkeleton(bones, unitsToMetres);
        try
        {
            skeleton.Node.SetMeta("opennv_source_model", appearance.SkeletonPath);
            skeleton.Node.Scale = Vector3.One * appearance.BaseScale;
            return new(appearance, idle, skeleton, appearance.Models.Select(Part).ToArray());
        }
        catch
        {
            skeleton.Node.Free();
            throw;
        }

        RuntimeNativeNifScene Part(string path)
        {
            try
            {
                var scene = NativeNifMeshBuilder.AddActorPart(NativeOwnedNifCache.Read(content, path, out _), skeleton,
                    externalTransformTargets: idle.ControlledNodes, contentSource: content);
                scene.Root.SetMeta("opennv_source_model", path);
                scene.Root.SetMeta("opennv_source_form", appearance.ModelOwner.ToString());
                return scene;
            }
            catch (Exception error) when (error is InvalidDataException or NotSupportedException or FileNotFoundException)
            {
                throw new NotSupportedException($"CREA {appearance.Creature} part {path}: {error.Message}", error);
            }
        }
    }
}
