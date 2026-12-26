using Godot;
using OpenNV.Runtime.Campaigns.Tactics.Play;

namespace OpenNV.Runtime.Campaigns.Tactics.Screens;

/// <summary>A window with lists beside each other, whose rows have buttons. It is written anew after each of them.</summary>
internal abstract partial class TacticsColumns : CenterContainer
{
    private const int Wide = 390, Tall = 380;

    private readonly Func<string, string> _nameOf;
    private readonly HBoxContainer _columns = new();

    /// <param name="nameOf">What the game calls somebody or something by its key.</param>
    protected TacticsColumns(Func<string, string> nameOf, Action close)
    {
        _nameOf = nameOf;
        SetAnchorsAndOffsetsPreset(LayoutPreset.FullRect);
        var plate = TacticsMakeshift.Plate(16);
        AddChild(plate);
        var rows = new VBoxContainer();
        rows.AddThemeConstantOverride("separation", 10);
        plate.AddChild(rows);
        _columns.AddThemeConstantOverride("separation", 18);
        rows.AddChild(_columns);
        rows.AddChild(TacticsMakeshift.Key("Close", close, 17));
    }

    public override void _Ready() => Write();

    /// <summary>Fills the columns.</summary>
    protected abstract void Fill();

    protected string NameOf(TacticsSheet sheet) => _nameOf(sheet.Name);

    protected string Told(TacticsGear gear) => $"{_nameOf(gear.Kind.Name)}{(gear.Count > 1 ? $" x{gear.Count}" : "")}{(gear.Kind.Weapon is { Calibre.Length: > 0 } gun ? $" {gear.Left}/{gun.Magazine}" : "")}";

    protected VBoxContainer Column(string title)
    {
        var column = new VBoxContainer();
        column.AddChild(TacticsMakeshift.Line(title, 19, TacticsMakeshift.Bright));
        var scroll = new ScrollContainer { CustomMinimumSize = new(Wide, Tall) };
        var rows = new VBoxContainer { SizeFlagsHorizontal = SizeFlags.ExpandFill };
        scroll.AddChild(rows);
        column.AddChild(scroll);
        _columns.AddChild(column);
        return rows;
    }

    protected HBoxContainer Row(string text, params (string Text, Action Pressed)[] uses)
    {
        var row = new HBoxContainer();
        var name = TacticsMakeshift.Line(text, 16);
        (name.SizeFlagsHorizontal, name.ClipText) = (SizeFlags.ExpandFill, true);
        row.AddChild(name);
        foreach (var (use, pressed) in uses) row.AddChild(TacticsMakeshift.Key(use, () => Do(pressed), 13));
        return row;
    }

    protected void Do(Action use)
    {
        use();
        Write();
    }

    private void Write()
    {
        foreach (var column in _columns.GetChildren())
        {
            _columns.RemoveChild(column);
            column.QueueFree();
        }
        Fill();
    }
}
