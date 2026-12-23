using System.Text;
using System.Text.Json;
using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.World.Actors;
using OpenNV.Runtime.Presentation.Rendering;

public partial class NativeNifInstanceAudit : Node
{
    public override async void _Ready()
    {
        try
        {
            // The game leaves an odd part out and names it. These checks read the rule itself.
            RuntimeNativeNifMeshBuilder.RaisePartRefusals = true;
            if (OS.GetCmdlineUserArgs() is ["--scalar-snapshots"])
            {
                ExerciseScalarSnapshots(); GetTree().Quit(); return;
            }
            if (OS.GetCmdlineUserArgs() is ["--owned-scalar-snapshots", var scalarRoot])
            {
                ExerciseOwnedScalarSnapshots(scalarRoot); GetTree().Quit(); return;
            }
            if (OS.GetCmdlineUserArgs() is ["--owned-archive-index", var archiveGame, .. var archivePaths])
            {
                ExerciseOwnedArchiveIndex(archiveGame, archivePaths); GetTree().Quit(); return;
            }
            if (OS.GetCmdlineUserArgs() is ["--owned-static-assembly", var staticGame, var staticModel])
            {
                ExerciseOwnedStaticAssembly(staticGame, staticModel); GetTree().Quit(); return;
            }
            if (OS.GetCmdlineUserArgs() is ["--reference-disable-lifecycle"])
            {
                ExerciseReferenceDisableLifecycle(); GetTree().Quit(); return;
            }
            if (OS.GetCmdlineUserArgs() is ["--particle-publication"])
            {
                ExerciseParticleBuffer(); ExerciseParticleTransformCache(); GetTree().Quit(); return;
            }
            if (OS.GetCmdlineUserArgs() is ["--shader-no-fade"])
            {
                ExerciseShaderNoFade(); GetTree().Quit(); return;
            }
            if (OS.GetCmdlineUserArgs() is ["--owned-controlled-lights", var installation, var campaign, var cell, .. var references])
            {
                ExerciseControlledLights(installation, campaign, cell, references); GetTree().Quit(); return;
            }
            if (OS.GetCmdlineUserArgs() is ["--lighting-cache"])
            {
                ExerciseRenderedMenuMaterialOutput();
                ExercisePointLightOverflow();
                ExerciseIsolatedModelLifetime();
                ExerciseAuthoredDecalSurfaces(); ExerciseDormantEnvironmentMask();
                ExerciseDormantBillboardEnvironmentFlag(); ExerciseLocalMapHideSecret();
                ExerciseLightingShaderCache();
                GetTree().Quit(); return;
            }
            if (OS.GetCmdlineUserArgs() is ["--material-channel-interleaving"])
            {
                ExerciseTextureAddressing(); GetTree().Quit(); return;
            }
            if (OS.GetCmdlineUserArgs() is ["--external-animation-targets"])
            {
                ExerciseExternalAnimationTargets(); GetTree().Quit(); return;
            }
            if (OS.GetCmdlineUserArgs() is ["--particle-shapes-colors"])
            {
                ExerciseParticleShapesColors(); GetTree().Quit(); return;
            }
            if (OS.GetCmdlineUserArgs() is ["--particle-transform-cache"])
            {
                ExerciseParticleTransformCache(); GetTree().Quit(); return;
            }
            if (OS.GetCmdlineUserArgs() is ["--particle-gravity"])
            {
                await ExerciseParticleGravity(); GetTree().Quit(); return;
            }
            if (OS.GetCmdlineUserArgs() is ["--owned-particle-gravity", var gravityGame, var gravityModel])
            {
                await ExerciseParticleGravity(gravityGame, gravityModel); GetTree().Quit(); return;
            }
            if (OS.GetCmdlineUserArgs() is ["--source-controller-chains"])
            {
                await ExerciseSourceControllerChains();
                await ExerciseManagerControllerChains(); GetTree().Quit(); return;
            }
            if (OS.GetCmdlineUserArgs() is ["--manager-controller-chains", var managerGame, .. var managerModels])
            {
                await ExerciseManagerControllerChains(managerGame, managerModels); GetTree().Quit(); return;
            }
            if (OS.GetCmdlineUserArgs() is ["--convex-list-sources", var sourceRoot, .. var sourceOptions])
            {
                AuditConvexListSources(sourceRoot, sourceOptions); GetTree().Quit(); return;
            }
            if (OS.GetCmdlineUserArgs() is ["--convex-lists"])
            {
                await ExerciseConvexLists(); GetTree().Quit(); return;
            }
            if (OS.GetCmdlineUserArgs() is ["--owned-convex-lists", var convexRoot, var convexModel, .. var convexOptions])
            {
                await ExerciseOwnedConvexLists(convexRoot, convexModel, convexOptions); GetTree().Quit(); return;
            }
            if (OS.GetCmdlineUserArgs() is ["--collision-lifetime"])
            {
                await ExerciseCollisionLifetime(); GetTree().Quit(); return;
            }
            if (OS.GetCmdlineUserArgs() is ["--owned-collision-lifetime", var collisionRoot,
                var collisionModel, var collisionError, .. var collisionOptions])
            {
                await ExerciseOwnedCollisionLifetime(collisionRoot, collisionModel, collisionError, collisionOptions);
                GetTree().Quit(); return;
            }
            if (OS.GetCmdlineUserArgs() is ["--lod-alpha-gpu"])
            {
                await ExerciseLodAlphaPixels(); GetTree().Quit(); return;
            }
            if (OS.GetCmdlineUserArgs() is ["--detail-grid-binding"])
            {
                ExerciseDetailGridBinding(); GetTree().Quit(); return;
            }
            if (OS.GetCmdlineUserArgs() is ["--exterior-detail-gpu"])
            {
                await ExerciseExteriorDetailPixels(); GetTree().Quit(); return;
            }
            if (OS.GetCmdlineUserArgs() is ["--actor-sound-emitters"])
            {
                await ExerciseActorSoundEmitters(); GetTree().Quit(); return;
            }
            if (OS.GetCmdlineUserArgs() is ["--head-persistence-contracts"])
            {
                ExerciseHeadTracking(); GetTree().Quit(); return;
            }
            if (OS.GetCmdlineUserArgs() is ["--managed-sequence-registration"])
            {
                ExerciseEmptyManagedSequences(); ExerciseRepeatedManagedSequences(); GetTree().Quit(); return;
            }
            if (OS.GetCmdlineUserArgs() is ["--empty-managed-sequences"])
            {
                ExerciseEmptyManagedSequences(); GetTree().Quit(); return;
            }
            if (OS.GetCmdlineUserArgs() is ["--owned-wall-screen", var screenGame, var screenMod, var screenRoot,
                var screenCell, var screenReference, .. var screenDependencies])
            {
                ExerciseEmptyManagedSequences();
                ExerciseOwnedWallScreen(screenGame, screenMod, screenRoot, screenCell, screenReference, screenDependencies);
                GetTree().Quit(); return;
            }
            if (OS.GetCmdlineUserArgs() is ["--owned-light-parents", var lightGame, var lightMod, var lightRoot, var lightOutput, .. var lightArguments])
            {
                ExerciseOwnedLightParents(lightGame, lightMod, lightRoot, lightOutput, lightArguments);
                GetTree().Quit(); return;
            }
            if (OS.GetCmdlineUserArgs() is ["--owned-models", var modelGame, var modelMod, var modelRoot, .. var modelArguments])
            {
                ExerciseTextureAddressing(); ExerciseOwnedModels(modelGame, modelMod, modelRoot, modelArguments);
                GetTree().Quit(); return;
            }
            if (OS.GetCmdlineUserArgs() is ["--owned-install-models", var installationRoot, .. var installationModels])
            {
                ExerciseWorldAxesContracts();
                ExerciseOwnedInstallationModels(installationRoot, installationModels);
                GetTree().Quit(); return;
            }
            if (OS.GetCmdlineUserArgs() is ["--model-textures"])
            {
                ExerciseModelTextures(); GetTree().Quit(); return;
            }
            if (OS.GetCmdlineUserArgs() is ["--facegen-attachment"])
            {
                await ExerciseFaceGenAttachment(); GetTree().Quit(); return;
            }
            if (OS.GetCmdlineUserArgs() is ["--head-equipment-attachment"])
            {
                await ExerciseHeadEquipmentAttachment(); GetTree().Quit(); return;
            }
            if (OS.GetCmdlineUserArgs() is ["--owned-head-equipment", var equipmentGame, var equipmentMod,
                var equipmentRoot, var equipmentNpc, .. var equipmentDependencies])
            {
                await ExerciseOwnedHeadEquipment(equipmentGame, equipmentMod, equipmentRoot, equipmentNpc, equipmentDependencies);
                GetTree().Quit(); return;
            }
            if (OS.GetCmdlineUserArgs() is ["--actor-skin-root"])
            {
                ExerciseActorSkinRoot(); GetTree().Quit(); return;
            }
            if (OS.GetCmdlineUserArgs() is ["--owned-actor-skins", var skinGame, var skinMod, var skinRoot, var skinSkeleton, .. var skinArguments])
            {
                ExerciseOwnedActorSkins(skinGame, skinMod, skinRoot, skinSkeleton, skinArguments); GetTree().Quit(); return;
            }
            if (OS.GetCmdlineUserArgs() is ["--upload-cost", var uploadRoot, var uploadModel])
            {
                ExerciseUploadCost(uploadRoot, uploadModel);
                GetTree().Quit();
                return;
            }
            if (OS.GetCmdlineUserArgs() is ["--environment-gpu"])
            {
                await ExerciseEnvironmentPixels();
                GetTree().Quit();
                return;
            }
            if (OS.GetCmdlineUserArgs() is ["--particle-buffer"])
            {
                ExerciseParticleBuffer();
                GetTree().Quit();
                return;
            }
            if (OS.GetCmdlineUserArgs() is ["--sound-events", var soundRoot, var soundModel])
            {
                ExerciseSoundEvents(soundRoot, soundModel);
                GetTree().Quit();
                return;
            }
            if (OS.GetCmdlineUserArgs() is ["--text-keys", var eventRoot, var eventModel])
            {
                ExerciseTextKeys(eventRoot, eventModel);
                GetTree().Quit();
                return;
            }
            if (OS.GetCmdlineUserArgs() is ["--particles", var particleRoot, var particleModel])
            {
                await ExerciseParticles(particleRoot, particleModel);
                GetTree().Quit();
                return;
            }
            if (OS.GetCmdlineUserArgs() is ["--particle-bounds", var boundsRoot, var boundsModel])
            {
                await ExerciseParticles(boundsRoot, boundsModel, checkBounds: true);
                GetTree().Quit();
                return;
            }
            if (OS.GetCmdlineUserArgs() is ["--rigid", var rigidRoot, var rigidModel])
            {
                await ExerciseRigidBodyPhysics(rigidRoot, rigidModel);
                GetTree().Quit();
                return;
            }
            if (OS.GetCmdlineUserArgs() is ["--hinge", var hingeRoot, var hingeModel])
            {
                await ExerciseHingePhysics(hingeRoot, hingeModel);
                GetTree().Quit(); return;
            }
            if (OS.GetCmdlineUserArgs() is ["--wind", var windRoot, var windModel])
            {
                await ExerciseWind(windRoot, windModel);
                GetTree().Quit();
                return;
            }
            var failed = new List<string>();
            await Each(nameof(ExerciseCollisionLifetime), () => ExerciseCollisionLifetime());
            await Each(nameof(ExerciseRenderedMenuMaterialOutput), () => { ExerciseRenderedMenuMaterialOutput(); return Task.CompletedTask; });
            await Each(nameof(ExerciseReferenceAngles), () => { ExerciseReferenceAngles(); return Task.CompletedTask; });
            await Each(nameof(ExerciseActorSkinRoot), () => { ExerciseActorSkinRoot(); return Task.CompletedTask; });
            await Each(nameof(ExerciseActorSoundEmitters), () => ExerciseActorSoundEmitters());
            await Each(nameof(ExerciseFaceGenAttachment), () => ExerciseFaceGenAttachment());
            await Each(nameof(ExerciseHeadEquipmentAttachment), () => ExerciseHeadEquipmentAttachment());
            await Each(nameof(ExerciseObjectAnimation), () => { ExerciseObjectAnimation(); return Task.CompletedTask; });
            await Each(nameof(ExerciseEmptyManagedSequences), () => { ExerciseEmptyManagedSequences(); return Task.CompletedTask; });
            await Each(nameof(ExerciseRepeatedManagedSequences), () => { ExerciseRepeatedManagedSequences(); return Task.CompletedTask; });
            await Each(nameof(ExerciseManagerControllerChains), () => ExerciseManagerControllerChains());
            await Each(nameof(Exercise), () => { Exercise(Synthetic(), 0.02f, "synthetic"); return Task.CompletedTask; });
            await Each(nameof(ExercisePlaced), () => { ExercisePlaced(Synthetic(false), 0.02f); return Task.CompletedTask; });
            await Each(nameof(ExerciseExternalAnimationTargets), () => { ExerciseExternalAnimationTargets(); return Task.CompletedTask; });
            await Each(nameof(ExercisePlacedLights), () => { ExercisePlacedLights(); return Task.CompletedTask; });
            await Each(nameof(ExerciseMorphBasis), () => { ExerciseMorphBasis(); return Task.CompletedTask; });
            await Each(nameof(ExerciseManagedMorph), () => { ExerciseManagedMorph(); return Task.CompletedTask; });
            await Each(nameof(ExerciseScalarSnapshots), () => { ExerciseScalarSnapshots(); return Task.CompletedTask; });
            await Each(nameof(ExerciseWorldAxesContracts), () => { ExerciseWorldAxesContracts(); return Task.CompletedTask; });
            await Each(nameof(ExerciseParticleChannels), () => { ExerciseParticleChannels(); return Task.CompletedTask; });
            await Each(nameof(ExerciseParticleTransformCache), () => { ExerciseParticleTransformCache(); return Task.CompletedTask; });
            await Each(nameof(ExerciseParticleShapesColors), () => { ExerciseParticleShapesColors(); return Task.CompletedTask; });
            await Each(nameof(ExerciseParticleGravity), () => ExerciseParticleGravity());
            await Each(nameof(ExerciseDdsImages), () => { ExerciseDdsImages(); return Task.CompletedTask; });
            await Each(nameof(ExerciseTextureReuse), () => { ExerciseTextureReuse(); return Task.CompletedTask; });
            await Each(nameof(ExerciseTextureAddressing), () => { ExerciseTextureAddressing(); return Task.CompletedTask; });
            await Each(nameof(ExerciseHeadTracking), () => { ExerciseHeadTracking(); return Task.CompletedTask; });
            await Each(nameof(ExerciseAuthoredDecalSurfaces), () => { ExerciseAuthoredDecalSurfaces(); return Task.CompletedTask; });
            await Each(nameof(ExerciseShaderNoFade), () => { ExerciseShaderNoFade(); return Task.CompletedTask; });
            await Each(nameof(ExerciseDormantEnvironmentMask), () => { ExerciseDormantEnvironmentMask(); return Task.CompletedTask; });
            await Each(nameof(ExerciseDormantBillboardEnvironmentFlag), () => { ExerciseDormantBillboardEnvironmentFlag(); return Task.CompletedTask; });
            await Each(nameof(ExerciseLocalMapHideSecret), () => { ExerciseLocalMapHideSecret(); return Task.CompletedTask; });
            await Each(nameof(ExerciseDirectRefraction), () => { ExerciseDirectRefraction(); return Task.CompletedTask; });
            await Each(nameof(ExerciseModelTextures), () => { ExerciseModelTextures(); return Task.CompletedTask; });
            async Task Each(string name, Func<Task> group)
            {
                // Every group runs, so that one change of a rule shows all that it touches.
                try { await group(); }
                catch (Exception error) when (error is not OutOfMemoryException) { failed.Add($"{name}: {error}"); }
            }
            if (failed.Count != 0) throw new InvalidDataException($"{failed.Count} groups failed:\n{string.Join("\n", failed)}");
            if (OS.GetCmdlineUserArgs() is ["--look", var lookRoot, var lookActor, var lookQuest])
            {
                ExerciseOwnedHeadTracking(lookRoot, lookActor, lookQuest);
                GetTree().Quit();
                return;
            }
            if (OS.GetCmdlineUserArgs() is ["--dds-gpu", ..])
            {
                await ExerciseDdsPixels(OS.GetCmdlineUserArgs()[1..]);
                GetTree().Quit();
                return;
            }
            if (OS.GetCmdlineUserArgs() is ["--morph-gpu"])
            {
                await ExerciseMorphPixels();
                GetTree().Quit();
                return;
            }
            if (OS.GetCmdlineUserArgs() is ["--placement", var placementRoot, var cellHex, var observations])
            {
                ExerciseObservedPlacement(placementRoot, cellHex, observations);
                GetTree().Quit();
                return;
            }
            if (OS.GetCmdlineUserArgs() is ["--actor", var actorRoot, var actorHex])
            {
                RuntimeLiveContentSource.Configure(actorRoot, RuntimeLiveContentSource.FalloutNewVegasGame);
                using var content = RuntimeLiveContentSource.Current!;
                using var records = FalloutPluginStack.Load(content.PluginSources);
                var appearance = FalloutNpcAppearanceResolver.Resolve(records,
                    records.RuntimeFormKey(Convert.ToUInt32(actorHex, 16))) with
                { RuntimeFace = true };
                var actor = RuntimeNativeNpc.Create(appearance, content, 0.0142875f,
                    (npc, part, nif, geometry) => NativeNpcMaterial.Resolve(npc, part, nif, geometry, records, Colors.Black));
                AddChild(actor);
                var morphSurfaces = 0;
                foreach (var mesh in actor.FindChildren("*", "", true, false).OfType<MeshInstance3D>()
                    .Where(mesh => mesh.Mesh is ArrayMesh array && array.GetBlendShapeCount() > 0))
                {
                    CheckMorphBasis(mesh);
                    morphSurfaces++;
                }
                GD.Print($"OPENNV_OWNED_MORPH_BASIS_PASS surfaces={morphSurfaces} basis=packed-runtime-weights pixels=unverified");
                GD.Print($"OPENNV_SOURCE_ACTOR_BUILD_PASS actor={appearance.Npc} parts={actor.Parts.Count} surfaces={actor.Parts.Sum(part => part.Surfaces)} dynamicFaceGen=true");
                actor.Free();
                await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
                GetTree().Quit();
                return;
            }
            if (OS.GetCmdlineUserArgs() is ["--build" or "--build-lod", var buildRoot, var buildModel])
            {
                RuntimeLiveContentSource.Configure(buildRoot, RuntimeLiveContentSource.FalloutNewVegasGame);
                using var content = RuntimeLiveContentSource.Current!;
                if (!content.TryRead(buildModel, null, out var bytes, out var identity)) throw new FileNotFoundException(buildModel);
                var nif = FalloutNifFile.Read(bytes);
                foreach (var block in nif.Blocks.Where(block => block.TypeName is "NiTriShape" or "NiTriStrips" or "BSSegmentedTriShape"))
                {
                    var geometry = nif.ReadGeometry(block.Index);
                    var data = nif.ReadMeshData(geometry.Data);
                    GD.Print($"OPENNV_NIF_SOURCE_GEOMETRY block={block.Index} type={block.TypeName} name={geometry.Name} flags={geometry.Flags:x4} properties={string.Join(',', geometry.Properties)} " +
                        $"vertices={data.Vertices.Length} normals={data.Normals.Length} tangents={data.Tangents.Length} uv={data.TextureCoordinates.Length} additional={data.AdditionalData}");
                }
                foreach (var block in nif.Blocks.Where(block => block.TypeName == "BSShaderPPLightingProperty"))
                {
                    var shader = (FalloutNifShaderProperty)nif.ReadObject(block.Index);
                    GD.Print($"OPENNV_NIF_SOURCE_SHADER block={block.Index} type={shader.ShaderType} flags={shader.ShaderFlags:x8}/{shader.ShaderFlags2:x8}");
                    if (nif.ReadObject(shader.TextureSet) is FalloutNifShaderTextureSet textures)
                        GD.Print($"OPENNV_NIF_SOURCE_TEXTURES {string.Join('|', textures.Textures)}");
                }
                var terrainRoles = RuntimeNativeNifMeshBuilder.TerrainStreamRoles(nif);
                var coverage = new RuntimeNativeNifMeshBuilder.TerrainStreamCoverage(nif);
                var omittedGeometry = new HashSet<int>();
                Action<FalloutNifGeometry>? unbound = OS.GetCmdlineUserArgs()[0] == "--build-lod"
                    ? geometry =>
                    {
                        omittedGeometry.Add(geometry.Block.Index);
                        var role = coverage.Omit(geometry.Block.Index);
                        GD.Print($"OPENNV_NIF_LOD_UNBOUND_DRAW geometry={geometry.Block.Index} role={role} material=world-owner-required");
                    }
                : null;
                var scene = RuntimeNativeNifMeshBuilder.Build(nif, 0.0142875f, unboundPropertyFreeLod: unbound);
                AddChild(scene.Root);
                if (unbound is not null)
                {
                    var preparedSource = FalloutNifFile.Read(bytes);
                    await Task.Run(() => RuntimeNativeNifMeshBuilder.PrepareStaticGeometry(preparedSource, 0.0142875f, CancellationToken.None));
                    using var assembly = new RuntimeNativeNifMeshBuilder.LodAssembly(preparedSource, 0.0142875f, content, unbound);
                    var steps = 1;
                    while (!assembly.Advance()) steps++;
                    var staged = assembly.Take(); AddChild(staged.Root);
                    try
                    {
                        if (scene.Nodes != staged.Nodes || scene.Surfaces != staged.Surfaces || scene.Vertices != staged.Vertices || scene.Triangles != staged.Triangles)
                            throw new InvalidOperationException("Incremental distant assembly changed source counts.");
                        var original = scene.Root.FindChildren("*", "", true, false).OfType<MeshInstance3D>().ToArray();
                        var candidate = staged.Root.FindChildren("*", "", true, false).OfType<MeshInstance3D>().ToArray();
                        if (original.Length != candidate.Length) throw new InvalidOperationException("Incremental distant assembly changed mesh count.");
                        for (var index = 0; index < original.Length; index++)
                        {
                            if (original[index].GlobalTransform != candidate[index].GlobalTransform ||
                                original[index].Mesh.GetSurfaceCount() != candidate[index].Mesh.GetSurfaceCount())
                                throw new InvalidOperationException("Incremental distant assembly changed source transforms/surfaces.");
                            for (var surface = 0; surface < original[index].Mesh.GetSurfaceCount(); surface++)
                                if (!GD.VarToBytes(original[index].Mesh.SurfaceGetArrays(surface))
                                    .SequenceEqual(GD.VarToBytes(candidate[index].Mesh.SurfaceGetArrays(surface))))
                                    throw new InvalidOperationException("Incremental distant assembly changed source mesh arrays.");
                        }
                        GD.Print($"OPENNV_LOD_INCREMENTAL_PASS steps={steps} meshes={original.Length} arrays=exact transforms=exact");
                        if (terrainRoles.Count != 0)
                        {
                            var children = nif.ReadNode(nif.Roots.Single()).Children;
                            var expected = new[] { RuntimeNativeNifMeshBuilder.TerrainStreamRole.Terrain,
                                RuntimeNativeNifMeshBuilder.TerrainStreamRole.OrdinaryWater,
                                RuntimeNativeNifMeshBuilder.TerrainStreamRole.ReflectiveWater };
                            for (var slot = 0; slot < children.Length; ++slot)
                                if (children[slot] >= 0 && terrainRoles[children[slot]] != expected[slot])
                                    throw new InvalidOperationException("Terrain stream role differs from its source container slot.");
                        }
                        var missingOrdinary = omittedGeometry.Count(block => terrainRoles.GetValueOrDefault(block) ==
                            RuntimeNativeNifMeshBuilder.TerrainStreamRole.OrdinaryWater);
                        var missingReflective = omittedGeometry.Count(block => terrainRoles.GetValueOrDefault(block) ==
                            RuntimeNativeNifMeshBuilder.TerrainStreamRole.ReflectiveWater);
                        if (coverage.MissingOrdinaryWaterGeometries != missingOrdinary ||
                            coverage.MissingReflectiveWaterGeometries != missingReflective ||
                            coverage.OrdinaryWaterComplete && missingOrdinary != 0 ||
                            coverage.ReflectiveWaterComplete && missingReflective != 0 ||
                            omittedGeometry.Any(block => terrainRoles.GetValueOrDefault(block) ==
                                RuntimeNativeNifMeshBuilder.TerrainStreamRole.Unknown) &&
                                (coverage.OrdinaryWaterComplete || coverage.ReflectiveWaterComplete) ||
                            coverage.TerrainComplete != !omittedGeometry.Any(block => terrainRoles.GetValueOrDefault(block) is
                                RuntimeNativeNifMeshBuilder.TerrainStreamRole.Unknown or RuntimeNativeNifMeshBuilder.TerrainStreamRole.Terrain))
                            throw new InvalidOperationException("Missing water and unknown source draws were conflated with terrain coverage.");
                        GD.Print($"OPENNV_LOD_SOURCE_COVERAGE_PASS terrain={coverage.TerrainComplete} " +
                            $"missingOrdinaryWater={missingOrdinary} missingReflectiveWater={missingReflective} waterPixels=unbound");
                    }
                    finally { staged.Root.Free(); }
                }
                Aabb? bounds = null;
                foreach (var mesh in scene.Root.FindChildren("*", "", true, false).OfType<MeshInstance3D>().Where(mesh => mesh.Mesh is not null))
                {
                    var box = mesh.GlobalTransform * mesh.GetAabb();
                    bounds = bounds?.Merge(box) ?? box;
                }
                GD.Print($"OPENNV_NIF_SOURCE_BOUNDS metres={bounds}");
                foreach (var material in scene.Root.FindChildren("*", "", true, false).OfType<MeshInstance3D>()
                    .Where(mesh => mesh.Mesh is not null).SelectMany(mesh => Enumerable.Range(0, mesh.Mesh.GetSurfaceCount())
                        .Select(index => mesh.Mesh.SurfaceGetMaterial(index))).OfType<ShaderMaterial>()
                    .Where(material => material.HasMeta("opennv_nif_shader_flags2")))
                    GD.Print($"OPENNV_NIF_SOURCE_MATERIAL flags2={material.GetMeta("opennv_nif_shader_flags2").AsUInt32():x8} " +
                        $"environment={material.GetShaderParameter("use_environment").AsBool()} lightFade={material.GetShaderParameter("environment_light_fade").AsBool()}");
                GD.Print($"OPENNV_NIF_SOURCE_BUILD_PASS source={identity} nodes={scene.Nodes} surfaces={scene.Surfaces} vertices={scene.Vertices}");
                ExerciseOwnedMaterialSequences(scene.Root);
                GetTree().Quit();
                return;
            }
            if (OS.GetCmdlineUserArgs() is [var dataRoot, var model])
            {
                RuntimeLiveContentSource.Configure(dataRoot, RuntimeLiveContentSource.FalloutNewVegasGame);
                using var source = RuntimeLiveContentSource.Current!;
                if (!source.TryRead(model, null, out var bytes, out var identity)) throw new FileNotFoundException(model);
                Exercise(bytes, 0.0142875f, identity);
            }
            GD.Print("OPENNV_NIF_INSTANCE_AUDIT_PASS controllers=independent targets=instance-owned prototype=unchanged");
            GetTree().Quit();
        }
        catch (Exception error)
        {
            GD.PushError(error.ToString());
            GetTree().Quit(1);
        }
    }

    private void Exercise(byte[] bytes, float units, string label)
    {
        var prototype = new RuntimeNativeNifPrototype(bytes, units);
        var first = prototype.Instantiate();
        var second = prototype.Instantiate();
        try
        {
            AddChild(first); AddChild(second);
            var beforePrototype = Transforms(prototype.Scene.Root);
            var beforeFirst = Transforms(first);
            var beforeSecond = Transforms(second);
            var firstPlayer = first.FindChildren("*", "", true, false).OfType<RuntimeNifControllerPlayer>().Single();
            var secondPlayer = second.FindChildren("*", "", true, false).OfType<RuntimeNifControllerPlayer>().Single();
            var sequence = firstPlayer.ActiveSequence ?? throw new InvalidOperationException("No automatic source animation.");
            var range = firstPlayer.SequenceRange(sequence);
            firstPlayer.SeekSourceTime(range.StartTime + (range.StopTime - range.StartTime) * 0.271);
            if (Transforms(first).SequenceEqual(beforeFirst)) throw new InvalidOperationException("Instance clock did not move its target.");
            if (!Transforms(second).SequenceEqual(beforeSecond) || !Transforms(prototype.Scene.Root).SequenceEqual(beforePrototype))
                throw new InvalidOperationException("Instance playback mutated a sibling or its prototype.");
            var afterFirst = Transforms(first);
            secondPlayer.SeekSourceTime(range.StartTime + (range.StopTime - range.StartTime) * 0.713);
            if (Transforms(second).SequenceEqual(beforeSecond) || !Transforms(first).SequenceEqual(afterFirst))
                throw new InvalidOperationException("Second instance has a missing or shared animation owner.");
            GD.Print($"OPENNV_NIF_INSTANCE_SOURCE source={label} sequence={sequence} interval={range.StartTime:R}..{range.StopTime:R}");
        }
        finally { first.Free(); second.Free(); prototype.Scene.Root.Free(); }
    }

    private static Transform3D[] Transforms(Node3D root) => root.FindChildren("*", "", true, false)
        .OfType<Node3D>().Select(node => node.Transform).ToArray();

    private void ExercisePlaced(byte[] bytes, float units)
    {
        var prototype = new RuntimeNativeNifPrototype(bytes, units);
        var standalone = prototype.Instantiate();
        var placement = new Transform3D(new Basis(Vector3.Up, 0.37f).Scaled(Vector3.One * 1.3f), new Vector3(8, 3, -2));
        var placed = prototype.InstantiatePlaced(placement);
        try
        {
            AddChild(standalone); AddChild(placed);
            var authored = prototype.Scene.Root.GetChild<Node3D>(0).Transform;
            if (authored.IsEqualApprox(Transform3D.Identity) || !standalone.GetChild<Node3D>(0).Transform.IsEqualApprox(authored))
                throw new InvalidOperationException("Standalone NIF lost its non-identity authored root.");
            if (!placed.GetChild<Node3D>(0).GlobalTransform.IsEqualApprox(placement))
                throw new InvalidOperationException("Placed NIF composed the exported root over its reference placement.");
        }
        finally { standalone.Free(); placed.Free(); prototype.Scene.Root.Free(); }
    }

    private void ExerciseObservedPlacement(string dataRoot, string cellHex, string observationPath)
    {
        const float units = 0.0142875f;
        RuntimeLiveContentSource.Configure(dataRoot, RuntimeLiveContentSource.FalloutNewVegasGame);
        using var content = RuntimeLiveContentSource.Current!;
        using var records = FalloutPluginStack.Load(content.PluginSources);
        var scene = FalloutCellSceneReader.Read(records, records.RuntimeFormKey(Convert.ToUInt32(cellHex, 16)));
        using var observations = JsonDocument.Parse(File.ReadAllBytes(observationPath));
        var compared = 0;
        foreach (var row in observations.RootElement.EnumerateArray())
        {
            var reference = scene.References.Single(value => records.RuntimeFormId(value.FormKey) == Convert.ToUInt32(row.GetProperty("id").GetString(), 16));
            var model = scene.BaseObjects[reference.Base].ModelPath ?? throw new InvalidDataException("Observed reference has no source model.");
            if (!content.TryRead(model, null, out var bytes, out var identity)) throw new FileNotFoundException(model);
            var prototype = new RuntimeNativeNifPrototype(bytes, units);
            var placement = new Transform3D(GamebryoCoordinate.ConvertReferenceEuler(
                new Vector3(reference.RotationRadians[0], reference.RotationRadians[1], reference.RotationRadians[2]), reference.Scale),
                GamebryoCoordinate.ConvertVector(new Vector3(reference.Position[0], reference.Position[1], reference.Position[2])) * units);
            var instance = prototype.InstantiatePlaced(placement);
            try
            {
                AddChild(instance);
                var actual = instance.FindChildren("*", "", true, false).OfType<Node3D>()
                    .Where(node => node.HasMeta("opennv_nif_source_name")).ToArray();
                void Compare(JsonElement expected)
                {
                    var name = expected.GetProperty("name").GetString();
                    var node = actual.Single(value => value.GetMeta("opennv_nif_source_name").AsString() == name);
                    var values = expected.GetProperty("world").EnumerateArray().Select(value => value.GetSingle()).ToArray();
                    if (values.Length != 13) throw new InvalidDataException("Observed NiTransform has an invalid extent.");
                    var transform = new Transform3D(GamebryoCoordinate.ConvertBasis(values[..9], values[12], "observed placed node"),
                        GamebryoCoordinate.ConvertVector(new Vector3(values[9], values[10], values[11])) * units);
                    if (!node.GlobalTransform.IsEqualApprox(transform))
                        throw new InvalidOperationException($"Native placement differs: {reference.FormKey}/{name}: expected {transform}; actual {node.GlobalTransform}.");
                    compared++;
                    if (expected.TryGetProperty("children", out var children)) foreach (var child in children.EnumerateArray()) Compare(child);
                }
                Compare(row.GetProperty("node"));
                GD.Print($"OPENNV_PLACEMENT_SOURCE_PASS reference={reference.FormKey} source={identity} transformOwner=reference observedNodes={compared}");
            }
            finally { instance.Free(); prototype.Scene.Root.Free(); }
        }
        if (compared == 0) throw new InvalidDataException("No observed nodes were compared.");
        GD.Print($"OPENNV_NATIVE_PLACEMENT_AUDIT_PASS nodes={compared} comparison=converted-transform-approximate pixels=unverified");
    }

    private static byte[] Synthetic(bool animated = true, float? accumulationDistance = null)
    {
        var blocks = new (string Type, byte[] Bytes)[]
        {
            ("NiNode", Bytes(writer =>
            {
                writer.Write(0); writer.Write(0); writer.Write(animated ? 1 : -1); writer.Write((ushort)14); writer.Write((ushort)0);
                foreach (var value in new float[] { 5, 7, 11, 0, -1, 0, 1, 0, 0, 0, 0, 1, 2 }) writer.Write(value);
                writer.Write(0); writer.Write(-1); writer.Write(0); writer.Write(0);
            })),
            ("NiTransformController", Bytes(writer =>
            {
                writer.Write(-1); writer.Write((ushort)8);
                foreach (var value in new float[] { 1, 0, 0, 1 }) writer.Write(value);
                writer.Write(0); writer.Write(2);
            })),
            ("NiTransformInterpolator", Bytes(writer =>
            {
                for (var index = 0; index < 8; index++) writer.Write(float.MinValue);
                writer.Write(3);
            })),
            ("NiTransformData", Bytes(writer =>
            {
                if (accumulationDistance is { } distance)
                {
                    writer.Write(0U);
                    writer.Write(2U); writer.Write(1U);
                    foreach (var time in new[] { 0f, 1f })
                    { writer.Write(time); writer.Write(0f); writer.Write(time * distance); writer.Write(0f); }
                    writer.Write(0U);
                    return;
                }
                writer.Write(1); writer.Write(4U);
                for (var axis = 0; axis < 3; axis++)
                {
                    writer.Write(2); writer.Write(2U);
                    foreach (var time in new[] { 0f, 1f })
                    {
                        writer.Write(time); writer.Write(axis == 2 ? time * MathF.PI : 0);
                        writer.Write(0f); writer.Write(0f);
                    }
                }
                writer.Write(0); writer.Write(0);
            })),
        };
        return Bytes(writer =>
        {
            writer.Write(Encoding.ASCII.GetBytes("Gamebryo File Format, Version 20.2.0.7\n"));
            writer.Write(FalloutNifFile.Version); writer.Write((byte)1); writer.Write(FalloutNifFile.UserVersion);
            writer.Write(blocks.Length); writer.Write(34U); writer.Write(new byte[] { 1, 0, 1, 0, 1, 0 });
            writer.Write((ushort)blocks.Length);
            foreach (var block in blocks) { writer.Write(block.Type.Length); writer.Write(Encoding.ASCII.GetBytes(block.Type)); }
            for (var index = 0; index < blocks.Length; index++) writer.Write((ushort)index);
            foreach (var block in blocks) writer.Write(block.Bytes.Length);
            writer.Write(1); writer.Write(13); writer.Write(13); writer.Write("ArbitraryNode"u8);
            writer.Write(0U);
            foreach (var block in blocks) writer.Write(block.Bytes);
            writer.Write(1U); writer.Write(0);
        });
    }

    private static byte[] Bytes(Action<BinaryWriter> emit)
    {
        using var stream = new MemoryStream();
        using var writer = new BinaryWriter(stream);
        emit(writer);
        return stream.ToArray();
    }
}
