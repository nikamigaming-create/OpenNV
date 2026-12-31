using System.Buffers.Binary;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Content;

/// <summary>Read the winning speech through the game's decoder. Report missing lip data separately from unreadable lines.</summary>
internal static class RecordedSpeech
{
    internal static void MixedLine()
    {
        const int rate = 16000;
        var lip = new byte[44 + 1 + 16];
        void Write(int offset, int value) => BinaryPrimitives.WriteInt32BigEndian(lip.AsSpan(offset), value);
        Write(0, 2);
        Write(16, rate);
        Write(20, 1);
        Write(28, 2);
        lip[44] = 2;
        Write(57, rate);
        var exact = new ClassicRecordedLine("first", rate, new byte[rate], ClassicLipTrack.Read(lip, rate));
        var audio = new byte[rate];
        for (var i = 0; i < rate; i += 2) BinaryPrimitives.WriteInt16LittleEndian(audio.AsSpan(i), (short)((i % 96 - 48) * 360));
        var heard = new ClassicRecordedLine("second", rate, audio, null);
        var joined = exact.Then(heard.Then(exact));
        Written.Require(joined.Seconds == 2 && joined.Tracked == 2 && joined.Clips == 3, "Speech clips lost their clocks.");
        Written.Require(joined.MouthAt(.23).Open == 1 && joined.MouthAt(1.75).Open == 1, "A neighbouring cue lost its authored track.");
        Written.Require(joined.MouthAt(1.1).Open is > 0 and < .5f, "Untracked voice did not drive the mouth.");
        Written.Require(new[] { -.1, .61, 1.39, 2, double.NaN }.All(time => joined.MouthAt(time) == default), "Mouth moved during silence.");
        Console.WriteLine("OPENNV_CLASSIC_MIXED_SPEECH_PASS tracked=2 heard=1 rests=5");
    }

    internal static void Check(IFalloutClassicOwnedSource source, string campaign)
    {
        var library = new ClassicSpeechLibrary(source);
        var files = ClassicSpeechLibrary.Index(source.EffectiveLogicalPaths("sound/speech/", ".acm"));
        var motions = source.EffectiveLogicalPaths("sound/speech/", ".lip").Select(ClassicMapCatalog.Canonical)
            .ToHashSet(StringComparer.OrdinalIgnoreCase);
        var failures = new List<string>();
        var decoded = 0;
        var tracked = 0;
        var different = 0;
        var overrun = 0;
        var retimed = 0;
        var measured = 0;
        var longest = 0d;
        var untracked = new List<string>();
        var ambiguous = 0;
        long samples = 0;
        foreach (var group in files.OrderBy(group => group.Key, StringComparer.Ordinal))
        {
            if (group.Count() != 1)
            {
                ambiguous += group.Count();
                Console.WriteLine($"OPENNV_CAST_AMBIGUOUS campaign={campaign} cue={group.Key} matches={group.Count()}");
                continue;
            }
            try
            {
                var line = library.Decode(group.Key);
                Written.Require(line.Seconds > 0 && double.IsFinite(line.Seconds), $"Invalid length for {group.Key}");
                samples += line.Pcm.Length / 2;
                decoded++;
                retimed += line.Retimed;
                if (line.Retimed > 0) Console.WriteLine($"OPENNV_CAST_REST campaign={campaign} cue={group.Key} difference={line.Lip!.Seconds - line.Seconds:F3}");
                if (line.Lip is { } track)
                {
                    motions.Remove(Path.ChangeExtension(line.Path, ".lip"));
                    tracked++;
                    if (track.AudioBytes != line.Pcm.Length) different++;
                    if (track.Seconds - line.Seconds > .035) overrun++;
                    longest = Math.Max(longest, track.Seconds - line.Seconds);
                }
                else untracked.Add(line.Path);
                var active = false;
                for (var i = 0; i <= 16; i++)
                {
                    var pose = line.MouthAt(i * line.Seconds / 16);
                    active |= pose != default;
                    Written.Require(pose.Shapes.All(shape => float.IsFinite(shape.Weight) && shape.Weight is >= 0 and <= 1.001f),
                        $"Invalid mouth weight for {group.Key}");
                }
                if (active && line.Lip is null) measured++;
            }
            catch (Exception error) when (error is InvalidDataException or NotSupportedException or IOException or ArgumentException)
            {
                failures.Add($"{group.Key}: {error.Message}");
            }
        }
        static string Folders(IEnumerable<string> paths) => string.Join(",", paths.GroupBy(Path.GetDirectoryName)
            .OrderBy(group => group.Key, StringComparer.Ordinal).Select(group => $"{Path.GetFileName(group.Key)}={group.Count()}"));
        Console.WriteLine($"OPENNV_CAST_MOTION campaign={campaign} overrun={overrun} longest={longest:F3} retimed={retimed} fromAudio={measured} untrackedByFolder={Folders(untracked)} unmatchedByFolder={Folders(motions)}");
        Console.WriteLine($"OPENNV_CAST_AUDIO campaign={campaign} decoded={decoded} samples={samples} tracked={tracked} noTrack={decoded - tracked} " +
            $"byteLengthDiffers={different} unmatchedLip={motions.Count} ambiguous={ambiguous} failed={failures.Count}");
        Written.Require(decoded > 0 && failures.Count == 0 && ambiguous == 0, string.Join(Environment.NewLine, failures.Take(12)));
    }
}
