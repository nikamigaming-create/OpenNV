using System.Text.RegularExpressions;
using Godot;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Views;

/// <summary>Which key does what, as the player's own copy of the game has it.</summary>
internal sealed partial class TacticsKeys
{
    private const string File = "keys.cfg";

    private static readonly Dictionary<Key, string> Names = new()
    {
        [Key.Up] = "up",
        [Key.Down] = "down",
        [Key.Left] = "left",
        [Key.Right] = "right",
        [Key.Escape] = "escape",
        [Key.Tab] = "tab",
        [Key.Backspace] = "back",
        [Key.Enter] = "return",
        [Key.Space] = "space",
        [Key.Comma] = "comma",
        [Key.Period] = "period",
        [Key.Slash] = "slash",
        [Key.Minus] = "minus",
        [Key.Equal] = "equals",
        [Key.Bracketleft] = "lbracket",
        [Key.Bracketright] = "bracket",
        [Key.Apostrophe] = "apostrophe",
        [Key.Semicolon] = "semicolon",
        [Key.Pause] = "pause",
        [Key.KpEnter] = "npenter",
        [Key.KpAdd] = "add",
        [Key.KpSubtract] = "subtract",
        [Key.Home] = "home",
        [Key.End] = "end",
        [Key.Pageup] = "pgup",
        [Key.Pagedown] = "pgdn",
        [Key.Insert] = "insert",
        [Key.Delete] = "delete",
        [Key.Quoteleft] = "grave",
        [Key.Backslash] = "backslash",
    };

    private readonly Dictionary<string, string[]> _functions = new(StringComparer.Ordinal);

    internal static TacticsKeys Read(TacticsInstall install)
    {
        var keys = new TacticsKeys();
        foreach (var line in System.Text.Encoding.Latin1.GetString(install.Read(File)).Split('\n'))
            if (Bound().Match(line) is { Success: true } bound) keys._functions[bound.Groups["key"].Value] = bound.Groups["functions"].Value.Split('/');
        return keys;
    }

    /// <summary>What a key does. Some do one thing when it can be done and another when it cannot.</summary>
    internal IReadOnlyList<string> FunctionsOf(InputEventKey key)
    {
        var name = Names.GetValueOrDefault(key.Keycode) ?? OS.GetKeycodeString(key.Keycode);
        return _functions.GetValueOrDefault($"{(key.AltPressed ? "<alt>" : "")}{(key.CtrlPressed ? "<ctrl>" : "")}{(key.ShiftPressed ? "<shift>" : "")}{name}") ?? [];
    }

    [GeneratedRegex(@"^\s*(?<key>[^\s/=]+)\s*=\s*\{(?<functions>[^}]+)\}")]
    private static partial Regex Bound();
}
