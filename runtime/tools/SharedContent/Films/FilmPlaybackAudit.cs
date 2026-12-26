using Godot;
using OpenNV.Runtime.Campaigns.Classic.Films;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.SharedContent;
using OpenNV.Runtime.Tools.SharedContent;

namespace OpenNV.Runtime.Tools;

/// <summary>
/// Holds recorded films against the films themselves. The film is played once more in steps of random length, and at every step
/// the camera, the bones and the lights are compared with what the recording says of that moment.
/// Arguments: install, game, New Vegas data, folder of the export, and names of films.
/// </summary>
public sealed partial class FilmPlaybackAudit : Node3D
{
    private const float ShortestStep = .004f, LongestStep = .11f;
    private const int Seed = 4711;

    public override void _Ready()
    {
        try
        {
            var args = OS.GetCmdlineUserArgs();
            if (args.Length < 5) throw new ArgumentException("Provide install, game, New Vegas data, folder of the export and names of films.");
            AddChild(new RuntimeNifApplicationClock());
            using var films = new FilmParts(new(args[1], args[0], args[2], FilmParts.Module, args[4..], ""), this);
            using var source = NotedGameSource.Open(args[1], args[0]);
            using var catalog = new ClassicMapCatalog(source, args[1]);
            foreach (var name in args[4..]) Compare(films, catalog, name, new(Path.Combine(args[3], args[1]), name));
            GetTree().Quit();
        }
        catch (Exception error)
        {
            GD.PushError($"OPENNV_SHARED_FILM_AUDIT_FAIL {error}");
            GetTree().Quit(1);
        }
    }

    private static void Compare(FilmParts films, ClassicMapCatalog catalog, string name, FilmPlayer player)
    {
        var scene = films.Open(name, catalog);
        try
        {
            using var sound = new FilmReelSound(ClassicFilm.Load(catalog, catalog.Campaign, name), scene);
            var comparison = new FilmComparison(scene, player);
            var dice = new Random(Seed);
            for (var at = 0f; sound.Reach(TimeSpan.FromSeconds(at)); at += Mathf.Lerp(ShortestStep, LongestStep, dice.NextSingle()))
            {
                scene.Show(TimeSpan.FromSeconds(at));
                comparison.Add(at);
            }
            GD.Print($"OPENNV_SHARED_FILM_AUDIT film={name} seconds={player.Film.Seconds:f1} {comparison}");
        }
        finally { FilmParts.Close(scene); }
    }
}

/// <summary>The largest differences between a film and its recording, and when they were seen.</summary>
internal sealed class FilmComparison
{
    private readonly FilmPlayer _player;
    private readonly (Camera3D Live, int Number)[] _cameras;
    private readonly (Light3D Live, int Number)[] _lights;
    private readonly (Skeleton3D Live, int Number)[] _bodies;
    private readonly SortedDictionary<string, (float Off, float At)> _worst = new(StringComparer.Ordinal);
    private int _moments, _unalike;

    internal FilmComparison(ClassicStagedFilm scene, FilmPlayer player)
    {
        _player = player;
        Node[] live = [.. Below(scene)];
        _cameras = Paired(live.OfType<Camera3D>(), node => node.Camera is not null, "cameras");
        _lights = Paired(live.OfType<Light3D>(), node => node.Light is not null, "lights");
        _bodies = Paired(live.OfType<Skeleton3D>(), node => node.Body is not null, "bodies");
    }

    private static IEnumerable<Node> Below(Node node) => node is ClassicCountry ? [] : node.GetChildren().SelectMany(Below).Prepend(node);

    // Both name them in the order in which they stand in the scene.
    private (T, int)[] Paired<T>(IEnumerable<T> live, Func<FilmNode, bool> kind, string what)
    {
        T[] there = [.. live];
        int[] recorded = [.. Enumerable.Range(0, _player.Film.Nodes.Length).Where(number => kind(_player.Film.Nodes[number]))];
        if (there.Length != recorded.Length) throw new InvalidDataException($"The film has {there.Length} {what} and its recording {recorded.Length}.");
        return [.. there.Zip(recorded)];
    }

    internal void Add(float at)
    {
        _moments++;
        var sample = _player.Sample(at);
        foreach (var (live, number) in _cameras)
        {
            Places("camera", live.GlobalTransform, _player.Place(number, sample), at);
            Note("camera_angle_deg", Math.Abs(live.Fov - Mathf.RadToDeg(_player.Value(_player.Film.Nodes[number].Camera!.Angle, sample)[0])), at);
        }
        foreach (var (live, number) in _lights)
        {
            if (!Alike(live, number, sample)) continue;
            Places("light", live.GlobalTransform, _player.Place(number, sample), at);
            var light = _player.Film.Nodes[number].Light!;
            var energy = _player.Value(light.Energy, sample)[0];
            Note("light_energy_share", Math.Abs(live.LightEnergy - energy) / Math.Max(1, live.LightEnergy), at);
            Note("light_colour", live.LightColor.Light().Zip(_player.Value(light.Colour, sample), (own, recorded) => Math.Abs(own - recorded)).Max(), at);
        }
        foreach (var (live, number) in _bodies)
        {
            if (!Alike(live, number, sample)) continue;
            var place = _player.Place(number, sample);
            for (var bone = 0; bone < live.GetBoneCount(); bone++)
                Places("bone", live.GlobalTransform * live.GetBoneGlobalPose(bone), place * _player.Bone(_player.Film.Nodes[number].Body!, bone, sample), at);
        }
    }

    /// <summary>Whether both are to be seen. A difference in that is counted by itself.</summary>
    private bool Alike(Node3D live, int number, float sample)
    {
        var seen = _player.Seen(number, sample);
        if (seen != live.IsVisibleInTree()) _unalike++;
        return seen && live.IsVisibleInTree();
    }

    private void Places(string what, Transform3D live, Transform3D recorded, float at)
    {
        Note($"{what}_mm", live.Origin.DistanceTo(recorded.Origin) * 1000, at);
        Note($"{what}_deg", Mathf.RadToDeg(live.Basis.GetRotationQuaternion().AngleTo(recorded.Basis.GetRotationQuaternion())), at);
    }

    private void Note(string what, float off, float at)
    {
        if (!_worst.TryGetValue(what, out var known) || off > known.Off) _worst[what] = (off, at);
    }

    public override string ToString() => $"moments={_moments} cameras={_cameras.Length} lights={_lights.Length} bodies={_bodies.Length} seen_unalike={_unalike} " +
        string.Join(' ', _worst.Select(row => $"{row.Key}={row.Value.Off:0.####}@{row.Value.At:0.00}s"));
}
