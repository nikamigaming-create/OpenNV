using Godot;
using OpenNV.Runtime.Campaigns.Classic.Films;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.SharedContent;

namespace OpenNV.Runtime.Tools.SharedContent;

/// <summary>Watches a staged film from beginning to end and writes down what is there.</summary>
internal sealed class FilmRecorder
{
    // Pictures of the old games, which the scenes do not show.
    private const uint Shown = ~ClassicWorldPreview.SpriteLayer;
    private static readonly FilmBounds Bounds = new(Metres: .0005f, Turn: .0005f, Share: .002f);

    private readonly string _game;
    private readonly ClassicStagedFilm _film;
    private readonly SharedPart _part;
    private readonly SceneBook _book;
    private readonly List<NodeWatch> _nodes = [];
    private readonly HashSet<ulong> _known = [];
    private readonly Dictionary<ulong, SurfaceWatch> _materials = [];
    private readonly List<AirWatch> _airs = [];
    private readonly TrackLine _air = new(1, steps: true), _shade = new(4), _landSeen = new(1, steps: true), _landAt = new(3);
    private ClassicCountry? _land;
    private int _nodeCount;

    internal FilmRecorder(string game, ClassicStagedFilm film, SharedPart part, SceneBook book) => (_game, _film, _part, _book) = (game, film, part, book);

    internal static uint Layers => Shown;

    /// <summary>Notes everything as it is now.</summary>
    internal void Watch(int sample, ClassicFilmShade shade)
    {
        // Few films put up anything once they have begun. Looking through all nodes each time would cost more than the rest.
        if (_film.GetTree().GetNodeCount() is var count && count != _nodeCount)
        {
            _nodeCount = count;
            Meet(_film, sample);
        }
        foreach (var node in _nodes) node.Add(sample);
        foreach (var material in _materials.Values) material.Add(sample);
        _shade.Add(sample, [shade.Red, shade.Green, shade.Blue, shade.Amount]);
        if (_land is not null)
        {
            _landSeen.Add(sample, [_land.Visible ? 1 : 0]);
            _landAt.Add(sample, _land.Position.Row());
        }
        if (_film.FindChildren("*", "WorldEnvironment", true, false).OfType<WorldEnvironment>().FirstOrDefault()?.Environment is not { } air) return;
        var number = _airs.FindIndex(known => known.Of(air));
        if (number < 0)
        {
            number = _airs.Count;
            _airs.Add(new(air));
            foreach (var reason in SharedAir.LeftOut(air)) _part.Unsupported($"air {number}", reason);
        }
        _airs[number].Add(sample);
        _air.Add(sample, [number]);
    }

    private void Meet(Node node, int sample)
    {
        // The land is a part of its own.
        if (node is ClassicCountry land) { _land = land; return; }
        if (node is Node3D placed && _known.Add(placed.GetInstanceId()))
        {
            _nodes.Add(new(placed, sample));
            foreach (var material in Materials(placed)) _materials.TryAdd(material.GetInstanceId(), new(material, _book.Surfaces));
        }
        foreach (var child in node.GetChildren()) Meet(child, sample);
    }

    private static IEnumerable<Material> Materials(Node3D node) => (node switch
    {
        MeshInstance3D { Mesh: { } mesh } one => Enumerable.Range(0, mesh.GetSurfaceCount()).Select(surface => one.MaterialOverride ?? one.GetActiveMaterial(surface)),
        MultiMeshInstance3D { Multimesh.Mesh: { } mesh } many => Enumerable.Range(0, mesh.GetSurfaceCount()).Select(surface => many.MaterialOverride ?? mesh.SurfaceGetMaterial(surface)),
        _ => [],
    }).OfType<Material>();

    internal Film Write(string id, string[] startedBy, float seconds, IReadOnlyList<float> samples, FilmOriginal original)
    {
        var file = _book.Numbers;
        var changing = _materials.Values.Where(material => material.Changes).Select(material => material.Write(_book.Surfaces.Alone(material.Material), file, Bounds)).ToArray();
        var nodes = Nodes(file);
        return new(id, startedBy, seconds, file.Add<float>([.. samples]), [.. _film.CutTimes.Where(cut => cut < seconds)], original, Bounds, nodes,
            [.. _airs.Select(air => air.Write(file, Bounds))], changing, _book.Close(), _airs.Count == 0 ? null : _air.Write(file, 0),
            _shade.Is(0, 0, 0, 0) ? null : _shade.Write(file, Bounds.Share),
            _land is null ? null : new(_landAt.Write(file, Bounds.Metres), _landSeen.Is(1) ? null : _landSeen.Write(file, 0)));
    }

    // A node counts if it lives, or if something that lives stands in it. Everything else is part of the shape of the node above it.
    private FilmNode[] Nodes(SharedArrays file)
    {
        var watched = _nodes.ToDictionary(watch => watch.Node.GetInstanceId());
        var kept = new HashSet<ulong> { _film.GetInstanceId() };
        var hidden = _nodes.Where(watch => watch.Hidden).Select(watch => watch.Node.GetInstanceId()).ToHashSet();
        foreach (var watch in _nodes.Where(watch => watch.Lives && GodotObject.IsInstanceValid(watch.Node) && !IsBelow(watch.Node, hidden)))
            for (Node? above = watch.Node; above is Node3D node && kept.Add(node.GetInstanceId());) above = node.GetParent();
        foreach (var watch in _nodes.Where(watch => watch.Rebuilt)) _part.Unsupported(watch.Node.Name, "It gets another shape while the film goes on. Only its last one is told.");
        var gone = _nodes.Count(watch => !GodotObject.IsInstanceValid(watch.Node));
        foreach (var watch in _nodes.Where(watch => !watch.Hidden && GodotObject.IsInstanceValid(watch.Node)))
            if (SharedShapes.LeftOut(watch.Node) is { } reason) _part.Unsupported(watch.Node.Name, reason);
        if (gone > 0) _part.Unsupported($"{gone} nodes", "They were taken down before the film was over, and with them their shapes.");

        // A node always comes after the one it stands in, because that is how they were met.
        var numbers = new Dictionary<ulong, int>();
        foreach (var watch in _nodes.Where(watch => GodotObject.IsInstanceValid(watch.Node) && kept.Contains(watch.Node.GetInstanceId())))
            numbers.Add(watch.Node.GetInstanceId(), numbers.Count);
        return [.. numbers.Keys.Select(number =>
        {
            var watch = watched[number];
            var node = watch.Node;
            if (watch.Crooked) _part.Unsupported(node.Name, "It is sheared, which a turn and a size cannot say.");
            var shape = _book.Shapes.Number(node, below => below is ClassicCountry || below != node && kept.Contains(below.GetInstanceId()));
            var written = watch.Write(file, Bounds, node == _film ? null : numbers[Above(node, kept).GetInstanceId()]);
            return written with
            {
                Shape = shape,
                Skin = watch.Bends ? Skin((MeshInstance3D)node, numbers, file) : null,
                Face = shape is null ? null : watch.Face(file, Bounds),
                Effect = node is GpuParticles3D cloud ? FilmEffects.Read(cloud, _book.Shapes, watch.On(file)) : null,
                Plays = node is ClassicPlayerBody ? Plays(node) : null,
            };
        })];
    }

    // The film's own character is the only one that nobody named.
    private string Plays(Node3D body)
    {
        if (!body.HasMeta("plays")) return "player";
        var key = body.GetMeta("plays").AsString();
        return ClassicPeople.Known.Any(person => person.Campaign == _game && person.Script == key) ? SharedIdentity.Person(_game, key) : key;
    }

    /// <summary>Whether the node or one above it is among these.</summary>
    private static bool IsBelow(Node node, HashSet<ulong> these)
    {
        for (Node? above = node; above is not null; above = above.GetParent())
            if (these.Contains(above.GetInstanceId())) return true;
        return false;
    }

    private static Node3D Above(Node node, HashSet<ulong> kept)
    {
        var above = node.GetParent();
        while (above is not Node3D || !kept.Contains(above.GetInstanceId())) above = above.GetParent();
        return (Node3D)above;
    }

    private static FilmSkin Skin(MeshInstance3D mesh, Dictionary<ulong, int> numbers, SharedArrays file)
    {
        var body = mesh.GetNode<Skeleton3D>(mesh.Skeleton);
        var binds = Enumerable.Range(0, mesh.Skin.GetBindCount()).ToArray();
        int Bone(int bind) => mesh.Skin.GetBindName(bind) is { IsEmpty: false } name ? body.FindBone(name) : mesh.Skin.GetBindBone(bind);
        return new(numbers[body.GetInstanceId()], [.. binds.Select(Bone)], file.Add<float>([.. binds.SelectMany(bind => mesh.Skin.GetBindPose(bind).Row())], SharedNumbers.PlaceLength));
    }
}
