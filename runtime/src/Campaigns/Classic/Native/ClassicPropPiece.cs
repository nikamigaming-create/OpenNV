using System.Globalization;
using Godot;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>
/// One model of a prop that is put together from several. A prop is spelled as model paths joined by "+", each optionally followed
/// by "@x,y,z,turn,scale,pitch,roll" in metres and degrees. "own:name" is a model of ours, "body:outfit:face:pose" a person of the
/// later game frozen in a pose, and any other the path of a model of the owned games.
/// </summary>
internal sealed record ClassicPropPiece(string Model, Vector3 Position, Vector3 Degrees, float Scale)
{
    private const string PosedBody = "body:";

    /// <summary>The frozen person, where the piece is one.</summary>
    internal ClassicPosedPerson? Body => Model.StartsWith(PosedBody, StringComparison.Ordinal) ? ClassicPosedPerson.Parse(Model[PosedBody.Length..]) : null;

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

/// <summary>What a frozen person wears, who lends the face (the hexadecimal number of their record), and the name of the pose.</summary>
internal sealed record ClassicPosedPerson(string Outfit, string Face, string Pose)
{
    internal static ClassicPosedPerson Parse(string text) => text.Split(':') is [var outfit, var face, var pose]
        ? new(outfit, face, pose) : throw new InvalidDataException("Unknown body: " + text);
}
