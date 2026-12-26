using Godot;
using OpenNV.Runtime.Campaigns.Fallout1;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>
/// A building of which the original only drew the front: behind it everything was painted black, since nobody could ever look there. In
/// a land one can walk around in, the rest of it has to stand as well. It takes its walls from the front it already has.
/// </summary>
internal sealed record ClassicFinishedHall(string Map, int Level, string Cover, string Front, int FirstRow, int LastRow, int FirstColumn, int LastColumn, int Doorway)
{
    private static readonly ClassicFinishedHall[] All =
    [
        // Gecko's power plant, of which the settlement only sees the long wall with the letters on it.
        new("gecksetl", 0, "bld", "dv10", 29, 57, 14, 25, 43)
    ];

    internal static ClassicFinishedHall? Of(string map, int level) =>
        All.FirstOrDefault(hall => hall.Level == level && hall.Map.Equals(Path.GetFileNameWithoutExtension(map.TrimEnd('\0')), StringComparison.OrdinalIgnoreCase));

    internal bool Holds(int square) => square / 100 >= FirstRow && square / 100 <= LastRow && square % 100 >= FirstColumn && square % 100 <= LastColumn;
    /// <summary>What nobody walks into. The first few steps behind the front belong to its doorway.</summary>
    internal bool Shut(int square) => Holds(square) && (square % 100 <= LastColumn - 3 || Math.Abs(square / 100 - Doorway) > 2);
    internal bool Covers(string art) => Path.GetFileName(art).StartsWith(Cover, StringComparison.OrdinalIgnoreCase);
    internal IEnumerable<int> Squares => Enumerable.Range(FirstRow, LastRow - FirstRow + 1).SelectMany(row => Enumerable.Range(FirstColumn, LastColumn - FirstColumn + 1).Select(column => row * 100 + column));

    /// <summary>The ground it stands on, from above.</summary>
    internal (float X0, float X1, float Z0, float Z1) Box
    {
        get
        {
            var (a, b) = (Fo1HexMath.FloorPatchCenter(FirstRow * 100 + LastColumn), Fo1HexMath.FloorPatchCenter(LastRow * 100 + FirstColumn));
            return (a.X - MathF.Sqrt(3) / 2, b.X + MathF.Sqrt(3) / 2, a.Z - 1, b.Z + 1);
        }
    }
}
