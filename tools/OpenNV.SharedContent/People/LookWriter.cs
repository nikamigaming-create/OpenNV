using System.Runtime.InteropServices;
using System.Text;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.SharedContent;
using OpenNV.SharedContent.Models;

namespace OpenNV.SharedContent.People;

/// <summary>Says in numbers and names what the running game would build a body of.</summary>
internal sealed class LookWriter(FalloutPluginStack records, SharedPart part)
{
    internal HumanLook Human(ClassicDressed dressed)
    {
        var appearance = dressed.Appearance;
        return new(appearance.Female, Form(appearance.Race), Form(dressed.Face), Convert.ToHexStringLower(appearance.HairColorBytes.AsSpan(0, 3)),
            [.. appearance.EquippedArmor.Select(garment => Clothes(appearance, garment))],
            [.. appearance.Models.Select(piece => new BodyPart(piece.Role, piece.ModelPath!, Form(piece.Source), piece.TexturePath))],
            // The head of a member of the crowd is the donor's own.
            dressed.Person is null ? null : Numbers(appearance.FaceGen),
            appearance.Hair is { } hair ? Form(hair) : null,
            appearance.HairLengthBytes is { Length: sizeof(float) } length ? BitConverter.ToSingle(length) : null,
            appearance.Eyes is { } eyes ? Form(eyes) : null,
            dressed.Ours.Length > 0 ? [.. dressed.Ours.Select(Outfit)] : null,
            dressed.Palette);
    }

    internal CreatureLook Creature(ClassicPersonBody body) => new(CreatureModel(body.Model), body.Parts,
        body.Ours is { } ours ? Outfit(ours) : null, body.Without, body.Hide);

    /// <summary>The path of a creature's model: our own in the export, or the one in the owned game.</summary>
    internal string CreatureModel(string name) => OurModels.IsOurs(name) ? part.Model($"creatures/{OurModels.Name(name)}") : name;

    private OwnOutfit Outfit(ClassicOwnOutfit outfit) => new(part.Model($"people/{outfit.File}"), outfit.Pieces, outfit.Hides, outfit.Dye);

    private Garment Clothes(FalloutNpcAppearance appearance, FalloutFormKey garment)
    {
        var armour = appearance.Armor.Single(row => row.Source == garment);
        return new(Form(garment), [.. armour.Addons.Prepend(armour.Model).Select(piece => piece.ModelPath).OfType<string>()]);
    }

    private StageForm Form(FalloutFormKey key) => new(key.OwnerPlugin, $"{key.ObjectId:x6}", EditorId(records.GetEffective(key)));

    private static string? EditorId(FalloutPluginRecord record) => record.ReadSubrecords().FirstOrDefault(row => row.Signature == "EDID").Data is { Length: > 0 } name
        ? Encoding.ASCII.GetString(name.Span).TrimEnd('\0') : null;

    private static FaceNumbers Numbers(FalloutNpcFaceGen face) => new(Floats(face.SymmetricGeometry), Floats(face.AsymmetricGeometry), Floats(face.SymmetricTexture));

    private static float[] Floats(byte[] bytes) => MemoryMarshal.Cast<byte, float>(bytes).ToArray();
}
