using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.SharedContent;
using OpenNV.SharedContent.Models;

namespace OpenNV.SharedContent.People;

/// <summary>What it takes to dress people for one part: the running game's rule, our recipe, the owned clothes, and this computer's own faces if there are any.</summary>
internal sealed class PeopleStage
{
    internal PeopleStage(ExportJob job, SharedPart part)
    {
        var (files, records) = job.OpenStage(part);
        var recipe = ClassicHumanRecipe.Read(part.ReadRepository(job.Repository, "runtime/" + ClassicHumanRecipe.Path));
        Dressing = new(files, records, recipe, LocalFaces(job, part));
        Writer = new(records, part);
        Pieces = new(part, files);
    }

    internal ClassicDressing Dressing { get; }

    internal LookWriter Writer { get; }

    internal PropPieces Pieces { get; }

    private static ClassicLocalFaces? LocalFaces(ExportJob job, SharedPart part)
    {
        part.MadeFrom(SharedStore.Overlay, ClassicLocalFaces.FileName, job.Hashes.Of(SharedStore.Overlay, ClassicLocalFaces.FileName));
        return job.Request.LocalFaces is { } file ? ClassicLocalFaces.Read(File.ReadAllBytes(file)) : null;
    }
}
