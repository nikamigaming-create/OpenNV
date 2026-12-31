using Godot;

namespace OpenNV.Runtime.Campaigns.Tactics.Screens;

/// <summary>Something that explains itself when the mouse rests on it.</summary>
internal interface ITacticsExplained
{
    string Help { get; }
}

/// <summary>What stands on a button.</summary>
/// <param name="At">Its upper left corner, or the middle of its upper edge when it is centred.</param>
internal sealed record TacticsLabel(TacticsType Type, string Text, Vector2 At, Color Ink, bool Centred = false)
{
    internal void Draw(CanvasItem on)
    {
        var left = Centred ? Mathf.Floor(Type.Font.WidthOf(Text) / 2f) : 0;
        Type.Write(on, At - new Vector2(left, 0), Text, Ink);
    }
}

/// <summary>A button of the game: one picture for up, one for down, and perhaps a plate below and words above them.</summary>
internal sealed partial class TacticsButton : BaseButton, ITacticsExplained
{
    private static readonly Color Dead = new(.5f, .5f, .5f);

    private readonly Texture2D _up, _down;

    internal Texture2D? Plate { get; init; }
    internal IReadOnlyList<TacticsLabel> Labels { get; init; } = [];
    public string Help { get; set; } = "";

    /// <summary>It was pressed with the other button of the mouse.</summary>
    internal event Action? Turned;

    internal TacticsButton(Texture2D up, Texture2D down, Vector2 size)
    {
        (_up, _down, Size) = (up, down, size);
        // The keys of the game stay with the game.
        FocusMode = FocusModeEnum.None;
    }

    public override void _GuiInput(InputEvent happening)
    {
        if (happening is not InputEventMouseButton { Pressed: true, ButtonIndex: MouseButton.Right }) return;
        Turned?.Invoke();
        AcceptEvent();
    }

    public override void _Draw()
    {
        SelfModulate = Disabled ? Dead : Colors.White;
        if (Plate is not null) DrawTexture(Plate, Vector2.Zero);
        DrawTexture(GetDrawMode() is DrawMode.Pressed or DrawMode.HoverPressed ? _down : _up, Vector2.Zero);
        foreach (var label in Labels) label.Draw(this);
    }
}
