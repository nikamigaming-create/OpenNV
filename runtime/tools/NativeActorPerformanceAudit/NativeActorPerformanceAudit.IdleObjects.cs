using System.Diagnostics;
using System.Text.Json;
using System.Text.Json.Nodes;
using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.World.Actors;
using OpenNV.Runtime.World.Cells;

public partial class NativeActorPerformanceAudit
{
    // The pose on show is worked out anew in single precision after a load, so its last digit may differ: 0.00000014 was the most seen on
    // Freddie's exam pencil. This allows a thousandth of a millimetre. Clocks, phases, the held pose and every name must be the same.
    private const double ShownPoseTolerance = 1e-6;

    private static bool IsShownPose(string path) =>
        path.StartsWith(".Pose.Bones[", StringComparison.Ordinal) ||
        path.StartsWith(".Current.Animation.ResidualPose.Bones[", StringComparison.Ordinal);

    /// <summary>Names every value that two saved states do not share.</summary>
    private static IEnumerable<string> Changes(string path, JsonNode? first, JsonNode? second)
    {
        if (first is JsonObject left && second is JsonObject right)
            return left.Select(value => value.Key).Union(right.Select(value => value.Key))
                .SelectMany(name => Changes($"{path}.{name}", left[name], right[name]));
        if (first is JsonArray before && second is JsonArray after && before.Count == after.Count)
            return Enumerable.Range(0, before.Count).SelectMany(index => Changes($"{path}[{index}]", before[index], after[index]));
        if (IsShownPose(path) && first?.GetValueKind() == JsonValueKind.Number && second?.GetValueKind() == JsonValueKind.Number &&
            Math.Abs(first.GetValue<double>() - second.GetValue<double>()) <= ShownPoseTolerance) return [];
        return JsonNode.DeepEquals(first, second) ? [] : [$"{path}: {first?.ToJsonString() ?? "nothing"} became {second?.ToJsonString() ?? "nothing"}"];
    }

    private async Task OwnedIdleObjects(string dataRoot, string game, string actorId, string idleId)
    {
        RuntimeLiveContentSource.Configure(dataRoot, game,
            activePlugins: RuntimeLiveContentSource.ResolveVanillaPlugins(dataRoot), includeImplicitPlugins: false);
        using var content = RuntimeLiveContentSource.Current!;
        using var records = FalloutPluginStack.Load(content.PluginSources);
        var caller = records.RuntimeFormKey(Convert.ToUInt32(actorId, 16));
        var cell = FalloutCellSceneReader.Read(records, FalloutCellSceneReader.ParentCell(records.GetEffective(caller))!.Value);
        var placed = cell.References.Single(value => value.FormKey == caller);
        var idle = FalloutActorIdleSource.Resolve(records, idleId);
        if (idle.Objects.Count == 0) throw new InvalidDataException("Selected source idle has no authored object.");
        foreach (var item in idle.Objects)
        {
            if (!content.TryRead(item.ModelPath, null, out var bytes, out _))
                throw new FileNotFoundException(item.ModelPath);
            var model = FalloutNifFile.Read(bytes);
            var binding = new FalloutActorIdleObjectBinding(item.Form,
                FalloutActorFurnitureContinuation.RecordHash(records.GetEffective(item.Form)), item.ModelPath, model.Sha256);
            binding.ValidateModel(model);
            Reject(() => (binding with { Sha256 = new string('0', 64) }).ValidateModel(model));
        }
        static void Reject(Action action)
        {
            try { action(); }
            catch (Exception error) when (error is InvalidDataException) { return; }
            throw new InvalidDataException("Changed idle object was admitted.");
        }
        var globals = FalloutGlobalState.Read(records);
        var clock = new FalloutGameTime(globals, FalloutGameTimeBindings.Read(records),
            FalloutCalendar.Read(Path.Combine(Path.GetDirectoryName(dataRoot)!, game == RuntimeLiveContentSource.Fallout3Game ? "Fallout3.exe" : "FalloutNV.exe")));
        var quests = new FalloutQuestState(records);
        var fixture = new Node3D();
        AddChild(fixture);
        try
        {
            using var world = new FalloutReferenceWorld(records);
            world.LoadCell(cell);
            RuntimeNativeNpc Assemble(FalloutReferenceWorld owner)
            {
                var templates = owner.InitializeActorTemplates(caller, 1, globals);
                var actor = RuntimeNativeNpc.Create(records, content, placed, .0142875f,
                    (_, _, _, _) => new StandardMaterial3D(), owner.EquippedArmor(caller, 1, globals), templates,
                    owner.ActorAppearanceOverride(caller));
                try
                {
                    Transform3D Placement(FalloutPlacedReference reference) => new(
                        GamebryoCoordinate.ConvertReferenceEuler(new(reference.RotationRadians[0], reference.RotationRadians[1],
                            reference.RotationRadians[2]), reference.Scale),
                        GamebryoCoordinate.ConvertVector(new(reference.Position[0], reference.Position[1], reference.Position[2])) * .0142875f);
                    actor.Transform = Placement(placed);
                    actor.Combat = RuntimeNativeActorCombat.Attach(actor, actor.Skeleton, actor.Appearance.SkeletonPath,
                        owner, owner.Get(caller), records, content, 1, 1);
                    actor.ConfigureAi(records, quests, cell, Placement, clock: clock, globals: globals, world: owner);
                    fixture.AddChild(actor);
                    actor.SetProcess(false);
                    actor.SetPhysicsProcess(false);
                    actor.Combat.SetPhysicsProcess(false);
                    return actor;
                }
                catch
                {
                    actor.Free();
                    throw;
                }
            }
            async Task Settle(FalloutReferenceInstance state)
            {
                var timer = Stopwatch.StartNew();
                while (!state.AnimationSoundEvents.CanCapture && timer.Elapsed.TotalSeconds < 12)
                    await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
                if (!state.AnimationSoundEvents.CanCapture) throw new InvalidDataException("Source idle voices did not finish naturally.");
            }
            var warm = Assemble(world);
            using var warmLifetime = new PackageFixtureLifetime(warm);
            warm.PlayIdle(records, idleId);
            warm._Process(14.21);
            await Settle(world.Get(caller));
            if (!world.Get(caller).IdleRequestsCaptureReady)
                throw new InvalidDataException("Somebody holding an authored object cannot be saved.");
            string Movement(FalloutReferenceWorld owner) => JsonSerializer.Serialize(owner.Get(caller).CaptureIdleRequests!());
            var saved = JsonSerializer.Deserialize<FalloutActorIdleRequestsSnapshot>(Movement(world))!;
            var animation = saved.Current?.Animation ??
                throw new InvalidDataException("Source object idle has no retained independent continuation.");
            if (animation.Objects?.Count != idle.Objects.Count || animation.Clock.Complete)
                throw new InvalidDataException("Source idle lost its live objects or selected clock.");
            using var cold = new FalloutReferenceWorld(records);
            cold.LoadCell(cell);
            cold.Get(caller).IdleRequests = saved;
            var resumed = Assemble(cold);
            using var resumedLifetime = new PackageFixtureLifetime(resumed);
            await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
            void SamePose()
            {
                if (warm.AnimationError is not null || resumed.AnimationError is not null)
                    throw new InvalidDataException(warm.AnimationError ?? resumed.AnimationError);
                var first = warm.FindChildren("*", "", true, false).OfType<Node3D>()
                    .Where(value => value.HasMeta("opennv_animation_object_form")).ToArray();
                var second = resumed.FindChildren("*", "", true, false).OfType<Node3D>()
                    .Where(value => value.HasMeta("opennv_animation_object_form")).ToArray();
                if (first.Length != idle.Objects.Count || second.Length != first.Length)
                    throw new InvalidDataException("Cold native actor did not rebuild its actual authored objects.");
                for (var index = 0; index < first.Length; ++index)
                    if (first[index].GetMeta("opennv_animation_object_form").AsString() != second[index].GetMeta("opennv_animation_object_form").AsString() ||
                        !first[index].GlobalTransform.IsEqualApprox(second[index].GlobalTransform) || first[index].Visible != second[index].Visible)
                        throw new InvalidDataException("Cold source object binding, pose or visibility differs.");
                var changed = Enumerable.Range(0, warm.Skeleton.Node.GetBoneCount())
                    .Where(bone => !warm.Skeleton.Node.GetBonePose(bone).IsEqualApprox(resumed.Skeleton.Node.GetBonePose(bone)))
                    .Select(bone => $"{warm.Skeleton.Node.GetBoneName(bone)}: {warm.Skeleton.Node.GetBonePose(bone)} became {resumed.Skeleton.Node.GetBonePose(bone)}")
                    .ToArray();
                if (changed.Length != 0)
                    throw new InvalidDataException($"Cold source idle changed {changed.Length} skeleton bones. {string.Join("; ", changed.Take(4))}");
            }
            SamePose();
            warm._Process(.39);
            resumed._Process(.39);
            await Settle(world.Get(caller));
            await Settle(cold.Get(caller));
            await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
            SamePose();
            var changes = Changes("", JsonNode.Parse(Movement(world)), JsonNode.Parse(Movement(cold))).ToArray();
            if (changes.Length != 0)
                throw new InvalidDataException($"Cold source object idle changed {changes.Length} saved values. {string.Join("; ", changes.Take(12))}");
            Console.WriteLine("OPENNV_NATIVE_OWNED_IDLE_OBJECTS_PASS sourceObjects=true changedNifRefused=true nativeAttachment=true coldBones=true coldObjects=true suffix=true sourceClock=true recording=false ordinarySandbox=unimplemented parity=unverified");
        }
        finally
        {
            fixture.Free();
            RuntimeLiveContentSource.Clear();
        }
    }
}
