using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Formats.Gamebryo;

internal sealed partial class RuntimeNifControllerPlayer
{
    private string? _pendingSequence;
    private bool _scriptSelected;

    internal void RequireManagedFiniteSequence(string name)
    {
        // A door built to go round would open again and again; it stops at its end like any other.
        if (_sequences.TryGetValue(name, out var turning) && turning.CycleType != 2 && turning.DirectClock is null)
            _sequences[name] = turning with { CycleType = 2 };
        if (SourceController < 0 || SourceSha256 is not { Length: 64 } || !SourceSha256.All(Uri.IsHexDigit) ||
            !_sequences.TryGetValue(name, out var sequence) || sequence.DirectClock is not null || sequence.CycleType != 2)
            throw new NotSupportedException("Door motion requires a finite managed source animation sequence.");
    }

    internal void RequestSourceSequence(string name, int initialization)
    {
        if (!_sequences.TryGetValue(name, out var sequence)) throw new KeyNotFoundException($"Unknown source animation group {name}.");
        if (SourceController < 0 || sequence.DirectClock is not null)
            throw new NotSupportedException("PlayGroup requires a managed object animation sequence.");
        if (initialization is < 0 or > 2) throw new InvalidDataException("PlayGroup initialization must be 0, 1 or 2.");
        var start = sequence.StartTime;
        if (initialization == 2)
        {
            var loops = sequence.TextKeys.Where(key => key.Value.Trim().Equals("loop start", StringComparison.OrdinalIgnoreCase)).ToArray();
            if (loops.Length > 1 || loops.Length == 0 && sequence.CycleType != 0)
                throw new NotSupportedException("Immediate-loop animation needs a unique authored loop start.");
            if (loops.Length == 1) start = loops[0].Time;
            if (start < sequence.StartTime || start >= sequence.StopTime)
                throw new InvalidDataException("Animation loop start is outside its sequence.");
        }
        _scriptSelected = true;
        if (initialization == 0 && Playing)
        {
            _pendingSequence = sequence.Name;
            return;
        }
        PlaySourceSequence(name);
        if (start != sequence.StartTime)
        {
            _elapsedSeconds = (start - sequence.StartTime) / sequence.Frequency;
            Apply(start);
        }
    }

    internal FalloutObjectAnimationSnapshot? CaptureScriptState() => !_scriptSelected ? null : CaptureObjectState();

    internal FalloutObjectAnimationSnapshot? CaptureObjectState() => _active is null ? null :
        new(SourceController, SourceSha256, _active.Name, _elapsedSeconds, _includeStart, _pendingSequence, _scriptSelected);

    internal void RestoreScriptState(FalloutObjectAnimationSnapshot state)
    {
        ValidateScriptState(state);
        RestoreObjectState(state);
    }

    internal void RestoreObjectState(FalloutObjectAnimationSnapshot state)
    {
        ValidateObjectState(state);
        if (!state.ScriptSelected && _sequences[state.Sequence].CycleType == 0 &&
            !CanRestoreImplicitLoop(_sequences[state.Sequence]))
        {
            // Older saves captured the generic sole-loop startup as if it had
            // a playback owner. Only the admitted default or an explicit
            // source request owns a placed object's managed continuation.
            Godot.GD.Print($"OPENNV_OBJECT_ANIMATION_STARTUP_CORRECTED model={SourceSha256} " +
                $"controller={SourceController} sequence={state.Sequence} formerAutomaticSeconds={state.ElapsedSeconds}");
            return;
        }
        PlaySourceSequence(state.Sequence);
        _scriptSelected = state.ScriptSelected;
        _elapsedSeconds = state.ElapsedSeconds;
        _includeStart = state.StartPending;
        _pendingSequence = state.PendingSequence;
        Apply(ResolveSourceTime(_active!, _elapsedSeconds));
        SetProcess(Playing || _includeStart || _pendingSequence is not null);
    }

    internal void ValidateScriptState(FalloutObjectAnimationSnapshot state)
    {
        if (!state.ScriptSelected) throw new InvalidDataException("Saved animation was not selected by a source command.");
        ValidateObjectState(state);
    }

    internal bool IsPlayingState(FalloutObjectAnimationSnapshot state)
    {
        ValidateScriptState(state);
        var sequence = _sequences[state.Sequence];
        return sequence.CycleType == 0 || ResolveSourceTime(sequence, state.ElapsedSeconds) < sequence.StopTime;
    }

    internal void ValidateObjectState(FalloutObjectAnimationSnapshot state)
    {
        state.Validate();
        if (SourceController < 0 || state.Controller != SourceController ||
            !state.Sha256.Equals(SourceSha256, StringComparison.OrdinalIgnoreCase) ||
            !_sequences.TryGetValue(state.Sequence, out var sequence) || sequence.DirectClock is not null ||
            state.PendingSequence is { } pending && (!_sequences.TryGetValue(pending, out var next) || next.DirectClock is not null))
            throw new NotSupportedException("Saved object animation differs from the winning model.");
    }
}
