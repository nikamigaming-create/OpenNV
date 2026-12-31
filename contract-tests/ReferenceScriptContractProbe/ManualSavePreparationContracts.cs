using System.Security.Cryptography;
using System.Text.Json;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.World.Cells;

internal static class ManualSavePreparationContracts
{
    private const string Schema = "opennv-reference-save-preparation-contract/v1";

    internal static void Run(FalloutPluginStack records)
    {
        var directory = Path.Combine(".audit-artifacts", "manual-save-preparation-" + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(directory);
        try
        {
            var session = Guid.NewGuid();
            const string source = "synthetic-source-stack";
            var reference = new FalloutFormKey("Pose.esm", 0x901);
            var sound = new FalloutFormKey("Pose.esm", 0x68);
            using var world = new FalloutReferenceWorld(records);
            var state = world.Get(reference);
            var canonical = Path.Combine(directory, "continue.json");
            File.WriteAllText(canonical, Encode(source, world.Capture()));
            var previous = File.ReadAllBytes(canonical);
            var catalog = new RuntimeSaveSlotCatalog(canonical, root => Validate(root, source));
            var descriptor = FalloutSoundRecordReader.Read(records, sound);
            var selected = FalloutAnimationSound.Select(descriptor, [descriptor.LogicalPath], state.SoundRandom, true, true);
            var generation = state.AnimationSoundEvents.Begin(records, selected, "Sound: FixturePartial", true, [descriptor.LogicalPath]);
            state.AnimationSoundEvents.BindMedia(generation, new string('a', 64));
            var entry = state.AnimationSoundEvents.Events.Single();
            var voice = new FalloutFiniteSoundVoice(124, reference, generation, sound, entry.SoundSha256, entry.Path!, entry.MediaSha256!);
            var random = state.SoundRandom.State;
            var queue = new RuntimeManualSaveRequests();
            var request = queue.Request(session, source, 10, RuntimeManualSaveOrigin.SessionMenu);
            queue.Prepare(10, 1000, Finite(voice), [voice]);
            Require(queue.Request(session, source, 10).Slot == request.Slot && queue.Receipt!.RequestCount == 2 &&
                queue.Receipt.Origin == RuntimeManualSaveOrigin.SessionMenu, "F5/menu pending requests acquired different writers or slots.");
            var writes = 0;
            RuntimeSaveSlotMetadata Write(Guid id)
            {
                writes++;
                return catalog.Create(id, () => File.WriteAllText(canonical, Encode(source, world.Capture())));
            }
            Require(!queue.DrainPrepared(session, source, 10, 1000,
                () => throw new InvalidDataException("Input-phase native inspection ran."),
                () => throw new InvalidDataException("Input-phase capture admission ran."), Write) && writes == 0,
                "Save preparation wrote within its input phase.");
            Require(!queue.DrainPrepared(session, source, 11, 1010, () => [voice], () => Finite(voice), Write) &&
                queue.Pending && writes == 0 && File.ReadAllBytes(canonical).SequenceEqual(previous) &&
                !RuntimeManualSaveFeedback.Describe(queue.Receipt!).Contains("Game saved.", StringComparison.Ordinal),
                "Finite save preparation reported creation, changed Continue or wrote active audio.");
            Reject(() => world.Capture());
            state.AnimationSoundEvents.Complete(generation, FalloutAnimationSoundEnd.NativeFinished);
            Require(queue.DrainPrepared(session, source, 12, 1020, () => [], () => new(RuntimeManualSaveAdmissionKind.Ready), Write) &&
                writes == 1 && queue.Receipt!.Preparation?.Phase == RuntimeManualSavePreparationPhase.Completed &&
                queue.Receipt.AwaitedVoices?.Single() == voice && catalog.ReadSlots().Single().Id == request.Slot.ToString("N") &&
                RuntimeManualSaveFeedback.Describe(queue.Receipt).StartsWith("Game saved.", StringComparison.Ordinal),
                "Genuine completion did not commit exactly one shared complete slot and receipt.");
            Require(!queue.DrainPrepared(session, source, 13, 1030, () => throw new InvalidDataException("Native lease replayed."),
                () => throw new InvalidDataException("Admission replayed."), Write) && writes == 1,
                "Completed prepared save replayed its writer.");
            using (var cold = new FalloutReferenceWorld(records))
            {
                using var document = JsonDocument.Parse(File.ReadAllBytes(queue.Receipt!.CommittedSlot!.Path));
                cold.Restore(document.RootElement.GetProperty("References").Deserialize<FalloutReferenceSnapshot[]>()!);
                Require(JsonSerializer.Serialize(cold.Capture()) == JsonSerializer.Serialize(world.Capture()) &&
                    state.SoundRandom.State == random && state.AnimationSoundEvents.Events.Count == 1,
                    "Complete cold capture replayed finite selection, producer generations or source RNG.");
            }
            QueueFailures(session, source, voice, queue, ref writes);
            RegistryLeases(records, voice);
            CompletionPauseBoundary(voice);
            PausedSourceInput();
            ManualSaveSourceOrderingContracts.Run(directory);
            CatalogRollback(directory, canonical, catalog, source);
            var fabricated = queue.History.First(receipt => receipt.Disposition == "completed") with
            { CommittedSlot = new(request.Slot.ToString("N"), Path.Combine(directory, "missing.json"), Schema, null, null, null, DateTime.UtcNow) };
            Reject(() => RuntimeManualSaveFeedback.Describe(fabricated));
            Require(queue.History.Any(receipt => receipt.Disposition == "completed") &&
                queue.History.Any(receipt => receipt.Disposition == "failed") &&
                queue.History.Any(receipt => receipt.Disposition == "cancelled") && writes == 1,
                "Failure/cancellation erased request history or retried a completed writer.");
            Console.WriteLine("OPENNV_MANUAL_SAVE_PREPARATION_CONTRACT_PASS f5MenuOneOwner=true inputPhase=false fixedFiniteSet=true nativeFinishedOnly=true boundedFailure=true sourceNativeGenerationCancel=true unknownLoopRefused=true producerRngRetained=true writerOnce=true cold=true priorContinueRollback=true visibleReceipt=true campaignAndParity=unverified");
        }
        finally { Directory.Delete(directory, true); }
    }

    private static void QueueFailures(Guid session, string source, FalloutFiniteSoundVoice voice,
        RuntimeManualSaveRequests queue, ref int writes)
    {
        var initializing = new RuntimeManualSaveAdmission(RuntimeManualSaveAdmissionKind.Refused, "actor-procedure-initialization");
        Require(RuntimeManualSaveAdmissionWait.ShouldWait(initializing, false, 100, 101) &&
            !RuntimeManualSaveAdmissionWait.ShouldWait(initializing, false, 100, 15100) &&
            !RuntimeManualSaveAdmissionWait.ShouldWait(initializing, true, 100, 101) &&
            !RuntimeManualSaveAdmissionWait.ShouldWait(new(RuntimeManualSaveAdmissionKind.Refused, "unknown-audio"), false, 100, 101),
            "Manual save waited on a paused, expired, or unsupported actor initialization.");
        var script = new RuntimeManualSaveAdmission(RuntimeManualSaveAdmissionKind.Refused, "script-in-progress");
        Require(RuntimeManualSaveAdmissionWait.ShouldWait(script, false, 0, 5000) &&
            !RuntimeManualSaveAdmissionWait.ShouldWait(script, true, 0, 5000) &&
            !RuntimeManualSaveAdmissionWait.ShouldWait(script, false, 0, 15000),
            "A yielding quest needs a bounded wait in a running session before an ordered save.");
        foreach (var reason in new[] { "exterior-cell-entry", "regional-reference-gameplay-binding", "actor-corpse-continuation" })
        {
            var crossing = new RuntimeManualSaveAdmission(RuntimeManualSaveAdmissionKind.Refused, reason);
            Require(RuntimeManualSaveAdmissionWait.ShouldWait(crossing, false, 0, 59999) &&
                !RuntimeManualSaveAdmissionWait.ShouldWait(crossing, false, 0, 60000) &&
                !RuntimeManualSaveAdmissionWait.ShouldWait(crossing, true, 0, 1),
                "Streamed cells and actor equipment must settle in the running world before the save can pause it.");
        }
        var entering = new RuntimeManualSaveAdmission(RuntimeManualSaveAdmissionKind.Refused, "exterior-cell-entry");
        Require(RuntimeManualSaveAdmissionWait.ShouldWait(entering, false, 0, 78000, 64000) &&
            !RuntimeManualSaveAdmissionWait.ShouldWait(entering, false, 0, 124000, 64000) &&
            !RuntimeManualSaveAdmissionWait.ShouldWait(entering, true, 0, 78000, 64000) &&
            !RuntimeManualSaveAdmissionWait.ShouldWait(script, false, 0, 78000, 64000),
            "Only a running exterior transition may renew its stall window on completed streaming work.");
        var speaking = new RuntimeManualSaveAdmission(RuntimeManualSaveAdmissionKind.Refused, "spoken-line-playing");
        Require(RuntimeManualSaveAdmissionWait.ShouldWait(speaking, false, 10, 90009) &&
            !RuntimeManualSaveAdmissionWait.ShouldWait(speaking, false, 10, 90010) &&
            !RuntimeManualSaveAdmissionWait.ShouldWait(speaking, true, 10, 11) &&
            !RuntimeManualSaveAdmissionWait.ShouldWait(new(RuntimeManualSaveAdmissionKind.Refused, "speech"), false, 10, 11),
            "Only an active finite line may wait for speech completion in the running session.");
        var conversation = new RuntimeManualSaveAdmission(RuntimeManualSaveAdmissionKind.Refused, "dialogue-in-progress");
        Require(RuntimeManualSaveAdmissionWait.ShouldWait(conversation, false, 10, 11010) &&
            !RuntimeManualSaveAdmissionWait.ShouldWait(conversation, false, 10, 180010) &&
            !RuntimeManualSaveAdmissionWait.ShouldWait(conversation, true, 10, 11) &&
            !RuntimeManualSaveAdmissionWait.ShouldWait(new(RuntimeManualSaveAdmissionKind.Refused, "conversation"), false, 10, 11),
            "An interactive dialogue and a failed conversation need different save admission.");
        var sample = queue.History.First() with { CommittedSlot = null, Preparation = null };
        Require(RuntimeManualSaveAdmissionWait.ShouldWait(initializing, false, 100, 8100) &&
            RuntimeManualSaveFeedback.Describe(sample with { Disposition = "pending", WaitingFor = "spoken-line-playing" }) == "Saving after dialogue..." &&
            RuntimeManualSaveFeedback.Describe(sample with { Disposition = "failed", Error = "speech" }) == "Game not saved. Try again after dialogue." &&
            RuntimeManualSaveFeedback.Describe(sample with { Disposition = "failed", Error = "unknown-diagnostic", CleanupError = "private-data" }) == "Could not save the game." &&
            RuntimeManualSaveFeedback.Describe(sample with { Disposition = "cancelled", Error = "internal" }) == "Save cancelled.",
            "Player feedback leaked diagnostics or lost the failed save.");
        var written = writes;
        RuntimeSaveSlotMetadata NoWrite(Guid id) => throw new InvalidDataException("Refused prepared state reached its writer.");
        queue.Request(session, source, 20);
        queue.Prepare(20, 2000, Finite(voice), [voice], 20);
        Require(!queue.DrainPrepared(session, source, 21, 2021, () => [voice], () => Finite(voice), NoWrite) &&
            queue.Receipt!.Disposition == "failed" && queue.Receipt.Error!.Contains("bounded", StringComparison.Ordinal),
            "A finite voice waited forever or elapsed time supplied Finished.");
        foreach (var blocker in new[] { "unknown-audio", "looping-audio", "cancelled-audio", "opaque-audio",
            "actor-procedure", "movement", "conversation", "source-continuation", "missing-native-Finished" })
        {
            queue.Request(session, source, 30);
            queue.Prepare(30, 3000, Finite(voice), [voice]);
            Require(!queue.DrainPrepared(session, source, 31, 3010, () => [voice],
                () => new(RuntimeManualSaveAdmissionKind.Refused, blocker), NoWrite) &&
                queue.Receipt!.Disposition == "failed" && queue.Receipt.Error == blocker &&
                queue.Receipt.AwaitedVoices?.Single() == voice, "An independent save owner was waived: " + blocker);
        }
        foreach (var changed in new[] { voice with { Generation = voice.Generation + 1 },
            voice with { NativeOwner = voice.NativeOwner + 1 }, voice with { MediaSha256 = new string('b', 64) },
            voice with { SoundSha256 = new string('c', 64) } })
        {
            queue.Request(session, source, 40);
            queue.Prepare(40, 4000, Finite(voice), [voice]);
            Require(!queue.DrainPrepared(session, source, 41, 4010, () => [changed], () => Finite(changed), NoWrite) &&
                queue.Receipt!.Disposition == "cancelled", "Save preparation migrated to changed source/native/media/generation.");
        }
        queue.Request(session, source, 50);
        queue.Prepare(50, 5000, Finite(voice), [voice]);
        Require(!queue.DrainPrepared(Guid.NewGuid(), source, 51, 5010,
            () => throw new InvalidDataException("Retired native lease queried."), () => Finite(voice), NoWrite) &&
            queue.Receipt!.Disposition == "cancelled", "Save preparation migrated across reload/session generation.");
        queue.Request(session, source, 60);
        queue.Prepare(60, 6000, Finite(voice), [voice]);
        queue.Cancel("Actual user cancellation.");
        Require(queue.Receipt!.Disposition == "cancelled" && queue.Receipt.Preparation?.Phase == RuntimeManualSavePreparationPhase.Cancelled,
            "Cancellation lost the actual prepared request.");
        queue.Request(session, source, 70);
        queue.Prepare(70, 7000, Finite(voice), [voice]);
        Require(!queue.DrainPrepared(session, source, 71, 7010, () => [], () => Finite(voice), NoWrite) &&
            queue.Receipt!.Disposition == "failed", "A missing native generation was assumed finished from admission alone.");
        Reject(() => new RuntimeManualSavePreparation(1, 1, Finite(voice), [voice, voice]));
        Reject(() => new RuntimeManualSavePreparation(1, 1, new(RuntimeManualSaveAdmissionKind.Ready), [voice]));
        Require(writes == written, "A refused prepared request invoked the writer.");
    }

    private static void RegistryLeases(FalloutPluginStack records, FalloutFiniteSoundVoice voice)
    {
        var registry = new FalloutSoundVoices(records);
        var active = true;
        var leases = new List<Lease>();
        using var registration = registry.Register(voice.Sound, voice.Reference, "contract-finite", () => active,
            () => throw new InvalidDataException("Save preparation supplied source Stop."),
            sourceReference: voice.Reference, finiteWait: () => active ? voice : null, prepareSaveDrain: () =>
            {
                var lease = new Lease(voice, () => !active);
                leases.Add(lease);
                return lease;
            });
        using (var drain = registry.PrepareFiniteSaveDrain())
        {
            Reject(() => registry.PrepareFiniteSaveDrain());
            drain.Activate();
            Require(drain.ObservePending().Single() == voice && leases.Single().Active, "Save preparation failed its original finite registry binding.");
            active = false;
            registration.Dispose();
            Require(drain.ObservePending().Count == 0, "Genuine completion retained a live registry lease.");
        }
        Require(leases.Single().Disposed && !leases.Single().Active, "Completed drain failed exact lease cleanup.");
        active = true;
        using var rebound = registry.Register(voice.Sound, voice.Reference, "contract-finite-retry", () => active, () => { },
            sourceReference: voice.Reference, finiteWait: () => voice, prepareSaveDrain: () => new Lease(voice, () => !active));
        using (var drain = registry.PrepareFiniteSaveDrain())
        {
            drain.Activate();
            using var changed = registry.Register(voice.Sound, voice.Reference, "new-generation", () => true, () => { });
            Reject(() => drain.ObservePending());
        }
        var partial = new Lease(voice, () => false);
        var failed = new FalloutSoundVoices(records);
        using var first = failed.Register(voice.Sound, voice.Reference, "proven-first", () => true, () => { },
            sourceReference: voice.Reference, finiteWait: () => voice, prepareSaveDrain: () => partial);
        using var unknown = failed.Register(voice.Sound, voice.Reference, "opaque-next", () => true, () => { });
        Reject(() => failed.PrepareFiniteSaveDrain());
        Require(partial.Disposed && !partial.Active, "Partial audio preparation leaked or activated a lease after an opaque refusal.");
        var loop = new FalloutFormKey("Pose.esm", 0x6a);
        var loopProof = voice with
        {
            Sound = loop,
            SoundSha256 = Convert.ToHexString(SHA256.HashData(records.GetEffective(loop).ReadData())),
            Path = "sound\\fixture\\loop.wav"
        };
        var looping = new FalloutSoundVoices(records);
        using var loopRegistration = looping.Register(loop, voice.Reference, "source-loop", () => true, () => { },
            sourceReference: voice.Reference, finiteWait: () => loopProof, prepareSaveDrain: () => new Lease(loopProof, () => false));
        Reject(() => looping.PrepareFiniteSaveDrain());

        // A CELL handoff owns only its overlapping source references. Independent
        // interface voices do not join that continuation, while a new selected
        // source generation invalidates it even if that registration has ended.
        var scoped = new FalloutSoundVoices(records);
        var scopedActive = true;
        using var selected = scoped.Register(voice.Sound, voice.Reference, "transfer-source", () => scopedActive, () => { },
            sourceReference: voice.Reference, finiteWait: () => voice,
            prepareSaveDrain: () => new Lease(voice, () => !scopedActive));
        using (var drain = scoped.PrepareFiniteSourceDrain(new HashSet<FalloutFormKey> { voice.Reference.RequireSource() }))
        {
            using var unrelated = scoped.Register(voice.Sound, null, "independent-interface", () => true, () => { });
            Require(drain.ObservePending().Single() == voice, "Independent audio contaminated the selected source handoff.");
            using (scoped.Register(voice.Sound, voice.Reference, "new-source-prefix", () => true, () => { }, sourceReference: voice.Reference)) { }
            Reject(() => drain.ObservePending());
        }
        using (var drain = scoped.PrepareFiniteSourceDrain(new HashSet<FalloutFormKey> { voice.Reference.RequireSource() }))
        {
            scopedActive = false;
            selected.Dispose();
            Require(drain.ObservePending().Count == 0, "Source handoff did not retain its genuine completion.");
        }
    }

    private static void CompletionPauseBoundary(FalloutFiniteSoundVoice voice)
    {
        var wait = new FalloutFiniteSoundCompletionWait(voice, 10, 20, 30);
        Require(wait.ObserveSavePreparation(voice, 10, 20, 30, false, true, 1, 100) is null,
            "Unobserved native startup became a finite save lease.");
        Require(wait.Observe(voice, 10, 20, 30, true, 2, 110) == voice &&
            wait.ObserveSavePreparation(voice, 10, 20, 30, false, true, 30, 5000) == voice &&
            wait.Phase == "native-playing", "A tree-pause notification invented a mixer completion window.");
        Require(wait.ObserveSavePreparation(voice, 10, 20, 30, false, false, 31, 5010) == voice &&
            wait.ObserveSavePreparation(voice, 10, 20, 30, false, false, 34, 5011) is null && wait.Error is not null,
            "Missing native Finished was not refused after its genuine bounded dispatch window.");
    }

    private static void CatalogRollback(string directory, string canonical, RuntimeSaveSlotCatalog catalog, string source)
    {
        var before = File.ReadAllBytes(canonical);
        var slots = catalog.ReadSlots().Count;
        var writtenUtc = File.GetLastWriteTimeUtc(canonical);
        Reject(() => catalog.Create(Guid.NewGuid(), () =>
        {
            File.WriteAllText(canonical, "invalid");
            throw new IOException("Actual writer failure.");
        }));
        Require(File.ReadAllBytes(canonical).SequenceEqual(before) && catalog.ReadSlots().Count == slots,
            "Writer failure replaced the prior complete Continue save or published a slot.");
        var invalidCandidateFailure = Reject(() => catalog.Create(Guid.NewGuid(), () => File.WriteAllText(canonical, "{}")));
        Require(File.ReadAllBytes(canonical).SequenceEqual(before) && catalog.ReadSlots().Count == slots,
            $"Invalid candidate replaced Continue before its complete slot committed. {invalidCandidateFailure}");
        var validations = 0;
        var readFailure = new RuntimeSaveSlotCatalog(canonical, root =>
        {
            Validate(root, source);
            if (++validations == 2) throw new InvalidDataException("Actual committed-metadata validation failure.");
        });
        Reject(() => readFailure.Create(Guid.NewGuid(), () => File.WriteAllText(canonical, Encode(source, []))));
        Require(File.ReadAllBytes(canonical).SequenceEqual(before) && File.GetLastWriteTimeUtc(canonical) == writtenUtc && catalog.ReadSlots().Count == slots &&
            !Directory.EnumerateFiles(directory, "*.tmp", SearchOption.AllDirectories).Any(),
            "Post-write metadata failure left a new slot, changed Continue or leaked write scratch files.");
    }

    private static void PausedSourceInput()
    {
        var events = new FalloutScriptEvents();
        var script = new FalloutFormKey("Synthetic.esm", 0x500);
        var player = new FalloutFormKey("Synthetic.esm", 0x14);
        var calls = 0;
        double Invoke(FalloutFormKey source, FalloutFormKey? caller, IReadOnlyList<double> arguments, double seconds)
        {
            calls++;
            return 0;
        }
        events.SetKey(script, player, true, true, 63);
        events.SetKey(script, player, true, false, 63);
        events.Key(63, true, Invoke);
        var before = JsonSerializer.Serialize(events.State);
        events.ObserveSavePausedKey(63, false);
        events.ObserveSavePausedKey(63, true);
        events.ObserveSavePausedKey(63, false);
        Require(!events.IsKeyPressed(63) && calls == 1 && JsonSerializer.Serialize(events.State) == before,
            "Save pause lost genuine key releases, executed a source callback or replayed input effects.");
        events.Key(63, true, Invoke);
        Require(calls == 2 && events.IsKeyPressed(63), "Save pause did not preserve independent later source input.");
    }

    private sealed class Lease(FalloutFiniteSoundVoice voice, Func<bool> finished) : IFalloutFiniteSoundSaveDrainLease
    {
        public FalloutFiniteSoundVoice Voice { get; } = voice;
        internal bool Active, Disposed;
        public bool ObserveFinished() => finished();
        public void Activate() => Active = true;
        public void Dispose()
        {
            Active = false;
            Disposed = true;
        }
    }

    private static RuntimeManualSaveAdmission Finite(FalloutFiniteSoundVoice voice) => new(RuntimeManualSaveAdmissionKind.FiniteSourceAudio, Voices: [voice]);
    private static string Encode(string source, IReadOnlyList<FalloutReferenceSnapshot> references) =>
        JsonSerializer.Serialize(new { Schema, SaveCompatibilityId = source, References = references });
    private static void Validate(JsonElement root, string source)
    {
        Require(root.GetProperty("Schema").GetString() == Schema && root.GetProperty("SaveCompatibilityId").GetString() == source &&
            root.GetProperty("References").ValueKind == JsonValueKind.Array, "Component capture lacks its strict source/world identity.");
    }
    private static Exception Reject(Action action)
    {
        try { action(); }
        catch (Exception error) when (error is IOException or InvalidDataException or InvalidOperationException or NotSupportedException or JsonException or KeyNotFoundException)
        {
            return error;
        }
        throw new InvalidDataException("Invalid save preparation/capture was admitted.");
    }
    private static void Require(bool value, string message)
    {
        if (!value) throw new InvalidDataException(message);
    }
}
