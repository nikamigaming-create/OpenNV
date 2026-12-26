using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.SharedContent;
using OpenNV.SharedContent.Models;

namespace OpenNV.SharedContent.Creatures;

/// <summary>For every picture of a creature the body the running game gives it, how it moves, speaks and lives.</summary>
internal sealed class CreatureCatalogWriter
{
    private const int SeenFromTheSide = 1;
    private const string SmallestPose = "aa";

    private readonly ExportJob _job;
    private readonly SharedPart _part;
    private readonly ClassicMapCatalog _catalog;
    private readonly RuntimeLiveContentSource _stage;
    private readonly ClassicCreatureRecipe _bodies;
    private readonly ClassicHumanRecipe _people;
    private readonly ClassicWildlifeRecipe _wild;
    private readonly HashSet<string> _pictures;
    private readonly byte[] _palette;
    private readonly float _pixelsPerMetre;

    internal CreatureCatalogWriter(ExportJob job, SharedPart part)
    {
        (_job, _part) = (job, part);
        _catalog = job.OpenGame(part);
        _stage = job.OpenStage(part).Files;
        byte[] Ours(string path) => part.ReadRepository(job.Repository, "runtime/" + path);
        _bodies = ClassicCreatureRecipe.Read(Ours(ClassicCreatureRecipe.Path));
        _people = ClassicHumanRecipe.Read(Ours(ClassicHumanRecipe.Path));
        _wild = ClassicWildlifeRecipe.Read(Ours(ClassicWildlifeRecipe.Path));
        _pixelsPerMetre = ClassicBlockoutPolicy.Read(Ours(ClassicBlockoutPolicy.Path)).PixelsPerMeter;
        _palette = _catalog.Read("color.pal", out _);
        _pictures = [.. Fallout1NativeLists.Read(_catalog.Read("art/critters/critters.lst", out _)).Select(line => line.Split(',')[0].Trim().ToLowerInvariant())];
    }

    internal CreatureCatalog Write()
    {
        var creatures = new List<Creature>();
        foreach (var art in _pictures.Order(StringComparer.Ordinal))
        {
            if (_bodies.Binding(art + SmallestPose) is { } binding) creatures.Add(Describe(art, binding));
            else if (_people.Binding(art + SmallestPose) is null)
                _part.Unsupported(SharedIdentity.Creature(_job.Game, art), "There is no 3D body for this picture; the game shapes one from it.");
        }
        return new([.. creatures], _job.Game == "fallout-1" ? [.. _wild.FirstGame.Select(Describe)] : null);
    }

    private Creature Describe(string art, ClassicCreatureBinding binding) => new(
        SharedIdentity.Creature(_job.Game, art), art,
        binding.IsOwn ? _part.Model($"creatures/{binding.OwnName}") : Owned(binding.Model),
        binding.Skeleton.Length > 0 ? OwnedClips(binding) : OwnClips(binding.OwnName, SharedIdentity.Creature(_job.Game, art)),
        binding.Scale > 0 ? new(binding.Scale) : SizeOfPicture(art),
        binding.Skeleton.Length > 0 ? Owned(binding.Skeleton) : null,
        binding.Parts is { } parts ? [.. parts.Select(Owned)] : null,
        binding.Held is { } held ? [.. held.OrderBy(row => row.Key).Select(row => new ArmedStance(row.Key, Owned(row.Value[0]), Owned(row.Value[1])))] : null,
        binding.Held is null ? null : binding.WeaponScale,
        binding.Speech is { } speech ? Mouth(speech) : null,
        _wild.Beasts.FirstOrDefault(beast => beast.Art.Equals(art, StringComparison.OrdinalIgnoreCase)) is { } beast ? Habits(beast) : null);

    private CreatureClip[] OwnedClips(ClassicCreatureBinding binding) => [.. binding.Animations.Select(clip =>
    {
        var file = FalloutNifFile.Read(Read(clip.Value));
        var sequences = file.Roots.Select(file.ReadObject).OfType<FalloutNifControllerSequence>().ToArray();
        var sequence = sequences[ClassicOwnedCreatures.SelectSequence([.. sequences.Select(row => row.Name)], binding.SequenceNames?.GetValueOrDefault(clip.Key), clip.Value)];
        int[] animations = [.. binding.SourceAnimations.Where(row => row.Value == clip.Key).Select(row => row.Key).Order()];
        return new CreatureClip(sequence.Name, animations, sequence.StopTime - sequence.StartTime, clip.Value);
    })];

    private CreatureClip[] OwnClips(string model, string user)
    {
        const int animations = 48;
        var made = AuthoredModel.Read($"creatures/{model}.glb", user, _job, _part);
        var used = Enumerable.Range(0, animations).ToLookup(ClassicCreatureBody.OwnClip);
        return [.. made.Clips.Select(clip => new CreatureClip(clip.Name, [.. used[clip.Name]], clip.Seconds))];
    }

    private CreatureSize SizeOfPicture(string art)
    {
        var frame = Fallout1NativeFrmReader.ReadFrame(_catalog.Read($"art/critters/{art}{SmallestPose}.frm", out _), SeenFromTheSide, 0);
        var shown = ClassicDrawnProps.Unshadowed(ClassicArtCache.Colours(frame, _palette), frame);
        var pixels = Enumerable.Range(0, shown.Length).Where(index => shown[index]).ToArray();
        var width = pixels.Max(index => index % frame.Width) - pixels.Min(index => index % frame.Width) + 1;
        var height = pixels[^1] / frame.Width - pixels[0] / frame.Width + 1;
        return new(Scale: null, width, height, Row(ClassicSceneryPlacement.ScreenX), Row(ClassicSceneryPlacement.ScreenY(_pixelsPerMetre)));
    }

    private static CreatureMouth Mouth(ClassicCreatureSpeech speech) => new(speech.Heads, speech.Rooted, speech.Jaws is null ? null : [.. speech.Jaws.Select(jaw =>
    {
        var turn = new Vector3(jaw.Open[0], jaw.Open[1], jaw.Open[2]);
        return new Jaw(jaw.Bone, Row(turn.Normalized()), Mathf.DegToRad(turn.Length()));
    })]);

    private CreatureHabits Habits(ClassicBeast beast) => new(beast.Walk, beast.Run, beast.Girth, beast.Timid,
        beast.Hunts is null ? null : [.. beast.Hunts.Where(_pictures.Contains).Select(prey => SharedIdentity.Creature(_job.Game, prey))]);

    private WildPack Describe(ClassicPackRecipe pack) => new(pack.Zones, SharedIdentity.Critter(_job.Game, pack.Critter), pack.Least, pack.Most, pack.Chance);

    private string Owned(string path)
    {
        Read(path);
        return path;
    }

    private byte[] Read(string path) => _stage.TryRead(path, null, out var bytes, out _) ? bytes : throw new FileNotFoundException($"The owned New Vegas has no {path}.");

    private static float[] Row(Vector3 place) => [place.X, place.Y, place.Z];
}
