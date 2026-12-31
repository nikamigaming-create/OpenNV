using System.Security.Cryptography;
using System.Text;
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

    private static readonly Dictionary<string, float> Wasted = new()
    {
        ["FaceHeavy"] = -6,
        ["FaceGaunt"] = 7,
        ["CheeksHollow"] = 7,
        ["CheekbonesStrong"] = 5,
        ["LipsFull"] = -1,
        ["EyesLarge"] = -2,
        ["NoseLong"] = -4,
    };

    /// <summary>
    /// How many tenths of the owned head's own colouring to take away, red, orange and blue alike. How dark the skin is stays.
    /// </summary>
    private const string Even = "SkinEven";

    internal static bool Knows(string word) => word == Even || Words.ContainsKey(word);

    /// <summary>
    /// A face nobody else has. The number decides every bone of it, so that nothing is left of whoever the head was borrowed from,
    /// and the same number always gives the same face. Colour and age of the skin stay. A ghoul is wasted besides: no flesh on the skull.
    /// </summary>
    internal static IReadOnlyDictionary<string, float> Invented(string who, bool ghoul = false)
    {
        const float ordinary = 1.9f, most = 4.2f;
        var dice = new Random(BitConverter.ToInt32(SHA256.HashData(Encoding.UTF8.GetBytes(who))));
        return Words.Where(row => row.Value.Group == Bones).Select(row => row.Key).Order(StringComparer.Ordinal).ToDictionary(word => word, word =>
        {
            // Most features are ordinary and a few are strong, as in any crowd.
            var chance = Math.Sqrt(-2 * Math.Log(1 - dice.NextDouble())) * Math.Cos(Math.Tau * dice.NextDouble());
            var usual = ghoul ? Wasted.GetValueOrDefault(word) : 0;
            return usual + Math.Clamp((float)chance * ordinary, -most, most) * (usual == 0 ? 1 : .4f);
        });
    }

    internal FalloutNpcFaceGen Move(FalloutNpcFaceGen face, FalloutNpcFaceGen race, int? years, IReadOnlyDictionary<string, float> features)
    {
        var bones = face.SymmetricGeometry;
        var skin = face.SymmetricTexture;
        if (years is { } age)
        {
            bones = FalloutFaceGenControls.SetAttribute(bones, race.SymmetricGeometry, AgeAxes(0), 0, age);
            skin = FalloutFaceGenControls.SetAttribute(skin, race.SymmetricTexture, AgeAxes(1), 0, age);
        }
        if (features.TryGetValue(Even, out var tenths)) skin = Evened(skin, race.SymmetricTexture, tenths);
        foreach (var (word, amount) in features)
        {
            if (word == Even) continue;
            var (group, index, sign) = Words[word];
            var axis = sliders.Controls[group][index].Axis;
            if (group == Bones) bones = FalloutFaceGenControls.SetControl(bones, race.SymmetricGeometry, axis, sign * amount);
            else skin = FalloutFaceGenControls.SetControl(skin, race.SymmetricTexture, axis, sign * amount);
        }
        return face with { SymmetricGeometry = bones, SymmetricTexture = skin };
    }

    private byte[] Evened(byte[] skin, byte[] race, float tenths)
    {
        var (group, index, _) = Words["SkinLight"];
        var shade = sliders.Controls[group][index].Axis;
        var dark = FalloutFaceGenControls.Project(skin, race, shade);
        return FalloutFaceGenControls.SetControl(FalloutFaceGenControls.Soften(skin, race, shade.Length, 1 - tenths / 10), race, shade, dark);
    }

    private FalloutCtlAffineAxis[] AgeAxes(int domain) => [sliders.AffineAxes[0][0][domain], sliders.AffineAxes[0][1][domain]];
}
