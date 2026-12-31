using Godot;

namespace OpenNV.Runtime.Campaigns.Tactics.Screens;

/// <summary>The Pip-Boy 2000: what the squad was told and has heard, the map of the mission and the films.</summary>
internal sealed partial class TacticsPipboy : TacticsPane
{
    private const float KeysLeft = 16, FirstKey = 322, KeyStep = 30;
    // What the glass of its screen leaves free.
    private static readonly Rect2 Screen = new(246, 50, 516, 376), Remark = new(246, 409, 502, 33);
    private static readonly Vector2 MapField = new(246, 59);

    private readonly TacticsRecord _record;
    private readonly Action<string> _play;
    private readonly Control _page = new() { MouseFilter = MouseFilterEnum.Ignore };

    /// <param name="last">What the key that ends it says.</param>
    /// <param name="play">Shows a film.</param>
    internal TacticsPipboy(TacticsPieces pieces, TacticsRecord record, string last, Action<string> play, Action done) : base(pieces, "back/Pipboy", 0, 0, done)
    {
        (_record, _play) = (record, play);
        AddChild(_page);
        var top = FirstKey;
        foreach (var (word, pressed) in new[] { ("pipboy_briefings", () => ShowArticles(record.Briefings)), ("pipboy_dialogue", () => ShowArticles(record.Talks)), ("pipboy_map", ShowMap), ("pipboy_archives", ShowFilms), (last, done) })
        {
            AddChild(pieces.Knob("small", KeysLeft, top, pieces.Text(word), pressed));
            top += KeyStep;
        }
    }

    private void Turn(params Control[] parts)
    {
        foreach (var old in _page.GetChildren()) old.QueueFree();
        foreach (var part in parts) _page.AddChild(part);
    }

    private void ShowArticles(IReadOnlyList<TacticsArticle> articles) =>
        Turn(new TacticsTopics(Pieces, Screen, [.. articles.Select(article => article.Title)], number => Show(articles[number], () => ShowArticles(articles))));

    /// <param name="back">Where the way back leads. Null when there is only this to read.</param>
    internal void Show(TacticsArticle article, Action? back = null)
    {
        const float Head = 24, Foot = 24;
        var words = new TacticsScroll(Pieces, new(Screen.Position + new Vector2(0, Head), Screen.Size - new Vector2(16, Head + Foot)));
        words.Write(article.Text);
        var title = new TacticsLine(Pieces.Art.Type(TacticsFace.Monitor), new(Screen.Position, new(Screen.Size.X, 11)), TacticsInks.Warning) { Text = article.Title };
        if (back is null) Turn(title, words);
        else Turn(title, words, new TacticsTopics(Pieces, new(new(Screen.Position.X, Screen.End.Y - 16), new(60, 16)), [Pieces.Text("pipboy_back")], _ => back()));
    }

    internal void ShowMap()
    {
        if (_record.Map is not { } map)
        {
            Turn();
            return;
        }
        var remark = new TacticsScroll(Pieces, Remark);
        var chart = new TextureRect { Texture = map, Position = MapField };
        chart.AddChild(new TextureRect { Texture = Pieces.Art.Picture("misc/pmap/north"), Position = new(8, 6), Modulate = TacticsInks.Mark });
        var circles = new ButtonGroup();
        foreach (var mark in _record.Marks) chart.AddChild(new TacticsCircle(Pieces, mark, circles, () => remark.Write(mark.Text)));
        Turn(chart, remark);
    }

    private void ShowFilms() => Turn(new TacticsTopics(Pieces, Screen, [.. _record.Films.Select(film => Path.GetFileNameWithoutExtension(film))], number => _play(_record.Films[number])));
}
