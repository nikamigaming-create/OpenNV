using Godot;
using OpenNV.Runtime.Campaigns.Tactics.Play;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Screens;

/// <summary>The screen beside a pack that says how somebody is and what they fight and are armoured with, or describes one of their things.</summary>
internal sealed partial class TacticsStatistics : Control
{
    private const int RowTall = 10;
    private const float Wide = 145;
    // The numbers end here.
    private const float Right = 140;

    private static readonly (TacticsHarm Harm, string Name)[] Harms =
    [
        (TacticsHarm.Normal, "normal"), (TacticsHarm.Fire, "fire"), (TacticsHarm.Gas, "gas"), (TacticsHarm.Explode, "explode"), (TacticsHarm.Energy, "energy"), (TacticsHarm.Electrical, "electric"),
    ];

    private readonly TacticsPieces _pieces;
    private readonly TacticsType _type;
    private readonly Func<string, string> _nameOf;
    private readonly TacticsDoll _doll;
    private readonly TacticsScroll _description;

    internal TacticsSoldier Soldier { get; set; }

    internal TacticsStatistics(TacticsPieces pieces, TacticsSoldier soldier, Func<string, string> nameOf)
    {
        (_pieces, _type, _nameOf, Soldier) = (pieces, pieces.Art.Type(TacticsFace.Monitor), nameOf, soldier);
        (Position, Size) = (new(217, 34), new(Wide, 234));
        AddChild(_doll = new(pieces.Art, new(45, 92)));
        AddChild(_description = new(pieces, new(0, 0, Wide - 12, 230)) { Visible = false });
        _description.MouseFilter = MouseFilterEnum.Pass;
    }

    /// <summary>Shows what the game says about a thing until the player clicks on it.</summary>
    internal void Describe(TacticsGear gear)
    {
        var name = _nameOf(gear.Kind.Name);
        _description.Write($"<Cy>{name}<C->\n\n{_pieces.Text("items", "desc_" + gear.Kind.Name)}");
        _description.Show();
    }

    internal void ShowSoldier() => _description.Hide();

    public override void _GuiInput(InputEvent happening)
    {
        if (happening is InputEventMouseButton { Pressed: true, ButtonIndex: MouseButton.Left }) ShowSoldier();
    }

    public override void _Process(double delta)
    {
        _doll.Show(Soldier.Sheet.Sprite);
        _doll.Visible = !_description.Visible;
        QueueRedraw();
    }

    private void Write(float left, float top, string text) => _type.Write(this, new(left, top), text, TacticsInks.Screen);

    private void WriteRight(float top, string text) => Write(Right - _type.Font.WidthOf(text), top, text);

    private void Underline(float top) => DrawRect(new(0, top, Wide, 1), TacticsInks.Screen);

    public override void _Draw()
    {
        if (_description.Visible) return;
        Write(0, 0, _nameOf(Soldier.Sheet.Name));
        Underline(13);
        for (var stat = TacticsStat.Strength; stat <= TacticsStat.Luck; stat++)
        {
            var top = 24 + (int)stat * RowTall;
            Write(99, top, _pieces.Text("stat", "short_" + TacticsAttributes.Stats[(int)stat]));
            WriteRight(top, Soldier.Sheet[stat].ToString());
        }
        Write(4, 106, _pieces.Text("equipMenu_HP"));
        WriteRight(106, $"{Soldier.HitPoints}/{Soldier.Sheet.MostHitPoints}");
        Underline(119);
        DrawWeapon();
        Underline(159);
        DrawArmour();
    }

    private void DrawWeapon()
    {
        if (Soldier.Weapon is not { Kind.Weapon: { } arms } weapon) return;
        Write(2, 124, _nameOf(weapon.Kind.Name));
        var melee = arms.Calibre.Length == 0 ? Soldier.Sheet.MeleeDamage : 0;
        Write(2, 134, $"{_pieces.Text("equipMenu_Dmg")} {arms.Least}-{arms.Most + melee}");
        Write(82, 134, $"{_pieces.Text("equipMenu_Rng")} {Soldier.Mode?.Metres ?? 0:0}");
        if (arms.Calibre.Length > 0) Write(2, 144, $"{_pieces.Text("equipMenu_Ammo")} {weapon.Left}/{arms.Magazine} {(weapon.Loaded is { } rounds ? _nameOf(rounds.Name) : "")}");
    }

    private void DrawArmour()
    {
        const float First = 173;
        Write(20, First - RowTall, $"{_pieces.Text("equipMenu_AC")} {Soldier.ArmorClass}");
        for (var row = 0; row < Harms.Length; row++)
        {
            var (harm, name) = Harms[row];
            Write(30, First + row * RowTall, _pieces.Text("misc", "damage_" + name));
            Write(80, First + row * RowTall, $"{Soldier.ThresholdAgainst(harm)}/{Soldier.ResistAgainst(harm)}%");
        }
    }
}
