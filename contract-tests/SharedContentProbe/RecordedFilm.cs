using Godot;
using OpenNV.Runtime.Tools.SharedContent;
using OpenNV.SharedContent.Samples;

namespace OpenNV.SharedContentProbe;

/// <summary>Plays the fixture's film from its files alone and holds it against the motion it was made from.</summary>
internal static class RecordedFilm
{
    // Between two samples a thirtieth of a second apart the straight line leaves the curve by this much more.
    private const float BetweenSamples = .004f;

    internal static void Check()
    {
        var player = new FilmPlayer(KeptFiles.Fixture, SampleFilm.Title);
        var film = player.Film;
        var camera = Array.FindIndex(film.Nodes, node => node.Camera is not null);
        var body = Array.FindIndex(film.Nodes, node => node.Body is not null);
        var flame = Array.FindIndex(film.Nodes, node => node.Light is not null);
        var dice = new Random(4711);
        for (var time = 0; time < 1000; time++)
        {
            var at = dice.NextSingle() * (SampleFilm.Seconds - 1 / 30f);
            // Nobody has to know how the picture gets over a cut.
            if (Math.Abs(at - SampleFilm.Cut) < .001f) continue;
            var sample = player.Sample(at);
            Close(player.Place(camera, sample), SampleFilm.Eye(at), $"The camera at {at} s");
            Close(player.Bone(film.Nodes[body].Body!, 1, sample), new Transform3D(Basis.Identity, new(0, 1.4f, 0)) * SampleFilm.Elbow(at), $"The elbow at {at} s");
            var energy = player.Value(film.Nodes[flame].Light!.Energy, sample)[0];
            Expect.That(Math.Abs(energy - SampleFilm.Flame(at)) < SampleFilm.Bounds.Share + .01f, $"The flame at {at} s burns with {energy}.");
        }
        var still = film.Nodes[camera].Camera!.Angle;
        Expect.That(still.Keys.Count == 1, "What never changes should have one key.");
        Expect.That(film.Nodes[flame].Light!.Energy.Keys.Count < film.Samples.Count, "Keys that the others tell as well should be gone.");
    }

    private static void Close(Transform3D played, Transform3D known, string what)
    {
        Expect.That(played.Origin.DistanceTo(known.Origin) < SampleFilm.Bounds.Metres * 2, $"{what} is off by {played.Origin.DistanceTo(known.Origin)} m.");
        var turn = played.Basis.GetRotationQuaternion().AngleTo(known.Basis.GetRotationQuaternion());
        Expect.That(turn < SampleFilm.Bounds.Turn * 4 + BetweenSamples, $"{what} is turned by {turn} too much.");
    }
}
