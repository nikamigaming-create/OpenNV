using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.FaceGen;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>
/// Moves an owned head to somebody else's by hand-set sliders. The sliders themselves are read from the owned game;
/// 0 is an ordinary face, five steps either way a strong feature and ten nearly a caricature.
/// </summary>
internal sealed class ClassicFaceShape(FalloutCtlFile sliders)
{
    private const int Bones = 0, Skin = 2;
    /// <summary>Our word for a slider, where the owned file keeps it, and whether more of the word is its upper end.</summary>
    private static readonly Dictionary<string, (int Group, int Index, int Sign)> Words = new()
    {
        ["BrowHigh"] = (Bones, 0, -1),
        ["CheekbonesHigh"] = (Bones, 3, 1),
        ["CheekbonesStrong"] = (Bones, 4, 1),
        ["CheeksHollow"] = (Bones, 7, 1),
        ["ChinForward"] = (Bones, 10, 1),
        ["ChinLarge"] = (Bones, 12, 1),
        ["ChinWide"] = (Bones, 14, -1),
        ["EyesLarge"] = (Bones, 16, 1),
        ["EyesApart"] = (Bones, 18, 1),
        ["FaceHeavy"] = (Bones, 21, -1),
        ["FaceGaunt"] = (Bones, 22, 1),
        ["FaceWide"] = (Bones, 23, 1),
        ["ForeheadLarge"] = (Bones, 24, 1),
        ["JawForward"] = (Bones, 27, 1),
        ["JawWide"] = (Bones, 28, -1),
        ["MouthSad"] = (Bones, 32, 1),
        ["LipsFull"] = (Bones, 34, 1),
        ["NoseBridgeLow"] = (Bones, 41, 1),
        ["NoseBridgeLong"] = (Bones, 42, 1),
        ["NostrilsLarge"] = (Bones, 46, 1),
        ["NoseLong"] = (Bones, 53, 1),
        ["NoseUp"] = (Bones, 54, 1),
        ["Stubble"] = (Skin, 1, 1),
        ["SkinLight"] = (Skin, 29, 1),
        ["CheekLines"] = (Skin, 25, 1),
        ["Ruddy"] = (Skin, 32, -1),
    };

    internal static bool Knows(string word) => Words.ContainsKey(word);

    internal FalloutNpcFaceGen Move(FalloutNpcFaceGen face, FalloutNpcFaceGen race, int? years, IReadOnlyDictionary<string, float> features)
    {
        var bones = face.SymmetricGeometry; var skin = face.SymmetricTexture;
        if (years is { } age)
        {
            bones = FalloutFaceGenControls.SetAttribute(bones, race.SymmetricGeometry, AgeAxes(0), 0, age);
            skin = FalloutFaceGenControls.SetAttribute(skin, race.SymmetricTexture, AgeAxes(1), 0, age);
        }
        foreach (var (word, amount) in features)
        {
            var (group, index, sign) = Words[word]; var axis = sliders.Controls[group][index].Axis;
            if (group == Bones) bones = FalloutFaceGenControls.SetControl(bones, race.SymmetricGeometry, axis, sign * amount);
            else skin = FalloutFaceGenControls.SetControl(skin, race.SymmetricTexture, axis, sign * amount);
        }
        return face with { SymmetricGeometry = bones, SymmetricTexture = skin };
    }

    private FalloutCtlAffineAxis[] AgeAxes(int domain) => [sliders.AffineAxes[0][0][domain], sliders.AffineAxes[0][1][domain]];
}
