using System.Globalization;
using System.Text;
using System.Text.RegularExpressions;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>Original script message lists, read on demand. Stable handles survive saved INT variables.</summary>
internal sealed class ClassicNativeScriptMessages(Func<string, byte[]> read) : IClassicIntMessageSource
{
    private const int AbsentId = 65535;
    private static readonly ClassicMessageLine Absent = new("Error", null);
    private readonly HashSet<string> _absent = new(StringComparer.Ordinal);
    /// <summary>Lines scripts ask for that the installed text does not contain. The original shows "Error" for each.</summary>
    internal IReadOnlyCollection<string> AbsentLines => _absent;
    private IReadOnlyList<string>? _scripts;
    private readonly Dictionary<int, Dictionary<int, ClassicMessageLine>> _lists = [];
    private readonly Dictionary<int, ClassicTopics> _topics = [];

    public int Handle(int list, int id)
    {
        // The negative handle space is private C# state, not a retail address.
        // Both fields have an explicit extent; never alias unknown messages.
        if (list is <= 0 or > 32767 || id is < 0 or >= AbsentId)
        {
            _absent.Add($"{list}:{id}");
            (list, id) = (Math.Clamp(list, 1, 32767), AbsentId);
        }
        _ = Line(list, id);
        return unchecked((int)(0x80000000u | (uint)list << 16 | (uint)id));
    }

    public ClassicIntMessageEffect Resolve(int handle, int? objectHandle, int? color)
    {
        if (handle >= 0) throw new InvalidDataException("Script message handle has no source identity.");
        var list = (handle >> 16) & 0x7fff;
        var id = handle & 0xffff;
        if (list == 0) (list, id) = (1, AbsentId); // A number that is no line at all reads as "Error".
        return new(list, id, handle, objectHandle, color) { Text = Line(list, id).Text };
    }

    public string? TextForHandle(int handle)
    {
        if (handle >= 0) return null;
        return _lists.TryGetValue((handle >> 16) & 0x7fff, out var entries)
            ? entries.GetValueOrDefault(handle & 0xffff)?.Text : null;
    }

    /// <summary>What is said for a line, or for words a script put together itself. Those are heard as the recordings of their parts.</summary>
    internal ClassicMessageLine Spoken(int list, int id, ClassicIntText? composed)
    {
        if (composed is not null) return Joined(composed.Words, composed.Lines);
        if (id < 0)
        {
            var message = Resolve(id, null, null);
            return Line(message.MessageList, message.MessageId);
        }
        return Line(list, id);
    }

    internal ClassicMessageLine Joined(string words, int[] handles)
    {
        var cues = handles.Select(handle => Spoken(0, handle, null).VoiceCue).OfType<string>().ToArray();
        return new(words, cues.FirstOrDefault()) { LaterCues = cues.Skip(1).ToArray() };
    }

    /// <summary>What somebody can be asked about, from the list their own words come from.</summary>
    internal ClassicTopics Topics(int list)
    {
        if (_topics.TryGetValue(list, out var topics)) return topics;
        return _topics[list] = ClassicTopics.Read(List(list) ?? []);
    }

    internal IEnumerable<int> Recorded(int list) => (List(list) ?? []).Where(row => row.Value.VoiceCue is not null).Select(row => row.Key);

    internal ClassicMessageLine Line(int list, int id)
    {
        if (List(list)?.TryGetValue(id, out var text) == true) return text;
        _absent.Add($"{list}:{id}");
        return Absent;
    }

    private Dictionary<int, ClassicMessageLine>? List(int list)
    {
        if (!_lists.TryGetValue(list, out var messages))
        {
            _scripts ??= Fallout1NativeLists.Read(read("scripts/scripts.lst"));
            if (list <= 0 || list > _scripts.Count) return null;
            var name = Path.ChangeExtension(_scripts[list - 1], ".msg");
            var path = ClassicMapCatalog.Canonical("text/english/dialog/" + name);
            // The first game leaves a few people an empty file. They have nothing to say.
            try { messages = read(path) is { Length: > 0 } bytes ? ReadDialogue(bytes) : []; }
            catch (FileNotFoundException) { messages = []; }
            _lists.Add(list, messages);
        }
        return messages;
    }

    internal static Dictionary<int, string> ReadMessages(byte[] bytes) =>
        ReadDialogue(bytes).ToDictionary(row => row.Key, row => row.Value.Text);

    internal static Dictionary<int, ClassicMessageLine> ReadDialogue(byte[] bytes)
    {
        var messages = new Dictionary<int, ClassicMessageLine>();
        foreach (Match match in Regex.Matches(Encoding.Latin1.GetString(bytes), @"^\s*\{(\d+)\}\s*\{([^}]*)\}\s*\{([^}]*)\}", RegexOptions.Multiline))
        {
            var id = int.Parse(match.Groups[1].Value, CultureInfo.InvariantCulture);
            // Duplicate source IDs replace earlier entries in the loaded list.
            var cue = match.Groups[2].Value.Trim();
            messages[id] = new(match.Groups[3].Value.Replace("\r", "", StringComparison.Ordinal), cue.Length > 0 ? cue : null);
        }
        if (messages.Count == 0) throw new InvalidDataException("Source script message list has no readable entries.");
        return messages;
    }
}
