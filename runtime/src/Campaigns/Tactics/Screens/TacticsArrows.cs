using Godot;

namespace OpenNV.Runtime.Campaigns.Tactics.Screens;

/// <summary>The arrows above and below a field that shows only some of its rows. They know which row is the first to be seen.</summary>
internal sealed partial class TacticsArrows : Control
{
    internal static readonly Vector2 One = new(11, 9);

    private readonly int _step;
    private readonly Action _turned;

    internal int First { get; private set; }

    /// <summary>The first row when the last one is seen too.</summary>
    internal int Last { get; private set; }

    /// <param name="tall">How far it is from the upper edge of the one to the lower edge of the other.</param>
    /// <param name="step">How many rows go by at once.</param>
    /// <param name="turned">Other rows are seen now.</param>
    internal TacticsArrows(TacticsPieces pieces, float left, float tall, int step, Action turned)
    {
        (_step, _turned) = (step, turned);
        (Position, Visible, MouseFilter) = (new(left, 0), false, MouseFilterEnum.Ignore);
        AddChild(pieces.Button("scrollu", 0, 0, "Arrow", () => Turn(-_step)));
        AddChild(pieces.Button("scrolld", 0, tall - One.Y, "Arrow", () => Turn(_step)));
    }

    /// <param name="rows">How many there are.</param>
    /// <param name="seen">How many can be seen at once.</param>
    internal void Fit(int rows, int seen)
    {
        Last = Math.Max(rows - seen, 0);
        Visible = Last > 0;
        First = Math.Min(First, Last);
    }

    internal void GoTo(int row) => Turn(row - First);

    /// <summary>Turns with the wheel of the mouse. Says no when that is not what happens.</summary>
    internal bool Turn(InputEvent happening)
    {
        if (happening is not InputEventMouseButton { Pressed: true } click || click.ButtonIndex is not (MouseButton.WheelUp or MouseButton.WheelDown)) return false;
        Turn(click.ButtonIndex == MouseButton.WheelUp ? -_step : _step);
        return true;
    }

    private void Turn(int rows)
    {
        First = Math.Clamp(First + rows, 0, Last);
        _turned();
    }
}
