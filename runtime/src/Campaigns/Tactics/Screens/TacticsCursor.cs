using System.Text.RegularExpressions;
using Godot;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Screens;

/// <summary>What the mouse means at a place.</summary>
/// <param name="Cursor">The name its picture has in the game.</param>
/// <param name="Told">What is written below it, row by row.</param>
/// <param name="AlsoOnWindows">Whether it means that on a window as well.</param>
internal sealed record TacticsPointing(string Cursor, string Told = "", bool AlsoOnWindows = false)
{
    internal static readonly TacticsPointing Plain = new("normal"), Drags = new("drag");
}

/// <summary>The mouse, painted by the game itself. It also says what it points at.</summary>
internal sealed partial class TacticsCursor : Control
{
    private const int RowTall = 13;
    private static readonly Vector2 ToldAt = new(1, 14);

    private readonly TacticsArt _art;
    private readonly TacticsType _type;
    private readonly Dictionary<string, (string Picture, Vector2 Tip)> _cursors = new(StringComparer.Ordinal);
    private TacticsPointing _pointing = TacticsPointing.Plain;
    private string? _carried;

    internal TacticsCursor(TacticsInstall install, TacticsArt art)
    {
        (_art, _type, MouseFilter) = (art, art.Type(TacticsFace.Outlined), MouseFilterEnum.Ignore);
        foreach (var file in new[] { "gui/def_style.cfg", "gui/cursors.cfg" })
            foreach (Match cursor in Defined().Matches(System.Text.Encoding.Latin1.GetString(install.Read(file))))
                _cursors[cursor.Groups["name"].Value] = (cursor.Groups["picture"].Value, new(cursor.Groups["x"].Value.ToInt(), cursor.Groups["y"].Value.ToInt()));
    }

    /// <param name="carried">The sprite of what the mouse carries, if it carries anything.</param>
    internal void Show(TacticsPointing pointing, Vector2 at, string? carried)
    {
        Position = at;
        if (_pointing == pointing && _carried == carried) return;
        (_pointing, _carried) = (pointing, carried);
        QueueRedraw();
    }

    public override void _Draw()
    {
        if (_carried is not null) _art.Item(_carried, large: false)?.DrawInMiddle(this, Vector2.Zero);
        var (picture, tip) = _cursors[_pointing.Cursor];
        DrawTexture(_art.Picture(picture), -tip);
        var at = ToldAt;
        foreach (var row in TacticsWriting.Lay(_pointing.Told, _type.Font, int.MaxValue))
        {
            _type.Write(this, at, row, TacticsInks.Label);
            at.Y += RowTall;
        }
    }

    [GeneratedRegex(@"^cursor_(?<name>\w+)\s*=\s*\{Cursor\(""gui/(?<picture>[^""]+)"",\s*Point\((?<x>\d+),\s*(?<y>\d+)\)", RegexOptions.Multiline)]
    private static partial Regex Defined();
}
