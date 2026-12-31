using Godot;

namespace OpenNV.Runtime.Campaigns.Classic.Films;

internal static class ClassicSkip
{
    /// <summary>Whether the player wants no more of what fills the screen: any key, or the left mouse button.</summary>
    internal static bool Wanted(InputEvent input) =>
        input is InputEventKey { Pressed: true, Echo: false } or InputEventMouseButton { Pressed: true, ButtonIndex: MouseButton.Left };
}
