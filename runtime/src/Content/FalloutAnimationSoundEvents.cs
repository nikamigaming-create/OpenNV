using System.Security.Cryptography;

namespace OpenNV.Runtime.Content;

internal enum FalloutAnimationSoundEnd { Active, NativeFinished, SourceStopped, ChanceSkipped, Cancelled, Faulted, SourceUnloaded }
internal sealed record FalloutAnimationSoundBoneEmitterSnapshot(FalloutFormKey Reference,
    string SkeletonPath, string SkeletonSha256, int Block, string Name)
{
    internal void Validate(FalloutFormKey reference)
    {
        if (Reference != reference || string.IsNullOrWhiteSpace(Reference.OwnerPlugin) ||
            Reference.ObjectId is 0 or > FalloutFormKey.ObjectIdMask || Block < 0 ||
            string.IsNullOrWhiteSpace(Name) || !FalloutAnimationSoundEventsSnapshot.Hash(SkeletonSha256) ||
            string.IsNullOrWhiteSpace(SkeletonPath) ||
            FalloutBsaArchive.CanonicalPath(SkeletonPath) != SkeletonPath ||
            !SkeletonPath.StartsWith("meshes\\", StringComparison.OrdinalIgnoreCase) ||
            !SkeletonPath.EndsWith(".nif", StringComparison.OrdinalIgnoreCase))
            throw new InvalidDataException("Saved sound bone has an invalid source skeleton identity.");
    }
}
internal sealed record FalloutAnimationSoundPlaybackSnapshot(FalloutPcmPlaybackSnapshot Samples, string EmitterPath,
    bool FollowEmitter, FalloutAnimationSoundBoneEmitterSnapshot? SourceBone = null, string? SourceScene = null,
    bool PlayerCamera = false);
internal sealed record FalloutAnimationSoundPlaybackDiagnostic(bool Ready, string? Error);
internal sealed record FalloutAnimationSoundFault(string TextKey, string Error);

internal sealed record FalloutAnimationSoundEvent(long Generation, FalloutFormKey Sound, string SoundSha256,
    string TextKey, string LogicalPath, IReadOnlyList<string> Variants, bool Played, string? Path, string? MediaSha256, float PitchScale,
    ulong RandomBefore, ulong RandomAfter, bool StereoOutput, IReadOnlyList<string> PartialLanes,
    FalloutAnimationSoundEnd End, string? Error = null, FalloutAnimationSoundPlaybackSnapshot? Playback = null)
{
    internal FalloutAnimationSoundEvent Copy() => this with
    { PartialLanes = Array.AsReadOnly(PartialLanes.ToArray()), Variants = Array.AsReadOnly(Variants.ToArray()) };
}

internal sealed record FalloutAnimationSoundEventsSnapshot(FalloutSpatialReferenceId Reference, long Generation,
    IReadOnlyList<FalloutAnimationSoundEvent> Events, string? OpaqueError = null, IReadOnlyList<FalloutAnimationSoundFault>? Faults = null,
    IReadOnlyList<string>? PartialLanes = null)
{
    internal void Validate()
    {
        Reference.Validate();
        if (Generation < 0 || Events is null)
            throw new InvalidDataException("Saved animation sound history has invalid owner or generations.");
        if (PartialLanes is not null && (PartialLanes.Any(string.IsNullOrWhiteSpace) ||
            PartialLanes.Distinct(StringComparer.Ordinal).Count() != PartialLanes.Count))
            throw new InvalidDataException("Saved partial sound lanes are blank or repeated.");
        if (Faults?.Any(fault => fault is null || string.IsNullOrWhiteSpace(fault.TextKey) || string.IsNullOrWhiteSpace(fault.Error)) == true ||
            OpaqueError is not null && Faults?.Any(fault => fault.Error == OpaqueError) != true)
            throw new InvalidDataException("Saved animation sound failure has no original source event.");
        long previous = 0;
        foreach (var entry in Events)
        {
            if (entry is null || entry.Generation <= previous || entry.Generation > Generation || !Hash(entry.SoundSha256) ||
                string.IsNullOrWhiteSpace(entry.Sound.OwnerPlugin) || entry.Sound.ObjectId is 0 or > FalloutFormKey.ObjectIdMask ||
                string.IsNullOrWhiteSpace(entry.TextKey) || !Path(entry.LogicalPath) || entry.Variants is not { Count: > 0 } ||
                entry.Variants.Any(path => !Path(path)) || entry.Variants.Distinct(StringComparer.OrdinalIgnoreCase).Count() != entry.Variants.Count ||
                !float.IsFinite(entry.PitchScale) || entry.PitchScale <= 0 ||
                entry.PartialLanes is null || entry.PartialLanes.Any(string.IsNullOrWhiteSpace) ||
                entry.PartialLanes.Distinct(StringComparer.Ordinal).Count() != entry.PartialLanes.Count ||
                !Enum.IsDefined(entry.End) ||
                (entry.End is FalloutAnimationSoundEnd.Cancelled or FalloutAnimationSoundEnd.Faulted
                    ? string.IsNullOrWhiteSpace(entry.Error) : entry.Error is not null) ||
                (entry.Played ? !Path(entry.Path) || !entry.Variants.Contains(entry.Path, StringComparer.OrdinalIgnoreCase) ||
                    (entry.MediaSha256 is not null && !Hash(entry.MediaSha256)) ||
                    (entry.End != FalloutAnimationSoundEnd.Faulted && entry.MediaSha256 is null) ||
                    entry.End is FalloutAnimationSoundEnd.ChanceSkipped or FalloutAnimationSoundEnd.Cancelled :
                    entry.End != FalloutAnimationSoundEnd.ChanceSkipped || entry.Path is not null || entry.MediaSha256 is not null))
                throw new InvalidDataException("Saved animation sound lacks a genuine settled source receipt.");
            previous = entry.Generation;
            if (entry.End == FalloutAnimationSoundEnd.Faulted &&
                Faults?.Any(fault => fault.TextKey == entry.TextKey && fault.Error == entry.Error) != true)
                throw new InvalidDataException("Failed sound has no matching original source event.");
            if (entry.End == FalloutAnimationSoundEnd.Active)
            {
                if (entry.Playback is not { } playback || string.IsNullOrWhiteSpace(playback.EmitterPath) ||
                    playback.EmitterPath.StartsWith('/') || playback.EmitterPath.Split('/').Contains(".."))
                    throw new InvalidDataException("Active sound has no complete PCM/emitter continuation.");
                playback.Samples.Validate();
                if (playback.SourceScene is { } scene &&
                    (string.IsNullOrWhiteSpace(scene) || scene.Length > 128 || scene.Any(char.IsControl)))
                    throw new InvalidDataException("Saved sound source-scene identity is invalid.");
                if (playback.PlayerCamera && (Reference.Source?.ObjectId != 0x14 || playback.SourceScene is null ||
                    !playback.FollowEmitter || playback.Samples.Loop.Mode == FalloutSoundLoopMode.None))
                    throw new InvalidDataException("Player camera audio has no live loop or player scene.");
                playback.SourceBone?.Validate(Reference.RequireSource());
            }
            else if (entry.Playback is not null) throw new InvalidDataException("Ended sound retains active PCM continuation.");
        }
    }

    internal static bool Hash(string? value) => value is { Length: 64 } && value.All(Uri.IsHexDigit);
    private static bool Path(string? value) => value is not null &&
        FalloutBsaArchive.CanonicalPath(value) == value && value.StartsWith("sound\\", StringComparison.OrdinalIgnoreCase);
}

// Native Finished and authored Stop are independent from a zero voice count.
// The ledger schedules no playback and never executes a saved request.
// A settled sound can be asked for until its reference begins another one, so
// that is when it is released. A save keeps only the sounds still playing.
internal sealed class FalloutAnimationSoundEvents(FalloutSpatialReferenceId reference, Func<bool>? referenceEnabled = null)
{
    private readonly SortedList<long, FalloutAnimationSoundEvent> _events = [];
    private long _generation;
    private string? _opaqueError;
    private readonly List<FalloutAnimationSoundFault> _faults = [];
    private readonly Dictionary<long, Func<FalloutAnimationSoundPlaybackSnapshot>> _playbackCaptures = [];
    private readonly SortedList<long, FalloutAnimationSoundEvent> _activeEvents = [];
    private readonly HashSet<long> _cancelledGenerations = [], _unreceiptedFaults = [];
    private readonly HashSet<string> _faultErrors = new(StringComparer.Ordinal), _ownedLanes = new(StringComparer.Ordinal);
    private readonly HashSet<(string TextKey, string Error)> _faultPairs = [];
    private readonly List<string> _partialLanes = [], _faultLanes = [];
    private readonly HashSet<string> _partialLaneSet = new(StringComparer.Ordinal);
    internal IEnumerable<FalloutAnimationSoundEvent> ActiveEvents => _activeEvents.Values;
    internal FalloutAnimationSoundEvent? FindEvent(long generation) => _events.GetValueOrDefault(generation);
    internal FalloutAnimationSoundEvent RequireEvent(long generation) => Find(generation);
    internal bool OwnsLane(string lane) => _ownedLanes.Contains(lane);
    private bool FaultsOwned => (_opaqueError is null || _faultErrors.Contains(_opaqueError)) &&
        _cancelledGenerations.Count == 0 && _unreceiptedFaults.Count == 0;
    internal FalloutSpatialReferenceId Identity => reference;
    internal FalloutFormKey Reference => reference.RequireSource();
    // Presentation-only staging can also visit the disable hook. Only the
    // effective source state (including XESP) may retire an emitter's loops.
    internal bool SourceEmitterDisabled => referenceEnabled?.Invoke() == false;
    internal void RequireEnabledSourceEmitter()
    {
        if (referenceEnabled is null)
            throw new NotSupportedException("Source sound bone has no authoritative reference enable owner.");
        if (!referenceEnabled())
            throw new NotSupportedException("Disabled source sound bone requires its independent emitter continuation.");
    }
    internal FalloutAnimationSoundHistoryDiagnostic CaptureDiagnostic => ObserveCaptureDiagnostic(CanCapture);

    // Reuse this publication's observed readiness without probing a native
    // emitter again. This diagnostic never grants persistent capture.
    internal FalloutAnimationSoundHistoryDiagnostic ObserveCaptureDiagnostic(bool observedReady) => new(reference, _generation, observedReady, _opaqueError,
        _events.Values
            .Where(entry => entry.End is FalloutAnimationSoundEnd.Active or FalloutAnimationSoundEnd.Faulted or FalloutAnimationSoundEnd.Cancelled)
            .Select(entry => new FalloutAnimationSoundCaptureBlocker(entry.Generation, entry.Sound, entry.SoundSha256,
                entry.TextKey, entry.Path, entry.MediaSha256, entry.End, entry.Error)).ToArray());
    internal bool CanCapture => FaultsOwned && (_activeEvents.Count == 0 ||
        _activeEvents.Values.All(entry => CanCapturePlayback(entry.Generation)));
    internal IReadOnlyList<FalloutAnimationSoundEvent> Events => _events.Values.AsReadOnly();
    /// <summary>The newest sound's number, which is also how many this reference ever began.</summary>
    internal long Generation => _generation;
    // This is admission to wait in the live session, never admission to capture.
    internal bool CanAwaitNativeCompletion => FaultsOwned && _activeEvents.Count != 0 &&
        _activeEvents.Values.All(entry => entry.Played && entry.Path is not null && FalloutAnimationSoundEventsSnapshot.Hash(entry.MediaSha256));
    internal IEnumerable<FalloutAnimationSoundEvent> PendingNativeCompletion =>
        _activeEvents.Values.Where(entry => !CanCapturePlayback(entry.Generation));
    internal string? PlaybackBlocker(long generation) => _playbackCaptures.TryGetValue(generation, out var capture)
        ? ObservePlayback(capture).Error : "no retained sample cursor";

    internal bool HasPlaybackBinding(long generation) => _playbackCaptures.ContainsKey(generation);
    internal bool HasLivePlayback(long generation) => CanCapturePlayback(generation);
    internal IEnumerable<string> PartialLanes => _partialLanes;
    internal IEnumerable<string> OwnedLanes => _partialLanes.Concat(_faultLanes);

    internal void BindPlayback(long generation, Func<FalloutAnimationSoundPlaybackSnapshot> capture)
    {
        if (Find(generation).End != FalloutAnimationSoundEnd.Active || !_playbackCaptures.TryAdd(generation, capture))
            throw new InvalidDataException("PCM continuation has no unique active source generation.");
    }
    private bool CanCapturePlayback(long generation)
    {
        if (!_playbackCaptures.TryGetValue(generation, out var capture)) return false;
        return ObservePlayback(capture).Ready;
    }

    // Readiness is diagnostic evidence, not a saved continuation. Keep an
    // unavailable emitter visible without aborting unrelated live telemetry.
    internal static FalloutAnimationSoundPlaybackDiagnostic ObservePlayback(Func<FalloutAnimationSoundPlaybackSnapshot> capture)
    {
        try
        {
            capture().Samples.Validate();
            return new(true, null);
        }
        catch (Exception error) when (error is InvalidDataException or InvalidOperationException or NotSupportedException)
        { return new(false, error.Message); }
    }

    internal long Begin(FalloutPluginStack records, FalloutAnimationSoundSelection selected, string textKey, bool stereoOutput,
        IReadOnlyList<string> variants)
    {
        var source = records.GetEffective(selected.Source.FormKey);
        if (source.Signature != "SOUN") throw new InvalidDataException("Animation sound event has no winning SOUN.");
        ReleaseSettled();
        var generation = checked(_generation + 1);
        var entry = new FalloutAnimationSoundEvent(generation, source.FormKey, source.ReadDataHash(), textKey,
            selected.Source.LogicalPath, Array.AsReadOnly(variants.Select(FalloutBsaArchive.CanonicalPath).ToArray()),
            selected.Play, selected.Play ? FalloutBsaArchive.CanonicalPath(selected.Path!) : null, null, selected.PitchScale,
            selected.RandomBefore, selected.RandomAfter, stereoOutput, Array.AsReadOnly(selected.Unbound.ToArray()),
            selected.Play ? FalloutAnimationSoundEnd.Active : FalloutAnimationSoundEnd.ChanceSkipped);
        _events.Add(generation, entry);
        IndexEvent(entry);
        _generation = generation;
        return generation;
    }

    internal void BindMedia(long generation, string sha256)
    {
        var entry = Find(generation);
        if (!entry.Played || entry.End != FalloutAnimationSoundEnd.Active || entry.MediaSha256 is not null || !FalloutAnimationSoundEventsSnapshot.Hash(sha256))
            throw new InvalidDataException("Animation sound media binding is missing, repeated or outside its active generation.");
        Replace(entry with { MediaSha256 = sha256 });
    }

    internal bool Complete(long generation, FalloutAnimationSoundEnd end)
    {
        if (end is not (FalloutAnimationSoundEnd.NativeFinished or FalloutAnimationSoundEnd.SourceStopped or FalloutAnimationSoundEnd.SourceUnloaded))
            throw new ArgumentException("A voice can end through native Finished, authored Stop or source unload.", nameof(end));
        if (Released(generation)) return false;
        var entry = Find(generation);
        if (entry.End == end) return false;
        if (entry.End != FalloutAnimationSoundEnd.Active || !FalloutAnimationSoundEventsSnapshot.Hash(entry.MediaSha256))
            throw new InvalidDataException("Animation sound completion has no matching active media generation.");
        Replace(entry with { End = end });
        return true;
    }

    internal void Cancel(long generation, string error)
    {
        if (Released(generation)) return;
        var entry = Find(generation);
        if (entry.End != FalloutAnimationSoundEnd.Active) return;
        Replace(entry with { End = FalloutAnimationSoundEnd.Cancelled, Error = error });
    }

    internal void Fail(long? generation, string error, string? textKey = null)
    {
        _opaqueError = error;
        if (!string.IsNullOrWhiteSpace(textKey))
        {
            AddFault(new(textKey, error));
        }
        if (generation is { } id && !Released(id) && Find(id) is { End: FalloutAnimationSoundEnd.Active } entry)
            Replace(entry with { End = FalloutAnimationSoundEnd.Faulted, Error = error });
    }

    internal FalloutAnimationSoundEventsSnapshot Capture()
    {
        if (!CanCapture)
        {
            var diagnostic = CaptureDiagnostic;
            var first = diagnostic.Unsettled.FirstOrDefault();
            throw new NotSupportedException($"Animation sound requires its active, cancelled or failed source continuation: reference={reference} " +
                (first is null ? $"opaque={_opaqueError}" : $"generation={first.Generation} sound={first.Sound} end={first.End} " +
                    $"sourceSha256={first.SoundSha256} error={first.Error ?? _opaqueError ?? "none"} unsettled={diagnostic.Unsettled.Count}"));
        }
        var playing = _activeEvents.Values.Select(entry => entry.Copy() with { Playback = _playbackCaptures[entry.Generation]() }).ToArray();
        var snapshot = new FalloutAnimationSoundEventsSnapshot(reference, _generation, playing,
            _opaqueError, _faults.Count == 0 ? null : _faults.ToArray(), _partialLanes.Count == 0 ? null : _partialLanes.ToArray());
        snapshot.Validate();
        return snapshot;
    }

    internal void Restore(FalloutAnimationSoundEventsSnapshot snapshot, FalloutPluginStack records)
    {
        if (_events.Count != 0 || _generation != 0 || _opaqueError is not null)
            throw new InvalidDataException("Cannot replace an existing animation sound history.");
        ValidateSource(snapshot, records, reference);
        _generation = snapshot.Generation;
        _opaqueError = snapshot.OpaqueError;
        foreach (var fault in snapshot.Faults ?? []) AddFault(fault);
        foreach (var lane in snapshot.PartialLanes ?? []) AddPartialLane(lane);
        // Older saves also hold every sound that had ended. Of those only what
        // could not be reproduced is still of use.
        foreach (var entry in snapshot.Events.Select(saved => saved.Copy()))
        {
            _events.Add(entry.Generation, entry);
            IndexEvent(entry);
        }
        ReleaseSettled();
    }

    internal static void ValidateSource(FalloutAnimationSoundEventsSnapshot snapshot, FalloutPluginStack records, FalloutSpatialReferenceId reference)
    {
        snapshot.Validate();
        if (snapshot.Reference != reference) throw new InvalidDataException("Animation sound history belongs to another reference.");
        foreach (var entry in snapshot.Events.Where(entry => entry.End == FalloutAnimationSoundEnd.Active))
        {
            var record = records.GetEffective(entry.Sound);
            if (record.Signature != "SOUN" || !record.ReadDataHash().Equals(entry.SoundSha256, StringComparison.OrdinalIgnoreCase))
                throw new InvalidDataException("Saved animation sound differs from the winning SOUN.");
            // Mutable source file overrides may change again after this
            // request. Retain that request's actual path and variant population.
            var source = FalloutSoundRecordReader.Read(record) with { LogicalPath = entry.LogicalPath };
            if (!FalloutAnimationSound.Variants(source, entry.Variants).SequenceEqual(entry.Variants, StringComparer.OrdinalIgnoreCase))
                throw new InvalidDataException("Saved sound variants are outside their source request.");
            var selected = FalloutAnimationSound.WithTextKeyContext(
                FalloutAnimationSound.Select(source, entry.Variants, new(entry.RandomBefore), true, entry.StereoOutput, supportsRadiusLoop: true), entry.TextKey);
            if (selected.Play != entry.Played || selected.Path != entry.Path || selected.PitchScale != entry.PitchScale ||
                selected.RandomAfter != entry.RandomAfter || !selected.Unbound.SequenceEqual(entry.PartialLanes))
                throw new InvalidDataException("Saved audio selection or partial lanes differ from the consumed source request.");
            if (entry.Playback is { } playback && playback.Samples.Loop != FalloutSoundLoop.Read(source))
                throw new InvalidDataException("Saved PCM loop differs from its original SOUN.");
        }
    }

    internal void ValidateMedia(RuntimeLiveContentSource content)
    {
        foreach (var entry in _events.Values.Where(entry => entry.Played && entry.MediaSha256 is not null).DistinctBy(entry => (entry.Path, entry.MediaSha256)))
            if (!content.TryRead(entry.Path!, null, out var bytes, out _) ||
                !Convert.ToHexString(SHA256.HashData(bytes)).Equals(entry.MediaSha256, StringComparison.OrdinalIgnoreCase))
                throw new InvalidDataException("Saved animation sound media differs from its owned resource.");
    }

    private FalloutAnimationSoundEvent Find(long generation) =>
        FindEvent(generation) ?? throw new InvalidDataException("Unknown animation sound generation.");
    private bool Released(long generation) => generation > 0 && generation <= _generation && !_events.ContainsKey(generation);

    // A cancelled sound, and a failure without its source event, still forbid the save and stay.
    private void ReleaseSettled()
    {
        foreach (var generation in _events.Keys.ToArray())
            if (!_activeEvents.ContainsKey(generation) && !_cancelledGenerations.Contains(generation) && !_unreceiptedFaults.Contains(generation))
                _events.Remove(generation);
    }
    private void Replace(FalloutAnimationSoundEvent entry)
    {
        _events[entry.Generation] = entry;
        IndexEvent(entry);
        // Ended generations never capture PCM again. Release the retired
        // emitter/node closure without removing its authoritative receipt.
        if (entry.End != FalloutAnimationSoundEnd.Active) _playbackCaptures.Remove(entry.Generation);
    }

    // The same sound can fail at every step: it is one fault, however often it is heard.
    private void AddFault(FalloutAnimationSoundFault fault)
    {
        if (!_faultPairs.Add((fault.TextKey, fault.Error))) return;
        _faults.Add(fault);
        _faultErrors.Add(fault.Error);
        var lane = fault.TextKey + ":" + fault.Error;
        _faultLanes.Add(lane);
        _ownedLanes.Add(lane);
        foreach (var generation in _unreceiptedFaults.ToArray())
        {
            var entry = Find(generation);
            if (_faultPairs.Contains((entry.TextKey, entry.Error!))) _unreceiptedFaults.Remove(generation);
        }
    }

    private void IndexEvent(FalloutAnimationSoundEvent entry)
    {
        var generation = entry.Generation;
        _activeEvents.Remove(generation);
        _cancelledGenerations.Remove(generation);
        _unreceiptedFaults.Remove(generation);
        if (entry.End == FalloutAnimationSoundEnd.Active) _activeEvents.Add(generation, entry);
        if (entry.End == FalloutAnimationSoundEnd.Cancelled) _cancelledGenerations.Add(generation);
        if (entry.End == FalloutAnimationSoundEnd.Faulted && !_faultPairs.Contains((entry.TextKey, entry.Error!)))
            _unreceiptedFaults.Add(generation);
        foreach (var partial in entry.PartialLanes) AddPartialLane(entry.Sound + ":" + partial);
    }

    private void AddPartialLane(string lane)
    {
        if (_partialLaneSet.Add(lane)) _partialLanes.Add(lane);
        _ownedLanes.Add(lane);
    }
}
