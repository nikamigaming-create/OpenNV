using Godot;
using OpenNV.Runtime;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.World.Actors;
using OpenNV.Runtime.World.Cells;

public partial class NativeActorPerformanceAudit
{
    /// <summary>A guard who is given something else to do before the first step to the post no longer holds up a save for that post.</summary>
    private void GuardRelieved(string root, string actorId, string guardId)
    {
        RuntimeLiveContentSource.Configure(root, RuntimeLiveContentSource.Fallout3Game,
            activePlugins: RuntimeLiveContentSource.ResolveVanillaPlugins(root), includeImplicitPlugins: false);
        var content = RuntimeLiveContentSource.Current!;
        using var records = FalloutPluginStack.Load(content.PluginSources);
        using var world = new FalloutReferenceWorld(records);
        var caller = FalloutDialogueTopic.Find(records, "ACHR", actorId).FormKey;
        var guard = FalloutDialogueTopic.Find(records, "PACK", guardId);
        var patrol = records.EffectiveRecords("PACK").First(package => NamesItsFirstPoint(records, package, caller));
        var globals = FalloutGlobalState.Read(records);
        var clock = new FalloutGameTime(globals, FalloutGameTimeBindings.Read(records), FalloutCalendar.Read(content.FalloutExecutablePath));
        var state = world.Get(caller);
        state.Enabled = true;
        world.HandScriptPackage(caller, guard.FormKey);
        var cell = FalloutCellSceneReader.Read(records, state.Cell);
        world.LoadCell(cell);
        var placed = cell.References.Single(value => value.FormKey == caller);
        var units = RuntimeConfiguration.Load().World.GameUnitsToMeters;
        Transform3D Placement(FalloutPlacedReference reference) => new(GamebryoCoordinate.ConvertReferenceEuler(
            new(reference.RotationRadians[0], reference.RotationRadians[1], reference.RotationRadians[2]), reference.Scale),
            GamebryoCoordinate.ConvertVector(new(reference.Position[0], reference.Position[1], reference.Position[2])) * units);
        var actor = RuntimeNativeNpc.Create(records, content, placed, units, (_, _, _, _) => new StandardMaterial3D(),
            world.EquippedArmor(caller, 1), world.InitializeActorTemplates(caller, 1));
        using var lifetime = new PackageFixtureLifetime(actor);
        actor.Transform = Placement(placed);
        AddChild(actor);
        actor.SetProcess(false);
        actor.SetPhysicsProcess(false);
        actor.ConfigureAi(records, new FalloutQuestState(records), cell, Placement, clock: clock, globals: globals, world: world);
        if (actor.CurrentPackage != guard.FormKey || state.ProcedureCaptureBlocker != FalloutScriptPackage.NotSetOutBlocker)
            throw new InvalidDataException($"The guard did not take the post: {actor.CurrentPackage} {actor.AiError} {state.ProcedureCaptureBlocker}");
        world.HandScriptPackage(caller, patrol.FormKey);
        actor.EvaluatePackages(false);
        actor._Process(0);
        if (actor.CurrentPackage != patrol.FormKey || actor.AiError is not null || state.ProcedureCaptureBlocker is not null || world.PendingProcedureCaptureCount != 0)
            throw new InvalidDataException($"The guard's old post still holds up the save: {actor.CurrentPackage} {actor.AiError} {state.ProcedureCaptureBlocker}");
        GD.Print($"OPENNV_NATIVE_GUARD_RELIEVED_PASS actor={caller} post={guard.FormKey} next={patrol.FormKey}");
    }

    private static bool NamesItsFirstPoint(FalloutPluginStack records, FalloutPluginRecord package, FalloutFormKey actor)
    {
        if (FalloutPackageData.Read(package).Procedure != 13 || FalloutPatrolRoute.RequiresLinkedStart(package)) return false;
        return FalloutPatrolRoute.Read(records, package, actor).Points.Count > 1;
    }
}
