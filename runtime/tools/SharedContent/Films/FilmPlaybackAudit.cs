using Godot;
using OpenNV.Runtime.Campaigns.Classic.Films;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.SharedContent;
using OpenNV.Runtime.Tools.SharedContent;

namespace OpenNV.Runtime.Tools;

/// <summary>
/// Holds recorded films against the films themselves. Gestures are drawn by lot, so no two showings of a film are alike. That is
/// why a film is recorded here once more, and in the same showing it is looked at between the samples too. Then the recording is
/// played from its files alone and has to say the same of those moments.
/// Arguments: install, game, New Vegas data, a folder that may be filled and emptied, and names of films.
/// </summary>
public sealed partial class FilmPlaybackAudit : Node3D
{
    // Looking at everything between all samples would take longer than the film.
    private const float Looked = .2f;
    private const int Seed = 4711;

    public override void _Ready()
    {
        try
        {
            var args = OS.GetCmdlineUserArgs();
            if (args.Length < 5) throw new ArgumentException("Provide install, game, New Vegas data, a folder for scratch and names of films.");
            AddChild(new RuntimeNifApplicationClock());
            foreach (var name in args[4..]) Compare(new(args[1], args[0], args[2], FilmParts.Module, [name], Path.Combine(args[3], name)), name);
            GetTree().Quit();
        }
        catch (Exception error)
        {
            GD.PushError($"OPENNV_SHARED_FILM_AUDIT_FAIL {error}");
            GetTree().Quit(1);
        }
    }

    private void Compare(SharedRequest request, string name)
    {
        var dice = new Random(Seed);
        List<FilmMoment> seen = [];
        try
        {
            using (var films = new FilmParts(request, this)
            {
                Between = (scene, from, until) =>
                {
                    if (dice.NextSingle() > Looked) return;
                    var at = Mathf.Lerp(from, until, dice.NextSingle());
                    scene.Show(TimeSpan.FromSeconds(at));
                    seen.Add(new(at, scene));
                },
            }) films.Make(name, new(request.Module, request.Folder));
            GD.Print($"OPENNV_SHARED_FILM_AUDIT film={name} {new FilmComparison(new(request.Folder, name), seen)}");
        }
        finally
        {
            if (Directory.Exists(request.Folder)) Directory.Delete(request.Folder, recursive: true);
        }
    }
}

/// <summary>Whatever a film showed at one moment, in the order in which it stands in the scene.</summary>
internal sealed class FilmMoment
{
    internal FilmMoment(float at, ClassicStagedFilm scene)
    {
        At = at;
        Node3D[] shown = [.. Below(scene).OfType<Node3D>().Where(node => node.IsVisibleInTree())];
        Cameras = [.. shown.OfType<Camera3D>().Select(camera => (camera.GlobalTransform, camera.Fov))];
        Lights = [.. shown.OfType<Light3D>().Select(light => (light.GlobalTransform, light.LightEnergy, light.LightColor.Light()))];
        Bodies = [.. shown.OfType<Skeleton3D>().Select(body => Enumerable.Range(0, body.GetBoneCount()).Select(bone => body.GlobalTransform * body.GetBoneGlobalPose(bone)).ToArray())];
    }

    internal float At { get; }
    internal (Transform3D Place, float Angle)[] Cameras { get; }
    internal (Transform3D Place, float Energy, float[] Colour)[] Lights { get; }
    internal Transform3D[][] Bodies { get; }

    private static IEnumerable<Node> Below(Node node) => node is ClassicCountry ? [] : node.GetChildren().SelectMany(Below).Prepend(node);
}

/// <summary>How far a recording is from what the film showed: at most, when and where that was, and in 99 of 100 cases.</summary>
internal sealed class FilmComparison
{
    private readonly FilmPlayer _player;
    private readonly SortedDictionary<string, List<(float Off, float At, string Where)>> _found = new(StringComparer.Ordinal);
    private readonly int _moments;
    private int _unalike;

    internal FilmComparison(FilmPlayer player, IReadOnlyCollection<FilmMoment> seen)
    {
        (_player, _moments) = (player, seen.Count);
        foreach (var moment in seen) Add(moment, player.Sample(moment.At));
    }

    private void Add(FilmMoment moment, float sample)
    {
        foreach (var ((place, angle), number) in Paired(moment.Cameras, node => node.Camera is not null, sample))
        {
            var node = _player.Film.Nodes[number];
            Places("camera", place, _player.Place(number, sample), moment.At, node.Name);
            Note("camera_angle_deg", Math.Abs(angle - Mathf.RadToDeg(_player.Value(node.Camera!.Angle, sample)[0])), moment.At, node.Name);
        }
        foreach (var ((place, energy, colour), number) in Paired(moment.Lights, node => node.Light is not null, sample))
        {
            var node = _player.Film.Nodes[number];
            Places("light", place, _player.Place(number, sample), moment.At, node.Name);
            Note("light_energy_share", Math.Abs(energy - _player.Value(node.Light!.Energy, sample)[0]) / Math.Max(1, energy), moment.At, node.Name);
            // A lamp that is out has no colour.
            if (energy > 0) Note("light_colour", colour.Zip(_player.Value(node.Light.Colour, sample), (own, recorded) => Math.Abs(own - recorded)).Max(), moment.At, node.Name);
        }
        foreach (var (bones, number) in Paired(moment.Bodies, node => node.Body is not null, sample))
        {
            var (place, body) = (_player.Place(number, sample), _player.Film.Nodes[number].Body!);
            for (var bone = 0; bone < bones.Length; bone++) Places("bone", bones[bone], place * _player.Bone(body, bone, sample), moment.At, body.Bones[bone].Name);
        }
    }

    /// <summary>What was seen, with the numbers of what the recording shows then. If those are not equally many, nothing can be compared.</summary>
    private IEnumerable<(T Seen, int Number)> Paired<T>(T[] seen, Func<FilmNode, bool> kind, float sample)
    {
        int[] recorded = [.. Enumerable.Range(0, _player.Film.Nodes.Length).Where(number => kind(_player.Film.Nodes[number]) && _player.Seen(number, sample))];
        if (seen.Length == recorded.Length) return seen.Zip(recorded);
        _unalike++;
        return [];
    }

    private void Places(string what, Transform3D seen, Transform3D recorded, float at, string where)
    {
        Note($"{what}_mm", seen.Origin.DistanceTo(recorded.Origin) * 1000, at, where);
        // What has shrunk to nothing has no turn.
        if (!Mathf.IsZeroApprox(seen.Basis.Determinant()) && !Mathf.IsZeroApprox(recorded.Basis.Determinant()))
            Note($"{what}_deg", Mathf.RadToDeg(seen.Basis.GetRotationQuaternion().AngleTo(recorded.Basis.GetRotationQuaternion())), at, where);
    }

    private void Note(string what, float off, float at, string where)
    {
        if (!_found.TryGetValue(what, out var rows)) _found[what] = rows = [];
        rows.Add((off, at, where));
    }

    public override string ToString() => $"seconds={_player.Film.Seconds:f1} moments={_moments} unalike={_unalike} " + string.Join(' ', _found.Select(row =>
    {
        var rows = row.Value.OrderBy(found => found.Off).ToArray();
        var (off, at, where) = rows[^1];
        return $"{row.Key}={off:0.###}@{at:0.00}s[{where}],p99={rows[rows.Length * 99 / 100].Off:0.###}";
    }));
}
