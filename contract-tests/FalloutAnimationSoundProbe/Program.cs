using System.Text;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;

var source = new FalloutSoundRecord(new("Synthetic.esm", 0x123), "AuthoredNoise", "sound\\fx\\variants", 0,
    2, 4, 10, FalloutSoundFlags.RandomFrequencyShift | FalloutSoundFlags.EnvironmentIgnored,
    837, 0, 0, new short[] { 100, 50, 20, 5, 0 }, 100, 128, 0, 0);
Require(FalloutAnimationSound.EditorId(" sound: AuthoredNoise ") == "AuthoredNoise" &&
    FalloutAnimationSound.EditorId("StartLoop") is null, "Source sound text keys were not parsed independently of phase markers.");
Reject(() => FalloutAnimationSound.EditorId("Sound: "));
Require(FalloutAnimationSound.RepeatedEvent("OwnedKey", ["Sound: OwnedKey"]) == "Sound: OwnedKey" &&
    FalloutAnimationSound.RepeatedEvent("OwnedKey", ["Sound: Other", "Sound: OwnedKey"]) == "Sound: OwnedKey" &&
    FalloutAnimationSound.RepeatedEvent("Different", ["Sound: OwnedKey"]) == "Different" &&
    FalloutAnimationSound.RepeatedEvent("OwnedKey", ["Sound: OwnedKey Arm"]) == "OwnedKey" &&
    FalloutAnimationSound.RepeatedEvent("OwnedKey", []) == "OwnedKey" &&
    FalloutAnimationSound.RepeatedEvent("OwnedKey", ["start", "Sound: OwnedKey"]) == "OwnedKey",
    "A repeated cue lost its matching source declaration or confused a different or missing key.");
var variants = FalloutAnimationSound.Variants(source, new[] { "sound/fx/variants/b.wav", "sound/fx/variants/a.wav",
    "sound/fx/variants/A.wav", "sound/fx/variants/nested/skip.wav", "sound/fx/variants/skip.dds", "sound/fx/other/c.wav" });
Require(variants.SequenceEqual(new[] { "sound\\fx\\variants\\a.wav", "sound\\fx\\variants\\b.wav" }), "Winning immediate-directory variants were not canonical and stable.");
var mixedVariants = FalloutAnimationSound.Variants(source, variants.Concat(new[]
{
    "sound/fx/variants/c.ogg", "sound/fx/variants/C.OGG", "sound/fx/variants/nested/skip.ogg",
    "sound/fx/variants/skip.flac", "sound/fx/other/skip.ogg"
}));
Require(mixedVariants.SequenceEqual(new[] { "sound\\fx\\variants\\a.wav", "sound\\fx\\variants\\b.wav", "sound\\fx\\variants\\c.ogg" }),
    "Owned Ogg directory variants changed canonical ordering, duplicate handling or directory boundaries.");
var oggOnly = FalloutAnimationSound.Variants(source, new[] { "sound/fx/variants/only.ogg" });
var oggRandom = new FalloutSoundRandomState(91);
var beforeOgg = oggRandom.State;
Require(FalloutAnimationSound.Select(source with { Flags = FalloutSoundFlags.EnvironmentIgnored }, oggOnly, oggRandom).Path == oggOnly[0] &&
    oggRandom.State == beforeOgg, "One owned Ogg variant did not retain exact single-variant selection and random-state ownership.");
var missingVariantsRejected = false;
try { _ = FalloutAnimationSound.Variants(source, new[] { "sound/fx/variants/unsupported.flac", "sound/fx/variants/nested/skip.ogg" }); }
catch (FileNotFoundException) { missingVariantsRejected = true; }
Require(missingVariantsRejected, "An unsupported codec or nested sound silently satisfied a missing source directory.");
var first = new FalloutSoundRandomState(123); var second = new FalloutSoundRandomState(123);
var choices = Enumerable.Range(0, 64).Select(_ => FalloutAnimationSound.Select(source, variants, first)).ToArray();
var replay = Enumerable.Range(0, 64).Select(_ => FalloutAnimationSound.Select(source, variants, second)).ToArray();
Require(choices.Zip(replay).All(pair => pair.First.Path == pair.Second.Path && pair.First.PitchScale == pair.Second.PitchScale) && first.State == second.State,
    "Variants and pitch were not reproducible from authoritative random state.");
Require(choices.All(value => value.Play && value.GainDb == -8.37f && value.PitchScale is >= .9f and <= 1.1f && value.Unbound.Count == 0) &&
    choices.Any(value => value.PitchScale < 1) && choices.Any(value => value.PitchScale > 1), "Source variance, attenuation sign or bounds were lost.");
var fixedSound = source with { FrequencyAdjustment = -5, Flags = FalloutSoundFlags.EnvironmentIgnored };
var lfeSound = source with { Flags = FalloutSoundFlags.TwoDimensional | FalloutSoundFlags.Lfe360 };
Reject(() => FalloutAnimationSound.Select(lfeSound, variants, first));
Require(FalloutAnimationSound.Select(lfeSound, variants, first, stereoOutput: true) is { Play: true, Unbound.Count: > 0 },
    "Stereo output discarded the full-band sound or hid the missing discrete LFE send.");
var noRoll = first.State; var fixedSelection = FalloutAnimationSound.Select(fixedSound, variants.Take(1).ToArray(), first);
Require(first.State == noRoll && fixedSelection.PitchScale == .95f, "Fixed-pitch exact variants consumed random state.");
Require(FalloutAnimationSound.Select(source with { Flags = FalloutSoundFlags.MuteWhenSubmerged, ReverbAttenuation = 80 }, variants, first)
    .Unbound.SequenceEqual(new[] { "source-environment-reverb-send", "authoritative-listener-submersion" }), "Unsupported wet/submerged lanes were hidden.");
var ambient = source with { Flags = FalloutSoundFlags.Radius2D | FalloutSoundFlags.Loop };
Reject(() => FalloutAnimationSound.Select(ambient, variants, first, ownsLoopStop: true));
Reject(() => FalloutAnimationSound.Select(ambient, variants, first, supportsRadiusLoop: true));
var radius = FalloutAnimationSound.Select(ambient, variants, first, ownsLoopStop: true, supportsRadiusLoop: true);
Require(radius is { Play: true, Source: { HasStereoRadius: true, IsTwoDimensional: false } } &&
    radius.Source.AttenuationDbAtDistanceGameUnits(10) == 0 &&
    MathF.Abs(radius.Source.AttenuationDbAtDistanceGameUnits(205) + 13.9794f) < .001f &&
    float.IsNegativeInfinity(radius.Source.AttenuationDbAtDistanceGameUnits(400)),
    "The placed stereo loop lost the original distance curve or acquired ordinary 2D routing.");
Reject(() => FalloutAnimationSound.Select(ambient with { Flags = ambient.Flags | FalloutSoundFlags.TwoDimensional },
    variants, first, ownsLoopStop: true, supportsRadiusLoop: true));
Reject(() => FalloutAnimationSound.Select(source with { Flags = FalloutSoundFlags.Loop }, variants, first));
Require(FalloutAnimationSound.Select(source with { Flags = FalloutSoundFlags.PlayAtRandom | FalloutSoundFlags.RandomLocation }, variants, first).Play,
    "A sound asked for by name waited for the world to choose its moment.");
Require(FalloutAnimationSound.Select(source with { Flags = FalloutSoundFlags.Radius2D }, variants, first).Unbound.Contains("source-radius-of-a-single-sound"),
    "A single sound's missing radius was hidden.");
var envelope = source with { Flags = FalloutSoundFlags.EnvelopeFast, LoopStartSample = 1200, LoopEndSample = 4800 };
Reject(() => FalloutAnimationSound.Select(envelope, variants, first));
Require(FalloutAnimationSound.Select(envelope, variants, first, ownsLoopStop: true).Play &&
    FalloutSoundLoop.Read(envelope).ReleasePosition(48000) == .1 &&
    FalloutSoundLoop.Read(envelope with { Flags = FalloutSoundFlags.EnvelopeSlow }).ReleasePosition(48000) is null,
    "Fast/slow envelope release discarded the source sample clock.");
Reject(() => FalloutSoundLoop.Read(envelope with { LoopEndSample = 1100 }));
Reject(() => FalloutSoundLoop.Read(envelope with { Flags = FalloutSoundFlags.Loop | FalloutSoundFlags.EnvelopeFast }));
Reject(() => FalloutSoundLoop.Read(envelope with { Flags = 0 }));
Console.WriteLine("OPENNV_ANIMATION_SOUND_CONTRACT_PASS sourceEvent=true variants=true savedRandom=true signedPitchVariance=true attenuationIsLoss=true partialLanesVisible=true");
if (args.Length == 0) return;
if (args.Length != 1) throw new ArgumentException("Optional argument: owned FalloutNV installation.");
RuntimeLiveContentSource.Configure(args[0], RuntimeLiveContentSource.FalloutNewVegasGame);
using var content = RuntimeLiveContentSource.Current!;
using var records = FalloutPluginStack.Load(content.PluginSources);
var ownedOggSound = FalloutSoundRecordReader.Read(records, FalloutSoundRecordReader.Find(records, "EMTFlagPole02").FormKey);
var ownedOggVariants = FalloutAnimationSound.Variants(ownedOggSound, content.ResourcePathsUnder(ownedOggSound.LogicalPath));
Require(ownedOggVariants.Count > 0 && ownedOggVariants.All(path => Path.GetExtension(path).Equals(".ogg", StringComparison.OrdinalIgnoreCase)),
    "Owned flag-pole directory did not retain its authored Ogg variants.");
foreach (var path in ownedOggVariants)
    Require(content.TryRead(path, null, out var oggBytes, out _) && oggBytes.AsSpan().StartsWith("OggS"u8),
        "Owned Ogg directory variant was not a readable Ogg container.");
const string clipPath = "meshes/characters/_male/idleanims/SmokingStanding.kf";
if (!content.TryRead(clipPath, null, out var bytes, out var identity)) throw new FileNotFoundException(clipPath);
var nif = FalloutNifFile.Read(bytes);
var sequence = nif.Blocks.Where(block => block.TypeName == "NiControllerSequence").Select(block => nif.ReadControllerSequence(block.Index)).Single();
var keys = ((FalloutNifTextKeyExtraData)nif.ReadObject(sequence.TextKeys)).Keys.Select(key => (key.Time, key.Value)).ToArray();
var events = new List<string>();
var phase = new FalloutIdleAnimationPlayback(sequence.StartTime, sequence.StopTime, sequence.Frequency, sequence.CycleType, keys, 1);
void Cross(FalloutIdleAnimationInterval interval)
{
    foreach (var key in keys.Where(key => key.Time <= interval.To && (key.Time > interval.From || interval.IncludeFrom && key.Time == interval.From)))
        foreach (var text in key.Value.Split(['\r', '\n'], StringSplitOptions.RemoveEmptyEntries))
            if (FalloutAnimationSound.EditorId(text) is { } editorId)
            {
                var record = records.EffectiveRecords("SOUN").Single(record => record.ReadSubrecords().Any(row => row.Signature == "EDID" &&
                    Encoding.ASCII.GetString(row.Data.Span).TrimEnd('\0') == editorId));
                var descriptor = FalloutSoundRecordReader.Read(record);
                var files = FalloutAnimationSound.Variants(descriptor, content.ResourcePathsUnder(descriptor.LogicalPath));
                foreach (var file in files) Require(content.TryRead(file, null, out _, out _), "A source sound variant did not resolve.");
                var selected = FalloutAnimationSound.Select(descriptor, files, first);
                Require(selected.Play && selected.PitchScale is >= .98f and <= 1.02f && selected.GainDb == -11.01f, "Owned smoking sound selection fields differ.");
                events.Add(editorId);
            }
}
phase.Advance(100, Cross);
Require(events.SequenceEqual(new[] { "NPCIdleSmokingIn", "NPCIdleSmokingOut", "NPCIdleSmokingIn", "NPCIdleSmokingOut" }),
    "Intro/repeat/outro traversal duplicated, omitted or reordered source sound events.");
Console.WriteLine($"OPENNV_ANIMATION_SOUND_OWNED_PASS source={identity} orderedEvents={events.Count} originalWav=true ownedOggDirectoryVariants={ownedOggVariants.Count} sourceVariance=true reverb=unbound submersion=unbound visualSmoke=unproven");
static void Require(bool value, string message)
{
    if (!value) throw new InvalidDataException(message);
}
static void Reject(Action action)
{
    try { action(); } catch (NotSupportedException) { return; }
    throw new InvalidDataException("Unsupported event behavior did not fail closed.");
}
