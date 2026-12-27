using System.Buffers.Binary;
using OpenNV.Runtime.Campaigns.Classic;
using OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>Lip files, things to ask about, moods and the choice of gestures, all with made up data.</summary>
internal static class ClassicSpeechContracts
{
    private const int Rate = 1000;

    internal static void Run()
    {
        Lips();
        Sets();
        Topics();
        Moods();
        Gestures();
        Console.WriteLine("OPENNV_CLASSIC_SPEECH_CONTRACT_PASS lips=12 topics=13 moods=9 gestures=6 sets=4");
    }

    private static void Sets()
    {
        static byte[] Read(string path) => path switch
        {
            "art/heads/heads.lst" => "reser\r\nface,1,2,3\r\n"u8.ToArray(),
            "art/backgrnd/backgrnd.lst" => "reserved.frm\nroom.frm\nCave02.FRM ; cold\n../oops.frm"u8.ToArray(),
            _ => throw new InvalidDataException(path)
        };
        Require(ClassicPortraitSet.Find(Read, 1, 2) == "art/backgrnd/cave02.frm", "Portrait set used the wrong list or slot.");
        Require(ClassicPortraitSet.Find(Read, -1, 2) is null && ClassicPortraitSet.Find(Read, 1, 0) is null, "The reserved picture was drawn.");
        foreach (var slot in new[] { 3, 7 })
        {
            try { ClassicPortraitSet.Find(Read, 1, slot); }
            catch (InvalidDataException) { continue; }
            throw new InvalidOperationException("A missing or unsafe background was accepted.");
        }
    }

    private static void Lips()
    {
        // Half a second at rest, half a second wide open (sound 2), half a second of padding.
        var file = Lip([0, 2, 0xcc], [0, 1000, 2000, 3000], 3000);
        var lip = ClassicLipTrack.Read(file, Rate);
        Require(lip is { Sounds: 3, AudioBytes: 3000, Padded: 1 } && lip.Seconds == 1.5, "A lip file lost its sounds or its clock.");
        Require(lip.At(.25) == default && lip.At(-1) == default && lip.At(9) == default, "A mouth at rest moved.");
        Require(lip.At(.75).Open == 1 && lip.At(.75).Jaw > .9f, "An open sound did not open the mouth.");
        Require(lip.At(.5).Open is > .4f and < .6f, "One mouth picture does not run into the next.");
        Require(lip.PictureAt(.4999) == 0 && lip.PictureAt(.5) == 1 && lip.PictureAt(1) == 0 &&
            lip.PictureAt(lip.Seconds) == 0 && lip.PictureAt(double.NaN) == 0, "A discrete lip picture crossed its sample boundary.");
        Require(lip.At(.4999).ForPortrait(lip.PictureAt(.4999)) == default &&
            lip.At(.5).ForPortrait(lip.PictureAt(.5)).Open == 1 && lip.At(.5).ForPortrait(null) == lip.At(.5),
            "A portrait anticipated its mouth picture, or an untracked sound lost its interpolation.");
        Require(lip.At(1.25) == default, "Padding moved the mouth.");
        var both = lip.Then(lip, 2);
        Require(both.At(.75).Open == 1 && both.At(1.75) == default && both.At(2.75).Open == 1 && both.Seconds == 3.5, "Joined recordings lost their mouths.");
        var trimmed = ClassicLipTrack.Read(Lip([2, 0, 2, 0, 2], [0, 800, 2400, 3600, 4500, 5500], 5500), Rate);
        var pcm = new byte[4700];
        for (var i = 0; i < pcm.Length; i += 2)
            if (i < 800 || i is >= 1600 and < 2800 || i >= 3700) BinaryPrimitives.WriteInt16LittleEndian(pcm.AsSpan(i), 900);
        var playback = trimmed.ForPlayback(pcm, Rate);
        Require(playback.PictureAt(.88) == 1 && trimmed.PictureAt(.88) == 0 && playback.PictureAt(1.61) == 0 &&
            playback.PictureAt(2.11) == 1 && playback.Seconds == 2.35, "An edited rest pulled the adjacent speech off the sample clock.");
        Require(ReferenceEquals(trimmed.ForPlayback(new byte[4700], Rate), trimmed) &&
            ReferenceEquals(trimmed.ForPlayback(new byte[5500], Rate), trimmed), "An uncertain edit changed the source cues.");
        Reject(file[..^1]);
        Reject(file[..20]);
        Reject(With(file, 0, 1));
        Reject(Lip([0, 42], [0, 10, 20], 20));
        Reject(Lip([0, 1], [0, 30, 20], 30));

        static void Reject(byte[] file)
        {
            try { _ = ClassicLipTrack.Read(file, Rate); }
            catch (InvalidDataException) { return; }
            throw new InvalidOperationException("A malformed lip file was accepted.");
        }
    }

    private static byte[] Lip(byte[] sounds, int[] starts, int audioBytes)
    {
        var file = new byte[44 + sounds.Length + starts.Length * 8];
        With(file, 0, 2);
        With(file, 16, audioBytes);
        With(file, 20, sounds.Length);
        With(file, 28, starts.Length);
        sounds.CopyTo(file, 44);
        for (var marker = 0; marker < starts.Length; marker++) With(file, 44 + sounds.Length + marker * 8 + 4, starts[marker]);
        return file;
    }

    private static byte[] With(byte[] file, int offset, int value)
    {
        BinaryPrimitives.WriteInt32BigEndian(file.AsSpan(offset), value);
        return file;
    }

    private static void Topics()
    {
        var water = new ClassicMessageLine("We drink it.", "w1");
        var topics = ClassicTopics.Read(new Dictionary<int, ClassicMessageLine>
        {
            [970] = new("I am the miller.", "me"),
            [980] = new("Never heard of it.", "no1"),
            [981] = new("No idea.", "no2"),
            [1000] = new("Water", null),
            [1001] = new("Water Shed", null),
            [1002] = new("Well", null),
            [1003] = new("Bridge", null),
            [1004] = new("An answer that strayed here", "stray"),
            [1100] = water,
            [1101] = new("It burned down.", "s1"),
            [1102] = water,
            [1104] = new("Never asked for.", "x"),
        });
        Require(topics.Topics.Count == 2, "Names with the same answer are one topic, and a name without an answer is none.");
        Require(topics.Topics[0].Names.SequenceEqual(["Water", "Well"]), "A topic lost one of its names.");
        Require(topics.Answers("Tell me about the WATER, please", "Miller").SequenceEqual([1100]), "A name inside a question was not heard.");
        Require(topics.Answers("water shed", "Miller").SequenceEqual([1101]), "The longer name must win.");
        Require(topics.Answers("well's", "Miller").SequenceEqual([1100]), "The end of a possessive is no word.");
        Require(topics.Answers("bridge", "Miller").SequenceEqual([980, 981]), "A name without an answer means nothing to the speaker.");
        Require(topics.Answers("wat", "Miller").SequenceEqual([980, 981]), "Half a word is no name.");
        Require(topics.Answers("who are you?", "Miller").SequenceEqual([970]), "The speaker does not know themself.");
        Require(topics.Answers("miller", "Miller").SequenceEqual([970]), "The speaker does not know their own name.");
        Require(topics.Answers("  ?", "Miller").Count == 0, "Nothing was asked.");
        Require(!topics.Within(new HashSet<string> { "shed" }).Any(), "Half of a name is not enough to have heard of it.");
        Require(topics.Within(new HashSet<string> { "well" }).Single() == ("Well", 1100), "A topic is offered by the name the player knows.");
        Require(topics.Within(new HashSet<string> { "water", "shed" }).Count() == 2, "Everything met can be asked.");
    }

    private static void Moods()
    {
        Require(ClassicMoods.Opening(1, null) == ClassicMood.Good && ClassicMoods.Opening(7, null) == ClassicMood.Bad, "A script's mood is not shown.");
        Require(ClassicMoods.Opening(4, 1) == ClassicMood.Bad && ClassicMoods.Opening(4, 3) == ClassicMood.Good, "An opinion does not show.");
        Require(ClassicMoods.Opening(99, 0) == ClassicMood.Neutral, "An unknown mood must be none in particular.");
        Require(ClassicMoods.After(ClassicMood.Bad, 49) == ClassicMood.Neutral, "Good words move a bad mood one step.");
        Require(ClassicMoods.After(ClassicMood.Neutral, 49) == ClassicMood.Good, "Good words are not taken well.");
        Require(ClassicMoods.After(ClassicMood.Good, 51) == ClassicMood.Neutral, "Bad words move a good mood one step.");
        Require(ClassicMoods.After(ClassicMood.Neutral, 51) == ClassicMood.Bad, "Bad words are not taken badly.");
        Require(ClassicMoods.After(ClassicMood.Good, 49) == ClassicMood.Good && ClassicMoods.After(ClassicMood.Bad, 51) == ClassicMood.Bad, "A mood has ends.");
        Require(ClassicMoods.After(ClassicMood.Bad, ClassicMoods.Indifferent) == ClassicMood.Bad, "Indifferent words change nothing.");
    }

    private static void Gestures()
    {
        (string, double)[] clips = [("short", 1), ("middle", 3), ("long", 6)];
        var random = new Random(7);
        Require(ClassicManners.Choose(clips, .5, null, random.Next) is null, "A gesture began on the last word.");
        Require(ClassicManners.Choose(clips, 1.2, null, random.Next) == "short", "A gesture outlasts its line.");
        Require(ClassicManners.Choose(clips, .9, "short", random.Next) == "middle", "When all are too long the shortest will do.");
        Require(ClassicManners.Choose([("only", 1)], 9, "only", random.Next) is null, "A gesture was repeated.");
        Require(ClassicManners.Choose([], 9, null, random.Next) is null, "A gesture came from nowhere.");
        string? last = null;
        var seen = new HashSet<string>();
        for (var turn = 0; turn < 300; turn++)
        {
            var next = ClassicManners.Choose(clips, 60, last, random.Next) ?? throw new InvalidOperationException("No gesture for a long line.");
            Require(next != last, "The same gesture came twice in a row.");
            seen.Add(last = next);
        }
        Require(seen.Count == clips.Length, "Some gestures are never seen.");
    }

    private static void Require(bool condition, string message)
    {
        if (!condition) throw new InvalidOperationException(message);
    }
}
