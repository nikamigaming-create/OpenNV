using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Gameplay.State;

// Queue, AP reservation and one-time shot publication are shared gameplay state.
// Presentation supplies a current source-backed target sample; attacks remain
// ordinary weapon actions through the existing projectile and damage owners.
internal sealed class FalloutVatsSession(FalloutPlayerVitals vitals)
{
    internal enum Phase { Selecting, Executing, Completed, Cancelled, Faulted }
    internal sealed record Target(FalloutFormKey Reference, byte Part, string ActorName, string PartName,
        float Chance, float ActionPointCost, bool Visible, FalloutFormKey Base, int PartActorValue);
    internal sealed record Attack(long Ordinal, FalloutFormKey Weapon, Guid WeaponInstance, Target Target, bool Success, double? Roll,
        FalloutVatsAction Action, FalloutVatsMove? Move = null);
    internal sealed record Impact(long Ordinal, FalloutFormKey Reference, byte Part, float HealthBefore, float HealthAfter);
    internal sealed class Publication(FalloutVatsSession owner, long ordinal)
    {
        internal FalloutVatsSession Owner => owner;
        internal long Ordinal => ordinal;
    }
    private readonly List<Attack> _queue = [];
    private readonly HashSet<long> _committed = [];
    private readonly HashSet<Publication> _publications = [];
    private readonly List<Impact> _impacts = [];
    private long _ordinal;
    private int _next;
    internal Phase CurrentPhase { get; private set; }
    internal string? Error { get; private set; }
    internal IReadOnlyList<Attack> Queue => _queue.ToArray();
    internal float AvailableActionPoints => vitals.State.ExactActionPoints;
    internal float ReservedActionPoints => _queue.Skip(_next).Sum(attack => attack.Target.ActionPointCost);
    internal Attack? CurrentAttack => CurrentPhase == Phase.Executing && _next < _queue.Count ? _queue[_next] : null;
    internal int CompletedAttacks => _next;
    internal bool CurrentShotCommitted => CurrentAttack is { } attack && _committed.Contains(attack.Ordinal);
    internal int PendingPublications => _publications.Count;
    internal IReadOnlyList<Impact> Impacts => _impacts.ToArray();

    internal void Add(FalloutFormKey weapon, Guid weaponInstance, Target target, Func<uint> nextRandom, bool alwaysHit,
        FalloutVatsAction action, FalloutVatsMove? move = null)
    {
        Require(Phase.Selecting);
        if (weaponInstance == Guid.Empty || !target.Visible || !float.IsFinite(target.Chance) || target.Chance is < 0 or > 100 ||
            !float.IsFinite(target.ActionPointCost) || target.ActionPointCost < 0 || target.Reference.ObjectId == 0 || target.Part > 14 ||
            target.Base.ObjectId == 0 || !Enum.IsDefined(action))
            throw new InvalidOperationException("The selected VATS body part is unavailable.");
        if (ReservedActionPoints + target.ActionPointCost > AvailableActionPoints)
            throw new InvalidOperationException("Not enough action points for another attack.");
        var roll = alwaysHit ? (double?)null : nextRandom() / 4294967296.0;
        _queue.Add(new(checked(++_ordinal), weapon, weaponInstance, target, alwaysHit || target.Chance / 100 >= roll!.Value, roll, action, move));
    }

    internal void RemoveLast()
    {
        Require(Phase.Selecting);
        if (_queue.Count > 0) _queue.RemoveAt(_queue.Count - 1);
    }

    internal void Execute()
    {
        Require(Phase.Selecting);
        if (_queue.Count == 0) throw new InvalidOperationException("Queue at least one VATS attack.");
        if (ReservedActionPoints > AvailableActionPoints) throw new InvalidOperationException("Queued action points are no longer available.");
        CurrentPhase = Phase.Executing;
    }

    internal void ApplyActorLineOfSight(long ordinal, Func<bool> canSeeActor)
    {
        var attack = CurrentAttack ?? throw new InvalidOperationException("VATS has no current queued attack.");
        if (attack.Ordinal != ordinal || CurrentShotCommitted)
            throw new InvalidOperationException("VATS sight outcome no longer owns the pending action.");
        // Sight can downgrade a chosen success. It neither redraws the roll nor
        // removes the queued shot, spends AP, or promotes an existing miss.
        if (attack.Success && !canSeeActor()) _queue[_next] = attack with { Success = false };
    }

    internal void CommitShot(long ordinal)
    {
        var attack = CurrentAttack ?? throw new InvalidOperationException("VATS has no current queued attack.");
        if (attack.Ordinal != ordinal || _committed.Contains(ordinal))
            throw new InvalidOperationException("This VATS attack has already published its action-point cost.");
        if (attack.Target.ActionPointCost > 0) vitals.SpendActionPoints(attack.Target.ActionPointCost);
        _committed.Add(ordinal);
    }

    internal bool CanCompleteAttack(bool weaponActionPending, int pendingDischarges)
    {
        var attack = CurrentAttack ?? throw new InvalidOperationException("VATS has no current queued attack.");
        if (pendingDischarges < 0) throw new ArgumentOutOfRangeException(nameof(pendingDischarges));
        // A retired session's projectile still blocks global save admission,
        // but cannot become this action's completion obligation.
        return !weaponActionPending && pendingDischarges == 0 &&
            !_publications.Any(publication => publication.Ordinal == attack.Ordinal);
    }

    internal void CompleteAttack(bool fired)
    {
        var attack = CurrentAttack ?? throw new InvalidOperationException("VATS has no current queued attack.");
        if (fired != _committed.Contains(attack.Ordinal)) throw new InvalidOperationException("VATS shot and AP publication disagree.");
        if (!CanCompleteAttack(false, 0))
            throw new InvalidOperationException("VATS attack still owns unfinished projectile publications.");
        ++_next;
        if (_next == _queue.Count) CurrentPhase = Phase.Completed;
    }

    internal void Cancel()
    {
        if (CurrentPhase is Phase.Completed or Phase.Cancelled or Phase.Faulted) return;
        CurrentPhase = Phase.Cancelled;
    }

    internal Publication BeginPublication()
    {
        var attack = CurrentAttack ?? throw new InvalidOperationException("Projectile publication has no queued VATS action.");
        var publication = new Publication(this, attack.Ordinal);
        _publications.Add(publication);
        return publication;
    }

    internal void FinishPublication(Publication publication)
    {
        if (!ReferenceEquals(publication.Owner, this) || !_publications.Remove(publication))
            throw new InvalidOperationException("VATS projectile publication has no retained owner or finished twice.");
    }

    internal void RecordImpact(long ordinal, FalloutFormKey reference, byte part, float before, float after)
    {
        if (!_queue.Any(attack => attack.Ordinal == ordinal) || !float.IsFinite(before) || !float.IsFinite(after))
            throw new InvalidDataException("VATS impact has no actual queued action/health result.");
        _impacts.Add(new(ordinal, reference, part, before, after));
    }

    internal void Fail(Exception error)
    {
        Error ??= error.Message;
        CurrentPhase = Phase.Faulted;
    }
    private void Require(Phase phase)
    {
        if (CurrentPhase != phase) throw new InvalidOperationException("VATS action is unavailable in this phase.");
    }
}
