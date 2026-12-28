using System.Text.Json;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.World.Cells;

internal static class SoundCaptureDiagnosticContracts
{
    internal static void Run(FalloutPluginStack records)
    {
        var caller = new FalloutFormKey("Pose.esm", 0x900);
        var cell = new FalloutFormKey("Pose.esm", 0x800);
        var sound = new FalloutFormKey("Pose.esm", 0x68);
        using var world = new FalloutReferenceWorld(records);
        world.LoadCell(FalloutCellSceneReader.Read(records, cell));
        var state = world.Get(caller);
        Require(state.AnimationSoundCaptureDiagnostic is null && world.PendingAnimationSoundCaptureCount == 0,
            "Observation created an absent sound history.");
        var source = FalloutSoundRecordReader.Read(records, sound);
        var selected = FalloutAnimationSound.Select(source, [source.LogicalPath], state.SoundRandom, true, true);
        var events = state.AnimationSoundEvents;
        var generation = events.Begin(records, selected, "Sound: FixturePartial", true, [source.LogicalPath]);
        var before = JsonSerializer.Serialize(events.Events);
        var random = state.SoundRandom.State;
        var count = world.InstanceCount;
        for (var repetition = 0; repetition < 3; repetition++)
        {
            var diagnostic = state.AnimationSoundCaptureDiagnostic!;
            var blocker = diagnostic.Unsettled.Single();
            Require(!diagnostic.Ready && diagnostic.OpaqueError is null && diagnostic.Reference == caller &&
                blocker.Generation == generation && blocker.Sound == sound && blocker.End == FalloutAnimationSoundEnd.Active &&
                blocker.Error is null && FalloutAnimationSoundEventsSnapshot.Hash(blocker.SoundSha256) &&
                world.PendingAnimationSoundCaptureCount == 1,
                "The exact source Active refusal disappeared or acquired an invented opaque error.");
            _ = world.PendingAnimationSoundCaptures;
        }
        Require(state.SoundRandom.State == random && world.InstanceCount == count && JsonSerializer.Serialize(events.Events) == before,
            "Capture diagnostics consumed source state, randomness or history.");
        Reject(world, caller, generation, sound, FalloutAnimationSoundEnd.Active);
        world.UnloadCell(cell);
        using (var json = JsonDocument.Parse(JsonSerializer.Serialize(world.PendingAnimationSoundCaptures)))
            Require(json.RootElement[0].GetProperty("resident").GetBoolean() == false &&
                json.RootElement[0].GetProperty("history").GetProperty("Unsettled")[0].GetProperty("Generation").GetInt64() == generation,
                "Unloaded sound history lost its blocking reference or generation.");
        events.BindMedia(generation, new string('a', 64));
        events.Complete(generation, FalloutAnimationSoundEnd.NativeFinished);
        var finished = state.AnimationSoundCaptureDiagnostic!;
        Require(world.PendingAnimationSoundCaptureCount == 0 && finished.Ready &&
            finished.Unsettled.Count == 0 && world.Capture().Count > 0,
            "A genuine Finished receipt remained an unfinished-history diagnostic.");

        using var cancelled = new FalloutReferenceWorld(records);
        var cancelledState = cancelled.Get(caller);
        var cancelledEvents = cancelledState.AnimationSoundEvents;
        var cancellation = cancelledEvents.Begin(records, selected, "Sound: FixturePartial", true, [source.LogicalPath]);
        cancelledEvents.BindMedia(cancellation, new string('a', 64));
        cancelledEvents.Cancel(cancellation, "Actual emitter retirement.");
        Require(cancelledState.AnimationSoundCaptureDiagnostic!.Unsettled.Single() is
        { End: FalloutAnimationSoundEnd.Cancelled, Error: "Actual emitter retirement." },
            "Cancellation diagnostics erased the actual reason or converted it to completion.");
        Reject(cancelled, caller, cancellation, sound, FalloutAnimationSoundEnd.Cancelled);
        var unloaded = new FalloutAnimationSoundEvents(caller);
        var unloadGeneration = unloaded.Begin(records, selected, "Sound: FixturePartial", true, [source.LogicalPath]);
        unloaded.BindMedia(unloadGeneration, new string('a', 64));
        unloaded.Complete(unloadGeneration, FalloutAnimationSoundEnd.SourceUnloaded);
        var coldUnloaded = new FalloutAnimationSoundEvents(caller);
        coldUnloaded.Restore(unloaded.Capture(), records);
        Require(unloaded.Events.Single().End == FalloutAnimationSoundEnd.SourceUnloaded &&
            coldUnloaded.CaptureDiagnostic.Ready && !coldUnloaded.ActiveEvents.Any() && coldUnloaded.Generation == unloadGeneration,
            "Committed source unload came back as a playing sound or lost its place in the order.");
        var opaque = new FalloutAnimationSoundEvents(caller);
        opaque.Fail(null, "Missing source owner.");
        Require(!opaque.CaptureDiagnostic.Ready && opaque.CaptureDiagnostic.Unsettled.Count == 0 &&
            opaque.CaptureDiagnostic.OpaqueError == "Missing source owner.", "Opaque source failure lost its independent cause.");
        SinglePublication(records, caller);
        PlaybackDiagnostics(records, caller);
        Console.WriteLine("OPENNV_SOUND_CAPTURE_DIAGNOSTIC_PASS owner=true generation=true sourceHash=true activeRefused=true " +
            "cancelledRefused=true opaque=true unloaded=true readOnly=true finished=true pcmRefusalObservable=true singlePublication=true exactOwnerOrder=true freshReadiness=true noSaveSchema=true parity=unverified");
    }

    private static void SinglePublication(FalloutPluginStack records, FalloutFormKey reference)
    {
        using var world = new FalloutReferenceWorld(records);
        var source = FalloutSoundRecordReader.Read(records, new("Pose.esm", 0x6a));
        var playback = new FalloutAnimationSoundPlaybackSnapshot(new(120, 32000, 1, 48000,
            FalloutSoundLoop.Read(source), 33.25, 2, true, false), ".", true);
        var ready = false;
        var calls = 0;
        FalloutAnimationSoundPlaybackSnapshot Capture()
        {
            calls++;
            return ready ? playback : throw new NotSupportedException("Actual PCM emitter is not bound.");
        }
        // Reverse source order proves publication retains runtime FormID order,
        // rather than silently changing it to dictionary insertion order.
        var states = new[] { world.Get(new("Pose.esm", 0x902)), world.Get(reference) };
        foreach (var state in states)
        {
            var selected = FalloutAnimationSound.Select(source, [source.LogicalPath], state.SoundRandom, true);
            var history = state.AnimationSoundEvents;
            var generation = history.Begin(records, selected, "Sound:FixtureLoop", false, [source.LogicalPath]);
            history.BindMedia(generation, new string('a', 64));
            history.BindPlayback(generation, Capture);
        }
        var before = states.Select(state => JsonSerializer.Serialize(state.AnimationSoundEvents.Events)).ToArray();
        var random = states.Select(state => state.SoundRandom.State).ToArray();
        var expected = JsonSerializer.Serialize(world.PendingAnimationSoundCaptures);
        calls = 0;
        var first = world.ObserveCaptureReadiness(includeCorpseReadiness: false);
        Require(calls == 2 && first.PendingAnimationSounds == 2 &&
            JsonSerializer.Serialize(first.AnimationSoundOwners) == expected,
            "Single publication repeated native audio readiness or changed exact ordered owner/generation/fault diagnostics.");
        ready = true;
        var second = world.ObserveCaptureReadiness(includeCorpseReadiness: false);
        Require(calls == 4 && second.PendingAnimationSounds == 0 && first.PendingAnimationSounds == 2,
            "Native audio readiness leaked across publications or mutated a previous observation.");
        ready = false;
        try
        {
            world.Capture();
            throw new InvalidDataException("Live audio readiness observation authorized persistent capture.");
        }
        catch (NotSupportedException) { }
        Require(calls > 4 && states.Select((state, index) => state.SoundRandom.State == random[index] &&
            JsonSerializer.Serialize(state.AnimationSoundEvents.Events) == before[index]).All(value => value),
            "Observation changed source sound history/randomness or strict save skipped its live emitter check.");
    }

    private static void PlaybackDiagnostics(FalloutPluginStack records, FalloutFormKey reference)
    {
        const string refusal = "Anonymous source sound emitter has no typed continuation identity.";
        var source = FalloutSoundRecordReader.Read(records, new("Pose.esm", 0x6a));
        var random = new FalloutSoundRandomState(7);
        var selected = FalloutAnimationSound.Select(source, [source.LogicalPath], random, true);
        var history = new FalloutAnimationSoundEvents(reference);
        var generation = history.Begin(records, selected, "Sound:FixtureLoop", false, [source.LogicalPath]);
        history.BindMedia(generation, new string('a', 64));
        var playback = new FalloutAnimationSoundPlaybackSnapshot(new(120, 32000, 1, 48000,
            FalloutSoundLoop.Read(source), 33.25, 2, true, false), ".", true);
        var emitterBound = false;
        FalloutAnimationSoundPlaybackSnapshot Capture() => emitterBound ? playback : throw new NotSupportedException(refusal);
        history.BindPlayback(generation, Capture);
        var before = JsonSerializer.Serialize(history.Events);
        var randomBefore = random.State;
        for (var repetition = 0; repetition < 3; repetition++)
        {
            var diagnostic = FalloutAnimationSoundEvents.ObservePlayback(Capture);
            Require(!diagnostic.Ready && diagnostic.Error == refusal && !history.CanCapture,
                "A missing PCM emitter either escaped diagnostics or became capture-ready.");
            using var json = JsonDocument.Parse(JsonSerializer.Serialize(new { controls = new[] { "Quit" }, voice = diagnostic }));
            Require(json.RootElement.GetProperty("controls")[0].GetString() == "Quit" &&
                json.RootElement.GetProperty("voice").GetProperty("Error").GetString() == refusal,
                "The voice refusal suppressed unrelated controls or lost its original reason.");
        }
        Require(JsonSerializer.Serialize(history.Events) == before && random.State == randomBefore,
            "PCM diagnostics changed the source history or random stream.");
        try
        {
            history.Capture();
            throw new InvalidDataException("Diagnostic refusal waived persistent capture.");
        }
        catch (NotSupportedException) { }
        var invalid = FalloutAnimationSoundEvents.ObservePlayback(() => playback with
        { Samples = playback.Samples with { Position = double.NaN } });
        Require(!invalid.Ready && invalid.Error?.Contains("invalid sample clock", StringComparison.Ordinal) == true,
            "Invalid PCM samples were admitted by a diagnostic readiness probe.");
        emitterBound = true;
        Require(FalloutAnimationSoundEvents.ObservePlayback(Capture) is { Ready: true, Error: null } &&
            history.CanCapture && history.Capture().Events.Single().Playback == playback,
            "A subsequently bound PCM continuation remained refused or changed its sample clock.");
    }

    private static void Reject(FalloutReferenceWorld world, FalloutFormKey reference, long generation,
        FalloutFormKey sound, FalloutAnimationSoundEnd end)
    {
        try { world.Capture(); }
        catch (NotSupportedException error) when (error.Message.Contains(reference.ToString(), StringComparison.Ordinal) &&
            error.Message.Contains("generation=" + generation, StringComparison.Ordinal) &&
            error.Message.Contains("sound=" + sound, StringComparison.Ordinal) &&
            error.Message.Contains("end=" + end, StringComparison.Ordinal))
        { return; }
        throw new InvalidDataException("Capture waived an unfinished sound or lost its exact refusal identity.");
    }

    private static void Require(bool condition, string message)
    {
        if (!condition) throw new InvalidDataException(message);
    }
}
