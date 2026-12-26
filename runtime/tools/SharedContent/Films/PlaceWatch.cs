using Godot;
using OpenNV.Runtime.SharedContent;

namespace OpenNV.Runtime.Tools.SharedContent;

/// <summary>Where something is within something else, over time.</summary>
internal sealed class PlaceWatch
{
    private readonly TrackLine _at = new(3), _turn = new(4), _size = new(3);
    private Transform3D? _last;
    private Quaternion _lastTurn = Quaternion.Identity;

    internal bool Changes => _at.Changes || _turn.Changes || _size.Changes;

    /// <summary>It was sheared or mirrored at some time, which no turn and size can say.</summary>
    internal bool Crooked { get; private set; }

    internal void Add(int sample, Transform3D place)
    {
        if (_last != place)
        {
            var size = place.Basis.Scale;
            // What has shrunk to nothing has no turn of its own.
            var turn = size.X * size.Y * size.Z == 0 ? _lastTurn : place.Basis.GetRotationQuaternion();
            // The same turn has two spellings. Between two keys only the nearer one goes the short way.
            _lastTurn = turn.Dot(_lastTurn) < 0 ? -turn : turn;
            _last = place;
            Crooked |= !(new Basis(turn) * Basis.FromScale(size)).IsEqualApprox(place.Basis);
        }
        _at.Add(sample, place.Origin.Row());
        _turn.Add(sample, _lastTurn.Row());
        _size.Add(sample, _last.Value.Basis.Scale.Row());
    }

    internal (FilmTrack At, FilmTrack Turn, FilmTrack Size) Write(SharedArrays file, FilmBounds bounds) =>
        (_at.Write(file, bounds.Metres), _turn.Write(file, bounds.Turn), _size.Write(file, bounds.Share));

    internal (FilmTrack? At, FilmTrack? Turn, FilmTrack? Size) WriteUnlessNone(SharedArrays file, FilmBounds bounds) =>
        (_at.Is(0, 0, 0) ? null : _at.Write(file, bounds.Metres), _turn.Is(0, 0, 0, 1) ? null : _turn.Write(file, bounds.Turn),
            _size.Is(1, 1, 1) ? null : _size.Write(file, bounds.Share));
}
