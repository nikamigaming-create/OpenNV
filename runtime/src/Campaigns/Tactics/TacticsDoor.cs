using Godot;
using OpenNV.Runtime.Formats.Tactics;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Tactics;

/// <summary>A solid door that turns on its hinges or slides into the wall when somebody uses it.</summary>
internal sealed partial class TacticsDoor : AnimatableBody3D
{
    private const float SecondsToOpen = .6f;

    private readonly TacticsDoorway _doorway;
    private readonly Transform3D _shut;
    private Tween? _movement;

    internal bool IsOpen { get; private set; }

    internal TacticsDoor(TacticsDoorway doorway, Material material)
    {
        _doorway = doorway;
        // Not turned at all, a door faces along the game's Z axis, which is the negative one here.
        var facing = new Basis(Vector3.Up, Mathf.Atan2(-doorway.Ahead.X, -doorway.Ahead.Z));
        var size = doorway.Panel.Shape.Size;
        // The panel begins at its hinges and reaches from there along its own X axis.
        var middle = TacticsWorldShape.Metres(size.X / 2f, 0, size.Z / 2f);
        Transform = _shut = new(facing, doorway.Place - facing * middle);
        var panel = new TacticsSurface();
        TacticsWorldShape.AddBox(panel, new(doorway.Tile, default, default, size, 0), doorway.Picture);
        AddChild(new MeshInstance3D { Mesh = TacticsWorld.Mesh(panel, material) });
        var far = TacticsWorldShape.Metres(size.X, size.Y, size.Z);
        AddChild(new CollisionShape3D { Position = far / 2, Shape = NativeHold.Keep(new BoxShape3D { Size = far.Abs() }) });
        if (doorway.Open) (IsOpen, Transform) = (true, Opened(1));
    }

    /// <summary>Opens the door away from whoever uses it, or shuts it. A locked one stays as it is.</summary>
    internal void Use(Vector3 user)
    {
        if (_doorway.Locked) return;
        IsOpen = !IsOpen;
        var inFront = _doorway.Ahead.Dot(user - _doorway.Place) > 0;
        _movement?.Kill();
        _movement = CreateTween();
        _movement.SetProcessMode(Tween.TweenProcessMode.Physics);
        _movement.TweenProperty(this, "transform", IsOpen ? Opened(inFront ? 1 : -1) : _shut, SecondsToOpen).SetTrans(Tween.TransitionType.Sine);
    }

    private Transform3D Opened(int way) => _doorway.Slides
        ? _shut.TranslatedLocal(IntoWall(_doorway.Panel.Shape.Size))
        : _shut.RotatedLocal(Vector3.Up, -way * Mathf.Pi / 2);

    /// <summary>A gate goes along its longer side, whichever that is.</summary>
    private static Vector3 IntoWall(TacticsPoint size) => size.X >= size.Z ? TacticsWorldShape.Metres(size.X, 0, 0) : TacticsWorldShape.Metres(0, 0, size.Z);
}
