using System.Text.Json;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.SharedContent;

namespace OpenNV.SharedContent.People;

/// <summary>
/// The cast T4WVR kept before it read this export. Some of its heads were fitted to the original portraits. Only those are read
/// here, and they become local faces: a file for one computer, never for this repository.
/// </summary>
internal sealed record FittedCast(FittedPerson[] People)
{
    internal static ClassicLocalFaceList ToLocalFaces(byte[] cast)
    {
        var read = JsonSerializer.Deserialize<FittedCast>(cast) ?? throw new InvalidDataException("The older cast is empty.");
        return new(ClassicLocalFaces.Schema, [.. read.People.Where(person => person.Shape is not null).Select(person =>
            new ClassicLocalFace(SharedIdentity.Person(person.Campaign, person.Script), person.FaceDonor, person.Shape!.Even, person.Shape.Uneven))]);
    }
}

internal sealed record FittedPerson(string Campaign, string Script, uint FaceDonor, FittedShape? Shape = null);

internal sealed record FittedShape(float[] Even, float[] Uneven);
