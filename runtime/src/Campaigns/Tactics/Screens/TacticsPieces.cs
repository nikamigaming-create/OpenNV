using Godot;
using OpenNV.Runtime.Campaigns.Tactics.Content;

namespace OpenNV.Runtime.Campaigns.Tactics.Screens;

/// <summary>Makes what every screen consists of: pictures, buttons and words, in the language of the installed game.</summary>
internal sealed class TacticsPieces(TacticsArt art, TacticsClicks clicks, TacticsGameTexts texts)
{
    // The same plate never lies beside itself.
    private const int Plates = 11;
    private int _plates;

    internal TacticsArt Art => art;
    internal TacticsClicks Clicks => clicks;

    /// <summary>What the interface writes on itself.</summary>
    internal string Text(string key) => texts["gui_text"][key] ?? key;

    /// <summary>How the interface explains itself.</summary>
    internal string Help(string key) => texts["help_text"][key] ?? key;

    internal string Text(string file, string key) => texts[file][key] ?? key;

    /// <summary>The texts have a sign like %s or %d wherever something is to be filled in.</summary>
    internal static string Filled(string text, params object[] values)
    {
        foreach (var value in values)
        {
            var at = text.IndexOf('%');
            text = text[..at] + value + text[(at + 2)..];
        }
        return text;
    }

    internal TextureRect Picture(string name, float left, float top)
    {
        var picture = art.Picture(name);
        // What is painted there keeps the mouse from the world behind it.
        return new() { Texture = picture, Position = new(left, top), Size = picture.GetSize(), MouseFilter = Control.MouseFilterEnum.Stop };
    }

    /// <param name="name">The name of its two pictures without their endings for up and down.</param>
    /// <param name="sound">Which kind of click it makes.</param>
    internal TacticsButton Button(string name, float left, float top, string sound, Action pressed, params TacticsLabel[] labels)
    {
        var up = art.Picture($"btn/{name}_up");
        return Wire(new(up, art.Picture($"btn/{name}_dn"), up.GetSize()) { Position = new(left, top), Labels = labels }, sound, pressed);
    }

    /// <summary>One of two or more buttons of which one is always down.</summary>
    internal TacticsButton Switch(string name, float left, float top, string sound, Action pressed)
    {
        var button = Button(name, left, top, sound, pressed);
        button.ToggleMode = true;
        return button;
    }

    /// <summary>A narrow plate with a red knob and a word beside it.</summary>
    /// <param name="size">Small or med, by the width of the plate.</param>
    internal TacticsButton Knob(string size, float left, float top, string word, Action pressed) =>
        Knob(size, left, top, new(art.Type(TacticsFace.Medium), word, new(32, 2), TacticsInks.Plate), "SmallRed", pressed);

    internal TacticsButton BigKnob(float left, float top, string word, Action pressed) =>
        Knob("big", left, top, new(art.Type(TacticsFace.Large), word, new(50, 6), TacticsInks.Plate), "BigRed", pressed);

    private TacticsButton Knob(string size, float left, float top, TacticsLabel label, string sound, Action pressed)
    {
        var plate = art.Picture($"btn/{size}/{_plates++ % Plates}");
        return Wire(new(art.Picture($"btn/{size}/up"), art.Picture($"btn/{size}/dn"), plate.GetSize()) { Plate = plate, Position = new(left, top), Labels = [label] }, sound, pressed);
    }

    private TacticsButton Wire(TacticsButton button, string sound, Action pressed)
    {
        button.Pressed += () =>
        {
            clicks.Click(sound);
            pressed();
        };
        return button;
    }
}
