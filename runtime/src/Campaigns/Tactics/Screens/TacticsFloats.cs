using Godot;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Screens;

/// <summary>Words over people's heads: what they say, and what becomes of them.</summary>
internal sealed partial class TacticsFloats : Control
{
    private const int Widest = 300, RowTall = 13;
    private const float AboveHead = 2.2f, RisesEachSecond = 18;
    private const double SecondsOfNumbers = 1.4, SecondsEachWord = .45, SecondsAtLeast = 2;

    /// <param name="Rises">How many dots it goes up in a second.</param>
    private sealed record Words(Vector3 Place, IReadOnlyList<IReadOnlyList<TacticsRun>> Rows, double Until, double From, float Rises);

    private readonly TacticsType _type;
    private readonly List<Words> _words = [];
    private double _now;

    internal TacticsFloats(TacticsArt art) => (_type, MouseFilter) = (art.Type(TacticsFace.Outlined), MouseFilterEnum.Ignore);

    internal void Rise(Vector3 feet, string text) => Add(feet, text, SecondsOfNumbers, RisesEachSecond);

    internal void Speak(Vector3 feet, string text) => Add(feet, text, Math.Max(SecondsAtLeast, text.Split(' ').Length * SecondsEachWord), 0);

    private void Add(Vector3 feet, string text, double seconds, float rises) =>
        _words.Add(new(feet + Vector3.Up * AboveHead, TacticsWriting.Lay(text, _type.Font, Widest, centred: true), _now + seconds, _now, rises));

    internal void Clear() => _words.Clear();

    internal void Advance(double delta)
    {
        if (_words.Count == 0) return;
        _now += delta;
        _words.RemoveAll(words => words.Until < _now);
        QueueRedraw();
    }

    public override void _Draw()
    {
        if (GetViewport().GetCamera3D() is not { } camera) return;
        var toStage = GetGlobalTransformWithCanvas().AffineInverse();
        foreach (var words in _words.Where(words => !camera.IsPositionBehind(words.Place)))
        {
            var foot = toStage * camera.UnprojectPosition(words.Place) - new Vector2(Widest / 2, (float)(_now - words.From) * words.Rises + words.Rows.Count * RowTall);
            for (var row = 0; row < words.Rows.Count; row++) _type.Write(this, (foot + new Vector2(0, row * RowTall)).Floor(), words.Rows[row], Colors.White);
        }
    }
}
