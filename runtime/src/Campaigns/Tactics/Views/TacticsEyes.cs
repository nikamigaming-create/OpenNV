using Godot;
using OpenNV.Runtime.Campaigns.Tactics.Play;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Views;

/// <summary>Looks through the eyes of one of the squad, whom the player leads by hand.</summary>
internal sealed partial class TacticsEyes : Node3D
{
    private const float MostTilt = 1.5f;
    // How quickly the eyes follow when somebody crouches or lies down.
    private const float Lowering = 9;

    private readonly Camera3D _camera = new() { Near = .05f, Far = TacticsOverhead.Farsighted, Fov = 75 };
    private float _turn, _tilt, _height;

    internal Camera3D Camera => _camera;

    internal TacticsEyes() => AddChild(_camera);

    /// <summary>Begins to look where somebody is looking.</summary>
    internal void LookWith(TacticsSoldier soldier)
    {
        var ahead = soldier.Ahead.Way();
        (_turn, _tilt, _height) = (Mathf.Atan2(-ahead.X, -ahead.Z), 0, soldier.Bearing.EyeHeight * TacticsPoint.Metres);
    }

    internal void GoOnFrom(TacticsEyes other) => (_turn, _tilt, _height) = (other._turn, other._tilt, other._height);

    internal void Turn(Vector2 radians)
    {
        _turn -= radians.X;
        _tilt = Mathf.Clamp(_tilt - radians.Y, -MostTilt, MostTilt);
    }

    /// <param name="feet">Where they stand as they are shown.</param>
    internal void Advance(TacticsSoldier soldier, Vector3 feet, double delta)
    {
        _height = Mathf.Lerp(_height, soldier.Bearing.EyeHeight * TacticsPoint.Metres, Math.Min(1, Lowering * (float)delta));
        _camera.Position = feet + Vector3.Up * _height;
        _camera.Rotation = new(_tilt, _turn, 0);
    }

    /// <summary>Leads them where the player pushes: to the right and forward, as they look.</summary>
    internal void Lead(TacticsSquad squad, TacticsSoldier soldier, Vector2 way, bool runs)
    {
        var ahead = Vector3.Forward.Rotated(Vector3.Up, _turn);
        var going = new Vector3(way.X, 0, -way.Y).Rotated(Vector3.Up, _turn).LimitLength();
        squad.Steer(soldier, going.Way(), ahead.Way(), runs);
    }
}
