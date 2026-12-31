namespace OpenNV.Runtime.Content;

// Head targets have independent stored references and enabled flags. The
// cached selection is used for new-target notification, not as the selection
// authority. In particular StopLook does not immediately refresh that cache.
internal sealed class FalloutHeadTrackingState
{
    private readonly FalloutFormKey?[] _targets = new FalloutFormKey?[6];
    private readonly bool[] _enabled = new bool[6];
    private readonly float _defaultHoldSeconds;
    // A listener can be addressed by several live SayTo channels. Their
    // lifetimes overlap and their callbacks can complete in either order.
    private readonly List<(object Owner, FalloutFormKey Target)> _speechLooks = [];

    internal FalloutHeadTrackingState(float defaultHoldSeconds)
    {
        if (!float.IsFinite(defaultHoldSeconds) || defaultHoldSeconds < 0)
            throw new InvalidDataException("Head-tracking default hold duration is invalid.");
        _defaultHoldSeconds = defaultHoldSeconds;
    }

    internal float DefaultHoldSeconds { get; private set; }
    internal FalloutFormKey? CachedTarget { get; private set; }
    internal long Revision { get; private set; }
    internal long TargetRevision { get; private set; }
    internal IEnumerable<(int Priority, FalloutFormKey? Target, bool Enabled)> Slots =>
        _targets.Select((target, index) => (index, target, _enabled[index]));
    internal FalloutFormKey? SelectedTarget => Enumerable.Range(0, _targets.Length).Reverse()
        .Where(index => _enabled[index]).Select(index => _targets[index]).FirstOrDefault(target => target is not null);
    internal bool CanSelectDefault => DefaultHoldSeconds <= 0 && !_enabled.Skip(1).Any(value => value);

    internal FalloutHeadTrackingTargets Capture() => new(_defaultHoldSeconds, DefaultHoldSeconds,
        Slots.Select(slot => new FalloutHeadTrackingSlot(slot.Target, slot.Enabled)).ToArray(),
        CachedTarget, Revision, TargetRevision);

    internal void ValidateRestore(FalloutHeadTrackingTargets saved)
    {
        saved.Validate();
        if (saved.SourceHoldSeconds != _defaultHoldSeconds)
            throw new InvalidDataException("Saved head hold timer differs from its retained source setting.");
    }

    internal void Restore(FalloutHeadTrackingTargets saved)
    {
        ValidateRestore(saved);
        _speechLooks.Clear();
        for (var index = 0; index < _targets.Length; index++)
        {
            _targets[index] = saved.Slots[index].Target;
            _enabled[index] = saved.Slots[index].Enabled;
        }
        DefaultHoldSeconds = saved.DefaultHoldSeconds;
        CachedTarget = saved.CachedTarget;
        Revision = saved.Revision;
        TargetRevision = saved.TargetRevision;
    }

    internal void SetTarget(int priority, FalloutFormKey? target)
    {
        if ((uint)priority >= _targets.Length) throw new ArgumentOutOfRangeException(nameof(priority));
        _targets[priority] = target;
        _enabled[priority] = target is not null;
        Revision++;
        if (target is not null) RefreshSelection();
    }

    internal void Look(FalloutFormKey target) => SetTarget(2, target);

    internal void BeginActionLook(FalloutFormKey target)
    {
        // SayTo clears a scripted Look before publishing its action target.
        SetTarget(2, null);
        SetTarget(1, target);
    }

    internal void BeginSpeechLook(object owner, FalloutFormKey target)
    {
        ArgumentNullException.ThrowIfNull(owner);
        // Reciprocal self-speech publishes both writes but has one lifetime.
        _speechLooks.RemoveAll(look => ReferenceEquals(look.Owner, owner));
        _speechLooks.Add((owner, target));
        BeginActionLook(target);
    }

    internal void EndSpeechLook(object owner, bool reciprocalSelf)
    {
        var index = _speechLooks.FindIndex(look => ReferenceEquals(look.Owner, owner));
        if (index < 0) return;
        _speechLooks.RemoveAt(index);
        if (index < _speechLooks.Count) return;
        StopActionLook();
        if (reciprocalSelf) StopActionLook();
        // Resuming an older channel is not a new SayTo. Preserve any later
        // scripted Look occupying slot two.
        if (_speechLooks.Count > 0) SetTarget(1, _speechLooks[^1].Target);
    }

    internal void StopLook() => StopLookSlot(2);
    internal void StopActionLook() => StopLookSlot(1);

    private void StopLookSlot(int slot)
    {
        var previous = _targets[slot];
        _targets[slot] = null;
        _enabled[slot] = false;
        _targets[0] = previous;
        // Preserve slot zero's enabled flag; copying the reference alone does
        // not acquire the missing automatic/default head-target owner.
        DefaultHoldSeconds = _defaultHoldSeconds;
        Revision++;
    }

    internal void Advance(float seconds, Func<FalloutFormKey, bool> isLoaded)
    {
        if (!float.IsFinite(seconds) || seconds < 0) throw new ArgumentOutOfRangeException(nameof(seconds));
        if (DefaultHoldSeconds > 0) DefaultHoldSeconds -= seconds;
        var invalidated = false;
        for (var index = 0; index < _targets.Length; index++)
        {
            if (!_enabled[index] || _targets[index] is not { } target || isLoaded(target)) continue;
            _enabled[index] = false;
            invalidated = true;
        }
        if (!invalidated) return;
        Revision++;
        RefreshSelection();
    }

    private void RefreshSelection()
    {
        var selected = SelectedTarget;
        if (selected == CachedTarget) return;
        CachedTarget = selected;
        TargetRevision++;
    }
}
