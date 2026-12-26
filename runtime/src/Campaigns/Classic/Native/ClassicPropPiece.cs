using System.Globalization;
using Godot;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>
/// One model of a prop that is put together from several. A prop is spelled as model paths joined by "+", each optionally followed
/// by "@x,y,z,turn,scale,pitch,roll" in metres and degrees.
/// </summary>
internal sealed record ClassicPropPiece(string Model, Vector3 Position, Vector3 Degrees, float Scale)
{
    /// <summary>A prop that starts with "=" is several things laid out about the picture's own hex, and stays where it was laid. Any other stands around its own middle.</summary>
    internal static bool IsLaidOut(string prop) => prop.StartsWith('=');

    internal static ClassicPropPiece[] Parse(string prop) => [.. prop.TrimStart('=').Split('+', StringSplitOptions.TrimEntries).Select(ParseOne)];

    private static ClassicPropPiece ParseOne(string piece)
    {
        var at = piece.IndexOf('@');
        var numbers = at < 0 ? [] : piece[(at + 1)..].Split(',').Select(number => float.Parse(number, CultureInfo.InvariantCulture)).ToArray();
        float Number(int index, float other = 0) => index < numbers.Length ? numbers[index] : other;
        return new(at < 0 ? piece : piece[..at], new(Number(0), Number(1), Number(2)), new(Number(5), Number(3), Number(6)), Number(4, 1));
    }
}
