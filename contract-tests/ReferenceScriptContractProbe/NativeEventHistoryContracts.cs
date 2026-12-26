using System.Text.Json;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.World.Cells;

internal static class NativeEventHistoryContracts
{
    internal static void Run(FalloutPluginStack records)
    {
        SoundEmitterPersistenceContracts.Run(records);
        FiniteSoundCompletionWaitContracts.Run(records);
        FiniteSoundRegistryContracts.Run(records);
        AllLedgerFiniteSoundWaitContracts.Run(records);
        var caller = new FalloutFormKey("Pose.esm", 0x900);
        var sound = new FalloutFormKey("Pose.esm", 0x68);
        var idle = new FalloutFormKey("Pose.esm", 0x69);
        using var world = new FalloutReferenceWorld(records);
        var state = world.Get(caller);
        var source = FalloutSoundRecordReader.Read(records, sound);
        var selected = FalloutAnimationSound.Select(source, [source.LogicalPath], state.SoundRandom, true, true);
        var events = state.AnimationSoundEvents;
        var generation = events.Begin(records, selected, "Sound: FixturePartial", true, [source.LogicalPath]);
        Reject(() => world.Capture());
        events.BindMedia(generation, new string('a', 64));
        Require(!events.CanCapture, "Media binding was mistaken for native completion.");
        Reject(() => events.Complete(generation + 1, FalloutAnimationSoundEnd.NativeFinished));
        Require(events.Complete(generation, FalloutAnimationSoundEnd.NativeFinished) &&
            !events.Complete(generation, FalloutAnimationSoundEnd.NativeFinished), "Completion was not exactly once for its source generation.");
        Require(events.PartialLanes.Count() == 2 && events.CanCapture,
            "Completed partial audio erased its divergence or remained an unfinished voice.");
        var faults = state.HitReactionFaults;
        var attempt = faults.BeginAttempt();
        var random = state.HitReactionRandom.State;
        var binding = FalloutHitReactionFaults.Source(records.GetEffective(idle));
        faults.Record(new(attempt, 0, 0, binding, 0, 143, "Synthetic current procedure is unbound.",
            random, random, [binding], []), records);
        var saved = JsonSerializer.Deserialize<FalloutReferenceSnapshot[]>(JsonSerializer.Serialize(world.Capture()))!;
        using var cold = new FalloutReferenceWorld(records);
        cold.Restore(saved);
        Require(JsonSerializer.Serialize(cold.Capture()) == JsonSerializer.Serialize(saved) &&
            cold.Get(caller).CurrentHitReactionError == "Synthetic current procedure is unbound." &&
            cold.Get(caller).SoundRandom.State == state.SoundRandom.State && cold.Get(caller).HitReactionRandom.State == random,
            "Cold native history replayed source selection, erased faults or changed random state.");
        var before = JsonSerializer.Serialize(cold.Capture());
        var original = saved.Single(value => value.Reference == caller);
        var sounds = original.AnimationSoundEvents!;
        foreach (var invalid in new[]
        {
            sounds with { Reference = new("Pose.esm", 0x902) },
            sounds with { Events = [sounds.Events[0] with { End = FalloutAnimationSoundEnd.Active }] },
            sounds with { Events = [sounds.Events[0] with { End = FalloutAnimationSoundEnd.Cancelled }] },
            sounds with { Events = [sounds.Events[0] with { SoundSha256 = new string('0', 64) }] },
            sounds with { Events = [sounds.Events[0] with { PartialLanes = [] }] },
            sounds with { Events = [sounds.Events[0] with { MediaSha256 = "missing" }] }
        })
        {
            using var rejected = new FalloutReferenceWorld(records);
            Reject(() => rejected.Restore(saved.Select(value => value.Reference == caller ? value with { AnimationSoundEvents = invalid } : value).ToArray()));
            Require(rejected.InstanceCount == 0 && JsonSerializer.Serialize(cold.Capture()) == before,
                "Invalid sound history partially published a world or changed the cold source history.");
        }
        var stopped = original.HitReactionFaults!;
        using var rejectedRead = new FalloutReferenceWorld(records);
        Reject(() => rejectedRead.Restore(saved.Select(value => value.Reference == caller ? value with
        { HitReactionFaults = stopped with { Faults = [stopped.Faults[0] with { Function = 77 }] } } : value).ToArray()));
        Require(rejectedRead.InstanceCount == 0, "Invalid failed read partially published a cold world.");
        Require(JsonSerializer.Serialize(cold.Capture()) == before, "Invalid failed read partially replaced source history.");
        var cancelled = new FalloutAnimationSoundEvents(caller);
        var cancelGeneration = cancelled.Begin(records, selected, "Sound: FixturePartial", true, [source.LogicalPath]);
        cancelled.BindMedia(cancelGeneration, new string('a', 64));
        cancelled.Cancel(cancelGeneration, "Emitter retired.");
        Reject(() => cancelled.Capture());
        Reject(() => cancelled.Complete(cancelGeneration, FalloutAnimationSoundEnd.NativeFinished));
        var stoppedVoice = new FalloutAnimationSoundEvents(caller);
        var stopGeneration = stoppedVoice.Begin(records, selected, "Sound: FixturePartial", true, [source.LogicalPath]);
        stoppedVoice.BindMedia(stopGeneration, new string('a', 64));
        stoppedVoice.Complete(stopGeneration, FalloutAnimationSoundEnd.SourceStopped);
        Require(stoppedVoice.Capture().Events[0].End == FalloutAnimationSoundEnd.SourceStopped, "Authored stop lost its distinct source receipt.");
        var boundedHistory = new FalloutAnimationSoundEvents(caller);
        var oldestFault = boundedHistory.Begin(records, selected, "Sound: oldest-fault", true, [source.LogicalPath]);
        boundedHistory.Fail(oldestFault, "Original retained source failure.", "Sound: oldest-fault");
        for (var index = 0; index < FalloutAnimationSoundEvents.DiagnosticEventLimit + 5; ++index)
        {
            var completed = boundedHistory.Begin(records, selected, "Sound: completed-tail", true, [source.LogicalPath]);
            boundedHistory.BindMedia(completed, new string('a', 64));
            boundedHistory.Complete(completed, FalloutAnimationSoundEnd.NativeFinished);
        }
        var fullHistory = boundedHistory.Capture();
        var fullHistoryJson = JsonSerializer.Serialize(fullHistory);
        var diagnosticTail = boundedHistory.RecentDiagnosticEvents;
        Require(diagnosticTail.Count == FalloutAnimationSoundEvents.DiagnosticEventLimit &&
            diagnosticTail[0].Generation == 7 && diagnosticTail[^1].Generation == boundedHistory.EventCount &&
            fullHistory.Events.Count == FalloutAnimationSoundEvents.DiagnosticEventLimit + 6 &&
            fullHistory.Events[0].End == FalloutAnimationSoundEnd.Faulted && fullHistory.Faults!.Count == 1 &&
            fullHistoryJson == JsonSerializer.Serialize(boundedHistory.Capture()),
            "Bounded diagnostic tail erased/reordered authoritative history, old faults or source random receipts.");
        var coldHistory = new FalloutAnimationSoundEvents(caller);
        coldHistory.Restore(fullHistory, records);
        Require(JsonSerializer.Serialize(coldHistory.Capture()) == fullHistoryJson &&
            coldHistory.RecentDiagnosticEvents.Select(entry => entry.Generation).SequenceEqual(diagnosticTail.Select(entry => entry.Generation)),
            "Diagnostic history tail changed cold authoritative continuation or its observed recent generations.");
        var failed = new FalloutAnimationSoundEvents(caller);
        failed.Fail(null, "Missing source emitter.");
        Reject(() => failed.Capture());
        var ownedPcm = new FalloutAnimationSoundEvents(caller);
        var pcmGeneration = ownedPcm.Begin(records, selected, "Sound: FixturePartial", true, [source.LogicalPath]);
        ownedPcm.BindMedia(pcmGeneration, new string('a', 64));
        var samples = new FalloutPcmPlaybackSnapshot(120, 32000, 1, 48000, FalloutSoundLoop.Read(source), 33.25, 0, true, false);
        var playback = new FalloutAnimationSoundPlaybackSnapshot(samples, "OriginalEmitter", true);
        ownedPcm.BindPlayback(pcmGeneration, () => playback);
        var activePcm = JsonSerializer.Deserialize<FalloutAnimationSoundEventsSnapshot>(JsonSerializer.Serialize(ownedPcm.Capture()))!;
        var coldPcm = new FalloutAnimationSoundEvents(caller);
        coldPcm.Restore(activePcm, records);
        Require(!coldPcm.CanCapture && coldPcm.PendingNativeCompletion.Count() == 1,
            "Saved PCM data was mistaken for a rebuilt native playback owner.");
        coldPcm.BindPlayback(pcmGeneration, () => playback);
        Require(JsonSerializer.Serialize(coldPcm.Capture()) == JsonSerializer.Serialize(activePcm),
            "Cold PCM ownership changed its fractional source clock or selected history.");
        Reject(() => (activePcm with
        {
            Events = [activePcm.Events[0] with
            { Playback = playback with { EmitterPath = "../DifferentEmitter" } }]
        }).Validate());
        Reject(() => (activePcm with
        {
            Events = [activePcm.Events[0] with
            { Playback = playback with { Samples = samples with { Position = double.NaN } } }]
        }).Validate());
        Require(ownedPcm.ActiveEvents.Single().Generation == pcmGeneration && ownedPcm.HasPlaybackBinding(pcmGeneration),
            "Live ledger index lost its actual active playback generation.");
        ownedPcm.Complete(pcmGeneration, FalloutAnimationSoundEnd.NativeFinished);
        Require(!ownedPcm.ActiveEvents.Any() && !ownedPcm.HasPlaybackBinding(pcmGeneration) && ownedPcm.CanCapture &&
            ownedPcm.Events.Single().End == FalloutAnimationSoundEnd.NativeFinished,
            "Native completion retained a dead playback closure or erased its authoritative receipt.");
        Require(boundedHistory.PartialLanes.SequenceEqual(fullHistory.Events.SelectMany(entry => entry.PartialLanes.Select(lane => entry.Sound + ":" + lane)).Distinct(StringComparer.Ordinal)) &&
            boundedHistory.OwnedLanes.SequenceEqual(boundedHistory.PartialLanes.Concat(fullHistory.Faults!.Select(fault => fault.TextKey + ":" + fault.Error))) &&
            boundedHistory.OwnedLanes.All(boundedHistory.OwnsLane) && !boundedHistory.OwnsLane("unowned-lane") &&
            !boundedHistory.ActiveEvents.Any() && boundedHistory.CanCapture && !boundedHistory.CanAwaitNativeCompletion,
            "Derived live/lane indexes changed full-history ownership or its original lane order.");
        var orderedLive = new FalloutAnimationSoundEvents(caller);
        var observedOrder = new List<long>();
        long StartIndexedVoice()
        {
            var id = orderedLive.Begin(records, selected, "Sound: ordered-live", true, [source.LogicalPath]);
            orderedLive.BindMedia(id, new string('a', 64));
            orderedLive.BindPlayback(id, () =>
            {
                observedOrder.Add(id);
                return playback;
            });
            return id;
        }
        var firstIndexed = StartIndexedVoice();
        var secondIndexed = StartIndexedVoice();
        orderedLive.Complete(firstIndexed, FalloutAnimationSoundEnd.NativeFinished);
        var thirdIndexed = StartIndexedVoice();
        Require(orderedLive.CanCapture && observedOrder.SequenceEqual([secondIndexed, thirdIndexed]) &&
            orderedLive.ActiveEvents.Select(entry => entry.Generation).SequenceEqual([secondIndexed, thirdIndexed]),
            "Live index changed source generation/capture callback order after an earlier voice retired.");
        var lateReceipt = new FalloutAnimationSoundEvents(caller);
        var lateGeneration = lateReceipt.Begin(records, selected, "Sound: late-receipt", true, [source.LogicalPath]);
        lateReceipt.Fail(lateGeneration, "Late source error.");
        Require(!lateReceipt.CanCapture, "An unreceipted fault became capturable through the live index.");
        lateReceipt.Fail(null, "Late source error.", "Sound: late-receipt");
        Require(lateReceipt.CanCapture && lateReceipt.RequireEvent(lateGeneration).End == FalloutAnimationSoundEnd.Faulted,
            "A genuine later matching source receipt did not resolve the indexed fault ownership.");
        var sourceFault = new FalloutAnimationSoundEvents(caller);
        var faultGeneration = sourceFault.Begin(records, selected, "Sound: FixturePartial", true, [source.LogicalPath]);
        sourceFault.Fail(faultGeneration, "Original decoder failed.", "Sound: FixturePartial");
        var failedSnapshot = sourceFault.Capture();
        var coldFault = new FalloutAnimationSoundEvents(caller);
        coldFault.Restore(failedSnapshot, records);
        Require(coldFault.CanCapture && coldFault.OwnedLanes.Contains("Sound: FixturePartial:Original decoder failed.") &&
            JsonSerializer.Serialize(coldFault.Capture()) == JsonSerializer.Serialize(failedSnapshot),
            "A consumed source failure was erased or replayed while restoring.");
        Reject(() => (failedSnapshot with { Faults = [new("Sound: DifferentEvent", "Original decoder failed.")] }).Validate());
        Reject(() => (failedSnapshot with { Events = [failedSnapshot.Events[0] with { MediaSha256 = "invalid" }] }).Validate());
        state.HitReactionFaultCaptureBlocker = "Opaque post-selection pose failure.";
        Reject(() => world.Capture());
        Console.WriteLine("OPENNV_NATIVE_EVENT_HISTORY_CONTRACT_PASS activeRefused=true missingReceiptRefused=true finishedOnce=true partialRetained=true cancelledRefused=true sourceStop=true sourceHash=true coldNoReplay=true rng=true failedRead=true invalidAtomic=true opaqueRefused=true parity=unverified");
    }

    private static void Reject(Action action)
    {
        try { action(); }
        catch (Exception error) when (error is InvalidDataException or NotSupportedException) { return; }
        throw new InvalidDataException("Unowned or malformed native history was admitted.");
    }
    private static void Require(bool condition, string message)
    {
        if (!condition) throw new InvalidDataException(message);
    }
}
