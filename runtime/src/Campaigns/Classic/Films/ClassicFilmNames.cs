using Godot;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Films;

/// <summary>What is written over a film for a while: what somebody did for it, and their names below.</summary>
/// <param name="Left">Where the lines begin, as a share of the picture's width.</param>
/// <param name="Low">Whether the block stands on the lower edge instead of hanging from the upper one.</param>
internal readonly record struct ClassicFilmName(float From, float Until, float Left, bool Low, string Post, params string[] Names);

/// <summary>Writes names over a film in narrow, heavy letters. They come and go softly.</summary>
internal sealed partial class ClassicFilmNames(ClassicFilmName[] rows) : CanvasLayer
{
    private const int Above = 3;
    private const float Fades = .8f, Edge = .05f, PostHigh = .030f, NameHigh = .056f;

    private readonly Control _sheet = new() { MouseFilter = Control.MouseFilterEnum.Ignore };
    private readonly Font _letters = NativeHold.Keep(new SystemFont { FontNames = ["Impact", "Haettenschweiler", "Arial Narrow"], FontWeight = 700 });
    private float _seconds;

    public override void _Ready()
    {
        Layer = Above;
        _sheet.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        _sheet.Draw += Write;
        AddChild(_sheet);
    }

    internal void Show(float seconds)
    {
        _seconds = seconds;
        _sheet.QueueRedraw();
    }

    private void Write()
    {
        foreach (var row in rows)
        {
            var seen = Mathf.Clamp(Math.Min(_seconds - row.From, row.Until - _seconds) / Fades, 0, 1);
            if (seen > 0) Write(row, seen);
        }
    }

    private void Write(ClassicFilmName row, float seen)
    {
        var sheet = _sheet.Size;
        var (post, name) = ((int)(sheet.Y * PostHigh), (int)(sheet.Y * NameHigh));
        var tall = (row.Post.Length > 0 ? post * 1.25f : 0) + row.Names.Length * name * 1.12f;
        var at = new Vector2(sheet.X * row.Left, row.Low ? sheet.Y * (1 - Edge) - tall : sheet.Y * Edge);
        if (row.Post.Length > 0) Line(row.Post, post, 1.25f);
        foreach (var line in row.Names) Line(line, name, 1.12f);

        void Line(string words, int high, float step)
        {
            var foot = at + Vector2.Down * high;
            _sheet.DrawString(_letters, foot + Vector2.One * high * .05f, words, fontSize: high, modulate: new(0, 0, 0, seen * .8f));
            _sheet.DrawString(_letters, foot, words, fontSize: high, modulate: new(.96f, .96f, .94f, seen));
            at += Vector2.Down * high * step;
        }
    }
}
