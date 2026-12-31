namespace OpenNV.Runtime.Formats.Tactics;

/// <summary>
/// The one direction the game is painted from: 30 degrees down and halfway between the X and the Z axis. Because it never
/// changes, every dot of a tile's picture belongs to one spot on the three sides of its box that look towards the camera.
/// </summary>
internal static class TacticsCamera
{
    internal const float Across = 6, Along = 3;
    // The tile's side seen across is 6 times the root of 2 dots long. Standing upright, it is seen shortened by cos 30.
    internal const float Up = 7.3484692f;

    /// <summary>The dot, right and down from the nearest lower corner, at which a spot so far from that corner is painted.</summary>
    internal static (float Right, float Down) Dot(float x, float y, float z) => ((x - z) * Across, -(x + z) * Along - y * Up);
}
