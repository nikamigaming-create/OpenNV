using System.Text.Json;
using Godot;
using OpenNV.Runtime.Campaigns.Classic;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Tools;

public sealed partial class ClassicCastAudit
{
    private CastReel? _reel;
    private const int FramesPerSecond = 30;
    private sealed record CastReel(IFalloutClassicOwnedSource Source, string Directions)
    {
        internal ClassicSpeechLibrary Voices { get; } = new(Source);
        internal HashSet<string> Paths { get; } = Source.EffectiveLogicalPaths("art/heads/", ".frm")
            .Select(ClassicMapCatalog.Canonical).ToHashSet(StringComparer.OrdinalIgnoreCase);

        internal (string Head, string Background, ClassicRecordedLine Line) For(string script)
        {
            var parts = Directions.Split(';').Select(row => row.Split('/')).Single(row => row[0] == script);
            if (parts.Length != 4 || parts.Any(part => part.Length == 0 || !part.All(ch => char.IsAsciiLetterOrDigit(ch) || ch == '_')))
                throw new InvalidDataException("A reel needs the script, head, background and speech cue.");
            var line = Voices.Decode(parts[3]);
            if (!line.Path.Replace('\\', '/').Contains($"/{parts[1]}/", StringComparison.OrdinalIgnoreCase)
                || line.Lip is null || line.Seconds <= 0)
                throw new InvalidDataException($"There is no measured speech for {parts[1]} in {line.Path}.");
            return (parts[1], parts[2], line);
        }
    }

    /// <summary>
    /// A bounded performance from the speaker's own conversation rig, stage and line.
    /// The single-view export contains only the live portrait. The technical inspection
    /// additionally measures the source pictures and the complete mood sequence.
    /// </summary>
    private async Task Record(CastReel reel, ClassicArtCache art, IClassicSpeaker speaker, string script, string file)
    {
        var (head, background, line) = reel.For(script);
        var view = ClassicTalkingHead.Of(speaker, speaker.FacePosition + speaker.Facing, _camera, head, background)
            ?? throw new InvalidOperationException("The speaker is not visible.");
        var clean = OS.GetEnvironment("OPENNV_CAST_PERFORMANCE") == "1";
        var size = clean ? new Vector2I(1552, 800) : new Vector2I(776, 400);
        view.Size = size;
        var room = $"art/backgrnd/{background}.frm";
        view.UseSet(room, art);
        if (clean && view.Stage is { } set) set.Size = size;
        var performance = new ClassicPortraitPerformance(art.Read, reel.Paths, head);
        view.Track(performance);
        var requested = OS.GetEnvironment("OPENNV_CAST_STYLE");
        if (requested.Length != 0)
        {
            if (!Enum.TryParse<ClassicPortraitStyle>(requested, out var wanted) || !Enum.IsDefined(wanted) ||
                wanted == ClassicPortraitStyle.Original)
                throw new InvalidDataException($"Unsupported 3D comparison style {requested}.");
            view.SelectPortrait(wanted);
            if (view.Style != wanted) throw new InvalidDataException($"No {wanted} view for {script}.");
        }
        AddChild(view);
        var frames = 0;
        var startSpeech = -1;
        var track = new List<object>();
        var scenes = new List<object>();
        try
        {
            using var backdrop = clean ? null : art.Frame(room).Texture.GetImage();
            if (backdrop is not null && backdrop.GetSize() != size / 2)
                throw new InvalidDataException($"Invalid backdrop dimensions for {background}.");
            backdrop?.Convert(Image.Format.Rgba8);
            speaker.Feel(ClassicMood.Neutral);
            speaker.Shape(default);
            for (var i = 0; i < FramesToAttend; i++)
            {
                speaker.AttendTo(view.Eye, .1);
                await Settle();
            }
            if (OS.GetEnvironment("OPENNV_CAST_MEASURE") == "room")
            {
                var stage = view.Stage ?? throw new InvalidDataException($"No set for {room}.");
                await RecordStage(stage, file);
                return;
            }

            string PathOf(string kind) => $"art/heads/{head}{kind}.frm";
            string[] sequence = clean ? ["nf1", "np", "nf1"] : ["nf1", "nf2", "np", "ng", "gf1", "gn", "nb", "bf1", "bn"];
            foreach (var kind in sequence)
            {
                var path = PathOf(kind);
                if (!reel.Paths.Contains(path))
                {
                    if (kind == "nf2") continue;
                    throw new InvalidDataException($"Missing animation {path}.");
                }
                var first = art.Frame(path).Frame;
                var talking = kind == "np";
                if (talking) startSpeech = frames;
                var rate = first.StoredFps == 0 ? 10 : first.StoredFps;
                var seconds = talking ? line.Seconds : (double)first.FramesPerDirection / rate;
                var count = (int)Math.Ceiling(seconds * FramesPerSecond);
                if (clean && !talking) count = Math.Min(count, startSpeech < 0 ? 12 : 15);
                if (count > 900 || count <= 0) throw new InvalidDataException($"Unbounded reel segment {path}.");
                var mood = kind switch { "ng" or "gf1" => ClassicMood.Good, "nb" or "bf1" => ClassicMood.Bad, _ => ClassicMood.Neutral };
                scenes.Add(new { kind, begin = frames, count, storedFps = first.StoredFps, sourceFrames = first.FramesPerDirection });
                speaker.Feel(mood);
                var previous = -1;
                using var pair = clean ? null : Image.CreateEmpty(2 * size.X, size.Y, false, Image.Format.Rgba8);
                for (var frame = 0; frame < count; frame++, frames++)
                {
                    var t = (double)frame / FramesPerSecond;
                    var picture = talking ? line.Lip!.PictureAt(t) : (int)((long)frame * rate / FramesPerSecond);
                    if (pair is not null && backdrop is not null && picture != previous)
                    {
                        var reference = art.Frame(path, 0, picture);
                        using var original = reference.Texture.GetImage();
                        using var composite = Image.CreateFromData(backdrop.GetWidth(), backdrop.GetHeight(), false, Image.Format.Rgba8, backdrop.GetData());
                        original.Convert(Image.Format.Rgba8);
                        var (left, top) = ClassicPortraitPerformance.Origin(reference.Frame);
                        var origin = new Vector2I(left, top);
                        composite.BlendRect(original, new Rect2I(Vector2I.Zero, original.GetSize()), origin);
                        composite.Resize(size.X, size.Y, Image.Interpolation.Nearest);
                        pair.BlitRect(composite, new Rect2I(Vector2I.Zero, size), Vector2I.Zero);
                        previous = picture;
                    }
                    var movement = performance.Measure(kind, picture);
                    if (speaker is IClassicPortraitActor actor)
                    {
                        actor.PortraitStep = movement;
                        actor.MouthPicture = talking ? line.PictureAt(t) : null;
                    }
                    else throw new InvalidDataException("A dialogue performance needs a rig.");
                    speaker.Say(talking ? t : null, line.Seconds);
                    speaker.AttendTo(view.Eye, 1d / FramesPerSecond);
                    speaker.Shape(talking ? line.MouthAt(t) : default);
                    await Settle();
                    using var actual = view.GetTexture().GetImage();
                    if (actual.GetSize() != size) throw new InvalidOperationException("The render did not fill the portrait.");
                    actual.Convert(Image.Format.Rgba8);
                    using var under = view.Backdrop!.GetImage();
                    under.Convert(Image.Format.Rgba8);
                    if (under.GetSize() != size)
                        under.Resize(size.X, size.Y, clean ? Image.Interpolation.Cubic : Image.Interpolation.Nearest);
                    under.BlendRect(actual, new Rect2I(Vector2I.Zero, size), Vector2I.Zero);
                    pair?.BlitRect(under, new Rect2I(Vector2I.Zero, size), new Vector2I(size.X, 0));
                    if (frames == 0 && OS.GetEnvironment("OPENNV_CAST_MEASURE") is "1" or "rest" or "light")
                        CastSight.Measure((Node3D)speaker, view.Lens, actual, file, size);
                    track.Add(new { kind, picture, movement });
                    if ((pair ?? under).SaveJpg($"{file}-{frames:D4}.jpg", clean ? .96f : .98f) != Error.Ok)
                        throw new IOException("Cannot write dialogue frame.");
                    if (frames == 0 && OS.GetEnvironment("OPENNV_CAST_MEASURE") == "light")
                    {
                        await MeterLight(view, file);
                        return;
                    }
                    if (frames == 0 && OS.GetEnvironment("OPENNV_CAST_MEASURE") == "rest")
                    {
                        GD.Print($"OPENNV_CAST_REST script={script} head={head}");
                        return;
                    }
                }
            }
            if (startSpeech < 0) throw new InvalidDataException("No recorded line was used.");
            File.WriteAllBytes(file + ".pcm", line.Pcm);
            File.WriteAllText(file + ".json", JsonSerializer.Serialize(new
            {
                frames,
                fps = FramesPerSecond,
                script,
                head,
                background,
                cue = Path.GetFileNameWithoutExtension(line.Path),
                startSpeech,
                sampleRate = line.SampleRate,
                style = view.Style.ToString(),
                clean,
                scenes,
                track,
            }));
            GD.Print($"OPENNV_CAST_REEL script={script} head={head} frames={frames} speech={startSpeech} sounds={line.Lip!.Sounds}");
        }
        finally
        {
            speaker.Say(null, 0);
            view.Free();
        }
    }

    // One white key at a time, plus the unlit plate. Measure the response of the actual
    // skin and clothing before choosing a small set of lamps in the cast configuration.
    private async Task MeterLight(ClassicTalkingHead view, string file)
    {
        List<ClassicLamp> probes = [];
        foreach (var up in new[] { -52, -22, 0, 18, 34, 51, 68 })
        {
            foreach (var turn in new[] { -134, -96, -70, -48, -28, -12, 0, 12, 28, 48, 70, 96, 134 })
            {
                if (up < 0 && Math.Abs(turn) is 12 or 134 || Math.Abs(up) > 50 && Math.Abs(turn) is 12 or 48 or 96)
                    continue;
                var a = Mathf.DegToRad(turn);
                var b = Mathf.DegToRad(up);
                var x = Mathf.Sin(a) * Mathf.Cos(b);
                var z = Mathf.Cos(a) * Mathf.Cos(b);
                probes.Add(new ClassicLamp([x, Mathf.Sin(b), z], "ffffff", 9));
            }
        }
        for (var i = -1; i < probes.Count; i++)
        {
            view.Illuminate(i < 0 ? [] : [probes[i]]);
            await Settle();
            using var image = view.GetTexture().GetImage();
            image.Convert(Image.Format.Rgb8);
            if (image.SaveJpg($"{file}-{i + 2:D4}.jpg", .97f) != Error.Ok)
                throw new IOException("Cannot save the measured lighting.");
        }
        File.WriteAllText(file + ".json", JsonSerializer.Serialize(probes));
        GD.Print($"OPENNV_CAST_LIGHT probes={probes.Count}");
    }

    private async Task RecordStage(ClassicDialogueStage stage, string file)
    {
        const int count = 90;
        for (var i = 0; i < count; i++)
        {
            var t = Mathf.Tau * i / count;
            var delta = new Vector3(Mathf.Sin(t) * .38f, Mathf.Sin(2 * t) * .08f, -.2f * (1 - Mathf.Cos(t)));
            using var views = Image.CreateEmpty(1552, 400, false, Image.Format.Rgba8);
            for (var half = 0; half < 2; half++)
            {
                stage.MoveLens(delta, half != 0);
                await Settle();
                using var image = stage.GetTexture().GetImage();
                image.Convert(Image.Format.Rgba8);
                views.BlitRect(image, new Rect2I(Vector2I.Zero, image.GetSize()), new Vector2I(half * 776, 0));
            }
            if (views.SaveJpg($"{file}-{i:D4}.jpg", .98f) != Error.Ok)
                throw new IOException("Cannot write set inspection.");
        }
        var mesh = stage.Geometry;
        GD.Print($"OPENNV_CAST_ROOM name={mesh.Room} solids={mesh.Solids} triangles={mesh.Triangles} near={mesh.NearDepth} far={mesh.FarDepth}");
    }
}
