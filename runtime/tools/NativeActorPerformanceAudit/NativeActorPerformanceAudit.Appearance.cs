using System.Diagnostics;
using System.Text.Json;
using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.Presentation.Rendering;
using OpenNV.Runtime.World.Actors;
using OpenNV.Runtime.World.Cells;

public partial class NativeActorPerformanceAudit
{
    private void ExerciseAppearances(string root, string[] references)
    {
        RuntimeLiveContentSource.Configure(root, RuntimeLiveContentSource.FalloutNewVegasGame);
        using var content = RuntimeLiveContentSource.Current!;
        ExerciseAppearances(content, references);
    }

    private void ExerciseAppearances(RuntimeLiveContentSource content, string[] references)
    {
        if (references.Length == 0) throw new ArgumentException("Appearance audit requires placed actor identities.");
        using var records = FalloutPluginStack.Load(content.PluginSources);
        using var world = new FalloutReferenceWorld(records);
        var globals = FalloutGlobalState.Read(records);
        foreach (var hex in references)
        {
            var identity = hex.Split(':');
            var key = identity.Length == 2 ? new FalloutFormKey(identity[0], Convert.ToUInt32(identity[1], 16)) :
                records.RuntimeFormKey(Convert.ToUInt32(hex, 16));
            var source = records.GetEffective(key);
            var cell = FalloutCellSceneReader.Read(records, FalloutCellSceneReader.ParentCell(source)!.Value);
            var reference = cell.References.Single(item => item.FormKey == key);
            var selection = world.InitializeActorTemplates(key, 1, globals);
            var armor = world.EquippedArmor(key, 1, globals);
            var started = Stopwatch.GetTimestamp();
            var appearance = FalloutNpcAppearanceResolver.Resolve(records, reference.Base, key, armor, selection: selection);
            var sceneThread = System.Environment.CurrentManagedThreadId;
            var prepared = FalloutContentWorkers.Run(() =>
            {
                if (System.Environment.CurrentManagedThreadId == sceneThread) throw new InvalidOperationException("NPC source work ran on the scene thread.");
                return FalloutNpcPreparedGeometry.Read(appearance, content);
            }).GetAwaiter().GetResult();
            var prepareMilliseconds = Stopwatch.GetElapsedTime(started).TotalMilliseconds;
            VerifyPreparedNpc(prepared, content);
            RuntimeNativeNpc Build() => RuntimeNativeNpc.Build(prepared, content, .0142875f,
                (look, part, nif, geometry) => NativeNpcMaterial.Resolve(look, part, nif, geometry, records, new Color(.3f, .3f, .3f), content));
            started = Stopwatch.GetTimestamp();
            var actor = FalloutContentWorkers.Run(Build).GetAwaiter().GetResult();
            var buildMilliseconds = Stopwatch.GetElapsedTime(started).TotalMilliseconds;
            var direct = Build();
            try { Compare(direct, actor); }
            finally { direct.Free(); }
            actor.BindSourceBehavior(records, selection);
            GD.Print("OPENNV_NPC_WORKER_BODY " + JsonSerializer.Serialize(new { key, prepareMilliseconds, buildMilliseconds }));
            try
            {
                AddChild(actor);
                if (actor.Parts.Count != actor.Appearance.Models.Count ||
                    actor.Parts.Sum(part => part.Surfaces) == 0)
                    throw new InvalidDataException("Source NPC assembly omitted a selected body part.");
                GD.Print($"OPENNV_NPC_WORKER_BODY_PASS reference={key} parts={actor.Parts.Count} sameAsSceneThread=true ownedMaterials=true runtimeInventory=true finalPixels=unverified");
            }
            finally { actor.Free(); }
        }
    }
}
