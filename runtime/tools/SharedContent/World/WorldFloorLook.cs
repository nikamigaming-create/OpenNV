using System.Text.RegularExpressions;
using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.SharedContent;

namespace OpenNV.Runtime.Tools.SharedContent;

/// <summary>What one floor looks like when the game has built it.</summary>
internal sealed partial class WorldFloorLook
{
    // Hills painted around a map that lies in the open. The land itself takes their place.
    private static readonly string[] Painted = ["DistantRelief", "GroundBeyond"];

    private readonly string _game;
    private readonly ClassicMapLevel _level;
    private readonly int _floor;
    private readonly ClassicWorldPreview _view;
    private readonly SharedPart _part;
    private readonly SceneBook _book;
    private readonly Node3D[] _nodes;
    private readonly HashSet<string> _said = [];

    internal WorldFloorLook(string game, ClassicMapLevel level, int floor, ClassicWorldPreview view, SharedPart part, SceneBook book)
    {
        (_game, _level, _floor, _view, _part, _book) = (game, level, floor, view, part, book);
        var critters = level.Objects.TopLevelObjects.Where(WorldFloorPlan.IsCritter).Select(row => row.Serial).ToHashSet();
        _nodes = [.. view.GetChildren().OfType<Node3D>().Where(node => !Painted.Contains(node.Name.ToString()) && !(Serial(node) is { } serial && critters.Contains(serial)))];
        foreach (var gap in view.Unresolved) part.Unsupported(Here, gap);
        if (view.Outdoors) part.Unsupported(Here, "The hills painted behind the map are left out: the land in world/land is there in their place.");
    }

    private string Here => $"{SharedIdentity.Map(_game, _level.Path)} floor {_floor}";

    private static int? Serial(Node3D node) => node.HasMeta("source_serial") ? node.GetMeta("source_serial").AsInt32() : null;

    private string? Thing(Node3D node) => Serial(node) is { } serial ? SharedIdentity.Placed(_game, _level.Path, _floor, serial) : null;

    internal WorldSeen[] Seen()
    {
        List<WorldSeen> seen = [];
        foreach (var node in _nodes.Where(node => node.Visible))
        {
            if (node is ClassicWallPaint paint)
            {
                if (Paint(paint) is { } strokes) seen.Add(strokes);
                continue;
            }
            if (node is Sprite3D { Layers: ClassicWorldPreview.SharedLayer }) Say(Thing(node) ?? Here, "OpenNV has only the original's flat picture of it.");
            if (Shape(node) is { } shape) seen.Add(new(Kind(node), shape, _book.Shapes.Place(node.Transform), Thing(node), Models(node)));
        }
        return [.. seen];
    }

    private int? Shape(Node3D node) => _book.Shapes.Number(node, below =>
    {
        // The flat pictures of the original are for another view, or have been told already.
        var reason = below is MeshInstance3D { Skin: not null } ? "A part of it that bends is left out."
            : below is Sprite3D ? null : SharedShapes.LeftOut(below);
        if (reason is not null) Say(Thing(node) ?? Here, reason);
        return reason is not null;
    });

    private void Say(string subject, string reason)
    {
        if (_said.Add(subject + reason)) _part.Unsupported(subject, reason);
    }

    // Our names end with the number of a thing or a picture, and Godot numbers the ones that come twice.
    private static string Kind(Node3D node) => NameOnly().Match(node.Name.ToString().TrimStart('@')).Value;

    /// <summary>The door with its shapes, if it moves without being built anew.</summary>
    internal WorldDoor Door((string Thing, Fallout1NativeMapObject Row, WorldDoor Door) door)
    {
        var leaves = _nodes.Where(node => Serial(node) == door.Row.Serial).ToArray();
        if (leaves.Length == 0) return door.Door;
        var poses = leaves.Select(leaf => Pose(leaf, door.Door)).OfType<Action<int>>().ToArray();
        if (poses.Length == 0)
        {
            Say(door.Thing, "Its shape is there only as it stands when the map is first entered: OpenNV builds this door anew for every frame.");
            return door.Door;
        }
        var shapes = Enumerable.Range(0, door.Door.Frames).Select(frame =>
        {
            foreach (var pose in poses) pose(frame);
            return leaves.Select(Shape).OfType<int>().ToArray();
        }).ToArray();
        foreach (var pose in poses) pose(door.Door.Frame);
        return door.Door with { Shapes = shapes };
    }

    private static Action<int>? Pose(Node3D leaf, WorldDoor door) => leaf switch
    {
        ClassicInteriorAssembly { HasMotion: true } fitted => frame => fitted.Pose(frame, door.Frames),
        ClassicDrawnProp drawn => drawn.Show,
        // A model learns how it moves from the way it stands when it is closed.
        _ when door.Frame == 0 && ClassicMovingProp.Find(leaf) is { } moving => frame => moving.Pose(frame, door.Frames),
        _ => null,
    };

    private string[]? Models(Node3D node)
    {
        var models = new SortedSet<string>(StringComparer.Ordinal);
        foreach (var made in node.FindChildren("*", "Node3D", true, false).Append(node))
        {
            if (made.HasMeta("authored_sources")) models.UnionWith(made.GetMeta("authored_sources").AsStringArray().Select(Ours));
            else if (made.HasMeta("authored_model")) models.Add(Ours(made.GetMeta("authored_model").AsString()));
            if (!made.HasMeta("owned_model")) continue;
            // One of our recipes may put several models together.
            var recipe = made.GetMeta("owned_model").AsString();
            models.UnionWith(OwnModel().Matches(recipe).Select(found => Ours($"props/{found.Groups[1].Value}")));
            models.UnionWith(StageModel().Matches(recipe).Select(found => found.Value.ToLowerInvariant()));
        }
        return models.Count == 0 ? null : [.. models];
    }

    private string Ours(string name)
    {
        name = Path.ChangeExtension(name, null);
        _part.ReadRepository(SharedContentHost.Repository, SharedModels.InRepository($"{name}.glb"));
        return _part.Model(name);
    }

    internal SharedLight[] Lights() => [.. _view.FindChildren("*", "Light3D", true, false).OfType<Light3D>().Where(light => light.Visible && light.LightEnergy > 0)
        .Select(light => SharedLight.Read(light, Within(light), Owner(light)))];

    private Transform3D Within(Node3D node)
    {
        var place = node.Transform;
        for (var above = node.GetParent(); above is Node3D holder && holder != _view; above = above.GetParent()) place = holder.Transform * place;
        return place;
    }

    private string? Owner(Node3D node)
    {
        for (Node? above = node; above is Node3D holder && holder != _view; above = above.GetParent())
            if (Thing(holder) is { } thing) return thing;
        return null;
    }

    internal SortedDictionary<string, float[]> Air()
    {
        var air = _view.GetChildren().OfType<WorldEnvironment>().Single().Environment;
        foreach (var reason in SharedAir.LeftOut(air)) Say(Here, reason);
        return SharedAir.Read(air);
    }

    [GeneratedRegex(@"^[A-Za-z]+")]
    private static partial Regex NameOnly();
    [GeneratedRegex(@"own:([a-z0-9_]+)")]
    private static partial Regex OwnModel();
    [GeneratedRegex(@"meshes/[^@+=]+?\.nif", RegexOptions.IgnoreCase)]
    private static partial Regex StageModel();
}
