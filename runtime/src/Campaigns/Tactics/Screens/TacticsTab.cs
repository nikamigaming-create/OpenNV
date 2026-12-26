using Godot;
using OpenNV.Runtime.Campaigns.Tactics.Play;

namespace OpenNV.Runtime.Campaigns.Tactics.Screens;

/// <summary>The tab of one member of the squad: their name and how much health is left.</summary>
internal sealed partial class TacticsTab : BaseButton, ITacticsExplained
{
    private const float GaugeWide = 68;
    private static readonly Color[] Chosen = [Shade(0, 128, 0), Shade(12, 156, 14), Shade(36, 92, 30), Shade(23, 78, 14)], Others = [Shade(0, 24, 0), Shade(24, 62, 24), Shade(10, 108, 9), Shade(0, 87, 0)];

    private readonly TacticsPieces _pieces;
    private readonly string _name;
    private readonly int _number;
    private int _health = -1;
    private bool _isChosen;

    internal TacticsSoldier Soldier { get; }

    /// <summary>The player wants to see them.</summary>
    internal event Action<TacticsSoldier>? Sought;

    /// <summary>Something was dropped on the tab, for them.</summary>
    internal event Action<TacticsLoad, TacticsSoldier>? Given;

    public string Help
    {
        get
        {
            if (Soldier.IsDead) return TacticsPieces.Filled(_pieces.Help("squadmember_dead"), _name);
            return TacticsPieces.Filled(_pieces.Help("squadmember"), _name, Soldier.HitPoints, Soldier.Sheet.MostHitPoints, _number);
        }
    }

    internal TacticsTab(TacticsPieces pieces, TacticsSoldier soldier, string name, int number)
    {
        (_pieces, Soldier, _name, _number) = (pieces, soldier, name, number);
        (Size, FocusMode) = (new(80, 30), FocusModeEnum.None);
    }

    private static Color Shade(byte red, byte green, byte blue) => Color.Color8(red, green, blue);

    internal void Advance(bool isChosen)
    {
        if (_isChosen == isChosen && _health == Soldier.HitPoints) return;
        (_isChosen, _health) = (isChosen, Soldier.HitPoints);
        QueueRedraw();
    }

    public override void _GuiInput(InputEvent happening)
    {
        if (happening is not InputEventMouseButton { Pressed: true, ButtonIndex: MouseButton.Right }) return;
        Sought?.Invoke(Soldier);
        AcceptEvent();
    }

    public override bool _CanDropData(Vector2 atPosition, Variant data) => !Soldier.IsDead && data.AsGodotObject() is TacticsLoad;

    public override void _DropData(Vector2 atPosition, Variant data) => Given?.Invoke((TacticsLoad)data.AsGodotObject(), Soldier);

    public override void _Draw()
    {
        DrawTexture(_pieces.Art.Picture(_isChosen ? "btn/squad_Dn" : "btn/squad_Up"), Vector2.Zero);
        var type = _pieces.Art.Type(TacticsFace.Lite);
        new TacticsLabel(type, _name, new(40, _isChosen ? 4 : 5), Soldier.IsDead ? TacticsInks.Hurt : TacticsInks.Name, Centred: true).Draw(this);
        var wide = Mathf.Round(GaugeWide * Math.Clamp((float)_health / Soldier.Sheet.MostHitPoints, 0, 1));
        var rows = _isChosen ? Chosen : Others;
        for (var row = 0; row < rows.Length; row++) DrawRect(new(_isChosen ? 6 : 7, 20 + row, wide, 1), rows[row]);
    }
}
