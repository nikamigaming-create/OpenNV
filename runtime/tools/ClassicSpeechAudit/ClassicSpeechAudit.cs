using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Fallout2.Native;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Tools;

/// <summary>Inventory of unmodified English dialogue and recorded speech, without writing out lines or audio.</summary>
public sealed partial class ClassicSpeechAudit : Node
{
    public override void _Ready()
    {
        try
        {
            CheckParser();
            var args = OS.GetCmdlineUserArgs();
            if (args.Length != 2) throw new ArgumentException("Expected the two classic installation roots.");
            using var first = Fallout1OwnedContentSource.LoadInstall(args[0]);
            using var second = Fo2NativeOwnedSource.LoadInstall(args[1]);
            var failures = Measure(first, "fallout-1") + Measure(second, "fallout-2");
            GetTree().Quit(failures == 0 ? 0 : 2);
        }
        catch (Exception error)
        {
            GD.PushError(error.ToString());
            GetTree().Quit(1);
        }
    }

    private static void CheckParser()
    {
        var entries = ClassicNativeScriptMessages.ReadDialogue(
            "{23}{}{first}\n{24}{}{no recording}\n{23}{ CueA }{next\r\nline}"u8.ToArray());
        if (entries[23] != new ClassicMessageLine("next\nline", "CueA") || entries[24].VoiceCue is not null)
            throw new InvalidOperationException("A cue, duplicate ID, silent line or multiline response was lost.");
        var index = ClassicSpeechLibrary.Index(["sound/speech/a/cuea.acm", "sound/speech/a/b.acm", "sound/speech/b/b.acm"]);
        if (ClassicSpeechLibrary.Resolve(index, entries[23].VoiceCue) != "sound/speech/a/cuea.acm" ||
            ClassicSpeechLibrary.Resolve(index, null) is not null)
            throw new InvalidOperationException("Recorded and silent source lines were confused.");
        try
        {
            ClassicSpeechLibrary.Resolve(index, "b");
            throw new InvalidOperationException("Ambiguous speech accepted.");
        }
        catch (InvalidDataException) { }
        try
        {
            ClassicSpeechLibrary.Resolve(index, "cue");
            throw new InvalidOperationException("An unrelated recording was selected.");
        }
        catch (FileNotFoundException) { }
    }

    private static int Measure(IFalloutClassicOwnedSource source, string campaign)
    {
        var library = new ClassicSpeechLibrary(source);
        var files = source.EffectiveLogicalPaths("text/english/dialog/", ".msg");
        var matches = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        long samples = 0;
        var empty = 0;
        var total = 0;
        var unvoiced = 0;
        var recorded = 0;
        var failures = 0;
        foreach (var path in files)
        {
            Dictionary<int, ClassicMessageLine> lines;
            var bytes = source.Read(path, out _);
            if (bytes.Length == 0)
            {
                empty++;
                continue;
            }
            try { lines = ClassicNativeScriptMessages.ReadDialogue(bytes); }
            catch (InvalidDataException error)
            {
                GD.Print($"OPENNV_DIALOGUE_UNRESOLVED {path} {error.Message}");
                failures++;
                continue;
            }
            total += lines.Count;
            foreach (var (id, line) in lines)
            {
                if (line.VoiceCue is not { } cue)
                {
                    unvoiced++;
                    continue;
                }
                try
                {
                    var name = library.Resolve(cue)!;
                    if (!matches.Contains(name))
                    {
                        var sound = library.Decode(cue);
                        samples += sound.Pcm.Length / 2;
                        matches.Add(name);
                    }
                    recorded++;
                }
                catch (Exception error) when (error is InvalidDataException or FileNotFoundException or NotSupportedException)
                {
                    GD.Print($"OPENNV_SPEECH_UNRESOLVED {path} id={id} {error.Message}");
                    failures++;
                }
            }
        }
        GD.Print($"OPENNV_SPEECH_INDEX campaign={campaign} files={files.Count} emptyFiles={empty} entries={total} unvoicedFields={unvoiced} " +
            $"recorded={recorded} decoded={matches.Count} samples={samples} issues={failures} reachableDialogueUnverified=true");
        return failures;
    }
}
