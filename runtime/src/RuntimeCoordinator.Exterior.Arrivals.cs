using System.Diagnostics;
using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Diagnostics;
using OpenNV.Runtime.Presentation.Rendering;
using OpenNV.Runtime.World.Actors;

namespace OpenNV.Runtime;

// What stands on land that has just become resident: its scenery first, then its people and creatures. All of it is built by then, but putting
// it up still takes time, because it enters the scene with its physics, sounds and scripts. It is admitted within a time budget for each frame.
// The distant view of that land gives way only once the scenery stands.
public partial class RuntimeCoordinator
{
    private static TimeSpan NativeArrivalBudget => TimeSpan.FromMilliseconds(Math.Min(2, NativePublicationBudget.Milliseconds));

    private sealed record NativeArrival(FalloutPlacedReference Reference, Node3D? Scenery = null, RuntimeNativeNpc? Npc = null,
        RuntimeNativeCreature.Body? Creature = null)
    {
        internal void Discard()
        {
            if (Scenery is not null && GodotObject.IsInstanceValid(Scenery) && Scenery.GetParent() is null) FreeNativeScenery(Scenery);
            if (Npc is not null && GodotObject.IsInstanceValid(Npc) && Npc.GetParent() is null) Npc.Free();
            Creature?.Dispose();
        }
    }

    // The queue holds the order. Whoever is asked for by name leaves the dictionary early, and their turn in the queue is then skipped.
    private readonly Dictionary<FalloutFormKey, NativeArrival> _nativeArrivals = [];
    private readonly Queue<FalloutFormKey> _nativeArrivalOrder = [];
    // The land whose scenery is still arriving, and how much of the queue has to pass before it stands.
    private (FalloutExteriorGridScene Grid, int Before)? _nativeLandArriving;

    private void ExpectNativeArrival(NativeArrival arrival)
    {
        _nativeArrivals.Add(arrival.Reference.FormKey, arrival);
        _nativeArrivalOrder.Enqueue(arrival.Reference.FormKey);
    }

    /// <summary>Whatever has been queued so far is the scenery of this land.</summary>
    private void ExpectNativeLand(FalloutExteriorGridScene grid) => _nativeLandArriving = (grid, _nativeArrivalOrder.Count);

    private NativeArrival? TakeNativeArrival(FalloutFormKey reference) =>
        _nativeArrivals.Remove(reference, out var arrival) ? arrival : null;

    /// <summary>Admits those who wait, in order: all of them, or as many as fit the budget but at least one.</summary>
    private void AdmitNativeArrivals(TimeSpan? budget = null)
    {
        using var frameWork = RuntimeFrameWork.Measure(RuntimeFrameWork.Owner.LandArrivals);
        var started = Stopwatch.GetTimestamp();
        while (true)
        {
            if (_nativeLandArriving is { Before: 0 } arrived)
            {
                _nativeLandArriving = null;
                _nativeCurrentCellRoot!.DistantLand?.SetDetailGrid(arrived.Grid);
            }
            if (!_nativeArrivalOrder.TryDequeue(out var reference)) return;
            if (_nativeLandArriving is { } land) _nativeLandArriving = land with { Before = land.Before - 1 };
            if (TakeNativeArrival(reference) is not { } arrival)
            {
                // Its model was still there from the last time, or somebody asked for it by name meanwhile.
                _nativeReferencePresentation!.Return(reference);
                if (OutOfTime()) return;
                continue;
            }
            // Somebody may have been sent elsewhere while they waited.
            if (!_nativeReferences!.IsResident(reference))
            {
                arrival.Discard();
                if (OutOfTime()) return;
                continue;
            }
            if (PlaceNativeArrival(arrival) is { } node)
            {
                _nativeReferencePresentation!.Register(reference, node);
                _nativeReferenceEvents!.BindArrival(reference, node);
            }
            if (OutOfTime()) return;
        }

        bool OutOfTime() => budget is { } limit && Stopwatch.GetElapsedTime(started) >= limit;
    }

    private Node3D? PlaceNativeArrival(NativeArrival arrival)
    {
        var root = _nativeCurrentCellRoot!;
        if (arrival.Scenery is { } scenery)
        {
            root.AddChild(scenery);
            ObserveNativeReference(_nativeActiveCell!, arrival.Reference, "resident-presentation");
            return scenery;
        }
        var scene = _nativeActiveCell!;
        var firstNew = root.GetChildCount();
        try
        {
            PlaceNativeReference(root, scene, arrival.Reference, preparedNpc: arrival.Npc, preparedCreature: arrival.Creature);
            // A script may have disabled them while they waited.
            if (root.GetChildCount() == firstNew) return null;
            if (root.GetChildCount() != firstNew + 1 || root.GetChild(firstNew) is not (RuntimeNativeNpc or RuntimeNativeCreature))
                throw new InvalidDataException("An arrival did not produce its single source actor.");
            var actor = root.GetChild<Node3D>(firstNew);
            (actor as RuntimeNativeNpc)?.UpdateResidentScene(scene);
            return actor;
        }
        catch (Exception error) when (error is InvalidDataException or NotSupportedException or FileNotFoundException)
        {
            while (root.GetChildCount() > firstNew) root.GetChild(firstNew).Free();
            _nativeReferenceDivergences[arrival.Reference.FormKey.ToString()] = error.Message;
            GD.PushError($"OPENNV_NATIVE_REFERENCE_DIVERGENCE reference={arrival.Reference.FormKey} base={arrival.Reference.Base}: {error.Message}");
            return null;
        }
        finally { arrival.Discard(); }
    }

    private void DiscardNativeArrivals()
    {
        foreach (var arrival in _nativeArrivals.Values) arrival.Discard();
        _nativeArrivals.Clear();
        _nativeArrivalOrder.Clear();
        _nativeLandArriving = null;
    }

    /// <summary>Frees something placed that never entered the scene, which therefore cannot let go of its bindings and sounds by itself.</summary>
    private static void FreeNativeScenery(Node3D node)
    {
        ReleaseNativeActorBindings(node);
        NativeOwnedAnimationSoundPlayer.UnloadSourceLoops(node);
        node.Free();
    }
}
