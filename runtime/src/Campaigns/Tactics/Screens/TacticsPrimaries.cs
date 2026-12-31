using Godot;
using OpenNV.Runtime.Campaigns.Tactics.Play;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Screens;

/// <summary>The seven numbers everybody is made of, each on two wheels and with a word for how good it is.</summary>
internal sealed partial class TacticsPrimaries : Control
{
    private const int RowTall = 32, BestWord = 10;

    private readonly TacticsPieces _pieces;
    private readonly Action<TacticsTopic> _picked;
    private readonly TacticsWheels[] _wheels;
    private readonly int[] _numbers = new int[TacticsAttributes.Stats.Length];

    internal TacticsPrimaries(TacticsPieces pieces, Vector2 at, Action<TacticsTopic> picked)
    {
        (_pieces, _picked) = (pieces, picked);
        (Position, Size) = (at, new(140, RowTall * _numbers.Length));
        _wheels = [.. _numbers.Select((_, row) => new TacticsWheels(pieces.Art, "spin_large", new(31, 2 + row * RowTall), 2, 15))];
        foreach (var wheels in _wheels) AddChild(wheels);
    }

    internal void Show(TacticsSheet sheet)
    {
        for (var row = 0; row < _numbers.Length; row++)
        {
            _numbers[row] = sheet[(TacticsStat)row];
            _wheels[row].Show(_numbers[row]);
        }
        QueueRedraw();
    }

    public override void _GuiInput(InputEvent happening)
    {
        if (happening is not InputEventMouseButton { Pressed: true, ButtonIndex: MouseButton.Left } click) return;
        _pieces.Clicks.Click("Text");
        _picked(new("stat", TacticsAttributes.Stats[Math.Min((int)click.Position.Y / RowTall, _numbers.Length - 1)]));
    }

    public override void _Draw()
    {
        var (large, monitor) = (_pieces.Art.Type(TacticsFace.Large), _pieces.Art.Type(TacticsFace.Monitor));
        for (var row = 0; row < _numbers.Length; row++)
        {
            large.Write(this, new(0, row * RowTall), _pieces.Text("stat", "short_" + TacticsAttributes.Stats[row]), TacticsInks.Plate);
            monitor.Write(this, new(68, 9 + row * RowTall), _pieces.Text("stat", $"stat_rate{Math.Clamp(_numbers[row], 1, BestWord)}"), TacticsInks.Screen);
        }
    }
}
