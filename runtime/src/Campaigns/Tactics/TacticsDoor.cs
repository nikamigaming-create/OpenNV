using Godot;
using OpenNV.Runtime.Campaigns.Tactics.Bodies;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics;

/// <summary>A solid door that turns on its hinges or slides into the wall. Whether it is open is not for it to say.</summary>
internal sealed partial class TacticsDoor : Node3D
{
    private const float SecondsToOpen = .6f;

    private readonly TacticsDoorway _doorway;
    private readonly Transform3D _shut;
    private readonly Node3D _painted;
    private readonly Vector3 _middle;
    private Tween? _movement;
    private AnimationPlayer? _opening;
    private bool _isOpen;

    internal Vector3 Place => _doorway.Place;

    internal TacticsDoor(TacticsDoorway doorway, Material material)
    {
        _doorway = doorway;
        // Not turned at all, a door faces along the game's Z axis, which is the negative one here.
        var facing = new Basis(Vector3.Up, Mathf.Atan2(-doorway.Ahead.X, -doorway.Ahead.Z));
        var size = doorway.Panel.Shape.Size;
        // The panel begins at its hinges and reaches from there along its own X axis.
        _middle = TacticsWorldShape.Metres(size.X / 2f, 0, size.Z / 2f);
        Transform = _shut = new(facing, doorway.Place - facing * _middle);
        var panel = new TacticsSurface();
        TacticsWorldShape.AddBox(panel, new(doorway.Tile, default, default, size, 0), doorway.Picture);
        AddChild(_painted = new MeshInstance3D { Mesh = TacticsWorld.Mesh(panel, material) });
    }

    /// <summary>Takes a model in the place of the painted panel, if there is one. It may open by parts of its own.</summary>
    internal void Take(TacticsBodyMaker maker)
    {
        var size = _doorway.Panel.Shape.Size;
        if (maker.ForDoor(_doorway.Sprite, new Vector3(size.X, size.Y, size.Z) * TacticsPoint.Metres) is not { } model) return;
        _painted.QueueFree();
        model.Position += _middle;
        AddChild(model);
        _opening = TacticsParts.Opening(model);
    }

    /// <summary>Puts it where it belongs at once, as when a mission begins or is loaded.</summary>
    internal void Set(bool isOpen)
    {
        _movement?.Kill();
        _isOpen = isOpen;
        if (_opening is not null) TacticsParts.Set(_opening, isOpen);
        else Transform = isOpen ? Opened(1) : _shut;
    }

    /// <summary>Opens or shuts it before one's eyes. It opens away from whoever stands at it.</summary>
    internal void Move(bool isOpen, Vector3 user)
    {
        if (isOpen == _isOpen) return;
        _isOpen = isOpen;
        if (_opening is not null)
        {
            TacticsParts.Move(_opening, isOpen);
            return;
        }
        var inFront = _doorway.Ahead.Dot(user - _doorway.Place) > 0;
        _movement?.Kill();
        _movement = CreateTween();
        _movement.TweenProperty(this, "transform", isOpen ? Opened(inFront ? 1 : -1) : _shut, SecondsToOpen).SetTrans(Tween.TransitionType.Sine);
    }

    private Transform3D Opened(int way) => _doorway.Slides
        ? _shut.TranslatedLocal(IntoWall(_doorway.Panel.Shape.Size))
        : _shut.RotatedLocal(Vector3.Up, -way * Mathf.Pi / 2);

    /// <summary>A gate goes along its longer side, whichever that is.</summary>
    private static Vector3 IntoWall(TacticsPoint size) => size.X >= size.Z ? TacticsWorldShape.Metres(size.X, 0, 0) : TacticsWorldShape.Metres(0, 0, size.Z);
}
