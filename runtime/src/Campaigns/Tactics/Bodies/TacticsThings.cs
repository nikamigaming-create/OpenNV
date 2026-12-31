using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Tactics.Content;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Bodies;

/// <summary>Makes what lies and stands around in a mission: weapons, food, chests, vehicles.</summary>
/// <param name="assets">Null without the later game, which lends most models and the surfaces of ours.</param>
internal sealed class TacticsThings(TacticsInstall install, TacticsLooks looks, ClassicOwnedWorldAssets? assets)
{
    /// <summary>Under this name a node says what nobody has made a model of yet.</summary>
    internal static readonly StringName Missing = "tactics_missing";

    private const string Ours = "own:", Anywhere = "res://";
    // Long enough for the sprite that can do the most, and far less than its pictures.
    private const int BytesBeforePictures = 1 << 17;

    private readonly Dictionary<string, TacticsSprite> _beginnings = [];
    private readonly List<TacticsParts.Motion> _motions = [];
    private readonly Dictionary<(string Sprite, int Sequence, TacticsColours Colours), ArrayMesh> _cards = [];

    internal Node3D Of(string sprite, int sequence = 0, TacticsColours colours = default)
    {
        // The game names a few sprites it does not have, and draws nothing there. Neither do we.
        var made = !install.Has(sprite) ? Named(new Node3D(), Absent(sprite)) : looks.Of(sprite) switch
        {
            TacticsOrigin.Invisible => new Node3D(),
            TacticsThingLook look when look.Model.StartsWith("res://assets/tactics/props/", StringComparison.Ordinal) && Model(look.Model) is { } own =>
                Begun(own, sprite, sequence, look.Fit, look.Turn, look.BySequence),
            TacticsThingLook look when Model(look.Model) is { } model => TacticsShapes.Fitted(model, look.Fit, look.Turn + Ahead(sprite), BoxOf(sprite), LooksLeft(sprite)),
            TacticsArmsLook look when Weapon(look.Model) is { } model => TacticsShapes.Laid(model),
            TacticsMissingLook { Model: { } path } when IsThere(path) => Begun(Model(path)!, sprite, sequence),
            TacticsMissingLook look => Painted(sprite, sequence, colours, look.What),
            null => Painted(sprite, sequence, colours, $"nobody has said what {sprite} looks like"),
            _ => Painted(sprite, sequence, colours, "the models of Fallout: New Vegas"),
        };
        made.Name = System.IO.Path.GetFileNameWithoutExtension(sprite);
        return made;
    }

    /// <summary>The model of a door in the box of its panel. Null while there is none, and it is a panel with its picture.</summary>
    internal Node3D? Door(string sprite, Vector3 box) => looks.Of(sprite) switch
    {
        TacticsThingLook look when Model(look.Model) is { } model => TacticsShapes.Fitted(model, look.Fit, look.Turn, box, looksLeft: false),
        TacticsMissingLook { Model: { } path } when IsThere(path) => TacticsShapes.Fitted(Model(path)!, TacticsFit.None, 0, box, looksLeft: false),
        _ => null,
    };

    private Node3D Begun(Node3D model, string sprite, int sequence, TacticsFit fit = TacticsFit.None, float turn = 0, bool bySequence = false)
    {
        if (TacticsParts.Begin(model, WithAnimations(sprite), sequence, bySequence) is { } motion) _motions.Add(motion);
        return TacticsShapes.Fitted(model, fit, turn + Ahead(sprite), BoxOf(sprite), LooksLeft(sprite));
    }

    /// <summary>What was painted from several sides can be turned. It then looks along its way, and our models look against it.</summary>
    private float Ahead(string sprite) => WithAnimations(sprite).Animations is [{ Directions: > 1 }, ..] ? 180 : 0;

    internal void Pose(double seconds)
    {
        for (var index = _motions.Count - 1; index >= 0; index--)
            if (!_motions[index].Pose(seconds)) _motions.RemoveAt(index);
    }

    // ReadBeginning stops before directions and frame counts. The outlines follow it, still before any pixel data.
    internal TacticsSprite WithAnimations(string sprite)
    {
        var name = TacticsLooks.Plain(sprite);
        if (_beginnings.TryGetValue(name, out var known) && known.Animations.Count > 0) return known;
        var header = install.ReadBeginning(sprite, BytesBeforePictures);
        try { return _beginnings[name] = TacticsSprite.Read(new(header, sprite)); }
        catch (InvalidDataException) when (header.Length == BytesBeforePictures)
        {
            return _beginnings[name] = TacticsSprite.Read(new(install.Read(sprite), sprite));
        }
    }

    private static bool LooksLeft(string sprite)
    {
        var name = TacticsLooks.Plain(sprite);
        return name.EndsWith("sw.spr", StringComparison.Ordinal) || name.EndsWith(" s.spr", StringComparison.Ordinal);
    }

    internal static string Absent(string sprite) => $"{TacticsLooks.Plain(sprite)}, which the game names and does not have";

    internal static bool IsThere(string path) => ResourceLoader.Exists(path, nameof(PackedScene));

    /// <summary>One of the models a row names. Null where it cannot be had without the later game.</summary>
    internal Node3D? Model(string path)
    {
        if (path.StartsWith(Anywhere, StringComparison.Ordinal)) return assets?.OwnModel(path) ?? ClassicAuthoredScenery.LoadModel(path);
        return assets?.Placed(path);
    }

    /// <summary>The box a sprite fills, in metres.</summary>
    internal Vector3 BoxOf(string sprite) => TacticsFigures.SizeOf(Beginning(sprite));

    /// <summary>What a sprite can do, without its pictures.</summary>
    internal TacticsSprite Beginning(string sprite)
    {
        var name = TacticsLooks.Plain(sprite);
        return _beginnings.TryGetValue(name, out var known) ? known : _beginnings[name] = TacticsSprite.ReadBeginning(new(install.ReadBeginning(sprite, BytesBeforePictures), sprite));
    }

    private Node3D? Weapon(string path) => path.StartsWith(Ours, StringComparison.Ordinal) || path.StartsWith(Anywhere, StringComparison.Ordinal)
        ? assets?.OwnWeapon(path) : assets?.Placed(path);

    private Node3D Painted(string sprite, int sequence, TacticsColours colours, string what)
    {
        var key = (TacticsLooks.Plain(sprite), sequence, colours);
        if (!_cards.TryGetValue(key, out var card)) _cards[key] = card = Paint(sprite, sequence, colours);
        var height = BoxOf(sprite).Y;
        var node = new MeshInstance3D { Mesh = card, ExtraCullMargin = height };
        // The parent turns the thing. Its picture is chosen by where it looks, so it needs to be told as soon as it stands there.
        node.TreeEntered += () => TacticsFigures.Pose(node, -node.GlobalBasis.Z, -1);
        node.AddChild(TacticsPaintedBody.Sign(what, height));
        return Named(node, what);
    }

    private ArrayMesh Paint(string sprite, int sequence, TacticsColours colours)
    {
        var file = new TacticsReader(install.Read(sprite), sprite);
        var painted = TacticsSprite.Read(file);
        var movement = painted.Sequences[sequence];
        var pictures = TacticsSprite.ReadPictures(file, painted.Animations[movement.Animation]);
        return TacticsFigures.Card(TacticsFigureSheet.Paint(painted, movement, pictures, colours), TacticsFigures.SizeOf(painted));
    }

    private static Node3D Named(Node3D node, string what)
    {
        node.SetMeta(Missing, what);
        return node;
    }
}
