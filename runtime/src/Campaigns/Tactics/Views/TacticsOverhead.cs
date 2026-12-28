using Godot;
using OpenNV.Runtime.Campaigns.Tactics.Play;

namespace OpenNV.Runtime.Campaigns.Tactics.Views;

/// <summary>Looks down on the squad like the game did, but from any side and as near as one likes.</summary>
internal sealed partial class TacticsOverhead : Node3D
{
    private const float Nearest = 6, Farthest = 70, ZoomStep = 1.15f, TurnEachDot = .006f, StepTurn = Mathf.Pi / 4;
    // How fast the view moves over the ground, as a share of its distance in a second.
    private const float Speed = 1.1f;
    // Whatever is higher than this above somebody's feet goes, when there is a roof over them.
    private const float SeenInside = 2.4f, Sky = 400;
    /// <summary>How far one can see over open land, in metres.</summary>
    internal const float Farsighted = 6000;

    private static readonly Vector2 Tilt = new(Mathf.DegToRad(25), Mathf.DegToRad(80));

    private readonly Camera3D _camera = new() { Near = .1f, Far = Farsighted, Fov = 40 };
    // At first it looks from the side the game was painted from.
    private float _distance = 30, _turn = -Mathf.Pi / 4, _tilt = Mathf.DegToRad(52);

    internal Vector3 Focus { get; set; }
    internal Camera3D Camera => _camera;

    internal TacticsOverhead() => AddChild(_camera);

    /// <summary>Looks at a place as another view looked at the same place, which was counted from elsewhere.</summary>
    internal void GoOnFrom(TacticsOverhead other, Vector3 moved) =>
        (Focus, _distance, _turn, _tilt) = (other.Focus + moved, other._distance, other._turn, other._tilt);

    /// <param name="way">Where the player pushes the view: to the right and forward.</param>
    internal void Advance(Vector2 way, double delta)
    {
        if (way != Vector2.Zero) Focus += new Vector3(way.X, 0, -way.Y).Rotated(Vector3.Up, _turn) * _distance * Speed * (float)delta;
        var back = new Vector3(0, Mathf.Sin(_tilt), Mathf.Cos(_tilt)).Rotated(Vector3.Up, _turn);
        _camera.LookAtFromPosition(Focus + back * _distance, Focus);
    }

    internal void Turn(Vector2 dots)
    {
        _turn -= dots.X * TurnEachDot;
        _tilt = Mathf.Clamp(_tilt + dots.Y * TurnEachDot, Tilt.X, Tilt.Y);
    }

    internal void TurnStep(int steps) => _turn += steps * StepTurn;

    internal void Zoom(int steps) => _distance = Mathf.Clamp(_distance * Mathf.Pow(ZoomStep, steps), Nearest, Farthest);

    /// <summary>Above which height everything is left out, so that somebody can be seen who has a roof over them. Null in the open.</summary>
    internal static float? CutOver(TacticsPlay play, TacticsSoldier soldier)
    {
        var above = soldier.Spot.Above(soldier.Bearing.Height);
        return play.Board.Strike(above, above.Above(Sky), looks: true) < 1 ? soldier.Spot.Metres().Y + SeenInside : null;
    }

    /// <summary>The four corners of the ground that is in sight, at the height of what is looked at.</summary>
    internal Vector3[] Seen()
    {
        var window = GetViewport().GetVisibleRect().Size;
        var ground = new Plane(Vector3.Up, Focus.Y);
        return [.. new[] { Vector2.Zero, new(1, 0), Vector2.One, new(0, 1) }.Select(corner => OnGround(ground, window * corner))];
    }

    /// <summary>Above the horizon there is no ground. Then the farthest that can be seen counts.</summary>
    private Vector3 OnGround(Plane ground, Vector2 dot)
    {
        var (from, way) = (_camera.ProjectRayOrigin(dot), _camera.ProjectRayNormal(dot));
        return ground.IntersectsRay(from, way) ?? from + way * _camera.Far;
    }

    /// <summary>The line on which everything lies that is under a dot of the screen.</summary>
    internal static (TacticsSpot From, TacticsSpot To) Under(Camera3D camera, Vector2 dot)
    {
        var from = camera.ProjectRayOrigin(dot);
        return (from.Units(), (from + camera.ProjectRayNormal(dot) * Sky).Units());
    }
}
