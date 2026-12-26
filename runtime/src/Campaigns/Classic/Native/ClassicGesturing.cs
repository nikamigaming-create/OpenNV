using Godot;
using OpenNV.Runtime.Formats.Gamebryo;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>
/// Moves the hands and the stance of one body while it is in conversation, over the idle it stands in otherwise. Whatever comes next
/// starts from the pose that is on screen.
/// </summary>
internal sealed class ClassicGesturing(ClassicGestureLibrary library, RuntimeNativeNifSkeleton skeleton, bool seated, bool female, Func<int, bool> moves)
{
    private const double EaseSeconds = .35, WorthCutting = .8;

    private readonly Random _random = new();
    private readonly Dictionary<string, RuntimeNativeNifAnimation> _bound = new(StringComparer.Ordinal);
    private readonly bool[] _moves = Enumerable.Range(0, skeleton.Node.GetBoneCount()).Select(moves).ToArray();
    private readonly bool[] _gaze = [.. Enumerable.Range(0, skeleton.Node.GetBoneCount()).Select(bone =>
        skeleton.Node.GetBoneName(bone).ToString() is "Bip01 Neck" or "Bip01 Neck1" or "Bip01 Head")];
    private readonly Transform3D[] _under = new Transform3D[skeleton.Node.GetBoneCount()];
    private readonly Transform3D[] _shown = new Transform3D[skeleton.Node.GetBoneCount()];
    private Transform3D[]? _from;
    private bool _applied;
    private (RuntimeNativeNifAnimation Clip, double Seconds)? _playing;
    private string? _last;
    private double _eased, _pause;
    private double? _lineLeft;
    private bool _attending;
    private ClassicMood _mood = ClassicMood.Neutral;

    internal void Attend(ClassicMood mood)
    {
        if (_attending && mood == _mood) return;
        _attending = true;
        _mood = mood;
        Prepare();
        // A new mood shows in the stance at once. Somebody who is speaking finishes the movement first.
        if (_lineLeft is null) Next(0);
    }

    internal void Release()
    {
        _attending = false;
        _lineLeft = null;
        Next(0);
    }

    /// <summary>How much of a line is still to be said, or nothing when it is over.</summary>
    internal void Say(double? left)
    {
        var (began, ended) = (_lineLeft is null && left is not null, _lineLeft is not null && left is null);
        _lineLeft = left;
        if (began)
        {
            Prepare();
            Next(0);
        }
        else if (ended && _playing is { } rest && Length(rest.Clip) - rest.Seconds > WorthCutting) Next(Between(.6, 1.6));
    }

    private void Prepare() => library.Prepare(ClassicGestureLibrary.Recipe.Clips(seated, female, _mood));

    private static double Length(RuntimeNativeNifAnimation clip) => clip.Sequence.StopTime - clip.Sequence.StartTime;
    private double Between(double least, double most) => least + (most - least) * _random.NextDouble();

    private void Next(double pause)
    {
        if (_playing is not null) EaseFromHere();
        _playing = null;
        _pause = pause;
    }

    private void EaseFromHere()
    {
        _from = _applied ? [.. _shown] : null;
        _eased = 0;
    }

    /// <summary>Gives every joint back the pose that lies under the gesture.</summary>
    internal void Restore()
    {
        if (!_applied) return;
        for (var bone = 0; bone < _under.Length; bone++) skeleton.Node.SetBonePose(bone, _under[bone]);
    }

    /// <summary>Leaves the body to another movement at once.</summary>
    internal void Drop()
    {
        _playing = null;
        _from = null;
        _applied = false;
    }

    /// <summary>Lays the gesture over the idle that was just set.</summary>
    internal void Apply(double delta)
    {
        Advance(delta);
        if (_playing is null && _from is null)
        {
            _applied = false;
            return;
        }
        for (var bone = 0; bone < _under.Length; bone++) _under[bone] = skeleton.Node.GetBonePose(bone);
        if (_playing is { } gesture) gesture.Clip.ApplyTransformChannels(gesture.Clip.Sequence.StartTime + (float)gesture.Seconds);
        var share = Mathf.SmoothStep(0f, 1f, (float)(_eased / EaseSeconds));
        for (var bone = 0; bone < _under.Length; bone++)
        {
            var pose = _moves[bone] ? skeleton.Node.GetBonePose(bone) : _under[bone];
            // The listener target already supplies the head turn, nods and shakes. Let the
            // gesture contribute a little tilt without swinging the gaze off the listener.
            if (_gaze[bone]) pose = _under[bone].InterpolateWith(pose, _lineLeft is null ? .26f : .48f);
            if (_from is not null) pose = _from[bone].InterpolateWith(pose, share);
            skeleton.Node.SetBonePose(bone, pose);
            _shown[bone] = pose;
        }
        _applied = true;
        _eased += delta;
        if (_eased >= EaseSeconds) _from = null;
    }

    private void Advance(double delta)
    {
        if (_playing is { } gesture)
        {
            var seconds = gesture.Seconds + delta;
            if (seconds < Length(gesture.Clip)) _playing = gesture with { Seconds = seconds };
            else Next(_lineLeft is null ? Between(1, 3) : Between(.1, .5));
            return;
        }
        if (!_attending && _lineLeft is null || (_pause -= delta) > 0) return;
        var names = ClassicGestureLibrary.Recipe.Clips(seated, female, _mood, _lineLeft is not null);
        var ready = names.Where(name => library.Ready(name) is not null).Select(name => (name, library.Ready(name)!.Seconds)).ToArray();
        if (ClassicManners.Choose(ready, _lineLeft ?? double.MaxValue, _last, _random.Next) is not { } chosen) return;
        // From the idle a gesture begins at the pose the idle has now.
        for (var bone = 0; !_applied && bone < _shown.Length; bone++) _shown[bone] = skeleton.Node.GetBonePose(bone);
        _applied = true;
        EaseFromHere();
        _playing = (Bind(chosen), 0);
        _last = chosen;
    }

    private RuntimeNativeNifAnimation Bind(string name)
    {
        if (_bound.TryGetValue(name, out var bound)) return bound;
        var clip = library.Ready(name)!;
        // The body is moved by where it walks, never by a gesture. Parts this body does not have are not missed.
        return _bound[name] = new(clip.File, clip.Sequence, skeleton, accumulationRoot: _ => { }, externalObjectTargets: new HashSet<string>());
    }
}
