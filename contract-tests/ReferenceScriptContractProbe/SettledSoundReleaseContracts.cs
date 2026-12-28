using System.Text.Json;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.World.Cells;

/// <summary>A sound that has ended is let go, so neither the running world nor the save grows with every footstep.</summary>
internal static class SettledSoundReleaseContracts
{
    internal static void Run(FalloutPluginStack records)
    {
        var walker = new FalloutFormKey("Pose.esm", 0x900);
        using var world = new FalloutReferenceWorld(records);
        var state = world.Get(walker);
        var sounds = state.AnimationSoundEvents;
        var source = FalloutSoundRecordReader.Read(records, new("Pose.esm", 0x68));
        var everySound = new List<FalloutAnimationSoundEvent>();

        long Begin(string textKey)
        {
            var selected = FalloutAnimationSound.Select(source, [source.LogicalPath], state.SoundRandom, true, true);
            var generation = sounds.Begin(records, selected, textKey, true, [source.LogicalPath]);
            sounds.BindMedia(generation, new string('a', 64));
            return generation;
        }
        void Walk(int steps)
        {
            for (var step = 0; step < steps; step++)
            {
                var footstep = Begin("Sound: Footstep");
                sounds.Complete(footstep, FalloutAnimationSoundEnd.NativeFinished);
                everySound.Add(sounds.RequireEvent(footstep));
                var missing = Begin("Sound: MissingScuff");
                sounds.Fail(missing, "The scuff has no media.", "Sound: MissingScuff");
                everySound.Add(sounds.RequireEvent(missing));
            }
        }
        // Only the count of sounds and the state of the dice may differ, and they are numbers of a bounded length.
        int SaveLength() => JsonSerializer.Serialize(world.Capture()).Length;
        const int LongestCounters = 40;

        Walk(10);
        var shortWalk = SaveLength();
        Walk(5000);
        Require(SaveLength() <= shortWalk + LongestCounters, "The save grew over a long walk.");
        Require(sounds.Events.Count == 1 && sounds.Generation == 10020, "The running world kept sounds that had ended.");
        Require(sounds.PartialLanes.Count() == 2 && sounds.OwnedLanes.Count() == 3,
            "Letting sounds go forgot what could not be reproduced, or repeated one fault for every step.");

        var ended = everySound[0].Generation;
        Require(sounds.FindEvent(ended) is null && !sounds.Complete(ended, FalloutAnimationSoundEnd.NativeFinished),
            "A sound that was let go could end a second time.");
        sounds.Cancel(ended, "Its place is gone.");
        Require(sounds.CanCapture, "Clearing away after a sound that was let go forbade the save.");

        LoadOlderSave(records, sounds.Capture(), everySound);
        KeepWhatStillMatters(sounds, Begin);
        Console.WriteLine("OPENNV_SETTLED_SOUND_RELEASE_CONTRACT_PASS steps=5010 levelSave=true levelMemory=true faultsOnce=true partialKept=true olderSave=true playingKept=true cancelledRefused=true");
    }

    // A save from before this rule holds every sound since the start of the game.
    private static void LoadOlderSave(FalloutPluginStack records, FalloutAnimationSoundEventsSnapshot current,
        IReadOnlyList<FalloutAnimationSoundEvent> everySound)
    {
        var faults = everySound.Where(entry => entry.Error is not null)
            .Select(entry => new FalloutAnimationSoundFault(entry.TextKey, entry.Error!)).ToArray();
        var older = JsonSerializer.Deserialize<FalloutAnimationSoundEventsSnapshot>(JsonSerializer.Serialize(
            current with { Events = everySound, Faults = faults, PartialLanes = null }))!;
        var loaded = new FalloutAnimationSoundEvents(current.Reference);
        loaded.Restore(older, records);
        Require(loaded.Events.Count == 0 && JsonSerializer.Serialize(loaded.Capture()) == JsonSerializer.Serialize(current),
            "An older save did not load, or kept the sounds that had ended.");
    }

    private static void KeepWhatStillMatters(FalloutAnimationSoundEvents sounds, Func<string, long> begin)
    {
        var playing = begin("Sound: Long");
        var stopped = begin("Sound: Short");
        sounds.Complete(stopped, FalloutAnimationSoundEnd.SourceStopped);
        Require(sounds.RequireEvent(stopped).End == FalloutAnimationSoundEnd.SourceStopped, "A sound was let go before anybody could ask how it ended.");
        var cancelled = begin("Sound: Cut");
        sounds.Cancel(cancelled, "Its place is gone.");
        _ = begin("Sound: Next");
        Require(sounds.FindEvent(playing)?.End == FalloutAnimationSoundEnd.Active && sounds.FindEvent(stopped) is null &&
            sounds.FindEvent(cancelled)?.End == FalloutAnimationSoundEnd.Cancelled && !sounds.CanCapture,
            "A playing sound, or one that forbids the save, was let go.");
    }

    private static void Require(bool value, string message)
    {
        if (!value) throw new InvalidDataException(message);
    }
}
