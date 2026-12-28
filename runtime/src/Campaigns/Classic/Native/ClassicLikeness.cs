using System.Runtime.InteropServices;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.FaceGen;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>Gives a described person their own head and clothes out of the owned game.</summary>
internal sealed class ClassicLikeness(RuntimeLiveContentSource source, FalloutPluginStack records, ClassicLocalFaces? localFaces = null)
{
    private const string Owner = "FalloutNV.esm";
    private readonly Lazy<ClassicFaceShape> _shape = new(() => source.TryRead("facegen/si.ctl", null, out var bytes, out _)
        ? new(FalloutCtlFile.Read(bytes)) : throw new FileNotFoundException("Faces need the owned facegen/si.ctl."));

    /// <summary>Whose head they start from.</summary>
    internal FalloutFormKey Donor(ClassicPerson person) => new(Owner, localFaces?.Of(person)?.Donor ?? person.Face
        ?? throw new InvalidDataException($"{person.Script} has no face."));

    /// <summary>The person dressed in what they wear, and in what else they have on.</summary>
    internal FalloutNpcAppearance Resolve(ClassicPerson person, IReadOnlyList<FalloutFormKey> clothes)
    {
        var donor = FalloutNpcAppearanceResolver.Resolve(records, Donor(person), equippedArmor: []);
        if (donor.Female != person.Female) throw new InvalidDataException($"The face of {person.Script} is of the other sex.");
        // Brows belong to the face, a beard to the person.
        var brows = donor.Models.Where(part => part.Role == "head-addon").Select(part => part.Source)
            .Where(part => FalloutDialogueTopic.Text(records.GetEffective(part).ReadSubrecords().First(row => row.Signature == "EDID").Data.Span).StartsWith("Eyebrow", StringComparison.OrdinalIgnoreCase));
        return FalloutNpcAppearanceResolver.Resolve(records, donor.Npc, equippedArmor: clothes, appearanceState: new(person.Female, donor.Race,
            person.Hair is { } hair ? Named("HAIR", hair) : null, person.Eyes is { } eyes ? Named("EYES", eyes) : donor.Eyes,
            Head(person, donor),
            person.HairColor is { } dye ? [.. Convert.FromHexString(dye), 0] : donor.HairColorBytes, donor.HairLengthBytes,
            [.. brows, .. (person.Beard ?? []).Select(part => Named("HDPT", part))], HairOverridden: true));
    }

    /// <summary>The donor's head moved by our words, or the head somebody fitted on this computer.</summary>
    private FalloutNpcFaceGen Head(ClassicPerson person, FalloutNpcAppearance donor) => localFaces?.Of(person) is { } fitted
        ? donor.FaceGen with { SymmetricGeometry = Bytes(fitted.Even), AsymmetricGeometry = Bytes(fitted.Uneven) }
        : _shape.Value.Move(donor.FaceGen, donor.RaceFaceGen, person.Years, person.Features ?? ClassicFaceShape.Invented(person.Identity, Ghoul(donor)));

    /// <summary>Somebody of the crowd: the borrowed head with bones of its own. One borrowed head always becomes the same person.</summary>
    internal FalloutNpcAppearance Stranger(FalloutNpcAppearance donor) => donor with
    {
        FaceGen = _shape.Value.Move(donor.FaceGen, donor.RaceFaceGen, years: null, ClassicFaceShape.Invented(donor.Npc.ToString(), Ghoul(donor)))
    };

    private bool Ghoul(FalloutNpcAppearance donor) => FalloutDialogueTopic.Text(records.GetEffective(donor.Race).ReadSubrecords().First(row => row.Signature == "EDID").Data.Span).Contains("Ghoul", StringComparison.OrdinalIgnoreCase);

    private static byte[] Bytes(float[] numbers) => MemoryMarshal.AsBytes(numbers.AsSpan()).ToArray();

    private FalloutFormKey Named(string signature, string name) => FalloutDialogueTopic.Find(records, signature, name).FormKey;
}
