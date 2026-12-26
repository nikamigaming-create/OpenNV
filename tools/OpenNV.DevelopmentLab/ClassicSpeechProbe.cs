using OpenNV.Runtime.Campaigns.Classic;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Fallout2.Native;
using OpenNV.Runtime.Content;

/// <summary>Reads every owned lip file against its recording, and finds which recorded answers a player can ask for.</summary>
internal static class ClassicSpeechProbe
{
    private const ushort StartDialogue = 0x80de, Self = 0x80bc, Number = 0xc001;
    private const int FirstTopicLine = 970, LastTopicLine = 1199;

    internal static int Run(string install, string campaign)
    {
        using IFalloutClassicOwnedSource source = campaign == "fallout-1"
            ? Fallout1OwnedContentSource.LoadInstall(install) : Fo2NativeOwnedSource.LoadInstall(install);
        var failures = Lips(source, campaign);
        Topics(source, campaign);
        return failures == 0 ? 0 : 1;
    }

    private static int Lips(IFalloutClassicOwnedSource source, string campaign)
    {
        var recordings = source.EffectiveLogicalPaths("sound/speech/", ".acm").ToHashSet(StringComparer.OrdinalIgnoreCase);
        int read = 0, alone = 0, padded = 0, silent = 0, failures = 0, otherLength = 0;
        foreach (var path in source.EffectiveLogicalPaths("sound/speech/", ".lip"))
        {
            try
            {
                var recording = Path.ChangeExtension(path, ".acm");
                var header = recordings.Contains(recording) ? new ClassicAcmDecoder(source.Read(recording, out _)).Header : null;
                if (header is null) alone++;
                var rate = header?.SampleRate ?? 22050;
                var lip = ClassicLipTrack.Read(source.Read(path, out _), rate);
                read++;
                if (lip.Padded > 0) padded++;
                if (header is not null && Math.Abs(lip.AudioBytes - header.Samples * 2) > 1)
                {
                    otherLength++;
                    Console.WriteLine($"length {path} lip={lip.AudioBytes} recording={header.Samples * 2}");
                }
                if (!Enumerable.Range(0, (int)(lip.Seconds * 30) + 1).Any(frame => lip.At(frame / 30.0).Jaw > .1f))
                {
                    silent++;
                    Console.WriteLine($"never opens {path}");
                }
            }
            catch (Exception error) when (error is InvalidDataException or IOException)
            {
                failures++;
                Console.WriteLine($"unreadable {path}: {error.Message}");
            }
        }
        Console.WriteLine($"OPENNV_CLASSIC_LIPS campaign={campaign} read={read} withoutRecording={alone} padded={padded} otherLength={otherLength} neverOpen={silent} unreadable={failures}");
        return failures;
    }

    private static void Topics(IFalloutClassicOwnedSource source, string campaign)
    {
        if (campaign != "fallout-1") return;
        var messages = new ClassicNativeScriptMessages(path => source.Read(path, out _));
        var scripts = Fallout1NativeLists.Read(source.Read("scripts/scripts.lst", out _));
        var opened = Opened(source, scripts);
        // Several scripts can stand under one name. It is the same person then.
        opened = opened.DistinctBy(list => scripts[list - 1].ToLowerInvariant()).ToHashSet();
        var lists = Enumerable.Range(1, scripts.Count).OrderByDescending(opened.Contains).DistinctBy(list => scripts[list - 1].ToLowerInvariant());
        int topics = 0, reachable = 0, recorded = 0, speakers = 0;
        foreach (var list in lists)
        {
            var known = messages.Topics(list);
            if (opened.Contains(list) && known.Topics.Count > 0)
            {
                speakers++;
                topics += known.Topics.Count;
            }
            int[] answers = opened.Contains(list) ? [.. known.Topics.Select(topic => topic.Answer), .. known.AboutSelf, .. known.Unknown] : [];
            foreach (var id in messages.Recorded(list).Where(id => id is >= FirstTopicLine and <= LastTopicLine))
            {
                recorded++;
                if (answers.Any(answer => messages.Line(list, answer) == messages.Line(list, id))) reachable++;
                else Console.WriteLine($"unreachable {scripts[list - 1]} {id} {(opened.Contains(list) ? "no name leads to it" : "no script opens a conversation from this list")}");
            }
        }
        Console.WriteLine($"OPENNV_CLASSIC_TOPICS campaign={campaign} speakers={speakers} topics={topics} recordedLines={recorded} reachable={reachable}");
    }

    /// <summary>The message lists people speak from: their own, and the one a script opens with, which is the number given just before who speaks.</summary>
    private static HashSet<int> Opened(IFalloutClassicOwnedSource source, IReadOnlyList<string> scripts)
    {
        var lists = new HashSet<int>();
        foreach (var path in source.EffectiveLogicalPaths("scripts/", ".int"))
        {
            ClassicIntProgram program;
            try { program = ClassicNativeIntReader.Read(source.Read(path, out _), path); }
            catch (InvalidDataException error)
            {
                Console.WriteLine($"unreadable {path}: {error.Message}");
                continue;
            }
            foreach (var procedure in program.ProcedureOrder)
                for (var index = 0; index < procedure.Instructions.Count; index++)
                {
                    if (procedure.Instructions[index].Opcode != StartDialogue) continue;
                    var own = Enumerable.Range(1, scripts.Count).FirstOrDefault(list => scripts[list - 1].Equals(Path.GetFileName(path), StringComparison.OrdinalIgnoreCase));
                    if (own > 0) lists.Add(own);
                    var self = index;
                    while (self > 0 && procedure.Instructions[self].Opcode != Self) self--;
                    if (self > 0 && procedure.Instructions[self - 1] is { Opcode: Number, Operand: { } list }) lists.Add(list);
                }
        }
        return lists;
    }
}
