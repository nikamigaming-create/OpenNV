using Godot;
using OpenNV.Runtime.Campaigns.Tactics.Play;

namespace OpenNV.Runtime.Campaigns.Tactics.Screens;

/// <summary>What somebody carries, and beside it what lies in a chest or on a body.</summary>
internal sealed partial class TacticsBag : CenterContainer
{
    private const int Wide = 390, Tall = 380;

    private readonly TacticsPlay _play;
    private readonly TacticsSoldier _soldier;
    private readonly int? _other;
    private readonly Func<string, string> _nameOf;
    private readonly HBoxContainer _columns = new();

    /// <param name="other">The chest or the body they look into. Null when they only look at their own things.</param>
    internal TacticsBag(TacticsPlay play, TacticsSoldier soldier, int? other, Func<string, string> nameOf, Action close)
    {
        (_play, _soldier, _other, _nameOf) = (play, soldier, other, nameOf);
        SetAnchorsAndOffsetsPreset(LayoutPreset.FullRect);
        var plate = TacticsArt.Plate(16);
        AddChild(plate);
        var rows = new VBoxContainer();
        rows.AddThemeConstantOverride("separation", 10);
        plate.AddChild(rows);
        _columns.AddThemeConstantOverride("separation", 18);
        rows.AddChild(_columns);
        rows.AddChild(TacticsArt.Key("Close", close, 17));
        Fill();
    }

    /// <summary>What the chest or the body holds that is looked into.</summary>
    private List<TacticsGear>? Theirs => _other is not { } slot ? null : _play.Store(slot)?.Items ?? _play.Soldier(slot)?.Pack;

    private void Fill()
    {
        foreach (var column in _columns.GetChildren())
        {
            _columns.RemoveChild(column);
            column.QueueFree();
        }
        var own = Column($"{_nameOf(_soldier.Sheet.Name)}   {_soldier.Weight:0} of {_soldier.MostWeight:0} lb");
        foreach (var (worn, place) in new[] { (_soldier.Hands[0], "first hand"), (_soldier.Hands[1], "second hand"), (_soldier.Armour, "worn") })
            if (worn is not null) own.AddChild(TacticsArt.Line($"{Told(worn)}  ({place})", 16, TacticsArt.Good));
        foreach (var gear in _soldier.Pack) own.AddChild(Row(gear, [.. Uses(gear)]));
        if (_other is not { } slot) return;
        var theirs = Column(_play.Soldier(slot) is { } body ? _nameOf(body.Sheet.Name) : "In here");
        foreach (var gear in Theirs ?? []) theirs.AddChild(Row(gear, ("Take", () => _play.Handwork.Take(_soldier, Theirs!, gear))));
        theirs.AddChild(TacticsArt.Key("Take all", () => Do(TakeAll)));
    }

    private VBoxContainer Column(string title)
    {
        var column = new VBoxContainer();
        column.AddChild(TacticsArt.Line(title, 19, TacticsArt.Bright));
        var scroll = new ScrollContainer { CustomMinimumSize = new(Wide, Tall) };
        var rows = new VBoxContainer { SizeFlagsHorizontal = SizeFlags.ExpandFill };
        scroll.AddChild(rows);
        column.AddChild(scroll);
        _columns.AddChild(column);
        return rows;
    }

    private HBoxContainer Row(TacticsGear gear, params (string Text, Action Pressed)[] uses)
    {
        var row = new HBoxContainer();
        var name = TacticsArt.Line(Told(gear), 16);
        (name.SizeFlagsHorizontal, name.ClipText) = (SizeFlags.ExpandFill, true);
        row.AddChild(name);
        foreach (var (text, pressed) in uses) row.AddChild(TacticsArt.Key(text, () => Do(pressed), 13));
        return row;
    }

    private IEnumerable<(string, Action)> Uses(TacticsGear gear)
    {
        if (gear.Kind.Weapon is not null) yield return ("Hold", () => TacticsHandwork.Equip(_soldier, gear));
        if (gear.Kind.Armour is not null) yield return ("Wear", () => TacticsHandwork.Equip(_soldier, gear));
        if (gear.Kind.Remedy is not null) yield return ("Use", () => _play.Handwork.Swallow(_soldier, gear));
        if (Theirs is { } theirs) yield return ("Put in", () => Give(theirs, gear));
        else yield return ("Drop", () => _play.Drop(_soldier, gear));
    }

    private string Told(TacticsGear gear) => $"{_nameOf(gear.Kind.Name)}{(gear.Count > 1 ? $" x{gear.Count}" : "")}{(gear.Kind.Weapon is { Calibre.Length: > 0 } gun ? $" {gear.Left}/{gun.Magazine}" : "")}";

    private void Give(List<TacticsGear> to, TacticsGear gear)
    {
        _soldier.Pack.Remove(gear);
        to.Add(gear);
    }

    private void TakeAll()
    {
        foreach (var gear in Theirs!.ToArray())
            if (!_play.Handwork.Take(_soldier, Theirs!, gear)) return;
    }

    private void Do(Action use)
    {
        use();
        Fill();
    }
}
