using OpenNV.Runtime.SceneGraph;
using System.Text.Json;
using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.World.Actors;
using OpenNV.Runtime.World.Cells;

public partial class NativeActorCombatAudit : Node3D
{
    private static void CheckArrival(FalloutPluginStack records)
    {
        var actor = new RuntimeNativeActorCombat();
        var placement = new FalloutReferencePlacement(records.EffectiveRecords("CELL").First().FormKey,
            [12, -40, 72], [0, 0, 0]);
        try
        {
            void CheckBinding()
            {
                if (actor.PackagePlayerPlacement() != placement || actor.PackagePlayer is not null)
                    throw new InvalidOperationException("Package placement was lost or became a live combat target.");
            }
            actor.BindPackagesAtArrival(placement, CheckBinding);
            if (actor.PackagePlayerPlacement() is not null) throw new InvalidOperationException("Arrival survived binding.");
            var failure = new InvalidDataException("Fixture rejects a package.");
            try
            {
                actor.BindPackagesAtArrival(placement, () =>
            {
                CheckBinding();
                throw failure;
            });
            }
            catch (InvalidDataException error) when (ReferenceEquals(error, failure)) { }
            if (actor.PackagePlayerPlacement() is not null) throw new InvalidOperationException("Arrival survived rejection.");
        }
        finally { actor.Free(); }
        GD.Print("OPENNV_ACTOR_ARRIVAL_PASS scoped=true detached=true failureCleanup=true");
    }

    private static void CheckDefense(string root, string campaign)
    {
        RuntimeLiveContentSource.Configure(root, campaign,
            activePlugins: RuntimeLiveContentSource.ResolveVanillaPlugins(root), includeImplicitPlugins: false);
        using var content = RuntimeLiveContentSource.Current!;
        using var records = FalloutPluginStack.Load(content.PluginSources);
        CheckArrival(records);
        float full = new FalloutActorDefense(0, 0).Absorb(records, 100);
        float light = new FalloutActorDefense(0, 23).Absorb(records, 100);
        float heavy = new FalloutActorDefense(0, 99).Absorb(records, 100);
        float threshold = new FalloutActorDefense(30, 23).Absorb(records, 100);
        if (!Mathf.IsEqualApprox(full, 100) || !Mathf.IsEqualApprox(light, 77) ||
            !Mathf.IsEqualApprox(heavy, records.IsStandaloneFallout3 ? 15 : 20) ||
            !Mathf.IsEqualApprox(threshold, records.IsStandaloneFallout3 ? 77 : 47))
            throw new InvalidOperationException($"Armor mismatch {full} {light} {heavy} {threshold}.");
        float Rate(int agility) => FalloutWeaponReloadSpeed.FromSource(records, value =>
            value == 10 && !records.IsStandaloneFallout3 ? agility : throw new InvalidOperationException("Unneeded actor value."), [], _ => 1);
        var slow = Rate(1);
        var fast = Rate(10);
        var boosted = FalloutWeaponReloadSpeed.FromSource(records, _ => 10, [new(37, 3, 1.25f, [])], _ => 1);
        if ((records.IsStandaloneFallout3 ? slow != 1 || fast != 1 : fast <= slow) || !Mathf.IsEqualApprox(boosted, fast * 1.25f))
            throw new InvalidOperationException($"Reload clock mismatch {slow} {fast} {boosted}.");
        GD.Print($"OPENNV_DEFENSE campaign={campaign} full={full} light={light} heavy={heavy} threshold={threshold} " +
            $"reloadLow={slow} reloadHigh={fast} reloadPerk={boosted}");
    }

    public override async void _Ready()
    {
        try
        {
            var args = OS.GetCmdlineUserArgs();
            if (args is [var root, "--defense", var campaign])
            {
                CheckDefense(root, campaign);
                GetTree().Quit();
                return;
            }
            RuntimeLiveContentSource.Configure(args[0], RuntimeLiveContentSource.FalloutNewVegasGame);
            using var content = RuntimeLiveContentSource.Current!;
            using var records = FalloutPluginStack.Load(content.PluginSources);
            var globals = FalloutGlobalState.Read(records);
            if (args.Length is 4 or 5 && args[1] is "--retaliation" or "--ambient" or "--package-motion" or "--hit-reaction" or "--radius-warning" or "--sloped-retaliation" or "--attack-range-cold")
            {
                await ExerciseRetaliation(records, content, globals, args[2], args[3], args.Length == 5 && args[4] == "--unarmed",
                    args[1] is not ("--retaliation" or "--sloped-retaliation" or "--attack-range-cold"), args[1] == "--package-motion", args[1] == "--hit-reaction",
                    args[1] == "--radius-warning", args[1] == "--sloped-retaliation", args[1] == "--attack-range-cold");
                GetTree().Quit();
                return;
            }
            if (args.Length == 3 && args[1] == "--player-target")
            {
                await ExercisePlayerTarget(records, content, globals, args[2]);
                GetTree().Quit();
                return;
            }
            if (args.Length == 5 && args[1] == "--companion-combat")
            {
                await ExerciseCompanionCombat(records, content, globals, args[2], args[3], args[4]);
                await ExerciseCompanionCombat(records, content, globals, args[2], args[3], args[4], emptyMagazine: true);
                GetTree().Quit();
                return;
            }
            if (args.Length is 4 or 5 && args[1] == "--follow")
            {
                await ExerciseFollow(records, content, globals, args[2], args[3], args.Length == 5 ? args[4] : null);
                GetTree().Quit();
                return;
            }
            if (args.Length == 4 && args[1] == "--raised-follow")
            {
                await ExerciseRaisedFollow(records, content, globals, args[2], args[3]);
                GetTree().Quit();
                return;
            }
            foreach (var hex in args.Skip(1)) await Exercise(records, content, globals, hex);
            GD.Print("OPENNV_NATIVE_ACTOR_COMBAT_AUDIT_PASS sourceContacts=true health=true ragdoll=true deathInventory=true coldRestore=true ordinaryGameplay=separate");
            GetTree().Quit();
        }
        catch (Exception error)
        {
            GD.PushError("OPENNV_NATIVE_ACTOR_COMBAT_AUDIT_FAIL " + error);
            GetTree().Quit(1);
        }
    }

    private async Task Exercise(FalloutPluginStack records, RuntimeLiveContentSource content, FalloutGlobalState globals, string hex)
    {
        var key = records.RuntimeFormKey(Convert.ToUInt32(hex, 16));
        var cell = FalloutCellSceneReader.Read(records, FalloutCellSceneReader.ParentCell(records.GetEffective(key))!.Value);
        var placed = cell.References.Single(value => value.FormKey == key);
        using var world = new FalloutReferenceWorld(records);
        world.LoadCell(cell);
        world.InitializeActorTemplates(key, 1, globals);
        if (FalloutActorHealthSource.StartsDead(records, placed.Base, world.Get(key).Templates))
        {
            await ExerciseAuthoredCorpse(records, content, world, cell, placed);
            return;
        }
        var actor = RuntimeNativeCreature.Create(records, content, placed, world.Get(key), .0142875f);
        // This is a component physics fixture at the actual reference position.
        // The ordinary run separately uses resident source LAND and user input.
        actor.Transform = new(GamebryoCoordinate.ConvertReferenceEuler(new(placed.RotationRadians[0], placed.RotationRadians[1], placed.RotationRadians[2]), placed.Scale),
            GamebryoCoordinate.ConvertVector(new(placed.Position[0], placed.Position[1], placed.Position[2])) * .0142875f);
        AddChild(actor);
        var floor = new StaticBody3D { Position = actor.GlobalPosition - Vector3.Up * .05f };
        floor.AddChild(new CollisionShape3D { Shape = new BoxShape3D { Size = new(20, .1f, 20) } });
        AddChild(floor);
        RuntimeNativeActorContacts.Configure(actor, actor.Skeleton, 2);
        actor.Combat = RuntimeNativeActorCombat.Attach(actor, actor.Skeleton, actor.Appearance.SkeletonPath, world, world.Get(key), records, content, 2, 3);
        try
        {
            await Frames(3);
            var contact = actor.FindChildren("*", "Area3D", true, false).OfType<Area3D>()
                .First(area => actor.Combat.HitPart(area) == 0);
            var health = world.Health(key).Current;
            var defense = world.Defense(key, 1, globals);
            var first = actor.Combat.Hit(contact, new(health / 4, 1, 100, 1), records.RuntimeFormKey(0x14), 1, globals);
            var expected = health - defense.Absorb(records, health / 4);
            if (first.Dead || first.HealthAfter != expected) throw new InvalidDataException("Nonfatal source hit did not preserve life.");
            var died = actor.Combat.Hit(contact, new(health * 10, 1, 100, 1), records.RuntimeFormKey(0x14), 1, globals);
            if (!died.Died || !actor.Combat.Dead) throw new InvalidDataException("Fatal source hit did not publish death.");
            var initial = world.Get(key).Capture().Ragdoll!;
            await Frames(180);
            var fallen = world.Get(key).Capture().Ragdoll!;
            if (fallen.Bodies.Any(body => body.Transform.Any(value => !float.IsFinite(value))) ||
                !fallen.Bodies.Any(body => MathF.Abs(body.Transform[10] - initial.Bodies.Single(old => old.SourceBody == body.SourceBody).Transform[10]) > .03f))
                throw new InvalidDataException("Source ragdoll did not fall or became nonfinite.");
            var minY = fallen.Bodies.Min(body => body.Transform[10]);
            var maxY = fallen.Bodies.Max(body => body.Transform[10]);
            if (minY < floor.GlobalPosition.Y - .2f || maxY > actor.GlobalPosition.Y + 4)
                throw new InvalidDataException($"Ragdoll escaped its floor/joints: minimum={minY}, maximum={maxY}, floor={floor.GlobalPosition.Y}.");
            var inventory = world.Inventory(key, 1, globals).Contents;
            var before = inventory.Items.Sum(item => item.Count);
            var player = new FalloutPlayerInventory();
            foreach (var item in inventory.Items.ToArray()) inventory.TransferTo(player, item.FormKey, item.Count);
            if (player.Items.Sum(item => item.Count) != before || inventory.Items.Count != 0) throw new InvalidDataException("Corpse loot transfer lost items.");
            var saved = JsonSerializer.Deserialize<FalloutReferenceSnapshot>(JsonSerializer.Serialize(world.Get(key).Capture()))!;
            var authoredTransform = actor.Transform;
            actor.Free();
            using var restored = new FalloutReferenceWorld(records);
            restored.Restore([saved]);
            restored.LoadCell(cell);
            var cold = RuntimeNativeCreature.Create(records, content, placed, restored.Get(key), .0142875f);
            cold.Transform = authoredTransform;
            RuntimeNativeActorContacts.Configure(cold, cold.Skeleton, 2);
            GamebryoReferenceEnableRuntime.Apply(cold, false);
            cold.Combat = RuntimeNativeActorCombat.Attach(cold, cold.Skeleton, cold.Appearance.SkeletonPath, restored, restored.Get(key), records, content, 2, 3);
            // Production builds the whole cell off-tree before mounting it.
            // Exercise that ordering, including the parent's Ready traversal.
            var coldCell = new Node3D();
            coldCell.AddChild(cold);
            AddChild(coldCell);
            try
            {
                var initialized = new TaskCompletionSource();
                Callable.From(() => initialized.SetResult()).CallDeferred();
                await initialized.Task;
                if (cold.Combat.Error is not null) throw new InvalidDataException(cold.Combat.Error);
                var bodies = cold.FindChildren("*", "RigidBody3D", true, false).OfType<RigidBody3D>().ToArray();
                if (bodies.Any(body => body.CollisionLayer != 0 || body.CollisionMask != 0))
                    throw new InvalidDataException("Deferred death re-enabled a disabled reference's collision.");
                GamebryoReferenceEnableRuntime.Apply(cold, true);
                if (bodies.Length != saved.Ragdoll!.Bodies.Count || bodies.Any(body => !body.IsInsideTree() || body.CollisionLayer != 2))
                    throw new InvalidDataException("Cold corpse lacks live queryable source bodies.");
                if (cold.FindChildren("*", "Area3D", true, false).OfType<Area3D>().Any(area => area.CollisionLayer != 0))
                    throw new InvalidDataException("Reference enable resurrected living contacts on a corpse.");
                var after = restored.Get(key).Capture();
                if (!restored.IsDead(key) || restored.Inventory(key, 1, globals).Contents.Items.Count != 0 ||
                    !after.Ragdoll!.Bodies.Zip(saved.Ragdoll!.Bodies).All(pair => pair.First.Transform.Zip(pair.Second.Transform).All(v => MathF.Abs(v.First - v.Second) < .0002f)))
                    throw new InvalidDataException("Cold corpse lost pose, resurrected, or rerolled its inventory.");
                await Frames(3);
                var center = bodies[0].GlobalPosition;
                using var query = NativeRays.Between(center + Vector3.Up * 2, center - Vector3.Up, 2);
                var hit = GetWorld3D().DirectSpaceState.IntersectRay(query);
                if (hit.Count == 0 || RuntimeNativeActorCombat.Find(hit["collider"].AsGodotObject() as Node) != cold.Combat)
                    throw new InvalidDataException("Cold corpse cannot be targeted through the normal physics query.");
                GD.Print($"OPENNV_ACTOR_COMBAT_SOURCE_PASS reference={key} health={health} bodies={fallen.Bodies.Count} lootTransferred={before} floor={floor.GlobalPosition.Y} range={minY}..{maxY}");
            }
            finally { coldCell.Free(); }
        }
        finally
        {
            if (IsInstanceValid(actor)) actor.Free();
            floor.Free();
        }
    }

    private async Task Frames(int count)
    {
        for (var i = 0; i < count; i++)
        {
            await ToSignal(GetTree(), SceneTree.SignalName.PhysicsFrame);
            await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        }
    }
}
