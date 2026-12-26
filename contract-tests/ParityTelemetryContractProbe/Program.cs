using OpenNV.Runtime.Diagnostics.Parity;
using System.Diagnostics;
using System.Security.Cryptography;

NativeReferenceObservationProbe.Run();
RecordedInputProbe.Run();
PendingPublicationProbe.Run();
PrototypeRetirementProbe.Run();

var phaseCounter = new RuntimeFramePhaseCounter(7);
phaseCounter.EndAt(1, 7);
phaseCounter.BeginAt(10, 7); phaseCounter.BeginAt(20, 7); phaseCounter.EndAt(30, 7);
phaseCounter.BeginAt(40, 8); phaseCounter.EndAt(50, 8);
phaseCounter.BeginAt(60, 7); phaseCounter.EndAt(59, 7);
phaseCounter.BeginAt(70, 7, false); phaseCounter.EndAt(80, 7);
phaseCounter.BeginAt(90, 7); phaseCounter.Close(); phaseCounter.EndAt(100, 7);
phaseCounter.BeginAt(110, 7); phaseCounter.EndAt(130, 7);
var phaseSummary = System.Text.Json.JsonSerializer.SerializeToElement(phaseCounter.Capture());
if (phaseSummary.GetProperty("calls").GetInt64() != 2 || phaseSummary.GetProperty("begins").GetInt64() != 7 ||
    phaseSummary.GetProperty("ends").GetInt64() != 7 || phaseSummary.GetProperty("unpairedBegins").GetInt64() != 2 ||
    phaseSummary.GetProperty("unpairedEnds").GetInt64() != 2 || phaseSummary.GetProperty("invalidPairs").GetInt64() != 3 ||
    phaseSummary.GetProperty("threadMismatches").GetInt64() != 2 || phaseSummary.GetProperty("clockRegressions").GetInt64() != 1 ||
    phaseSummary.GetProperty("pending").GetBoolean() ||
    phaseSummary.GetProperty("totalMilliseconds").GetDouble() != 30 * (1000.0 / Stopwatch.Frequency) ||
    phaseSummary.GetProperty("maximumMilliseconds").GetDouble() != 20 * (1000.0 / Stopwatch.Frequency))
    throw new InvalidOperationException("Pipeline counters lost cumulative valid spans or accepted unpaired/wrong-thread/clock/ordering faults.");
Console.WriteLine("OPENNV_PIPELINE_PHASE_CONTRACT_PASS cumulative=true closeRetainsTotals=true orphanAndOverwrittenPairsVisible=true wrongThreadGuarded=true invalidOrderingGuarded=true clockRegressionGuarded=true");

var publicationCadence = new LiveHarnessPublicationCadence();
if (publicationCadence.Due(249) || !publicationCadence.Due(250))
    throw new InvalidOperationException("Live-state publication changed its exact 250 ms interval.");
publicationCadence.Scheduled(250);
publicationCadence.Scheduled(499);
if (publicationCadence.Due(500) || publicationCadence.Due(748) || !publicationCadence.Due(749))
    throw new InvalidOperationException("A forced publication failed to reset the periodic snapshot's interval.");
foreach (var clock in new[] { 0UL, 498UL })
{
    var refused = false;
    try { publicationCadence.Due(clock); } catch (InvalidDataException) { refused = true; }
    if (!refused) throw new InvalidOperationException("Publication clock regression became a wrapped deadline.");
}
var scheduleRefused = false;
try { publicationCadence.Scheduled(498); } catch (InvalidDataException) { scheduleRefused = true; }
if (!scheduleRefused) throw new InvalidOperationException("Publication scheduling accepted a regressed clock.");
if (!LiveHarnessPublicationCadence.WithinPendingDeadline(499, 250) ||
    LiveHarnessPublicationCadence.WithinPendingDeadline(500, 250) ||
    LiveHarnessPublicationCadence.WithinPendingDeadline(501, 250))
    throw new InvalidOperationException("Pending publication changed its exact 250 ms wait/deadline boundary.");
var pendingClockRefused = false;
try { LiveHarnessPublicationCadence.WithinPendingDeadline(249, 250); }
catch (InvalidDataException) { pendingClockRefused = true; }
if (!pendingClockRefused) throw new InvalidOperationException("A regressed pending writer clock became a valid deferred request.");
Console.WriteLine("OPENNV_PUBLICATION_CADENCE_CONTRACT_PASS intervalMilliseconds=250 forcedSnapshotResets=true currentClock=true regressionVisible=true pendingWriterFaultUnchanged=true");

var publicationSelection = new LiveHarnessPublicationSelection();
var selectionReads = 0;
var selectedGameplay = new object();
var selectedControls = new object();
(string StateKey, ulong EventOrdinal) CaptureSelectionIdentity()
{
    selectionReads++;
    return ("source-state", 41);
}
object CaptureSelectionGameplay()
{
    selectionReads++;
    return selectedGameplay;
}
object CaptureSelectionControls()
{
    selectionReads++;
    return selectedControls;
}
var fullSelection = publicationSelection.Capture(CaptureSelectionIdentity, CaptureSelectionGameplay, CaptureSelectionControls);
if (publicationSelection.Scope != "full" || fullSelection is null || selectionReads != 3 ||
    fullSelection.Identity != ("source-state", 41UL) || !ReferenceEquals(fullSelection.Gameplay, selectedGameplay) ||
    !ReferenceEquals(fullSelection.Controls, selectedControls))
    throw new InvalidOperationException("Default full publication changed its authoritative observation owners.");
publicationSelection.SetMode("performance");
if (publicationSelection.Capture(CaptureSelectionIdentity, CaptureSelectionGameplay, CaptureSelectionControls) is not null || selectionReads != 3)
    throw new InvalidOperationException("Performance publication invoked an omitted gameplay/identity/control owner.");
foreach (var invalidMode in new string?[] { null, "", "Full", "hidden" })
{
    var refused = false;
    try { publicationSelection.SetMode(invalidMode); } catch (ArgumentException) { refused = true; }
    if (!refused || publicationSelection.Scope != "performance")
        throw new InvalidOperationException("An invalid publication mode changed diagnostic selection.");
}
publicationSelection.SetMode("full");
if (publicationSelection.Capture(CaptureSelectionIdentity, CaptureSelectionGameplay, CaptureSelectionControls) is null || selectionReads != 6)
    throw new InvalidOperationException("Restoring full publication did not resume its real observations.");
Console.WriteLine("OPENNV_PUBLICATION_SELECTION_CONTRACT_PASS defaultFull=true omittedFactoriesSkipped=true explicitNullOmissions=true fullResumes=true invalidModeRefused=true");

var traceDirectory = Path.Combine(Path.GetTempPath(), "opennv-trace-contract-" + Guid.NewGuid().ToString("N"));
try
{
    Directory.CreateDirectory(traceDirectory);
    var livePath = Path.Combine(traceDirectory, "live-state.json");
    LiveHarnessAtomicFile.Write(livePath, "{\"sequence\":0}");
    using (var oldReader = new StreamReader(new FileStream(livePath, FileMode.Open, FileAccess.Read,
        FileShare.ReadWrite | FileShare.Delete)))
    {
        for (var sequence = 1; sequence <= 64; sequence++)
        {
            var expected = $"{{\"sequence\":{sequence}}}";
            LiveHarnessAtomicFile.Write(livePath, expected);
            if (File.ReadAllText(livePath) != expected)
                throw new InvalidOperationException("An open telemetry reader prevented complete snapshot replacement.");
        }
        if (oldReader.ReadToEnd() != "{\"sequence\":0}")
            throw new InvalidOperationException("Telemetry replacement modified a reader's in-flight snapshot.");
    }
    using (var exclusiveReader = new FileStream(livePath, FileMode.Open, FileAccess.Read, FileShare.None))
        if (LiveHarnessAtomicFile.TryRead(livePath, out var blockedText, out var blockedError) ||
            blockedText.Length != 0 || string.IsNullOrEmpty(blockedError))
            throw new InvalidOperationException("A locked command lost its visible retry outcome.");
    if (!LiveHarnessAtomicFile.TryRead(livePath, out var retriedText, out var retryError) ||
        retriedText != "{\"sequence\":64}" || retryError is not null)
        throw new InvalidOperationException("A released command did not return its complete original payload.");
    if (OperatingSystem.IsWindows())
    {
        Task<LiveHarnessFileWrite> blockedWriter;
        using (var reader = new FileStream(livePath, FileMode.Open, FileAccess.Read, FileShare.Read))
        {
            blockedWriter = Task.Run(() => LiveHarnessAtomicFile.Write(livePath, "{\"sequence\":65}"));
            if (!SpinWait.SpinUntil(() => File.Exists(livePath + ".pending"), TimeSpan.FromSeconds(3)))
                throw new InvalidOperationException("The blocked snapshot writer did not start.");
            Thread.Sleep(15);
            if (blockedWriter.IsCompleted)
            {
                var written = blockedWriter.GetAwaiter().GetResult();
                if (written.Attempts < 2 || written.LastRetryError is not (32 or 33 or 1175) ||
                    string.IsNullOrEmpty(written.LastRetryFailure) || written.Milliseconds <= 0)
                    throw new InvalidOperationException("A recovered snapshot lost its original lock and measured retry receipt.");
                throw new InvalidOperationException("A snapshot replaced a reader that denied delete sharing.");
            }
            using var textReader = new StreamReader(reader, leaveOpen: true);
            if (textReader.ReadToEnd() != "{\"sequence\":64}")
                throw new InvalidOperationException("A blocked replacement changed its reader's snapshot.");
        }
        blockedWriter.GetAwaiter().GetResult();
        if (File.ReadAllText(livePath) != "{\"sequence\":65}")
            throw new InvalidOperationException("A temporary reader lock lost the pending complete snapshot.");
        using (var reader = new FileStream(livePath, FileMode.Open, FileAccess.Read, FileShare.Read))
        {
            var denied = false;
            try { LiveHarnessAtomicFile.Write(livePath, "{\"sequence\":66}"); }
            catch (IOException) { denied = true; }
            if (!denied || File.ReadAllText(livePath) != "{\"sequence\":65}" ||
                File.ReadAllText(livePath + ".pending") != "{\"sequence\":66}")
                throw new InvalidOperationException("A persistent reader lock concealed loss or changed the prior snapshot.");
        }
        File.Delete(livePath + ".pending");
        var errorPath = Path.Combine(traceDirectory, "state-error.json");
        File.WriteAllText(errorPath, "{\"failed\":true}");
        using var deletionStarted = new ManualResetEventSlim();
        Task<LiveHarnessFileWrite> deletion;
        using (var reader = new FileStream(errorPath, FileMode.Open, FileAccess.Read, FileShare.Read))
        {
            deletion = Task.Run(() =>
            {
                deletionStarted.Set();
                return LiveHarnessAtomicFile.Delete(errorPath);
            });
            if (!deletionStarted.Wait(TimeSpan.FromSeconds(3)))
                throw new InvalidOperationException("The failure-marker retirement did not start.");
            Thread.Sleep(15);
            if (deletion.IsCompleted)
            {
                deletion.GetAwaiter().GetResult();
                throw new InvalidOperationException("A failure marker ignored its reader's delete-sharing boundary.");
            }
            if (!File.Exists(errorPath))
                throw new InvalidOperationException("A pending marker retirement concealed its failure.");
        }
        var deleted = deletion.GetAwaiter().GetResult();
        if (File.Exists(errorPath) || deleted.Attempts < 2 || deleted.LastRetryError is not (32 or 33 or 1175))
            throw new InvalidOperationException("A released failure marker did not retain its measured sharing retries.");
    }
    File.Delete(livePath);
    var cadence = new FrameIntervalWindow();
    if (cadence.Capture() is not null) throw new InvalidOperationException("Unobserved cadence reported timing.");
    double timestamp = 0;
    cadence.Record(timestamp);
    for (var index = 0; index < 100; index++) cadence.Record(timestamp += index == 99 ? 100 : 10);
    if (cadence.Capture() is not { Samples: 100, MedianMilliseconds: 10, P95Milliseconds: 10, MaximumMilliseconds: 100, OverBudgetIntervals: 100 })
        throw new InvalidOperationException("Frame cadence concealed a single long hitch.");
    for (var index = 0; index < 512; index++) cadence.Record(timestamp += 12);
    if (cadence.Capture() is not { Samples: 512, MedianMilliseconds: 12, P99Milliseconds: 12, MaximumMilliseconds: 12, OverBudgetIntervals: 512 })
        throw new InvalidOperationException("Frame cadence did not retire its bounded previous window.");
    for (var index = 0; index < 512; index++) cadence.Record(timestamp += 5);
    if (cadence.Capture() is not
        {
            Samples: 512, MedianMilliseconds: 5, OverBudgetIntervals: 0, OverBudgetFraction: 0,
            TotalSamples: 1124, TotalMaximumMilliseconds: 100, TotalOverFlatBudgetIntervals: 1, TotalOver144BudgetIntervals: 612
        })
        throw new InvalidOperationException("Frame cadence retained retired over-budget intervals.");
    var thresholdCadence = new FrameIntervalWindow();
    thresholdCadence.Record(0);
    timestamp = FrameIntervalWindow.FrameBudgetMilliseconds;
    thresholdCadence.Record(timestamp);
    thresholdCadence.Record(timestamp += FrameIntervalWindow.FrameBudgetMilliseconds + 0.001);
    thresholdCadence.Record(timestamp + FrameIntervalWindow.FrameBudgetMilliseconds - 0.001);
    if (thresholdCadence.Capture() is not { Samples: 3, TargetFramesPerSecond: 144, OverBudgetIntervals: 1 } threshold ||
        threshold.BudgetMilliseconds != 1000.0 / 144 || threshold.OverBudgetFraction != 1.0 / 3)
        throw new InvalidOperationException("Frame cadence did not retain the strict 144 Hz budget boundary.");
    thresholdCadence.Reset();
    if (thresholdCadence.Capture() is not null) throw new InvalidOperationException("A new measurement retained an old interval.");
    thresholdCadence.Record(100_000);
    if (thresholdCadence.Capture() is not null) throw new InvalidOperationException("A new measurement included its pre-entry gap.");
    thresholdCadence.Record(100_005);
    if (thresholdCadence.Capture() is not { Samples: 1, MedianMilliseconds: 5, MaximumMilliseconds: 5, OverBudgetIntervals: 0 })
        throw new InvalidOperationException("A new measurement did not resume on its own draw timestamps.");
    var flatThreshold = new FrameIntervalWindow();
    flatThreshold.Record(0);
    flatThreshold.Record(FrameIntervalWindow.FlatFrameBudgetMilliseconds);
    flatThreshold.Record(FrameIntervalWindow.FlatFrameBudgetMilliseconds * 2 + .001);
    if (flatThreshold.Capture() is not { TotalSamples: 2, TotalOverFlatBudgetIntervals: 1, TotalOver144BudgetIntervals: 2 })
        throw new InvalidOperationException("Frame cadence did not retain the strict 60 Hz budget boundary.");
    Console.WriteLine($"OPENNV_LIVE_DIAGNOSTIC_CONTRACT_OK replacementWithReader=64 oldSnapshotIntact=true commandReadRetry=true transientSharingRetry={OperatingSystem.IsWindows()} persistentSharingRefused={OperatingSystem.IsWindows()} boundedCadence=512 hitchVisible=true strict144HzBudget=true lateIntervalsRetired=true measurementReset=true");
    var store = new RenderTraceBlobStore(traceDirectory);
    byte[] payload = [0, 0, 0, 0x80, 7, 3, 255];
    var first = store.Put(payload);
    var repeated = store.Put(payload);
    if (first != repeated || !File.ReadAllBytes(first.File).SequenceEqual(payload) ||
        Directory.EnumerateFiles(traceDirectory).Count() != 1)
        throw new InvalidOperationException("Trace evidence lost bytes or failed content-addressed reuse.");
    File.WriteAllBytes(first.File, [4, 5, 6]);
    var rejected = false;
    try { store.Put(payload); } catch (InvalidDataException) { rejected = true; }
    if (!rejected) throw new InvalidOperationException("Trace accepted a corrupted existing blob.");
    Console.WriteLine("OPENNV_RENDER_TRACE_BLOB_CONTRACT_OK exactBytes=true negativeZeroBits=true immutable=true corruptFails=true");
}
finally
{
    var resolved = Path.GetFullPath(traceDirectory);
    var parent = Path.TrimEndingDirectorySeparator(Path.GetFullPath(Path.GetTempPath())) + Path.DirectorySeparatorChar;
    if (!resolved.StartsWith(parent, StringComparison.OrdinalIgnoreCase)) throw new InvalidOperationException("Trace fixture escaped temp.");
    if (Directory.Exists(resolved)) Directory.Delete(resolved, true);
}

var fields = new ParityTelemetryField[]
{
    ParityTelemetryField.Float64(ParityCategory.Camera, 2, 75.0),
    ParityTelemetryField.Utf8(ParityCategory.World, 1, "GoodspringsGeneralStore"),
    ParityTelemetryField.UInt64(ParityCategory.Quest, 10, 50),
};
var retail = new ParityTelemetryFrame(
    ParityEngine.Retail,
    400,
    1200,
    8_000_000_000,
    20,
    "cell:00104c1c/event:dialogue:00012345",
    fields);
var openNv = retail with
{
    Engine = ParityEngine.OpenNv,
    Sequence = 398,
    MonotonicNanoseconds = 8_000_100_000,
    Fields = fields.Reverse().ToArray(),
};

var encoded = ParityTelemetryCodec.Encode(retail);
var decoded = ParityTelemetryCodec.Decode(encoded);
if (decoded.Engine != retail.Engine || decoded.Sequence != retail.Sequence ||
    decoded.StateKey != retail.StateKey || decoded.Fields.Count != fields.Length)
    throw new InvalidOperationException("Parity telemetry did not round-trip its envelope and state.");
var exact = ParityFrameComparator.Compare(retail, openNv);
if (!exact.ComparableState || !exact.ExactStateMatch || exact.Deltas.Count != 0 ||
    exact.MonotonicNanosecondsDelta != 100_000)
    throw new InvalidOperationException("Parity telemetry did not isolate envelope timing from exact state bytes.");

foreach (var ordinal in new ulong[] { 0, retail.EventOrdinal + 1 })
{
    var unaligned = ParityFrameComparator.Compare(
        retail, openNv with { EventOrdinal = ordinal });
    if (unaligned.ComparableState || unaligned.ExactStateMatch ||
        string.IsNullOrWhiteSpace(unaligned.AlignmentFailure))
        throw new InvalidOperationException("Identical sampled bytes concealed unavailable or different event identity.");
}

// These patterns catch conversion through decimal text, double, signed-zero
// normalization, and NaN canonicalization in the observer/packet path.
foreach (var bits in new uint[] { 0, 0x80000000, 0x3f800001, 1, 0x7fc00001, 0x7fc00002 })
{
    var field = ParityTelemetryField.Float32Bits(ParityCategory.Actor, 42, bits);
    var snapshot = $$"""
        {"schema":"opennv-retail-parity-snapshot/v1","simulationTick":"1","monotonicNanoseconds":"2","eventOrdinal":"3","stateKey":"float-bits","fields":[{"category":"Actor","name":"source.float32","kind":"Float32","value":"{{Convert.ToHexString(field.Value)}}"}]}
        """;
    var frame = ParityRetailIngress.Parse(snapshot, 1);
    var roundTrip = ParityTelemetryCodec.Decode(ParityTelemetryCodec.Encode(frame));
    if (roundTrip.Fields.Single().Kind != ParityValueKind.Float32 ||
        !roundTrip.Fields.Single().Value.AsSpan().SequenceEqual(field.Value))
        throw new InvalidOperationException($"Retail Float32 bits changed: {bits:X8}");
}
var positiveZero = retail with
{
    Fields = [ParityTelemetryField.Float32Bits(ParityCategory.Actor, 42, 0)],
};
var negativeZero = positiveZero with
{
    Engine = ParityEngine.OpenNv,
    Fields = [ParityTelemetryField.Float32Bits(ParityCategory.Actor, 42, 0x80000000)],
};
var zeroDifference = ParityFrameComparator.Compare(positiveZero, negativeZero);
if (zeroDifference.ExactStateMatch || zeroDifference.Deltas.Single() is not
    { FirstByteOffset: 3, RetailHex: "00000000", OpenNvHex: "00000080", NumericDelta: 0 })
    throw new InvalidOperationException("Numerically equal float values concealed a source-byte mismatch.");

byte[] pixelLeft = [12, 34, 56, 255, 78, 90, 12, 255];
var pixelRight = pixelLeft.ToArray();
pixelRight[7]--;
var alphaMismatch = ParityPixelComparator.CompareRgba8(2, 1, pixelLeft, pixelRight);
if (alphaMismatch is not
    { ExactBytes: false, FirstByteOffset: 7, DifferentPixels: 1, DifferentChannels: 1, MaximumChannelDelta: 1 })
    throw new InvalidOperationException("Exact pixel comparison ignored a one-bit alpha difference.");
if (!ParityPixelComparator.CompareRgba8(2, 1, pixelLeft, pixelLeft).ExactBytes)
    throw new InvalidOperationException("Equal native pixel bytes diverged.");
if (ParityPixelComparator.CompareRgb8(1, 1, [12, 34, 56], [12, 34, 57]) is not
    { ExactBytes: false, FirstByteOffset: 2, DifferentPixels: 1 })
    throw new InvalidOperationException("Native RGB8 comparison concealed a differing blue byte.");

var changed = openNv with
{
    Fields =
    [
        ParityTelemetryField.Float64(ParityCategory.Camera, 2, 74.5),
        ParityTelemetryField.Utf8(ParityCategory.World, 1, "GoodspringsGeneralStore"),
        ParityTelemetryField.UInt64(ParityCategory.Quest, 10, 50),
        ParityTelemetryField.UInt64(ParityCategory.Effect, 90, 1),
    ],
};
var mismatch = ParityFrameComparator.Compare(retail, changed);
if (mismatch.ExactStateMatch || mismatch.FirstStateByteOffset is null ||
    mismatch.Deltas.Count != 2 ||
    mismatch.Deltas.Single(delta => delta.Category == ParityCategory.Camera).NumericDelta != -0.5 ||
    mismatch.Deltas.Single(delta => delta.Category == ParityCategory.Effect).Kind !=
        ParityDeltaKind.MissingRetail)
    throw new InvalidOperationException("Parity semantic delta expansion is incomplete.");

var liveJoiner = new ParityLiveJoiner(4);
var joined = liveJoiner.Push(retail with { Sequence = 1 });
if (joined is not null || liveJoiner.PendingRetailFrames != 1)
    throw new InvalidOperationException("Live parity join did not retain the unmatched retail frame.");
joined = liveJoiner.Push(openNv with { Sequence = 1 });
if (joined is null || !joined.Comparison.ExactStateMatch ||
    liveJoiner.PendingRetailFrames != 0 || liveJoiner.PendingOpenNvFrames != 0)
    throw new InvalidOperationException("Live parity join did not match exact semantic state FIFO.");
try
{
    _ = new ParityLiveJoiner().Push(retail with { Sequence = 2 });
    throw new InvalidOperationException("Live parity join concealed an initial producer gap.");
}
catch (InvalidDataException)
{
}
void RequireSequenceRefusal(Action request)
{
    try
    {
        request();
        throw new InvalidOperationException("Live parity join concealed a producer sequence error.");
    }
    catch (InvalidDataException) { }
}
RequireSequenceRefusal(() => new ParityLiveJoiner().Push(openNv with { Sequence = 2 }));
var retainedJoiner = new ParityLiveJoiner();
retainedJoiner.BeginRetainedWindow(ParityEngine.Retail, 42);
retainedJoiner.BeginRetainedWindow(ParityEngine.OpenNv, 70);
RequireSequenceRefusal(() => retainedJoiner.Push(retail with { Sequence = 43 }));
_ = retainedJoiner.Push(retail with { Sequence = 42 });
var retainedJoined = retainedJoiner.Push(openNv with { Sequence = 70 });
if (retainedJoined is null || retainedJoined.Retail.Sequence - 1 != 41 ||
    retainedJoined.OpenNv.Sequence - 1 != 69 || !retainedJoined.Comparison.ExactStateMatch)
    throw new InvalidOperationException("Retained parity attachment lost either initial producer prefix.");
_ = retainedJoiner.Push(retail with { Sequence = 43 });
if (retainedJoiner.Push(openNv with { Sequence = 71 }) is null)
    throw new InvalidOperationException("Retained parity attachment did not continue contiguously.");
try
{
    retainedJoiner.BeginRetainedWindow(ParityEngine.Retail, 45);
    throw new InvalidOperationException("Retained parity attachment allowed a later rebaseline.");
}
catch (InvalidOperationException error) when (error.Message == "Live parity producer already has an initial sequence.") { }
foreach (var frame in new[] { retail, openNv })
{
    foreach (var invalid in new ulong[] { 41, 42, 44 })
    {
        var attached = new ParityLiveJoiner();
        attached.BeginRetainedWindow(frame.Engine, 42);
        _ = attached.Push(frame with { Sequence = 42 });
        RequireSequenceRefusal(() => attached.Push(frame with { Sequence = invalid }));
    }
}
Console.WriteLine("OPENNV_PARITY_RETAINED_WINDOW_CONTRACT_OK strictDefault=true explicitBaseline=true bothPrefixes=true laterGapsRefused=true");
var boundedJoiner = new ParityLiveJoiner(2);
_ = boundedJoiner.Push(retail with { Sequence = 1, StateKey = "retail:one" });
_ = boundedJoiner.Push(retail with { Sequence = 2, StateKey = "retail:two" });
try
{
    _ = boundedJoiner.Push(retail with { Sequence = 3, StateKey = "retail:three" });
    throw new InvalidOperationException("Live parity join concealed unmatched-state overflow.");
}
catch (InvalidDataException)
{
}

var registry = new ParityObservationRegistry();
registry.ReplaceScope(
    "cell:FalloutNV.esm:103df9",
    [
        ("FalloutNV.esm:103e61", ParityCategory.World, new byte[] { 1, 2, 3 }),
        ("FalloutNV.esm:104c0f", ParityCategory.Actor, new byte[] { 4, 5, 6 }),
    ]);
registry.Observe(
    "cell:FalloutNV.esm:103df9",
    "FalloutNV.esm:103e61",
    [7, 8, 9]);
var eventOrdinal = registry.RecordEvent(
    ParityCategory.Input,
    "activate/FalloutNV.esm:103e61",
    [10, 11]);
var registrySnapshot = registry.Snapshot();
if (eventOrdinal != 1 || registrySnapshot.EventOrdinal != 1 ||
    registrySnapshot.Discovered != 3 || registrySnapshot.Observed != 2 ||
    registrySnapshot.Missing.Count != 1 ||
    !registrySnapshot.Missing[0].EndsWith("FalloutNV.esm:104c0f", StringComparison.Ordinal))
    throw new InvalidOperationException(
        "Live parity discovery, observation, event, or missing-state accounting differs.");

void CheckCoverage(ParityObservationRegistry observations)
{
    var coverage = observations.Coverage();
    var snapshot = observations.Snapshot();
    if (coverage.EventOrdinal != snapshot.EventOrdinal || coverage.Discovered != snapshot.Discovered ||
        coverage.Observed != snapshot.Observed || !coverage.Missing.SequenceEqual(snapshot.Missing))
        throw new InvalidOperationException("Summary coverage differs from the full canonical observation snapshot.");
}
CheckCoverage(registry);
var canonicalBefore = ParityTelemetryCodec.Encode(retail with { Fields = registrySnapshot.Fields });
_ = registry.Coverage();
if (!canonicalBefore.SequenceEqual(ParityTelemetryCodec.Encode(retail with { Fields = registry.Snapshot().Fields })))
    throw new InvalidOperationException("Reading summary coverage changed canonical observation bytes.");
registry.Observe("cell:FalloutNV.esm:103df9", "FalloutNV.esm:104c0f", [12, 13]);
CheckCoverage(registry);
if (registry.Coverage().Missing.Count != 0)
    throw new InvalidOperationException("Coverage retained an observed identity as missing.");
registry.ReplaceScope("cell:FalloutNV.esm:103df9", [("replacement", ParityCategory.World, new byte[] { 14 })]);
CheckCoverage(registry);
if (registry.Coverage().Missing.Single() != "cell:FalloutNV.esm:103df9/replacement")
    throw new InvalidOperationException("Scope replacement retained stale coverage identities.");
registry.RecordEvent(ParityCategory.Input, "second-event", [15]);
CheckCoverage(registry);
if (registry.Coverage().EventOrdinal != 2 || registry.Coverage().Discovered != 3)
    throw new InvalidOperationException("Summary coverage lost a newly recorded event.");
Console.WriteLine("OPENNV_PARITY_COVERAGE_CONTRACT_OK observe=true scopeReplacement=true events=true canonicalBytes=unchanged");

var corrupt = encoded.ToArray();
corrupt[^1] ^= byte.MaxValue;
try
{
    _ = ParityTelemetryCodec.Decode(corrupt);
    throw new InvalidOperationException("Parity telemetry accepted corrupt bytes.");
}
catch (InvalidDataException)
{
}

var ingress = ParityRetailIngress.Parse(
    """
    {"schema":"opennv-retail-parity-snapshot/v1","simulationTick":"1200","monotonicNanoseconds":"8000000000","eventOrdinal":"20","stateKey":"cell:00104c1c/event:dialogue:00012345","fields":[{"category":"World","name":"world.active-cell","kind":"Utf8","value":"GoodspringsGeneralStore"},{"category":"Camera","name":"camera.fov","kind":"Float64","value":"75"}]}
    """,
    1);
var ingressBytes = ParityTelemetryCodec.Encode(ingress);
var ingressDecoded = ParityTelemetryCodec.Decode(ingressBytes);
if (ingressDecoded.Engine != ParityEngine.Retail || ingressDecoded.Sequence != 1 ||
    ingressDecoded.Fields.Count != 2 || ingressDecoded.EventOrdinal != 20)
    throw new InvalidOperationException("Retail telemetry ingress did not produce packet v1.");
try
{
    _ = ParityRetailIngress.Parse(
        """
        {"schema":"opennv-retail-parity-snapshot/v1","simulationTick":"1","monotonicNanoseconds":"2","eventOrdinal":"3","stateKey":"bad","fields":[],"address":"0x1234"}
        """,
        2);
    throw new InvalidOperationException("Retail telemetry ingress accepted a private address field.");
}
catch (InvalidDataException)
{
}

if (OperatingSystem.IsWindows())
{
    var channel = "probe_" + Guid.NewGuid().ToString("N");
    using var writer = ParitySharedMemoryRing.CreateOrOpen(channel, 4, 64 * 1024);
    using var reader = ParitySharedMemoryRing.CreateOrOpen(channel, 4, 64 * 1024);
    var ringSequence = writer.Publish(ingressBytes);
    if (!reader.TryReadLatest(out var observedSequence, out var observed) ||
        observedSequence != ringSequence || !observed.AsSpan().SequenceEqual(ingressBytes) ||
        ParityTelemetryCodec.Decode(observed).Engine != ParityEngine.Retail)
        throw new InvalidOperationException("Parity shared-memory ring lost exact packet bytes.");
    for (var index = 0; index < 5; index++)
        writer.Publish(encoded);
    if (!reader.TryRead(3, out var retained) || !retained.AsSpan().SequenceEqual(encoded))
        throw new InvalidOperationException("Parity shared-memory ring did not retain an addressable sequence.");
    try
    {
        _ = reader.TryRead(2, out _);
        throw new InvalidOperationException("Parity shared-memory ring concealed an overrun.");
    }
    catch (InvalidDataException)
    {
    }

    var spanning = new byte[64 * 1024 + 317];
    new Random(2718).NextBytes(spanning);
    var spanningSequence = writer.Publish(spanning);
    if (!reader.TryRead(spanningSequence, out var assembled) || !assembled.AsSpan().SequenceEqual(spanning))
        throw new InvalidOperationException("A scene spanning slots lost canonical bytes.");
    writer.Publish(spanning);
    writer.Publish(encoded);
    try
    {
        _ = reader.TryRead(spanningSequence, out _);
        throw new InvalidOperationException("A partially overwritten scene was returned as a complete frame.");
    }
    catch (InvalidDataException) { }

    var retailChannel = "retail_" + Guid.NewGuid().ToString("N");
    var openNvChannel = "opennv_" + Guid.NewGuid().ToString("N");
    using var retailWriter = ParitySharedMemoryRing.CreateOrOpen(retailChannel, 4, 64 * 1024);
    using var retailReader = ParitySharedMemoryRing.CreateOrOpen(retailChannel, 4, 64 * 1024);
    using var openNvWriter = ParitySharedMemoryRing.CreateOrOpen(openNvChannel, 4, 64 * 1024);
    using var openNvReader = ParitySharedMemoryRing.CreateOrOpen(openNvChannel, 4, 64 * 1024);
    var joinedRetail = ParityTelemetryCodec.Encode(retail with { Sequence = 1 });
    var joinedOpenNv = ParityTelemetryCodec.Encode(openNv with { Sequence = 1 });
    _ = retailWriter.Publish(joinedRetail);
    _ = openNvWriter.Publish(joinedOpenNv);
    if (!retailReader.TryRead(1, out var retailPacket) ||
        !openNvReader.TryRead(1, out var openNvPacket))
        throw new InvalidOperationException("Distinct live parity channels did not retain both engines.");
    var ringJoiner = new ParityLiveJoiner();
    _ = ringJoiner.Push(ParityTelemetryCodec.Decode(retailPacket));
    var ringJoined = ringJoiner.Push(ParityTelemetryCodec.Decode(openNvPacket));
    if (ringJoined is null || !ringJoined.Comparison.ExactStateMatch)
        throw new InvalidOperationException("Distinct live parity channels did not join exact state.");

    for (ulong index = 2; index <= 8; ++index)
    {
        retailWriter.Publish(ParityTelemetryCodec.Encode(retail with { Sequence = index + 100 }));
        openNvWriter.Publish(ParityTelemetryCodec.Encode(openNv with { Sequence = index + 200 }));
    }
    var initialRetailRing = retailReader.EarliestAvailableSequence;
    var initialOpenNvRing = openNvReader.EarliestAvailableSequence;
    if (initialRetailRing != 5 || initialOpenNvRing != 5 ||
        !retailReader.TryRead(initialRetailRing, out var lateRetailPacket) ||
        !openNvReader.TryRead(initialOpenNvRing, out var lateOpenNvPacket))
        throw new InvalidOperationException("Retained parity fixture did not overwrite both initial ring windows.");
    var lateRetail = ParityTelemetryCodec.Decode(lateRetailPacket);
    var lateOpenNv = ParityTelemetryCodec.Decode(lateOpenNvPacket);
    var attachedRingJoiner = new ParityLiveJoiner();
    attachedRingJoiner.BeginRetainedWindow(ParityEngine.Retail, lateRetail.Sequence);
    attachedRingJoiner.BeginRetainedWindow(ParityEngine.OpenNv, lateOpenNv.Sequence);
    _ = attachedRingJoiner.Push(lateRetail);
    if (lateRetail.Sequence != 105 || lateOpenNv.Sequence != 205 ||
        attachedRingJoiner.Push(lateOpenNv) is not { Comparison.ExactStateMatch: true })
        throw new InvalidOperationException("Retained parity join confused ring and producer sequence identities.");
    for (ulong index = 9; index <= 13; ++index)
    {
        retailWriter.Publish(ParityTelemetryCodec.Encode(retail with { Sequence = index + 100 }));
        openNvWriter.Publish(ParityTelemetryCodec.Encode(openNv with { Sequence = index + 200 }));
    }
    RequireSequenceRefusal(() => retailReader.TryRead(initialRetailRing + 1, out _));
    RequireSequenceRefusal(() => openNvReader.TryRead(initialOpenNvRing + 1, out _));
    Console.WriteLine("OPENNV_PARITY_RETAINED_RING_CONTRACT_OK bothLateWindows=true producerAndRingDistinct=true postAttachmentOverrunRefused=true");

}

var clips = new ParityClipBuffer(2, 2, 4096);
clips.Push(1, 1, [1, 2, 3]);
clips.Push(2, 2, [4, 5, 6]);
if (!clips.Trigger("camera-byte-drift", 2))
    throw new InvalidOperationException("Parity clip trigger was not armed.");
clips.Push(3, 3, [7, 8, 9]);
clips.Push(4, 4, [10, 11, 12]);
if (!clips.TryTakeCompleted(out var clip) || clip.Frames.Count != 4 ||
    clip.DivergenceSequence != 2 || clip.Frames.Any(frame => frame.Sha256.Length != 32))
    throw new InvalidOperationException("Parity divergence clip did not retain its pre/post window.");

var videoArguments = ParityEvidenceClipWriter.Arguments(
    "D:\\retail",
    "D:\\opennv",
    "D:\\result.mp4",
    60);
if (!videoArguments.Contains("[0:v]setpts=PTS-STARTPTS[left];[1:v]setpts=PTS-STARTPTS[right];[left][right]hstack=inputs=2[v]") ||
    videoArguments[^1] != "D:\\result.mp4")
    throw new InvalidOperationException("Parity video plan is not retail-left/OpenNV-right.");

var traceRoot = Path.Combine(Path.GetTempPath(), "opennv-parity-" + Guid.NewGuid().ToString("N"));
var tracePath = Path.Combine(traceRoot, "retail.onvtrace");
try
{
    using (var trace = new ParityTraceWriter(tracePath))
    {
        trace.Append(encoded);
        trace.Append(ParityTelemetryCodec.Encode(openNv));
    }
    var packets = ParityTraceReader.ReadAll(tracePath);
    if (packets.Count != 2 || !packets[0].AsSpan().SequenceEqual(encoded))
        throw new InvalidOperationException("Parity trace did not preserve exact packet bytes.");
    var frameRoot = Path.Combine(traceRoot, "frames");
    using (var archive = new ParityFrameArchive(frameRoot))
    {
        var beforeDraw = openNv with { Sequence = 1 };
        var afterDraw = beforeDraw with { MonotonicNanoseconds = beforeDraw.MonotonicNanoseconds + 100 };
        archive.Append(beforeDraw, afterDraw, 100, 2, 1, "Rgba8", pixelLeft, [1, 2, 3]);
        try
        {
            archive.Append(beforeDraw with { Sequence = 3 }, afterDraw with { Sequence = 3 },
                102, 2, 1, "Rgba8", pixelRight, [1, 2, 3]);
            throw new InvalidOperationException("Viewport archive concealed a missing captured frame.");
        }
        catch (InvalidDataException)
        {
        }
        using var capturedIndex = new StreamReader(new FileStream(Path.Combine(frameRoot, "frames.jsonl"),
            FileMode.Open, FileAccess.Read, FileShare.ReadWrite));
        if (!File.ReadAllBytes(Path.Combine(frameRoot, "0000000001.pixels")).AsSpan().SequenceEqual(pixelLeft) ||
            capturedIndex.ReadToEnd().Split('\n', StringSplitOptions.RemoveEmptyEntries).Length != 1 ||
            ParityTelemetryCodec.Decode(File.ReadAllBytes(Path.Combine(frameRoot, "0000000001.before.onvpacket")))
                .Sequence != 1)
            throw new InvalidOperationException("Viewport capture changed pixel bytes or lost its state association.");
    }
    if (Directory.Exists(frameRoot)) throw new InvalidOperationException("Viewport capture left temporary frames after disposal.");
    TemporaryCaptureDirectory.DeleteIfOwned(traceRoot);
    if (!File.Exists(tracePath)) throw new InvalidOperationException("Capture cleanup deleted a directory it did not own.");
}
finally
{
    if (Directory.Exists(traceRoot))
        Directory.Delete(traceRoot, recursive: true);
}

var configuredFfmpeg = Environment.GetEnvironmentVariable("OPENNV_FFMPEG");
var configuredProofRoot = Environment.GetEnvironmentVariable("OPENNV_PARITY_PROOF_ROOT");
var encodedVideo = false;
var videoProof = "none";
if (!string.IsNullOrWhiteSpace(configuredFfmpeg) && File.Exists(configuredFfmpeg))
{
    var preserveMedia = !string.IsNullOrWhiteSpace(configuredProofRoot);
    var mediaRoot = preserveMedia
        ? Path.GetFullPath(configuredProofRoot!)
        : Path.Combine(Path.GetTempPath(), "opennv-parity-media-" + Guid.NewGuid().ToString("N"));
    if (preserveMedia && (Directory.Exists(mediaRoot) || File.Exists(mediaRoot)))
        throw new InvalidOperationException($"Parity proof output already exists: {mediaRoot}");
    Directory.CreateDirectory(mediaRoot);
    try
    {
        var retailPng = Path.Combine(mediaRoot, "retail.png");
        var openNvPng = Path.Combine(mediaRoot, "opennv.png");
        GeneratePng(configuredFfmpeg, "red", retailPng);
        GeneratePng(configuredFfmpeg, "blue", openNvPng);
        var retailBytes = File.ReadAllBytes(retailPng);
        var openNvBytes = File.ReadAllBytes(openNvPng);
        var retailClip = Clip("synthetic-color-divergence", retailBytes);
        var openNvClip = Clip("synthetic-color-divergence", openNvBytes);
        var report = ParityEvidenceClipWriter.WriteSideBySide(
            configuredFfmpeg,
            Path.Combine(mediaRoot, "clip"),
            retailClip,
            openNvClip,
            30);
        if (report.Probe.Codec != "h264" || report.Probe.Width != 32 ||
            report.Probe.Height != 16 || report.Frames != 4 ||
            report.VideoSha256.Length != 64)
            throw new InvalidOperationException("Parity video evidence did not pass its media contract.");
        encodedVideo = true;
        videoProof = Path.Combine(mediaRoot, "clip", "parity-clip-report.json");
    }
    finally
    {
        if (!preserveMedia)
            Directory.Delete(mediaRoot, recursive: true);
    }
}

Console.WriteLine(
    "OPENNV_PARITY_TELEMETRY_PASS canonical=1 exact-bytes=1 semantic-deltas=2 shared-memory=1 " +
    $"overrun=fail-closed retail-ingress=1 live-join=1 trace=2 live-coverage=fail-closed clip-window=4 " +
    $"video-plan=1 video-encoded={(encodedVideo ? 1 : 0)} " +
    $"video-proof={videoProof}");

static ParityEvidenceClip Clip(string reason, byte[] png)
{
    var frames = Enumerable.Range(0, 4)
        .Select(index => new ParityCapturedFrame(
            index * 33_333_333L,
            (ulong)(index + 1),
            png,
            SHA256.HashData(png)))
        .ToArray();
    return new ParityEvidenceClip(reason, 2, frames);
}

static void GeneratePng(string ffmpeg, string color, string output)
{
    var start = new ProcessStartInfo
    {
        FileName = ffmpeg,
        UseShellExecute = false,
        RedirectStandardError = true,
        RedirectStandardOutput = true,
        CreateNoWindow = true,
    };
    foreach (var argument in new[]
    {
        "-hide_banner", "-loglevel", "error", "-y",
        "-f", "lavfi", "-i", $"color=c={color}:s=16x16:d=0.04",
        "-frames:v", "1", output,
    })
        start.ArgumentList.Add(argument);
    using var process = Process.Start(start) ??
        throw new InvalidOperationException("Could not start ffmpeg synthetic parity frame generation.");
    var error = process.StandardError.ReadToEnd();
    process.WaitForExit();
    if (process.ExitCode != 0 || !File.Exists(output))
        throw new InvalidOperationException(
            $"Synthetic parity frame generation failed with {process.ExitCode}: {error}");
}
