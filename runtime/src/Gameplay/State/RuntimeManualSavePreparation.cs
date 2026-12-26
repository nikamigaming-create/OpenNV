using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Gameplay.State;

internal enum RuntimeManualSaveOrigin { PlayerInput, SessionMenu, DiagnosticCheckpoint }
internal enum RuntimeManualSavePreparationPhase { DrainingFiniteNativeAudio, Capturing, Completed, Failed, Cancelled, Writing }
internal static class RuntimeManualSaveAdmissionWait
{
    // Only a running world can finish an initialization or a spoken line.
    // A deadline never proves completion. Recheck full admission every frame.
    internal static bool ShouldWait(RuntimeManualSaveAdmission admission, bool paused, ulong started, ulong now, ulong exteriorProgress = 0)
    {
        admission.Validate();
        // Renew the exterior stall window only after a grid read or an upload finishes.
        // The owning request retains its absolute 180-second limit across all phases.
        if (admission.Blocker == "exterior-cell-entry") started = Math.Max(started, exteriorProgress);
        if (now < started) throw new InvalidDataException("Manual save admission clock regressed.");
        if (paused || admission.Kind != RuntimeManualSaveAdmissionKind.Refused) return false;
        return admission.Blocker switch
        {
            "actor-procedure-initialization" or "script-in-progress" or "player-move" => now - started < 15000,
            "exterior-cell-entry" or "regional-reference-gameplay-binding" or "actor-corpse-continuation" => now - started < 60000,
            "spoken-line-playing" => now - started < 90000,
            "dialogue-in-progress" => now - started < 180000,
            _ => false
        };
    }
}
internal sealed record RuntimeManualSavePreparationReceipt(ulong StartedPhase, ulong StartedMilliseconds,
    ulong MaximumWaitMilliseconds, RuntimeManualSavePreparationPhase Phase,
    IReadOnlyList<FalloutFiniteSoundVoice> Voices, IReadOnlyList<FalloutFiniteSoundVoice> RemainingVoices);

internal static class RuntimeManualSaveSourceBoundary
{
    internal static RuntimeManualSaveAdmission Observe(FalloutScriptManualSaveRequests requests, bool autoSaveWriting = false)
    {
        if (requests.WritingRequestedSlot)
            return new(RuntimeManualSaveAdmissionKind.Refused, "source-manual-save-writing");
        try { requests.RequireCapture(); }
        catch (NotSupportedException error)
        {
            return new(RuntimeManualSaveAdmissionKind.Refused,
                $"source-manual-save: {error.Message} generation={requests.Receipt?.Generation} disposition={requests.Receipt?.Disposition ?? "entered-source-invocation"}");
        }
        return autoSaveWriting ? new(RuntimeManualSaveAdmissionKind.Refused, "concurrent-auto-save") :
            new(RuntimeManualSaveAdmissionKind.Ready);
    }
}

internal sealed class RuntimeManualSavePreparation
{
    internal const ulong MaximumWaitMilliseconds = 60000;
    private ulong _lastPhase, _lastMilliseconds;
    internal RuntimeManualSavePreparationReceipt Receipt { get; private set; }

    internal RuntimeManualSavePreparation(ulong phase, ulong milliseconds, RuntimeManualSaveAdmission admission,
        IReadOnlyList<FalloutFiniteSoundVoice> preparedVoices, ulong maximumWaitMilliseconds = MaximumWaitMilliseconds)
    {
        admission.Validate();
        if (maximumWaitMilliseconds == 0 || maximumWaitMilliseconds > MaximumWaitMilliseconds)
            throw new ArgumentOutOfRangeException(nameof(maximumWaitMilliseconds));
        if (admission.Kind == RuntimeManualSaveAdmissionKind.Refused)
            throw new NotSupportedException(admission.Blocker);
        ValidateVoices(preparedVoices);
        if (!SameVoices(preparedVoices, admission.Voices ?? []))
            throw new NotSupportedException("Complete-save admission does not cover the exact prepared native finite set.");
        var voices = Array.AsReadOnly(preparedVoices.ToArray());
        Receipt = new(phase, milliseconds, maximumWaitMilliseconds,
            voices.Count == 0 ? RuntimeManualSavePreparationPhase.Capturing : RuntimeManualSavePreparationPhase.DrainingFiniteNativeAudio,
            voices, voices);
        _lastPhase = phase;
        _lastMilliseconds = milliseconds;
    }

    internal RuntimeManualSaveAdmission Observe(ulong phase, ulong milliseconds,
        IReadOnlyList<FalloutFiniteSoundVoice> nativePending, RuntimeManualSaveAdmission admission)
    {
        admission.Validate();
        ValidateVoices(nativePending);
        if (phase < _lastPhase || milliseconds < _lastMilliseconds)
            throw new InvalidDataException("Save-preparation phase or monotonic clock regressed.");
        _lastPhase = phase;
        _lastMilliseconds = milliseconds;
        if (milliseconds - Receipt.StartedMilliseconds > Receipt.MaximumWaitMilliseconds)
            return new(RuntimeManualSaveAdmissionKind.Refused, "Finite native save preparation exceeded its bounded wait; no save was committed.");
        if (nativePending.Any(voice => !Receipt.RemainingVoices.Contains(voice)))
            throw new FalloutFiniteSoundSaveDrainInvalidatedException("Save preparation acquired a new, changed or resumed source/native generation.");
        Receipt = Receipt with
        {
            RemainingVoices = Array.AsReadOnly(nativePending.ToArray()),
            Phase = nativePending.Count == 0 ? RuntimeManualSavePreparationPhase.Capturing :
                RuntimeManualSavePreparationPhase.DrainingFiniteNativeAudio
        };
        if (admission.Kind == RuntimeManualSaveAdmissionKind.Refused) return admission;
        if (!SameVoices(nativePending, admission.Voices ?? []))
            throw new InvalidDataException("Save admission and genuine native Finished receipts disagree.");
        return admission;
    }

    private static bool SameVoices(IReadOnlyList<FalloutFiniteSoundVoice> left, IReadOnlyList<FalloutFiniteSoundVoice> right) =>
        left.Count == right.Count && left.All(right.Contains);
    private static void ValidateVoices(IReadOnlyList<FalloutFiniteSoundVoice> voices)
    {
        foreach (var voice in voices) (voice ?? throw new InvalidDataException("Save preparation has a missing voice.")).Validate();
        if (voices.DistinctBy(voice => (voice.Reference, voice.Generation)).Count() != voices.Count)
            throw new InvalidDataException("Save preparation repeats a source generation.");
    }
}

internal static class RuntimeManualSaveFeedback
{
    internal static string Describe(RuntimeManualSaveReceipt receipt)
    {
        // The receipt and log preserve every technical error and source slot.
        // Only the user's own verified write can display a success notice.
        return receipt.Disposition switch
        {
            "pending" when receipt.Preparation is null && receipt.WaitingFor is "spoken-line-playing" or "dialogue-in-progress" =>
                "Saving after dialogue...",
            "pending" when receipt.Preparation is null => "Waiting to save...",
            "pending" => "Saving...",
            "completed" when receipt.CommittedSlot is { } slot && slot.Id == receipt.Slot.ToString("N") && File.Exists(slot.Path) =>
                "Game saved.",
            "failed" when receipt.Error is "speech" or "conversation" or "spoken-line-playing" or "dialogue-in-progress" =>
                "Game not saved. Try again after dialogue.",
            "failed" when receipt.Error is "actor-procedure-initialization" or "player-move" or "script-in-progress" or "unsupported-native-menu" or
                "exterior-cell-entry" or "regional-reference-gameplay-binding" or "actor-corpse-continuation" =>
                "Game not saved. Try again in a moment.",
            "failed" => "Could not save the game.",
            "cancelled" => "Save cancelled.",
            _ => throw new InvalidDataException("Manual save has no verified visible disposition.")
        };
    }
}
