using Godot;
using OpenNV.Runtime;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.World.Cells;

public partial class NativeReferencePresentationAudit : Node3D
{
    public override void _Ready()
    {
        Node3D? root = null;
        RuntimeNativeNifPrototype? prototype = null;
        try
        {
            var args = OS.GetCmdlineUserArgs();
            if (args is [var exteriorMode, var exteriorRoot] && exteriorMode is "--exterior-index" or "--exterior-statics")
            {
                AuditExteriorIndex(exteriorRoot, exteriorMode == "--exterior-statics");
                GetTree().Quit();
                return;
            }
            if (args.Length != 1) throw new ArgumentException("Reference presentation audit needs one owned root.");
            RuntimeLiveContentSource.Configure(args[0], RuntimeLiveContentSource.FalloutNewVegasGame);
            using var content = RuntimeLiveContentSource.Current!;
            using var records = FalloutPluginStack.Load(content.PluginSources);
            using var world = new FalloutReferenceWorld(records);
            var cell = FalloutCellSceneReader.Read(records, FalloutDialogueTopic.Find(records, "CELL", "GSDocMitchellHouse").FormKey);
            world.LoadCell(cell);
            if (!ReferenceEquals(FalloutCellSceneReader.ReadDefinition(records, cell.Cell.FormKey),
                    FalloutCellSceneReader.ReadDefinition(records, cell.Cell.FormKey)))
                throw new InvalidOperationException("Immutable cell definition was decoded again for the same source stack.");
            var cards = new[] { "TempRorschachTest01REF" }
                .Select(name => cell.References.Single(reference => reference.EditorId == name)).ToArray();
            var path = cell.BaseObjects[cards[0].Base].ModelPath!;
            if (!content.TryRead(path, null, out var bytes, out _)) throw new FileNotFoundException("Owned model is absent.", path);
            var units = RuntimeConfiguration.Load().World.GameUnitsToMeters;
            prototype = new(bytes, units);
            root = new Node3D();
            AddChild(root);
            var materializations = 0;
            var projection = new RuntimeNativeReferencePresentation(world, cards, reference =>
            {
                materializations++;
                var transform = new Transform3D(new Basis(Vector3.Up, -reference.RotationRadians[2]),
                    GamebryoCoordinate.ConvertVector(new(reference.Position[0], reference.Position[1], reference.Position[2])) * units);
                var node = prototype.InstantiatePlaced(transform);
                root.AddChild(node);
                return node;
            });
            root.AddChild(projection);
            var scene = cell with { References = cards };
            var events = new RuntimeNativeReferenceEvents();
            events.Configure(records, world, new(records), scene, root, new((_, _) => false, _ => { }),
                _ => Transform3D.Identity, units, 1);
            root.AddChild(events);
            events.SetProcess(false);
            var first = projection.Resolve(cards[0].FormKey)!;
            // An unplaced resource clone is the mutation control, not a second
            // gameplay reference with invented source identity or placement.
            var second = prototype.Instantiate();
            root.AddChild(second);
            static MeshInstance3D Target(Node3D node) => node.FindChildren("*", "", true, false).OfType<MeshInstance3D>()
                .Single(mesh => mesh.GetMeta("opennv_nif_source_name", "").AsString() == "PipBoyCard01:0");
            if (events.AimedPresentation(Target(first)) != first || events.AimedPresentation(Target(second)) is not null)
                throw new InvalidOperationException("Late materialization did not bind the owned reference exclusively.");
            events.SetResidency(scene, root);
            if (events.AimedPresentation(Target(first)) != first)
                throw new InvalidOperationException("Event residency ignored the presentation index for a source model without root metadata.");
            var otherMaterial = Target(second).GetActiveMaterial(0);
            var originalMaterial = Target(first).GetActiveMaterial(0);
            projection.Apply(new(FalloutReferenceEffectKind.Texture, cards[0].FormKey, cards[0].FormKey,
                NodeName: "PipBoyCard01:0", TexturePath: "clutter/rorchachtest/InkBlot02"));
            if (Target(first).GetActiveMaterial(0) == originalMaterial || Target(second).GetActiveMaterial(0) != otherMaterial)
                throw new InvalidOperationException("Texture replacement mutated the shared source material.");
            var replacement = Target(first).GetActiveMaterial(0);
            var texture = replacement switch
            {
                StandardMaterial3D standard => standard.AlbedoTexture,
                ShaderMaterial shader when shader.ResourceName == NativeNifLightingMaterial.ResourceIdentity => shader.GetShaderParameter("base_map").AsGodotObject() as Texture2D,
                ShaderMaterial shader when shader.ResourceName == NativeNifEffectMaterial.ResourceIdentity => shader.GetShaderParameter("source_texture").AsGodotObject() as Texture2D,
                _ => null,
            };
            if (texture?.GetMeta("opennv_logical_texture").AsString() != "textures/clutter/rorchachtest/InkBlot02.dds")
                throw new InvalidOperationException("The actual material does not bind the requested owned texture.");
            world.SetEnabled(cards[0].FormKey, true);
            projection.Apply(new(FalloutReferenceEffectKind.ReferenceEnable, cards[0].FormKey, cards[0].FormKey, Enable: true));
            projection.Advance(0);
            if (!first.Visible || !second.Visible || materializations != 1) throw new InvalidOperationException("Enabling a reference rebuilt it or changed the control instance.");
            var changes = 0;
            void Changed(FalloutFormKey _) => ++changes;
            world.PresentationChanged += Changed;
            for (var frame = 0; frame < 120; ++frame) projection.Advance(1d / 144);
            if (!first.Visible || changes != 0 || world.PendingEnableWorkCount != 0)
                throw new InvalidOperationException("Unchanged presentation generated visibility work.");
            world.PresentationChanged -= Changed;
            var state = world.Get(cards[0].FormKey);
            state.Taken = true;
            projection.Advance(0);
            if (first.Visible) throw new InvalidOperationException("Pickup failed to invalidate native visibility.");
            state.Taken = false;
            projection.Advance(0);
            state.Enabled = false;
            projection.Advance(0);
            if (first.Visible) throw new InvalidOperationException("Direct destruction disable failed to invalidate native visibility.");
            state.Enabled = true;
            projection.Advance(0);
            if (!first.Visible) throw new InvalidOperationException("Direct enable failed to restore native visibility.");
            world.SetEnabled(cards[0].FormKey, false, true);
            projection.Advance(.1);
            if (!first.Visible || !world.IsEnabled(cards[0].FormKey) || Target(first).Transparency <= 0 || Target(second).Transparency != 0)
                throw new InvalidOperationException("A fading reference disabled early, lacked opacity or faded the shared control instance.");
            world.SetEnabled(cards[0].FormKey, true, true);
            for (var frame = 0; frame < 60; frame++) projection.Advance(1d / 60);
            if (Target(first).Transparency != 0 || !first.Visible) throw new InvalidOperationException("Cancelled disable failed to recover opacity.");
            world.SetEnabled(cards[0].FormKey, false);
            projection.Apply(new(FalloutReferenceEffectKind.ReferenceEnable, cards[0].FormKey, cards[0].FormKey));
            projection.Advance(0);
            if (first.Visible || first.ProcessMode != ProcessModeEnum.Disabled ||
                first.FindChildren("*", "", true, false).OfType<CollisionObject3D>().Any(collision => collision.CollisionLayer != 0 || collision.CollisionMask != 0))
                throw new InvalidOperationException("Disable left rendering, processing or contact queries active.");
            world.SetEnabled(cards[0].FormKey, true);
            projection.Advance(0);
            var residencyTiming = new Dictionary<string, double>();
            projection.SetResidency([], _ => throw new InvalidOperationException("Inactive cache constructed new 3D."), _ => true, residencyTiming);
            string[] phases = ["index", "exchange", "settle"];
            if (residencyTiming.Count != phases.Length || phases.Any(phase =>
                    !residencyTiming.TryGetValue("reference-residency-" + phase, out var elapsed) || !double.IsFinite(elapsed) || elapsed < 0))
                throw new InvalidOperationException("Residency phase timing is incomplete or invalid.");
            events.SetResidency(scene with { References = [] }, root);
            if (events.AimedPresentation(Target(first)) is not null || events.TryActivate(Target(first)))
                throw new InvalidOperationException("Warm nonresident geometry retained gameplay activation.");
            if (projection.Nodes.Count != 0 || projection.WarmNodeCount != 1 || first.Visible ||
                first.ProcessMode != ProcessModeEnum.Disabled || !projection.HasPrepared(cards[0].FormKey))
                throw new InvalidOperationException("Warm 3D remained resident or was discarded.");
            projection.SetResidency(cards, _ => throw new InvalidOperationException("Boundary reversal rebuilt warm 3D."));
            events.SetResidency(scene, root);
            if (events.AimedPresentation(Target(first)) != first)
                throw new InvalidOperationException("Warm reentry lost the reference's native interaction binding.");
            if (projection.Resolve(cards[0].FormKey) != first || !first.Visible || projection.WarmNodeCount != 0 || materializations != 1 ||
                Target(first).GetActiveMaterial(0) != replacement)
                throw new InvalidOperationException("Boundary reversal lost the original instance or its material state.");
            projection.SetResidency([], _ => null, _ => false);
            if (projection.WarmNodeCount != 0 || projection.HasPrepared(cards[0].FormKey) || GodotObject.IsInstanceValid(first))
                throw new InvalidOperationException("Expired warm 3D was not evicted.");
            var failedMaterializations = 0;
            projection.SetResidency(cards, _ =>
            {
                failedMaterializations++;
                return null;
            });
            for (var attempt = 0; attempt < 120; attempt++)
                if (projection.Resolve(cards[0].FormKey) is not null)
                    throw new InvalidOperationException("Missing source geometry acquired a proxy presentation.");
            if (failedMaterializations != 1)
                throw new InvalidOperationException("Missing source geometry was retried on every query.");
            projection.SetResidency(cards, _ =>
            {
                failedMaterializations++;
                return null;
            });
            _ = projection.Resolve(cards[0].FormKey);
            if (failedMaterializations != 2)
                throw new InvalidOperationException("A changed residency retained an obsolete materialization failure.");
            var registered = prototype.Instantiate();
            root.AddChild(registered);
            projection.Register(cards[0].FormKey, registered);
            if (projection.Resolve(cards[0].FormKey) != registered || failedMaterializations != 2)
                throw new InvalidOperationException("Explicit source publication did not replace its earlier negative resolution.");
            GD.Print("OPENNV_NATIVE_REFERENCE_PRESENTATION_AUDIT_PASS sharedModel=true instanceTexture=true ownedDds=true enable=true disable=true noRebuild=true fadeOpacity=true reversal=true warmBoundary=true indexedEvents=true lateMaterialization=true inactiveContactsRejected=true boundedEviction=true pixels=unverified");
            GetTree().Quit();
        }
        catch (Exception error)
        {
            GD.PushError(error.ToString());
            GetTree().Quit(1);
        }
        finally
        {
            root?.Free();
            prototype?.Scene.Root.Free();
        }
    }

    private void AuditExteriorIndex(string ownedRoot, bool includeStatics)
    {
        RuntimeLiveContentSource.Configure(ownedRoot, RuntimeLiveContentSource.FalloutNewVegasGame);
        using var content = RuntimeLiveContentSource.Current!;
        using var records = FalloutPluginStack.Load(content.PluginSources);
        var interior = FalloutCellSceneReader.Read(records, FalloutDialogueTopic.Find(records, "CELL", "GSDocMitchellHouse").FormKey);
        var exit = FalloutDoorTransitionResolver.ResolveInteriorExits(records, interior).Single();
        var position = exit.SourceDoor.Teleport!.Position;
        var diameter = checked((int)FalloutInstallationSettings.Read(content).Unsigned("General", "uGridsToLoad"));
        var grid = new FalloutExteriorGrid(records);
        var first = grid.Resolve(exit.DestinationWorldspace, exit.DestinationScene.Cell.FormKey, position[0], position[1], diameter);
        var second = grid.Resolve(exit.DestinationWorldspace, exit.DestinationScene.Cell.FormKey, position[0] + 4096, position[1], diameter);
        using var world = new FalloutReferenceWorld(records);
        world.LoadCell(first.Scene);
        var root = new Node3D();
        AddChild(root);
        var prototypes = new Dictionary<string, RuntimeNativeNifPrototype>(StringComparer.OrdinalIgnoreCase);
        Node3D? Materialize(FalloutPlacedReference reference)
        {
            var path = first.Scene.BaseObjects[reference.Base].ModelPath ?? throw new InvalidDataException("Source static has no model.");
            if (!prototypes.TryGetValue(path, out var prototype))
            {
                if (!content.TryRead(path, null, out var bytes, out _)) throw new FileNotFoundException(path);
                prototype = new(bytes, RuntimeConfiguration.Load().World.GameUnitsToMeters);
                prototypes.Add(path, prototype);
            }
            var units = RuntimeConfiguration.Load().World.GameUnitsToMeters;
            var transform = new Transform3D(GamebryoCoordinate.ConvertReferenceEuler(
                new(reference.RotationRadians[0], reference.RotationRadians[1], reference.RotationRadians[2]), reference.Scale),
                GamebryoCoordinate.ConvertVector(new(reference.Position[0], reference.Position[1], reference.Position[2])) * units);
            var node = prototype.InstantiatePlaced(transform);
            root.AddChild(node);
            return node;
        }
        var projection = new RuntimeNativeReferencePresentation(world, first.Scene.References, Materialize);
        root.AddChild(projection);
        try
        {
            var selected = 0;
            var failures = 0;
            if (includeStatics)
            {
                var next = second.Scene.References.Select(reference => reference.FormKey).ToHashSet();
                foreach (var reference in first.Scene.References.Where(reference => !next.Contains(reference.FormKey) &&
                    first.Scene.BaseObjects[reference.Base].Signature == "STAT" &&
                    first.Scene.BaseObjects[reference.Base].ModelPath is not null).Take(32))
                {
                    try
                    {
                        if (projection.Resolve(reference.FormKey) is not null) selected++;
                    }
                    catch (Exception error) when (error is IOException or InvalidDataException or NotSupportedException)
                    {
                        failures++;
                        GD.Print($"OPENNV_EXTERIOR_RESIDENCY_SOURCE_FAILURE reference={reference.FormKey} error={error.Message}");
                    }
                }
                CompareTraversalStrategies(root);
            }
            world.LoadCell(second.Scene);
            world.UnloadCell(first.Scene.Cell.FormKey);
            var timing = new Dictionary<string, double>();
            projection.SetResidency(second.Scene.References, _ => null, _ => includeStatics, timing);
            if (timing.Count != 3 || timing.Values.Any(value => !double.IsFinite(value) || value < 0))
                throw new InvalidDataException("Owned exterior residency timings are incomplete.");
            GD.Print($"OPENNV_EXTERIOR_RESIDENCY_INDEX firstReferences={first.Scene.References.Count} secondReferences={second.Scene.References.Count} " +
                $"phases={System.Text.Json.JsonSerializer.Serialize(timing)} sampledStaticReferences={selected} sourceFailures={failures} warmNodes={projection.WarmNodeCount} gameplayAndStreaming=unverified");
        }
        finally
        {
            root.Free();
            foreach (var prototype in prototypes.Values) prototype.Scene.Root.Free();
        }
    }

    private static void CompareTraversalStrategies(Node root)
    {
        static List<Node> Snapshot(Node root)
        {
            var result = new List<Node>();
            var pending = new Stack<Node>();
            void Push(Node parent)
            {
                var children = parent.GetChildren();
                using var owner = (Godot.Collections.Array)children;
                for (var i = children.Count - 1; i >= 0; i--) pending.Push(children[i]);
            }
            Push(root);
            while (pending.TryPop(out var node))
            {
                result.Add(node);
                Push(node);
            }
            return result;
        }
        var baseline = OpenNV.Runtime.SceneGraph.NodeTraversal.Descendants<Node>(root).ToArray();
        if (!baseline.SequenceEqual(Snapshot(root))) throw new InvalidDataException("Indexed traversal changed the source tree order.");
        var syntheticRoot = new Node();
        var first = new Node();
        var removed = new Node();
        var added = new Node();
        syntheticRoot.AddChild(new Node(), false, Node.InternalMode.Front);
        syntheticRoot.AddChild(first);
        syntheticRoot.AddChild(removed);
        var grandchild = new Node();
        first.AddChild(grandchild);
        try
        {
            if (!OpenNV.Runtime.SceneGraph.NodeTraversal.Descendants<Node>(syntheticRoot, first).SequenceEqual([removed]))
                throw new InvalidDataException("Traversal included an internal child or an excluded subtree.");
            using var walk = OpenNV.Runtime.SceneGraph.NodeTraversal.Descendants<Node>(syntheticRoot).GetEnumerator();
            if (!walk.MoveNext() || walk.Current != first) throw new InvalidDataException("Traversal did not start in child order.");
            syntheticRoot.RemoveChild(removed);
            syntheticRoot.AddChild(added);
            if (!walk.MoveNext() || walk.Current != grandchild || !walk.MoveNext() || walk.Current != removed || walk.MoveNext())
                throw new InvalidDataException("Traversal did not preserve its pending child snapshot across mutation.");
        }
        finally
        {
            removed.Free();
            syntheticRoot.Free();
        }
        const int iterations = 20;
        var start = System.Diagnostics.Stopwatch.GetTimestamp();
        for (var i = 0; i < iterations; i++) _ = Snapshot(root);
        var snapshotMs = System.Diagnostics.Stopwatch.GetElapsedTime(start).TotalMilliseconds;
        start = System.Diagnostics.Stopwatch.GetTimestamp();
        for (var i = 0; i < iterations; i++) _ = OpenNV.Runtime.SceneGraph.NodeTraversal.Descendants<Node>(root).ToArray();
        var indexedMs = System.Diagnostics.Stopwatch.GetElapsedTime(start).TotalMilliseconds;
        GD.Print($"OPENNV_RESIDENCY_TRAVERSAL_COMPARE nodes={baseline.Length} iterations={iterations} snapshotMs={snapshotMs:F3} indexedMs={indexedMs:F3} pendingChildMutation=verified");
    }
}
