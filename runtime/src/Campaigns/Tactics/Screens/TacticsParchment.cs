using Godot;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Screens;

/// <summary>The old paper on which the game explains something, with a drawing beside the words.</summary>
internal sealed partial class TacticsParchment : Control
{
    private const int Wide = 270, RowTall = 11, MostRows = 11, Gap = 8;
    private static readonly Vector2 TitleAt = new(10, 12), LineAt = new(10, 39), WordsAt = new(10, 51);

    private readonly TacticsPieces _pieces;
    private Texture2D? _drawing;
    private string _title = "";
    private IReadOnlyList<IReadOnlyList<TacticsRun>> _rows = [];

    /// <param name="at">The upper left corner of the paper.</param>
    internal TacticsParchment(TacticsPieces pieces, Vector2 at)
    {
        _pieces = pieces;
        (Position, MouseFilter) = (at, MouseFilterEnum.Ignore);
    }

    internal void Explain(TacticsTopic topic)
    {
        var drawing = $"pip/{topic.Key}";
        _drawing = _pieces.Art.Picture(_pieces.Art.Has(drawing) ? drawing : "pip/generic");
        _title = _pieces.Text(topic.File, "name_" + topic.Key);
        _rows = Lay(_pieces.Text(topic.File, "desc_" + topic.Key), Wide - _drawing.GetWidth() - Gap - (int)WordsAt.X);
        QueueRedraw();
    }

    /// <summary>The words keep clear of the drawing, unless there are too many of them for that.</summary>
    private IReadOnlyList<IReadOnlyList<TacticsRun>> Lay(string text, int width)
    {
        var font = _pieces.Art.Type(TacticsFace.Monitor).Font;
        var rows = TacticsWriting.Lay(text, font, width);
        while (rows.Count > MostRows && width < Wide) rows = TacticsWriting.Lay(text, font, width += Gap);
        return rows;
    }

    public override void _Draw()
    {
        if (_drawing is null) return;
        DrawTexture(_drawing, new(Wide - _drawing.GetWidth(), WordsAt.Y - 1));
        _pieces.Art.Type(TacticsFace.TallThin).Write(this, TitleAt, _title, TacticsInks.Pen);
        DrawRect(new(LineAt, new(Wide + 5, 2)), TacticsInks.Pen);
        var type = _pieces.Art.Type(TacticsFace.Monitor);
        for (var row = 0; row < _rows.Count; row++) type.Write(this, WordsAt + new Vector2(0, row * RowTall), _rows[row], TacticsInks.Pen);
    }
}
