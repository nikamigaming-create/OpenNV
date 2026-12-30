extern alias Native;
using Godot;
using Native::OpenNV.Runtime.Tools;
using Native::OpenNV.Runtime;
using Native::OpenNV.Runtime.Content;
using Native::OpenNV.Runtime.World.Actors;
using System.Security.Cryptography;
using System.Text.Json;

public partial class Atlas
{
    private sealed record Reading(double Start, string File, string Digest, string Speaker, uint? Info = null, int Segment = 1, string? TextDigest = null);
    private sealed record Performance(string Reference, Reading[] Lines, string? Sound = null, string? SoundDigest = null,
        float Offset = 0, float Duration = 0, bool Close = false);
    private AudioStreamPlayer? microphone;
    private void ReleaseReading()
    {
        if (microphone != null)
        {
            microphone.Stop();
            microphone.QueueFree();
            microphone = null;
        }
        if (speaking && requestedSubject is RuntimeNativeNpc person && IsInstanceValid(person)) person.ClearSpeechFace();
        speaking = false;
        readings.Clear();
        requestedSubject = null;
    }

    private float ShotTime(float delta)
    {
        if (encoder != null) return Math.Max(0, (frame - (samplesPerFrame - 1) * .5f) / (filmRate * samplesPerFrame));
        // The performance follows the sound card, including a slow frame during paging.
        if (microphone?.Playing != true) return elapsed + delta;
        return Math.Max(elapsed, microphone.GetPlaybackPosition() + (float)AudioServer.GetTimeSinceLastMix() - (float)AudioServer.GetOutputLatency());
    }
    private readonly List<(double Start, FaceGenLipAnimation Motion)> readings = [];
    private FaceGenLipConfiguration? lip;
    private float[] faceWeights = [];
    private bool speaking;
    private int samplesWithMotion;
    private bool portrait;
    private bool closeShot;
    private float chapterOffset;
    private int completedReadings;

    private double InterviewEnd => readings.Count == 0 ? 0 : readings[^1].Start + readings[^1].Motion.FrameCount / (double)lip!.SampleRateHz;
    private double SightTestDuration => readings.Count == 0 ? 20 : InterviewEnd - chapterOffset + 1;
    private bool Interviewing(FalloutFormKey person) => observing && requestedSubject != null && residents.GetValueOrDefault(person) == requestedSubject &&
        readings.Count > 0 && (closeShot || elapsed + chapterOffset >= readings[0].Start - 1.6) && elapsed + chapterOffset <= InterviewEnd + .45;

    private void LoadReading(string[] args)
    {
        samplesWithMotion = 0;
        completedReadings = 0;
        chapterOffset = 0;
        if (args.FirstOrDefault(s => s.StartsWith("--offset=")) is { } offset &&
            (!float.TryParse(offset[9..], System.Globalization.CultureInfo.InvariantCulture, out chapterOffset) || !float.IsFinite(chapterOffset) || chapterOffset < 0))
            throw new InvalidDataException("Invalid chapter offset");
        readings.Clear();
        closeShot = interior != null || args.Contains("--close");
        indoorEye = null;
        portrait = args.Contains("--portrait") || closeShot;
        if (args.FirstOrDefault(s => s.StartsWith("--reading=")) is not { } option) return;
        var path = Path.GetFullPath(option[10..]);
        var source = JsonSerializer.Deserialize<Performance>(File.ReadAllBytes(path)) ?? throw new InvalidDataException("Empty performance");
        if (requestedSubject is not RuntimeNativeNpc person || !residents.Any(p => p.Value == person && p.Key.ToString() == source.Reference))
            throw new InvalidDataException("Recording belongs to another actor");
        closeShot |= source.Close;
        if (!args.Any(s => s.StartsWith("--offset="))) chapterOffset = source.Offset;
        if (!float.IsFinite(chapterOffset) || chapterOffset < 0 || source.Lines.Length == 0) throw new InvalidDataException("Invalid reading");
        var config = Path.GetFullPath(Path.Combine(ProjectSettings.GlobalizePath("res://"), "../../runtime/config/open-nv-runtime-v1.json"));
        using var manifest = JsonDocument.Parse(File.ReadAllBytes(config));
        lip = manifest.RootElement.GetProperty("actorCompiler").GetProperty("faceGenAnimation").GetProperty("lip")
            .Deserialize<FaceGenLipConfiguration>(new JsonSerializerOptions { PropertyNameCaseInsensitive = true })
            ?? throw new InvalidDataException("Missing FaceGen configuration");
        lip.Validate();
        person.ValidateSpeechFace(lip);
        faceWeights = new float[lip.TargetNames.Length];
        double readyAt = 0;
        foreach (var line in source.Lines)
        {
            if (line.Speaker != sightNames[person] || line.Start < readyAt || Path.GetFileName(line.File) != line.File ||
               !line.File.EndsWith(".lip", StringComparison.OrdinalIgnoreCase))
                throw new InvalidDataException("Invalid speaker or overlapping performance");
            if (line.Info.HasValue || line.TextDigest != null)
            {
                if (line.Info == null || line.TextDigest == null || records == null)
                    throw new InvalidDataException("Incomplete dialogue provenance");
                Casting.VerifyLine(records, residents.Single(r => r.Value == person).Key, line.Info.Value, line.Segment, line.TextDigest);
            }
            var bytes = File.ReadAllBytes(Path.Combine(Path.GetDirectoryName(path)!, line.File));
            if (!Convert.ToHexString(SHA256.HashData(bytes)).Equals(line.Digest, StringComparison.OrdinalIgnoreCase))
                throw new InvalidDataException("Performance motion has changed");
            var motion = FaceGenLipAnimation.Read(bytes, lip);
            readings.Add((line.Start, motion));
            readyAt = line.Start + motion.FrameCount / (double)lip.SampleRateHz;
            GD.Print($"Interview {line.Speaker} start={line.Start:F2} end={readyAt:F2} frames={motion.FrameCount}");
        }
        if (!args.Contains("--film"))
        {
            if (source.Sound == null || Path.GetFileName(source.Sound) != source.Sound || !source.Sound.EndsWith(".ogg", StringComparison.OrdinalIgnoreCase)
                || chapterOffset != source.Offset || chapterOffset > readings[0].Start || chapterOffset + source.Duration < InterviewEnd)
                throw new InvalidDataException("Missing interview soundtrack or incompatible timing");
            var recording = File.ReadAllBytes(Path.Combine(Path.GetDirectoryName(path)!, source.Sound));
            if (!Convert.ToHexString(SHA256.HashData(recording)).Equals(source.SoundDigest, StringComparison.OrdinalIgnoreCase))
                throw new InvalidDataException("Interview soundtrack has changed");
            var stream = AudioStreamOggVorbis.LoadFromBuffer(recording);
            if (stream == null || Math.Abs(stream.GetLength() - source.Duration) > .08)
                throw new InvalidDataException("Incorrect interview recording length");
            GD.Print($"Sound {source.Sound} {stream.GetLength():F2} seconds");
            if (DisplayServer.GetName() != "headless")
            {
                microphone = new AudioStreamPlayer { Stream = stream };
                AddChild(microphone);
                microphone.Play();
            }
        }
        portrait = true;
    }

    private void UpdateReading()
    {
        if (requestedSubject is not RuntimeNativeNpc person || lip == null) return;
        foreach (var (start, motion) in readings)
        {
            double t = elapsed + chapterOffset - start;
            if (t < 0 || t * lip.SampleRateHz >= motion.FrameCount) continue;
            motion.Sample(t, faceWeights);
            person.ApplySpeechFace(lip, faceWeights);
            speaking = true;
            if (faceWeights.Any(value => value > .01f)) samplesWithMotion++;
            return;
        }
        if (!speaking) return;
        person.ClearSpeechFace();
        if (samplesWithMotion > 0) completedReadings++;
        speaking = false;
        GD.Print($"Interview released {sightNames[person]} active samples={samplesWithMotion}");
        samplesWithMotion = 0;
    }

    private WildlifeView Portrait(WildlifeView view)
    {
        if (!portrait || requestedSubject == null || !bodySize.TryGetValue(requestedSubject, out var size)) return view;
        var scale = Metres / mapScale;
        var focus = requestedSubject is RuntimeNativeNpc ? Head(requestedSubject, size.X) - Vector3.Up * .07f
            : requestedSubject.GlobalPosition * scale + Vector3.Up * size.X * .84f;
        float ratio = (1 - Mathf.SmoothStep(4.5f, 12, view.High)) * Mathf.SmoothStep(8.3f, 11.2f, elapsed);
        var eye = view.Eye.Lerp(focus, .58f * ratio);
        return new(eye, view.Look.Lerp(focus, ratio), Mathf.Lerp(view.High, 1.02f, ratio), Mathf.Lerp(view.Deep, .35f, ratio));
    }
}
