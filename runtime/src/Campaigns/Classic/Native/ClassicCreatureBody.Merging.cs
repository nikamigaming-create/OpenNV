using Godot;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>Going over from one motion into the next: the body starts as it stood and is wholly in the new motion a moment later.</summary>
internal sealed partial class ClassicCreatureBody
{
    /// <summary>The states above those of the original, for animals of the open land: how they lie or go down, and habits of their kind.</summary>
    internal const int LiesLeft = 100, LiesRight = 101, GoesDown = 102, FirstHabit = 110;
    private const float SecondsToMerge = .26f, SecondsToFall = .62f;

    private Transform3D[] _before = [];
    private float _merging, _merges = SecondsToMerge;

    /// <summary>The habits it has clips for.</summary>
    internal IEnumerable<int> Habits => _actions.Keys.Where(state => state >= FirstHabit).Order();

    private Transform3D[] PoseNow() => [.. Enumerable.Range(0, _skeleton.Node.GetBoneCount()).Select(bone => _skeleton.Node.GetBonePose(bone))];

    private void Restore(Transform3D[] pose)
    {
        for (var bone = 0; bone < pose.Length; bone++) _skeleton.Node.SetBonePose(bone, pose[bone]);
    }

    // A knockdown has a recovery. For a fatal blow keep the descent and stop when the body is lowest.
    // Use the animated skeleton, since different species and sequences recover at different times.
    private (float Standing, float Fallen) Knockdown()
    {
        const int samples = 32;
        var sequence = _animation.Sequence;
        var heights = new float[samples + 1];
        try
        {
            for (var step = 0; step <= samples; step++)
            {
                var fraction = step / (float)samples;
                _animation.ApplySourceTime(Mathf.Lerp(sequence.StartTime, sequence.StopTime, fraction));
                var height = 0f;
                for (var bone = 0; bone < _skeleton.Node.GetBoneCount(); bone++)
                    height += _skeleton.Node.GetBoneGlobalPose(bone).Origin.Y;
                heights[step] = height;
            }
        }
        finally
        {
            Restore(_restPose);
            ClearRoot(sequence);
        }
        var lowest = heights.Min();
        var highest = heights.Max();
        if (!float.IsFinite(highest - lowest) || highest <= lowest)
            throw new InvalidDataException($"No fall in knockdown clip {sequence.Name}.");
        // Some files begin on the ground and contain only the recovery. Follow those keys backwards.
        var standing = heights[0] >= lowest + .8f * (highest - lowest) ? 0 :
            heights[^1] >= lowest + .8f * (highest - lowest) ? samples : Array.IndexOf(heights, highest);
        return (standing / (float)samples, Array.IndexOf(heights, lowest) / (float)samples);
    }

    private void RememberPose(int next)
    {
        _before = PoseNow();
        _merges = next is LiesLeft or LiesRight ? SecondsToFall : SecondsToMerge;
        _merging = _merges;
    }

    // A clip leaves alone what it does not move, so the mixture of the last picture has to go first.
    private void ForgetMerged()
    {
        if (_before.Length == 0) return;
        Restore(_restPose);
        ClearRoot(_animation.Sequence);
        if (_merging <= 0) _before = [];
    }

    private void Merge()
    {
        if (_before.Length == 0) return;
        var there = 1 - _merging / _merges;
        // Something that falls gathers speed. Everything else starts and ends softly.
        var share = _merges == SecondsToFall ? there * there : Mathf.SmoothStep(0, 1, there);
        for (var bone = 0; bone < _before.Length; bone++)
            _skeleton.Node.SetBonePose(bone, _before[bone].InterpolateWith(_skeleton.Node.GetBonePose(bone), share));
    }
}
