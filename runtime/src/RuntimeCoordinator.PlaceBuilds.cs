using System.Collections.Concurrent;
using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.Presentation.Rendering;
using OpenNV.Runtime.World.Actors;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime;

// What a place holds is built away from the game's own thread: every model once, as a prototype, from the prototype a copy for each thing that
// stands there, and the bodies of its people and creatures. The game's thread only gives them their behaviour and hangs them up.
// Whatever cannot be built ahead is left to its placement, which reports what is wrong with it.
public partial class RuntimeCoordinator
{
    /// <summary>A model as its file describes it, and built if it can be built ahead.</summary>
    private sealed record PreparedModel(FalloutNifFile Source, RuntimeNativeNifPrototype? Prototype);

    /// <summary>What the workers are making for one place.</summary>
    private sealed class NativePlaceBuilds
    {
        internal NativeWorkerBuilds<Node3D> Scenery { get; } = new(scenery => scenery.Free());
        internal NativeWorkerBuilds<RuntimeNativeNpc> People { get; } = new(person => person.Free());
        internal NativeWorkerBuilds<RuntimeNativeCreature.Body> Creatures { get; } = new(body => body.Dispose());
        internal Task Made(FalloutFormKey reference) =>
            Scenery.Find(reference) ?? People.Find(reference) ?? Creatures.Find(reference) ?? Task.CompletedTask;
        internal Task Discard() => Task.WhenAll(Scenery.Discard(), People.Discard(), Creatures.Discard());
    }

    private static bool SourceFault(Exception error) => error is IOException or InvalidDataException or NotSupportedException or InvalidOperationException;

    /// <summary>Reads and builds, on the workers, the models of a place that are not resident yet.</summary>
    private static async Task<IReadOnlyDictionary<string, PreparedModel>> PrepareModels(FalloutCellScene cell, RuntimeLiveContentSource content,
        IReadOnlySet<string> resident, float units, CancellationToken cancellation)
    {
        var prepared = new ConcurrentDictionary<string, PreparedModel>(StringComparer.OrdinalIgnoreCase);
        var wanted = cell.References.Select(reference => cell.BaseObjects[reference.Base])
            .Where(thing => thing.Signature is not ("NPC_" or "CREA") && thing.ModelPath is { } path &&
                !resident.Contains(path) && !path.EndsWith(".spt", StringComparison.OrdinalIgnoreCase))
            .DistinctBy(thing => thing.ModelPath, StringComparer.OrdinalIgnoreCase);
        try
        {
            await Task.WhenAll(wanted.Select(thing => FalloutContentWorkers.Run(() =>
                PrepareModel(thing, content, units) is { } model && prepared.TryAdd(thing.ModelPath!, model), cancellation)));
            return prepared;
        }
        catch
        {
            FreePrototypes(prepared);
            throw;
        }
    }

    private static PreparedModel? PrepareModel(FalloutBaseObjectDefinition thing, RuntimeLiveContentSource content, float units)
    {
        FalloutNifFile source;
        try { source = NativeOwnedNifCache.Read(content, thing.ModelPath!, out _); }
        catch (Exception error) when (SourceFault(error)) { return null; }
        // Placed water makes its own surface of the file, and a script's volume may need no model at all.
        if (thing.Signature == "PWAT" || FalloutNifScriptVolume.Candidate(source)) return new(source, null);
        try { return new(source, new RuntimeNativeNifPrototype(source, units, contentSource: content)); }
        catch (Exception error) when (SourceFault(error)) { return new(source, null); }
    }

    private void AdoptPrototypes(IReadOnlyDictionary<string, PreparedModel> models)
    {
        foreach (var (path, model) in models)
            if (model.Prototype is { } prototype && !_nativeNifPrototypes.TryAdd(path, prototype)) prototype.Scene.Root.Free();
    }

    private static void FreePrototypes(IReadOnlyDictionary<string, PreparedModel> models)
    {
        foreach (var model in models.Values) model.Prototype?.Scene.Root.Free();
    }

    private int NativePlayerLevel => _nativeOpeningStageDriver?.PlayerLevel ?? _nativeOpeningRestore?.State.Vitals?.Level ?? 1;

    private void BeginBuild(NativePlaceBuilds builds, FalloutCellScene cell, FalloutPlacedReference reference)
    {
        if (!_nativeReferences!.IsEnabled(reference.FormKey)) return;
        try
        {
            switch (cell.BaseObjects[reference.Base])
            {
                case { Signature: "NPC_" }:
                    BeginPerson(builds, cell, reference);
                    break;
                case { Signature: "CREA" }:
                    BeginCreature(builds, reference);
                    break;
                case { ModelPath: { } path } thing when _nativeNifPrototypes.TryGetValue(path, out var prototype) &&
                    !FalloutNewVegasBuiltinForms.IsInternalStatic(thing.Signature, _nativePluginStack!.RuntimeFormId(thing.FormKey)):
                    builds.Scenery.Begin(reference.FormKey, () => prototype.Instantiate(autoStartManagedLoops: false));
                    break;
            }
        }
        catch (Exception error) when (SourceFault(error)) { }
    }

    private void BeginPerson(NativePlaceBuilds builds, FalloutCellScene cell, FalloutPlacedReference reference)
    {
        var world = _nativeReferences!;
        var stack = _nativePluginStack!;
        var content = RuntimeLiveContentSource.Current!;
        var selection = world.InitializeActorTemplates(reference.FormKey, NativePlayerLevel, _nativeGlobals);
        if (selection.Absent) return;
        var worn = world.EquippedArmor(reference.FormKey, NativePlayerLevel, _nativeGlobals);
        var appearance = FalloutWeaponBipedModels.Apply(stack, FalloutNpcAppearanceResolver.Resolve(stack, reference.Base, reference.FormKey, worn,
            world.ActorAppearanceOverride(reference.FormKey), selection, world.FormLists),
            world.Get(reference.FormKey).Inventory?.Contents.EquippedObject(stack, 5), world.FormLists);
        var ambient = NativeAmbient(cell.Cell);
        var units = _configuration.World.GameUnitsToMeters;
        builds.People.Begin(reference.FormKey, () => RuntimeNativeNpc.Create(appearance, content, units,
            (look, part, model, geometry) => NativeNpcMaterial.Resolve(look, part, model, geometry, stack, ambient, content)));
    }

    private void BeginCreature(NativePlaceBuilds builds, FalloutPlacedReference reference)
    {
        var selection = _nativeReferences!.InitializeActorTemplates(reference.FormKey, NativePlayerLevel, _nativeGlobals);
        if (selection.Absent) return;
        var appearance = FalloutCreatureAppearanceResolver.Resolve(_nativePluginStack!, reference.Base, reference.FormKey, selection);
        var content = RuntimeLiveContentSource.Current!;
        var units = _configuration.World.GameUnitsToMeters;
        builds.Creatures.Begin(reference.FormKey, () => RuntimeNativeCreature.Build(appearance, content, units));
    }

    // Somebody may have changed their clothes since their body was begun.
    private void SynchronizeNativeNpcAppearance(RuntimeNativeNpc actor, FalloutCellScene cell) =>
        actor.SynchronizeAppearance(_nativeReferences!, _nativePluginStack!, RuntimeLiveContentSource.Current!,
            (appearance, part, nif, geometry) => NativeNpcMaterial.Resolve(appearance, part, nif, geometry,
                _nativePluginStack!, NativeAmbient(cell.Cell)), NativePlayerLevel, _nativeGlobals);

    private static void FreeUnplaced(Node? node)
    {
        if (GodotObject.IsInstanceValid(node) && node!.GetParent() is null) node.Free();
    }
}
