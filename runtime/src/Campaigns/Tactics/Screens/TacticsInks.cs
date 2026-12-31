using Godot;

namespace OpenNV.Runtime.Campaigns.Tactics.Screens;

/// <summary>The colours the interface writes in. Green and white stand in its style file, the others are those of the films the game shows of itself.</summary>
internal static class TacticsInks
{
    /// <summary>On screens: what is said, logged and explained.</summary>
    internal static readonly Color Screen = Color.Color8(60, 248, 0);
    /// <summary>On plates and beside things.</summary>
    internal static readonly Color Plate = Color.Color8(224, 198, 84);
    /// <summary>What stands on the keys of a keypad.</summary>
    internal static readonly Color Key = Color.Color8(186, 164, 70);
    /// <summary>The names on the tabs of the squad.</summary>
    internal static readonly Color Name = Color.Color8(250, 249, 181);
    internal static readonly Color Warning = Color.Color8(252, 252, 84);
    /// <summary>Under the mouse, beside people.</summary>
    internal static readonly Color Label = Color.Color8(136, 188, 84);
    /// <summary>The yellow of the style file, for remarks on the map.</summary>
    internal static readonly Color Mark = Color.Color8(196, 160, 40);
    internal static readonly Color Goal = Color.Color8(252, 60, 24);
    internal static readonly Color Start = Color.Color8(0, 252, 0);
    /// <summary>On paper.</summary>
    internal static readonly Color Pen = Colors.Black;
    internal static readonly Color Hurt = Color.Color8(252, 40, 24);
}
