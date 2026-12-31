using System.Text.Json;
using System.Text.Json.Serialization;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>
/// A head somebody fitted on their own computer, to an original portrait for instance. Person is their identity in the
/// shared content. Donor is the owned person who gives race, eyes and complexion. Even and Uneven are the 50 and 30 numbers that shape
/// a head, on top of those of the race.
/// </summary>
internal sealed record ClassicLocalFace(string Person, uint Donor, float[] Even, float[] Uneven);

[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
internal sealed record ClassicLocalFaceList(string Schema, ClassicLocalFace[] Faces);

/// <summary>
/// Heads that replace those of the cast on this computer alone. Numbers fitted to pictures of the owned games are made from those
/// games, so they stay outside the repository and outside every package.
/// </summary>
internal sealed class ClassicLocalFaces
{
    internal const string Schema = "opennv-local-faces/v1", FileName = "classic-local-faces.json";
    internal const int EvenCount = 50, UnevenCount = 30;

    private readonly Dictionary<string, ClassicLocalFace> _faces;

    private ClassicLocalFaces(ClassicLocalFaceList list)
    {
        if (list.Schema != Schema) throw new InvalidDataException("Unsupported local faces.");
        if (list.Faces.FirstOrDefault(face => face.Even.Length != EvenCount || face.Uneven.Length != UnevenCount) is { } wrong)
            throw new InvalidDataException($"The local face of {wrong.Person} does not have {EvenCount} even and {UnevenCount} uneven numbers.");
        _faces = list.Faces.ToDictionary(face => face.Person);
        var strangers = _faces.Keys.Except(ClassicPeople.Known.Select(person => person.Identity)).ToArray();
        if (strangers.Length > 0) throw new InvalidDataException($"There are local faces for people the cast does not know: {string.Join(", ", strangers)}.");
    }

    internal static ClassicLocalFaces Read(ReadOnlySpan<byte> bytes) =>
        new(JsonSerializer.Deserialize<ClassicLocalFaceList>(bytes) ?? throw new InvalidDataException("The local faces are empty."));

    internal static ClassicLocalFaces? ReadIfPresent(string path) => File.Exists(path) ? Read(File.ReadAllBytes(path)) : null;

    internal ClassicLocalFace? Of(ClassicPerson person) => _faces.GetValueOrDefault(person.Identity);
}
