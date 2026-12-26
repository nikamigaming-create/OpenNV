using Godot;
using OpenNV.Runtime.SharedContent;
using OpenNV.Runtime.Tools.SharedContent;

namespace OpenNV.SharedContent.Samples;

/// <summary>
/// A film that no game has: somebody bends an arm in the light of a flame, and halfway through the picture cuts to the other
/// side. Its motion is known exactly, so a reader can be held against it.
/// </summary>
internal sealed class SampleFilm : IContentModule
{
    internal const string Title = "sample";
    internal const float Seconds = 2, Cut = 1.01f;
    internal static readonly FilmBounds Bounds = new(Metres: .0005f, Turn: .0005f, Share: .002f);
    private const float BeforeCut = Cut - .0005f;

    public string Name => FilmParts.Module;

    public int Version => new FilmModule().Version;

    public IReadOnlyList<string> Parts(ExportJob job) => [Title];

    internal static Transform3D Eye(float at) => at < Cut
        ? new(Basis.Identity, new(.3f * at, 1.6f, 3))
        : new(new Basis(Vector3.Up, Mathf.Pi), new(0, 1.6f, -3 - .1f * at));

    internal static Transform3D Elbow(float at) => new(new Basis(Vector3.Right, .8f * Mathf.Sin(2 * at)), new(0, .3f, 0));

    internal static float Flame(float at) => 2 + .5f * Mathf.Sin(9 * at);

    public void Write(ExportJob job, IReadOnlyList<string> parts)
    {
        var part = job.Begin(this, Title);
        using (var numbers = part.Arrays(Title, SharedOrigin.Authored)) part.Document(Title, Film(numbers), SharedOrigin.Authored);
        part.Finish();
    }

    private static Film Film(SharedArrays numbers)
    {
        float[] samples = [.. Enumerable.Range(0, (int)(Seconds * 30)).Select(picture => picture / 30f).Concat([BeforeCut, Cut]).Order()];
        PlaceWatch still = new(), eye = new(), shoulder = new(), elbow = new();
        TrackLine angle = new(1), colour = new(3), energy = new(1), range = new(1), ambient = new(3), air = new(1, steps: true);
        for (var sample = 0; sample < samples.Length; sample++)
        {
            still.Add(sample, Transform3D.Identity);
            eye.Add(sample, Eye(samples[sample]));
            shoulder.Add(sample, new(Basis.Identity, new(0, 1.4f, 0)));
            elbow.Add(sample, Elbow(samples[sample]));
            angle.Add(sample, [.9f]);
            colour.Add(sample, [1, .6f, .3f]);
            energy.Add(sample, [Flame(samples[sample])]);
            range.Add(sample, [5]);
            ambient.Add(sample, [.05f, .05f, .08f]);
            air.Add(sample, [0]);
        }

        FilmNode Node(string name, PlaceWatch place, int? parent)
        {
            var (at, turn, size) = place.Write(numbers, Bounds);
            return new(name, at, turn, size, parent);
        }
        FilmBone Bone(string name, PlaceWatch place, int? parent)
        {
            var (at, turn, size) = place.WriteUnlessNone(numbers, Bounds);
            return new(name, parent, at, turn, size);
        }
        FilmNode[] nodes =
        [
            Node("Scene", still, null),
            Node("Camera", eye, 0) with { Camera = new(angle.Write(numbers, Bounds.Turn), Near: .05f, Far: 100) },
            Node("Body", still, 0) with { Body = new([Bone("shoulder", shoulder, null), Bone("elbow", elbow, 0)]), Plays = "player" },
            Node("Flame", still, 0) with { Light = new("lamp", Shadows: false, colour.Write(numbers, Bounds.Share), energy.Write(numbers, Bounds.Share), range.Write(numbers, Bounds.Metres), Fade: 1) },
        ];
        var scene = new SharedScene([], [], [], [], numbers.Add<float>([], SharedNumbers.PlaceLength), numbers.Add<float>([], SharedNumbers.ToneLength));
        return new(SharedIdentity.Film(Fixture.Game, Title), ["Nothing. It is a sample."], Seconds, numbers.Add<float>(samples), [Cut], new("art/cuts/sample.mve"), Bounds, nodes,
            [new(new(StringComparer.Ordinal) { ["ambient"] = ambient.Write(numbers, Bounds.Share) })], [], scene, air.Write(numbers, 0));
    }
}
