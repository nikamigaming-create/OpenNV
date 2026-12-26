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

    private void RememberPose(int next)
    {
        _before = [.. Enumerable.Range(0, _skeleton.Node.GetBoneCount()).Select(bone => _skeleton.Node.GetBonePose(bone))];
        _merges = next is LiesLeft or LiesRight ? SecondsToFall : SecondsToMerge;
        _merging = _merges;
    }

    // A clip leaves alone what it does not move, so the mixture of the last picture has to go first.
    private void ForgetMerged()
    {
        if (_before.Length == 0) return;
        _skeleton.ResetSourceBonePoses();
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
