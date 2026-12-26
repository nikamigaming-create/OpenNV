using System.Security.Cryptography;
using Godot;
using OpenNV.Runtime;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.World.Actors;
using OpenNV.Runtime.World.Cells;

public partial class NativeActorPerformanceAudit
{
    private void ExerciseCreatureAssembly(string game, string mod, string root, string[] references, string[] dependencies)
    {
        var installation = new FalloutModStackSelection([new(mod, root, dependencies)]).Resolve(game);
        using var content = installation.OpenSource();
        ExerciseCreatureAssembly(content, references);
    }

    private void ExerciseCreatureAssembly(RuntimeLiveContentSource content, string[] references)
    {
        if (references.Length == 0) throw new ArgumentException("Creature audit requires placed source references.");
        using var records = FalloutPluginStack.Load(content.PluginSources);
        var globals = FalloutGlobalState.Read(records);
        var quests = new FalloutQuestState(records);
        var units = RuntimeConfiguration.Load().World.GameUnitsToMeters;
        foreach (var identity in references)
        {
            using var world = new FalloutReferenceWorld(records);
            var parts = identity.Split(':');
            if (parts.Length != 2) throw new ArgumentException("Creature audit requires owner:FormID reference identities.");
            var key = new FalloutFormKey(parts[0], Convert.ToUInt32(parts[1], 16));
            var source = records.GetEffective(key);
            if (source.Signature != "ACRE") throw new ArgumentException($"{key} is not an owned creature reference.");
            var cell = FalloutCellSceneReader.Read(records, FalloutCellSceneReader.ParentCell(source)!.Value);
            world.LoadCell(cell);
            var reference = cell.References.Single(value => value.FormKey == key);
            world.InitializeActorTemplates(key, 1, globals);
            var state = world.Get(key);
            var appearance = FalloutCreatureAppearanceResolver.Resolve(records, reference.Base, key, state.Templates);
            var hashes = appearance.Models.Prepend(appearance.SkeletonPath).ToDictionary(path => path, Hash);
            var sourceHash = SHA256.HashData(source.ReadData());
            var clockBefore = System.Text.Json.JsonSerializer.Serialize(state.Animation.Capture());
            var started = System.Diagnostics.Stopwatch.GetTimestamp();
            using var body = FalloutContentWorkers.Run(() => RuntimeNativeCreature.Build(appearance, content, units)).GetAwaiter().GetResult();
            var workerMilliseconds = System.Diagnostics.Stopwatch.GetElapsedTime(started).TotalMilliseconds;
            if (state.QuerySpatialPlacement is not null || state.QueryCurrentPackage is not null ||
                clockBefore != System.Text.Json.JsonSerializer.Serialize(state.Animation.Capture()))
                throw new InvalidDataException("Detached creature geometry changed authoritative actor state.");
            GD.Print($"OPENNV_CREATURE_WORKER_BODY reference={key} parts={body.Parts.Count} workerMs={workerMilliseconds:F3}");
            using (var direct = RuntimeNativeCreature.Build(appearance, content, units))
            {
                VerifySameSkeleton(direct.Skeleton, body.Skeleton);
                Compare(direct.Skeleton.Node, body.Skeleton.Node);
                GD.Print($"OPENNV_CREATURE_WORKER_BODY_PASS reference={key} bones={body.Skeleton.Node.GetBoneCount()} sameAsSceneThread=true");
            }
            var actor = RuntimeNativeCreature.Create(records, content, reference, state, units, body: body);
            try
            {
                VerifyCreatureAttachmentIndex(actor, body.AttachmentTargets);
                actor.Transform = new(GamebryoCoordinate.ConvertReferenceEuler(
                    new(reference.RotationRadians[0], reference.RotationRadians[1], reference.RotationRadians[2]), reference.Scale),
                    GamebryoCoordinate.ConvertVector(new(reference.Position[0], reference.Position[1], reference.Position[2])) * units);
                var sourcePlacement = world.SpatialPlacement(key, null, units);
                actor.Combat = RuntimeNativeActorCombat.Attach(actor, actor.Skeleton, actor.Appearance.SkeletonPath,
                    world, state, records, content, 1, 1);
                if (state.QuerySpatialPlacement is not null ||
                    !world.SpatialPlacement(key, null, units).Position.SequenceEqual(sourcePlacement.Position))
                    throw new InvalidDataException("Detached creature published a live spatial owner during staging.");
                if (!ReferenceEquals(actor.Skeleton.Source, NativeOwnedNifCache.Read(content, appearance.SkeletonPath, out _)))
                    throw new InvalidDataException("Creature skeleton did not reuse its decoded source.");
                foreach (var path in appearance.Models)
                    if (!ReferenceEquals(NativeOwnedNifCache.Read(content, path, out _), NativeOwnedNifCache.Read(content, path, out _)))
                        throw new InvalidDataException("Creature source model was not reused.");
                AddChild(actor);
                actor.SetProcess(false);
                actor.SetPhysicsProcess(false);
                if (state.QuerySpatialPlacement is null ||
                    world.SpatialPlacement(key, null, units).Position.Zip(sourcePlacement.Position).Any(pair => MathF.Abs(pair.First - pair.Second) > .01f))
                    throw new InvalidDataException("Live creature did not publish its actual source placement after attachment.");
                var livePlacementOwner = state.QuerySpatialPlacement;
                var replacement = RuntimeNativeCreature.Create(records, content, reference, state, units);
                try
                {
                    replacement.Combat = RuntimeNativeActorCombat.Attach(replacement, replacement.Skeleton, replacement.Appearance.SkeletonPath,
                        world, state, records, content, 1, 1);
                    if (state.QuerySpatialPlacement != livePlacementOwner)
                        throw new InvalidDataException("Detached replacement displaced the live creature spatial owner.");
                }
                finally { RuntimeCoordinator.DiscardNativeActor(replacement, actor); }
                if (state.QuerySpatialPlacement != livePlacementOwner)
                    throw new InvalidDataException("Discarding detached replacement changed the live creature spatial owner.");
                actor.ConfigureAi(records, quests, world, globals: globals);
                actor.EvaluatePackages(true);
                if (actor.Error is not null || actor.Parts.Count != appearance.Models.Count ||
                    actor.Parts.Sum(part => part.Surfaces) == 0 || state.QueryCurrentPackage is null)
                    throw new InvalidDataException("Owned creature assembly lost source geometry or its package query owner.");
                GD.Print($"OPENNV_CREATURE_ASSEMBLY_PASS reference={key} parts={actor.Parts.Count} surfaces={actor.Parts.Sum(part => part.Surfaces)} " +
                    "ownedMaterials=true decodedSourceReuse=true packageOwnerRegistered=true packageExecution=unverified finalPixels=unverified");
            }
            finally { actor.Free(); }
            if (state.QueryCurrentPackage is not null || state.QuerySpatialPlacement is not null || !sourceHash.SequenceEqual(SHA256.HashData(source.ReadData())) ||
                hashes.Any(pair => pair.Value != Hash(pair.Key)))
                throw new InvalidDataException("Creature audit retained a retired package owner or changed an owned source input.");
            GD.Print($"OPENNV_CREATURE_ASSEMBLY_RETIREMENT_PASS reference={key} sourceReadonly=true ownerRetired=true");
        }

        string Hash(string path) => content.TryRead(path, null, out var bytes, out _)
            ? Convert.ToHexString(SHA256.HashData(bytes)) : throw new FileNotFoundException(path);
    }

    private static void VerifyCreatureAttachmentIndex(RuntimeNativeCreature actor,
        IReadOnlyDictionary<string, Node3D?> prepared)
    {
        var flags = System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.NonPublic;
        var indexMethod = typeof(RuntimeNativeCreature).GetMethod("IndexAttachmentTargets", flags)
            ?? throw new InvalidDataException("Creature attachment index owner is missing.");
        Dictionary<string, Node3D?> ReadIndex() => indexMethod.Invoke(actor, null) as Dictionary<string, Node3D?>
            ?? throw new InvalidDataException("Creature attachment index has invalid type.");
        var expected = actor.FindChildren("*", "", true, false).OfType<Node3D>()
            .GroupBy(node => node.GetMeta("opennv_nif_source_name", "").AsString(), StringComparer.Ordinal)
            .ToDictionary(group => group.Key, group => group.Count() == 1 ? group.Single() : null, StringComparer.Ordinal);
        var index = ReadIndex();
        if (prepared.Count != expected.Count || expected.Any(pair => !prepared.TryGetValue(pair.Key, out var node) || !ReferenceEquals(node, pair.Value)))
            throw new InvalidDataException("Detached creature attachment index differs from the adopted source-tree scan.");
        if (index.Count != expected.Count || expected.Any(pair => !index.TryGetValue(pair.Key, out var node) || !ReferenceEquals(node, pair.Value)))
            throw new InvalidDataException("Creature attachment index differs from the original source-tree scan.");
        const string syntheticName = "opennv-audit-duplicate-attachment-name";
        if (index.ContainsKey(syntheticName)) throw new InvalidDataException("Synthetic index identity collides with source tree.");
        var first = new Node3D();
        var second = new Node3D();
        try
        {
            first.SetMeta("opennv_nif_source_name", syntheticName);
            second.SetMeta("opennv_nif_source_name", syntheticName);
            actor.AddChild(first);
            actor.AddChild(second);
            if (!ReadIndex().TryGetValue(syntheticName, out var duplicate) || duplicate is not null)
                throw new InvalidDataException("Ambiguous creature attachment was accepted as unique.");
            second.Free();
            if (!ReferenceEquals(ReadIndex()[syntheticName], first))
                throw new InvalidDataException("Creature attachment index retained stale ambiguity.");
        }
        finally
        {
            if (GodotObject.IsInstanceValid(first)) first.Free();
            if (GodotObject.IsInstanceValid(second)) second.Free();
        }
        GD.Print($"OPENNV_CREATURE_ATTACHMENT_INDEX_PASS names={index.Count} uniqueAndDuplicate=true freshAfterChange=true animationTiming=unverified");
    }

    private static void VerifySameSkeleton(RuntimeNativeNifSkeleton direct, RuntimeNativeNifSkeleton actual)
    {
        var expected = direct.Node;
        var observed = actual.Node;
        if (expected.GetBoneCount() != observed.GetBoneCount())
            throw new InvalidDataException("A skeleton built on a worker has another number of bones.");
        for (var bone = 0; bone < expected.GetBoneCount(); bone++)
            if (expected.GetBoneName(bone) != observed.GetBoneName(bone) ||
                expected.GetBoneParent(bone) != observed.GetBoneParent(bone) ||
                !expected.GetBoneRest(bone).IsEqualApprox(observed.GetBoneRest(bone)) ||
                expected.GetBoneMeta(bone, "opennv_nif_block").AsInt32() != observed.GetBoneMeta(bone, "opennv_nif_block").AsInt32() ||
                expected.GetBoneMeta(bone, "opennv_nif_flags").AsInt32() != observed.GetBoneMeta(bone, "opennv_nif_flags").AsInt32())
                throw new InvalidDataException("A skeleton built on a worker has other bones.");
        if (!direct.GeometryAttachments.Select(value => (value.ParentBone, value.Geometry.Block.Index))
            .SequenceEqual(actual.GeometryAttachments.Select(value => (value.ParentBone, value.Geometry.Block.Index))))
            throw new InvalidDataException("A skeleton built on a worker carries other geometry.");
    }
}
