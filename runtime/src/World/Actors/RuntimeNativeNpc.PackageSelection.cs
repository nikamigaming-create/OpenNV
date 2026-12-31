using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.World.Actors;

internal partial class RuntimeNativeNpc
{
    private sealed record PackageSelection(FalloutPluginRecord? Record, FalloutScriptPackage? Declaration, bool Forced = true);
    private PackageSelection? _requestedSelection;
    private FalloutFormKey? _selectedSourcePackage;
    private bool _sourceSelectionKnown;
    private string? _selectionCaptureBlocker;
    private Func<FalloutFormKey, FalloutFormKey, double>? _aiItemCount;

    private PackageSelection SelectSourcePackage()
    {
        _failedSelectionCondition = null;
        var selected = _aiWorld?.HandedPackage(Appearance.Reference!.Value, _packageEvents?.Active?.Form, _packageEvents?.Done == true) ??
            FalloutAiPackages.Select(_aiStack!, Appearance.Npc, EvaluateSelectionCondition, _templates, _aiClock,
                evaluateRunOn: true, eligible: package => _aiWorld?.PackageEligible(Appearance.Reference!.Value, package,
                    _aiClock, _packageEvents?.Active?.Form, _packageEvents?.Done == true) ??
                    throw new NotSupportedException("NPC package eligibility has no reference state owner."));
        if (_aiReferenceState is not null) _aiReferenceState.SelectionFailure = null;
        return new(selected, selected is null ? null : FalloutScriptPackage.Read(selected), Forced: false);
    }

    private PackageSelection? SelectAtBinding()
    {
        var random = _aiRandom.State;
        try { return SelectSourcePackage(); }
        catch (RuntimeNativeActorCombat.DetectionNotResidentException) when (!IsInsideTree() &&
            _failedSelectionCondition?.Kind == OpenNV.Runtime.Content.Definitions.FalloutConditionFunction.GetDetected)
        {
            // A detached cell has no physics space for line of sight. Keep
            // the validated save lifecycle through binding, then evaluate
            // against the published body before its next package decision.
            // The interrupted scan must not advance the random stream.
            _aiRandom.Restore(random);
            _failedSelectionCondition = null;
            _aiPollRemaining = 0;
            _aiQuestRevision = -1;
            var retained = _packageEvents?.Active;
            Godot.GD.Print($"OPENNV_NATIVE_DETECTION_DEFERRED reference={Appearance.Reference} retained={retained?.Form} reason=detached-cell");
            return retained is null ? null : new(_aiStack!.GetEffective(retained.Form), retained, Forced: false);
        }
    }

    internal void EvaluatePackages(bool reset)
    {
        if (_aiStack is null || _questState is null)
            throw new NotSupportedException("Actor package commands require the live AI owner.");
        if (Combat?.Dead == true || _aiWorld?.IsDead(Appearance.Reference!.Value) == true) return;
        if (_packageEvents?.Error is { } eventError) throw new NotSupportedException(eventError);
        // EVP evaluates source conditions now. Procedure binding/movement is
        // performed by the ordinary actor frame, as it is for creatures. A
        // later native procedure fault is not the result of this void command.
        // Retain the selected result so random predicates are not drawn twice.
        var selected = SelectSourcePackage();
        if (_aiReferenceState is not null) ClearBindingFailure();
        if (reset)
        {
            _aiError = null;
            _packageIdleError = null;
        }
        _requestedSelection = selected with { Forced = true };
        if (_aiReferenceState is { } state) state.PendingPackageSelection = null;
        _selectedSourcePackage = selected.Record?.FormKey;
        _sourceSelectionKnown = true;
        _aiQuestRevision = -1;
        _aiPollRemaining = 0;
        BlockSelectionCapture(OpenNV.Runtime.World.Cells.FalloutActorPendingPackageSelection.CaptureBlocker);
    }

    private void BlockSelectionCapture(string message)
    {
        if (_aiReferenceState is not { } state) return;
        // Cell replacement binds this controller before retiring the previous
        // presentation. Adopt the same source failure through that current
        // binding; a stale or unrelated owner cannot replace another blocker.
        if (state.ProcedureCaptureBlocker is not null && state.ProcedureCaptureBlocker != _selectionCaptureBlocker &&
            (state.ProcedureCaptureBlocker != message ||
                !ReferenceEquals(state.CanCapturePackageBindingFailure, _bindingFailureReady) ||
                !ReferenceEquals(state.CapturePackageBindingFailure, _bindingFailureCapture))) return;
        state.ProcedureCaptureBlocker = _selectionCaptureBlocker = message;
    }

    private void ClearSelectionCapture()
    {
        if (_aiReferenceState is { } state && state.ProcedureCaptureBlocker == _selectionCaptureBlocker)
            state.ProcedureCaptureBlocker = null;
        _selectionCaptureBlocker = null;
    }
}
