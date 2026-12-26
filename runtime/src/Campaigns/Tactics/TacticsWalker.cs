using Godot;
using OpenNV.Runtime.SceneGraph;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime.Campaigns.Tactics;

/// <summary>Walks through a mission at eye level: over steps, up ladders and off roofs.</summary>
internal sealed partial class TacticsWalker : CharacterBody3D
{
    private const float Height = 1.8f, Radius = .3f, EyeHeight = 1.68f, StepHeight = .5f;
    private const float WalkSpeed = 2.2f, RunSpeed = 6.2f, ClimbSpeed = 1.8f, JumpSpeed = 4.4f, Gravity = 9.81f;
    private const float Reach = 2.4f, RadiansPerDot = .0022f, SteepestLook = 1.5f;

    private readonly DesktopInputConfiguration _keys;
    private readonly IReadOnlyList<Aabb> _ladders;
    private readonly Camera3D _eyes = new() { Name = "Eyes", Position = new(0, EyeHeight, 0), Near = .05f, Far = 4000, Fov = 75 };

    internal TacticsWalker(DesktopInputConfiguration keys, TacticsWorld world)
    {
        Name = "TacticsWalker";
        (_keys, _ladders, Position) = (keys, world.Ladders, world.Start);
        FloorSnapLength = StepHeight;
        AddChild(new CollisionShape3D { Position = new(0, Height / 2, 0), Shape = NativeHold.Keep(new CapsuleShape3D { Height = Height, Radius = Radius }) });
        AddChild(_eyes);
    }

    public override void _Ready()
    {
        _eyes.MakeCurrent();
        Input.MouseMode = Input.MouseModeEnum.Captured;
    }

    public override void _UnhandledInput(InputEvent input)
    {
        if (input is InputEventMouseMotion motion && Input.MouseMode == Input.MouseModeEnum.Captured) Look(motion.Relative * RadiansPerDot);
        else if (input.IsActionPressed(_keys.Activate.Action)) Use();
        else if (input.IsActionPressed(_keys.Cancel.Action)) Input.MouseMode = Input.MouseModeEnum.Visible;
        else if (input.IsActionPressed(_keys.CaptureMouse.Action)) Input.MouseMode = Input.MouseModeEnum.Captured;
    }

    internal void Look(Vector2 turn)
    {
        RotateY(-turn.X);
        _eyes.Rotation = new(Math.Clamp(_eyes.Rotation.X - turn.Y, -SteepestLook, SteepestLook), 0, 0);
    }

    /// <summary>Opens or closes the door in front of the eyes.</summary>
    internal void Use()
    {
        var from = _eyes.GlobalPosition;
        var sight = NativeHold.Keep(PhysicsRayQueryParameters3D.Create(from, from - _eyes.GlobalBasis.Z * Reach));
        sight.Exclude = [GetRid()];
        var met = GetWorld3D().DirectSpaceState.IntersectRay(sight);
        if (met.TryGetValue("collider", out var body) && body.AsGodotObject() is TacticsDoor door) door.Use(from);
    }

    public override void _PhysicsProcess(double delta)
    {
        var wish = Input.GetVector(_keys.MoveLeft.Action, _keys.MoveRight.Action, _keys.MoveForward.Action, _keys.MoveBackward.Action);
        var way = GlobalBasis * new Vector3(wish.X, 0, wish.Y);
        var pace = way * (Input.IsActionPressed(_keys.Sprint.Action) ? RunSpeed : WalkSpeed);
        Velocity = pace + Vector3.Up * Rise(way, (float)delta);
        NativeCharacterStep.TryStep(this, pace * (float)delta, StepHeight);
        MoveAndSlide();
    }

    /// <summary>How fast the walker goes up, or down when it is less than nothing.</summary>
    private float Rise(Vector3 way, float delta)
    {
        if (Ladder() is { } ladder)
        {
            var towards = ladder.GetCenter() - GlobalPosition;
            var pull = way.Dot(new Vector3(towards.X, 0, towards.Z).Normalized());
            if (pull > .3f) return ClimbSpeed;
            if (!IsOnFloor()) return pull < -.3f ? -ClimbSpeed : 0;
        }
        if (!IsOnFloor()) return Velocity.Y - Gravity * delta;
        return Input.IsActionJustPressed(_keys.Jump.Action) ? JumpSpeed : 0;
    }

    /// <summary>The ladder within reach of the hands or feet, if there is one.</summary>
    private Aabb? Ladder()
    {
        var reach = new Aabb(GlobalPosition + new Vector3(-Radius, 0, -Radius), new(2 * Radius, Height, 2 * Radius)).Grow(.15f);
        foreach (var ladder in _ladders) if (ladder.Intersects(reach)) return ladder;
        return null;
    }
}
