using Godot;

namespace OpenNV.Runtime.Campaigns.Tactics.Screens;

/// <summary>A number on wheels that stand beside each other.</summary>
internal sealed partial class TacticsWheels : Control
{
    // The ten digits, three wheels between two of them, and a minus.
    private const int InStrip = 14, Minus = 13;

    private readonly TacticsArt _art;
    private readonly string _wheel;
    private readonly int _count;
    private readonly float _step;
    private int _number;

    /// <param name="wheel">Which wheels: spin_large or spin_Small.</param>
    /// <param name="step">From one to the next.</param>
    internal TacticsWheels(TacticsArt art, string wheel, Vector2 at, int count, float step)
    {
        (_art, _wheel, _count, _step) = (art, wheel, count, step);
        (Position, MouseFilter) = (at, MouseFilterEnum.Ignore);
    }

    internal void Show(int number)
    {
        if (_number == number) return;
        _number = number;
        QueueRedraw();
    }

    public override void _Draw()
    {
        var strip = _art.Picture("font/" + _wheel);
        var wheel = new Vector2(strip.GetWidth() / InStrip, strip.GetHeight());
        var digits = Math.Abs(_number).ToString().PadLeft(_count, '0');
        for (var place = 0; place < _count; place++)
        {
            var frame = _number < 0 && place == 0 ? Minus : digits[place] - '0';
            DrawTextureRectRegion(strip, new(new(place * _step, 0), wheel), new(new(frame * wheel.X, 0), wheel));
        }
    }
}
