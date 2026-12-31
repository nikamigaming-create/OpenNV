using System.Buffers.Binary;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;

namespace OpenNV.Runtime.World.Cells;

/// <summary>One thing a script changed about the world that no plugin record holds: who it is about, what else it names, and its value.</summary>
internal sealed record FalloutScriptFact(FalloutScriptFactKind Kind, FalloutFormKey Subject, FalloutFormKey? Other, double Number, FalloutFormKey? Form);

internal enum FalloutScriptFactKind
{
    CellOwner, OwnerCleared, ActorName, CellName, CellImageSpace, MerchantContainer, ItemValue, Disposition,
    FactionReaction, PlayerEnemy, Spell, ActorStopped, ForceSneak, PowerArmorTraining, Eaten, ZoneRespawns, NavMeshClosed, CriticalStage,
    MinorCrimes, MajorCrimes, TrespassWarnings, DeathCause, AshPile, ForceFlee, CellPublic, Scale, CaughtPocket, CaughtStealing,
    Murders, MurderGrudge, VatsTarget,
    InteractionDisabled, CombatDisabled, NotEdible, SecuritronFace,
    ToldToWait, DistantLandInRuins, WaterChanged,
}

// Everything scripts can say about the world that is neither in a record nor already kept by an owner of its own. Each kind
// has a reader where that part of the game is decided; a save keeps the whole table.
internal sealed partial class FalloutReferenceWorld
{
    private readonly Dictionary<(FalloutScriptFactKind Kind, FalloutFormKey Subject, FalloutFormKey? Other), FalloutScriptFact> _scriptFacts = [];
    internal long ScriptFactRevision { get; private set; }

    internal FalloutScriptFact? ScriptFact(FalloutScriptFactKind kind, FalloutFormKey subject, FalloutFormKey? other = null) =>
        _scriptFacts.GetValueOrDefault((kind, subject, other));

    internal void SetScriptFact(FalloutScriptFactKind kind, FalloutFormKey subject, double number, FalloutFormKey? form = null, FalloutFormKey? other = null)
    {
        var fact = new FalloutScriptFact(kind, subject, other, number, form);
        RequireScriptFact(fact);
        _scriptFacts[(kind, subject, other)] = fact;
        ++ScriptFactRevision;
        TellRecords(fact, true);
    }

    // What shuts a piece of ground or changes a water is asked of the records themselves, wherever ground is walked and water is drawn.
    private void TellRecords(FalloutScriptFact fact, bool holds)
    {
        if (fact.Kind == FalloutScriptFactKind.NavMeshClosed) records.CloseNavigation(fact.Subject, holds && fact.Number != 0);
        else if (fact.Kind == FalloutScriptFactKind.WaterChanged) records.ChangeWater(fact.Subject, holds ? fact.Form : null);
    }

    internal void ForgetScriptFact(FalloutScriptFactKind kind, FalloutFormKey subject, FalloutFormKey? other = null)
    {
        if (!_scriptFacts.Remove((kind, subject, other), out var forgotten)) return;
        TellRecords(forgotten, false);
        ++ScriptFactRevision;
    }

    internal IReadOnlyList<FalloutScriptFact> CaptureScriptFacts() => [.. _scriptFacts.Values.OrderBy(fact => fact.Kind)
        .ThenBy(fact => fact.Subject.ToString(), StringComparer.Ordinal).ThenBy(fact => fact.Other?.ToString(), StringComparer.Ordinal)];

    internal void RestoreScriptFacts(IReadOnlyList<FalloutScriptFact>? saved)
    {
        var admitted = new Dictionary<(FalloutScriptFactKind, FalloutFormKey, FalloutFormKey?), FalloutScriptFact>();
        foreach (var fact in saved ?? [])
        {
            RequireScriptFact(fact ?? throw new InvalidDataException("A saved script fact is absent."));
            if (!admitted.TryAdd((fact.Kind, fact.Subject, fact.Other), fact)) throw new InvalidDataException("A saved script fact repeats.");
        }
        foreach (var old in _scriptFacts.Values) TellRecords(old, false);
        _scriptFacts.Clear();
        foreach (var (key, fact) in admitted) _scriptFacts.Add(key, fact);
        foreach (var told in admitted.Values) TellRecords(told, true);
        ++ScriptFactRevision;
    }

    private void RequireScriptFact(FalloutScriptFact fact)
    {
        if (!Enum.IsDefined(fact.Kind) || !double.IsFinite(fact.Number)) throw new InvalidDataException("A script fact has no valid kind or value.");
        void Is(FalloutFormKey? form, params string[] signatures)
        {
            if (form is not { } key || key != records.RuntimeFormKey(0x14) && !signatures.Contains(records.GetEffective(key).Signature))
                throw new InvalidDataException($"A script fact of kind {fact.Kind} names {form}, which is not {string.Join(" or ", signatures)}.");
        }
        switch (fact.Kind)
        {
            case FalloutScriptFactKind.CellOwner:
                Is(fact.Subject, "CELL");
                Is(fact.Form, "NPC_", "FACT");
                break;
            case FalloutScriptFactKind.CellImageSpace:
                Is(fact.Subject, "CELL");
                Is(fact.Form, "IMGS");
                break;
            case FalloutScriptFactKind.CellName:
                Is(fact.Subject, "CELL");
                Is(fact.Form, "MESG", "NPC_", "CREA", "MISC", "ACTI", "CELL");
                break;
            case FalloutScriptFactKind.CellPublic:
                Is(fact.Subject, "CELL");
                break;
            case FalloutScriptFactKind.InteractionDisabled:
                Is(fact.Subject, "REFR", "ACHR", "ACRE");
                break;
            case FalloutScriptFactKind.SecuritronFace:
                Is(fact.Subject, "ACRE");
                break;
            case FalloutScriptFactKind.OwnerCleared:
                Is(fact.Subject, "REFR", "ACHR", "ACRE");
                break;
            case FalloutScriptFactKind.MerchantContainer:
                Is(fact.Subject, "ACHR", "ACRE");
                Is(fact.Form, "REFR");
                break;
            case FalloutScriptFactKind.ActorName or FalloutScriptFactKind.ActorStopped or FalloutScriptFactKind.ForceSneak or FalloutScriptFactKind.ForceFlee or
                FalloutScriptFactKind.Eaten or FalloutScriptFactKind.PowerArmorTraining or FalloutScriptFactKind.CombatDisabled or FalloutScriptFactKind.NotEdible:
                Is(fact.Subject, "ACHR", "ACRE", "NPC_", "CREA");
                break;
            case FalloutScriptFactKind.Disposition:
                Is(fact.Subject, "ACHR", "ACRE");
                Is(fact.Other, "ACHR", "ACRE");
                break;
            case FalloutScriptFactKind.FactionReaction:
                Is(fact.Subject, "FACT");
                Is(fact.Other, "FACT");
                break;
            case FalloutScriptFactKind.PlayerEnemy or FalloutScriptFactKind.MurderGrudge:
                Is(fact.Subject, "FACT");
                break;
            case FalloutScriptFactKind.Spell:
                Is(fact.Subject, "ACHR", "ACRE");
                Is(fact.Other, "SPEL");
                break;
            case FalloutScriptFactKind.CaughtStealing:
                Is(fact.Subject, "NPC_", "CREA", "FACT", "ACHR");
                break;
            case FalloutScriptFactKind.Murders:
                Is(fact.Subject);
                break;
            case FalloutScriptFactKind.ZoneRespawns:
                Is(fact.Subject, "ECZN");
                break;
            case FalloutScriptFactKind.CriticalStage or FalloutScriptFactKind.MinorCrimes or FalloutScriptFactKind.MajorCrimes or
                FalloutScriptFactKind.TrespassWarnings or FalloutScriptFactKind.DeathCause or FalloutScriptFactKind.CaughtPocket:
                Is(fact.Subject, "ACHR", "ACRE");
                break;
            case FalloutScriptFactKind.VatsTarget:
                Is(fact.Subject, "REFR", "ACHR", "ACRE", "PGRE");
                break;
            case FalloutScriptFactKind.AshPile:
                Is(fact.Subject, "REFR");
                Is(fact.Form, "ACHR", "ACRE");
                break;
            case FalloutScriptFactKind.NavMeshClosed:
                Is(fact.Subject, "NAVM");
                break;
            case FalloutScriptFactKind.ToldToWait:
                Is(fact.Subject, "ACHR", "ACRE");
                Is(fact.Form, "PACK");
                break;
            case FalloutScriptFactKind.DistantLandInRuins:
                Is(fact.Subject);
                break;
            case FalloutScriptFactKind.WaterChanged:
                Is(fact.Subject, "WATR");
                Is(fact.Form, "WATR");
                break;
            default:
                _ = records.GetEffective(fact.Subject);
                break;
        }
    }

    private Dictionary<FalloutFormKey, bool> _vatsTargets = [];
    private long _vatsTargetRevision = -1;

    /// <summary>What scripts have opened to aiming in V.A.T.S., or closed to it. Everything else goes by its record.</summary>
    internal IReadOnlyDictionary<FalloutFormKey, bool> VatsTargets
    {
        get
        {
            if (_vatsTargetRevision != ScriptFactRevision)
                (_vatsTargets, _vatsTargetRevision) = (_scriptFacts.Values.Where(fact => fact.Kind == FalloutScriptFactKind.VatsTarget).ToDictionary(fact => fact.Subject, fact => fact.Number != 0), ScriptFactRevision);
            return _vatsTargets;
        }
    }

    // Reputation. AddReputation names one of five steps, whose sizes the game settings hold.
    private static readonly string[] ReputationSteps =
        ["fReputationBumpVeryMinor", "fReputationBumpMinor", "fReputationBumpAverage", "fReputationBumpMajor", "fReputationBumpVeryMajor"];

    /// <summary>Moves one side of a reputation by a named step (1 to 5; the one script that asks for more gets the largest).</summary>
    internal void StepReputation(FalloutFormKey form, double axis, double step, bool add)
    {
        if (!double.IsFinite(step) || step != Math.Truncate(step) || step < 1) throw new InvalidDataException("Reputation step must be a whole number from one.");
        MoveReputation(form, axis, FalloutGameSettingFloats.Read(records, ReputationSteps[(int)Math.Min(step, ReputationSteps.Length) - 1]) * (add ? 1 : -1));
    }

    /// <summary>Moves one side of a reputation by so many points, never below nothing nor above what the reputation holds.</summary>
    internal void MoveReputation(FalloutFormKey form, double axis, double points)
    {
        var before = (ReputationTier(form, 1), ReputationTier(form, 0));
        SetReputation(form, axis, Math.Clamp(Reputation(form, axis) + points, 0, ReputationSource(form).Capacity));
        var after = (Fame: ReputationTier(form, 1), Infamy: ReputationTier(form, 0));
        if (after != before) StandingChanged?.Invoke(form, after.Fame, after.Infamy);
    }

    /// <summary>What a people thinks of the player has a new name. A value that is set outright says nothing.</summary>
    internal Action<FalloutFormKey, int, int>? StandingChanged { get; set; }

    /// <summary>GetReputationThreshold: how a group sees the player, as seen from both sides (0), the good (1) or the bad (2).</summary>
    internal int ReputationStanding(FalloutFormKey form, double selector) => selector is 0 or 1 or 2
        ? ReputationThreshold(form, (byte)selector) : throw new InvalidDataException("Reputation standing selector must be zero, one or two.");

    // Factions that hold something against the player.
    internal bool PlayerEnemy(FalloutFormKey faction) => ScriptFact(FalloutScriptFactKind.PlayerEnemy, FactionSource(faction).FormKey) is { } changed
        ? changed.Number != 0 : (FactionSource(faction).ReadSubrecords().First(field => field.Signature == "DATA").Data.Span[0] & 0x10) != 0;

    // Fallout 3 keeps a like or dislike between two people on top of what their record begins with.
    internal float Disposition(FalloutFormKey actor, FalloutFormKey target)
    {
        var state = Actor(actor);
        var source = FalloutActorTemplateOwner.Resolve(records, records.GetEffective(state.Base), 128, state.Templates);
        var basis = source.ReadSubrecords().Single(field => field.Signature == "ACBS").Data;
        if (basis.Length != 24) throw new InvalidDataException("Actor disposition has invalid ACBS data.");
        double value = BinaryPrimitives.ReadUInt16LittleEndian(basis.Span[20..]);
        var others = ActorFactions(target);
        foreach (var mine in ActorFactions(actor).Where(faction => faction.Value >= 0))
            foreach (var other in others.Where(faction => faction.Value >= 0)) value += FactionReaction(mine.Key, other.Key);
        return (float)Math.Clamp(value + (ScriptFact(FalloutScriptFactKind.Disposition, actor, target)?.Number ?? 0), 0, 100);
    }

    internal void ModDisposition(FalloutFormKey actor, FalloutFormKey target, double change) => SetScriptFact(FalloutScriptFactKind.Disposition, actor,
        (ScriptFact(FalloutScriptFactKind.Disposition, actor, target)?.Number ?? 0) + change, other: target);

    private double FactionReaction(FalloutFormKey from, FalloutFormKey to)
    {
        if (ScriptFact(FalloutScriptFactKind.FactionReaction, from, to) is { } changed) return changed.Number;
        var source = FactionSource(from);
        foreach (var field in source.ReadSubrecords().Where(field => field.Signature == "XNAM" && field.Data.Length == 12))
            if (source.Plugin.AdjustFormId(BinaryPrimitives.ReadUInt32LittleEndian(field.Data.Span)) == to)
                return BinaryPrimitives.ReadInt32LittleEndian(field.Data.Span[4..]);
        return 0;
    }

    /// <summary>The level of an actor, scaled to the player where its record says so.</summary>
    internal int ActorLevel(FalloutFormKey reference)
    {
        var state = Actor(reference);
        var stats = FalloutActorTemplateOwner.Resolve(records, records.GetEffective(state.Base), 2, state.Templates);
        return FalloutActorLevel.Resolve(stats.ReadSubrecords().Single(field => field.Signature == "ACBS").Data.Span, PlayerLevelFor(state));
    }

    /// <summary>Whether a script has switched somebody's own mind off.</summary>
    internal bool Stopped(FalloutFormKey actor) => _scriptFacts.Count != 0 && ScriptFact(FalloutScriptFactKind.ActorStopped, actor) is { Number: not 0 };
    /// <summary>Whether the player has been taught to wear power armour.</summary>
    /// <summary>Whether somebody who follows by this package was told to stay where they are.</summary>
    internal bool ToldToWait(FalloutFormKey actor, FalloutFormKey package) =>
        _scriptFacts.Count != 0 && ScriptFact(FalloutScriptFactKind.ToldToWait, actor)?.Form == package;

    /// <summary>Whether the bomb has gone off that leaves ruins on the horizon.</summary>
    internal bool DistantLandInRuins => ScriptFact(FalloutScriptFactKind.DistantLandInRuins, records.RuntimeFormKey(0x14)) is not null;

    internal bool PowerArmorTrained => ScriptFact(FalloutScriptFactKind.PowerArmorTraining, records.RuntimeFormKey(0x14)) is { Number: not 0 };
    internal bool ForcedSneak(FalloutFormKey actor) => _scriptFacts.Count != 0 && ScriptFact(FalloutScriptFactKind.ForceSneak, actor) is { Number: not 0 };

    internal void StopCombat(FalloutFormKey reference)
    {
        // Everyone after the player lets go; the player has no fight of their own to stop.
        if (records.RuntimeFormId(reference) == 0x14)
        {
            StopCombatAlarmOnActor(reference);
            return;
        }
        var actor = Actor(reference);
        actor.EndInvestigation();
        if (actor.Engagement is null && actor.AggroWarning is null) return;
        actor.Engagement = null;
        actor.AggroWarning = null;
        actor.StopCombat?.Invoke();
        if (ScriptFact(FalloutScriptFactKind.ForceFlee, reference) is not null) ForgetScriptFact(FalloutScriptFactKind.ForceFlee, reference);
    }

    /// <summary>
    /// Raises an alarm about somebody. The one wronged turns on them, and with an assault so do all those nearby who are of the
    /// faction it is raised for, or on the side of the one wronged.
    /// </summary>
    /// <param name="counted">Whether the one wronged already holds this crime against the player.</param>
    internal void RaiseAlarm(FalloutFormKey wronged, FalloutFormKey culprit, FalloutFormKey? faction, bool assault, bool counted = false)
    {
        var player = records.RuntimeFormKey(0x14);
        if (culprit == wronged) culprit = player;
        if (faction is { } named) _ = FactionSource(named);
        var isActor = wronged != player && records.GetEffective(wronged).Signature is "ACHR" or "ACRE";
        if (isActor && !counted && culprit == player) CountCrime(wronged, assault);
        foreach (var other in ResidentInstances.ToArray())
        {
            if (other.Reference == culprit || records.GetEffective(other.Reference).Signature is not ("ACHR" or "ACRE")) continue;
            var concerned = other.Reference == wronged || assault && (faction is { } group ? ActorFactions(other.Reference).TryGetValue(group, out var rank) && rank >= 0
                : isActor && ActorRelation(other.Reference, wronged) >= 2);
            if (!concerned || other.PlayerTeammate && culprit == player || !IsEnabled(other.Reference) || IsDead(other.Reference) || other.Unconscious || other.Engagement is not null ||
                IgnoresCrime(other.Reference) && other.Reference != wronged) continue;
            StartCombat(other.Reference, culprit, ordered: false);
        }
    }

    /// <summary>Somebody remembers what the player did to them.</summary>
    internal void CountCrime(FalloutFormKey wronged, bool major)
    {
        var kind = major ? FalloutScriptFactKind.MajorCrimes : FalloutScriptFactKind.MinorCrimes;
        SetScriptFact(kind, wronged, (ScriptFact(kind, wronged)?.Number ?? 0) + 1);
    }

    /// <summary>Whether somebody would turn on somebody else at sight, as they feel now.</summary>
    internal bool WouldAttack(FalloutFormKey actor, FalloutFormKey target)
    {
        var state = Actor(actor);
        if (state.Engagement?.Target == target) return true;
        return FalloutActorThreat.Read(records, state.Base, state.Templates).Initiates(ActorRelation(actor, target));
    }

    internal void LeaveAllFactions(FalloutFormKey reference)
    {
        foreach (var faction in ActorFactions(reference).Where(faction => faction.Value >= 0).ToArray()) ChangeFaction(reference, faction.Key, -1, false);
    }

    // Lasting effects that scripts give to somebody or take away, on top of those a record, race or perk brings.
    internal void GrantSpell(FalloutFormKey actor, FalloutFormKey spell, bool given)
    {
        if (records.GetEffective(spell).Signature != "SPEL") throw new InvalidDataException("An actor effect given by a script is not SPEL.");
        if (actor != records.RuntimeFormKey(0x14)) _ = Actor(actor);
        SetScriptFact(FalloutScriptFactKind.Spell, actor, given ? 1 : 0, other: spell);
    }

    private IEnumerable<FalloutFormKey> BaseSpells(FalloutFormKey actor)
    {
        var selection = actor == records.RuntimeFormKey(0x14) ? null : Actor(actor).Templates;
        var source = FalloutActorTemplateOwner.Resolve(records, records.GetEffective(ActorBase(actor)), 8, selection);
        foreach (var field in source.ReadSubrecords())
            if (field.Signature == "SPLO" && field.Data.Length == 4 && source.Plugin.AdjustOptionalFormId(BinaryPrimitives.ReadUInt32LittleEndian(field.Data.Span)) is { } spell)
                yield return spell;
    }

    /// <summary>The lasting effects an actor has now, apart from those of what they wear, eat or were hit by.</summary>
    internal IReadOnlyList<FalloutFormKey> LastingSpells(FalloutFormKey actor)
    {
        var spells = BaseSpells(actor).Concat(PerkSpells(actor)).ToList();
        foreach (var fact in SpellFacts(actor)) if (fact.Number == 0) spells.Remove(fact.Other!.Value); else spells.Add(fact.Other!.Value);
        return [.. spells.Distinct()];
    }

    private IEnumerable<FalloutScriptFact> SpellFacts(FalloutFormKey actor) =>
        _scriptFacts.Count == 0 ? [] : _scriptFacts.Values.Where(fact => fact.Kind == FalloutScriptFactKind.Spell && fact.Subject == actor);

    /// <summary>Applies what scripts gave and took to a list of lasting effects. Only those whose workings are known change anything.</summary>
    internal IEnumerable<FalloutFormKey> WithGrantedSpells(FalloutFormKey actor, IEnumerable<FalloutFormKey> own)
    {
        if (_scriptFacts.Count == 0) return own;
        var facts = SpellFacts(actor).ToArray();
        if (facts.Length == 0) return own;
        var taken = facts.Where(fact => fact.Number == 0).Select(fact => fact.Other!.Value).ToHashSet();
        return own.Where(spell => !taken.Contains(spell)).Concat(facts.Where(fact => fact.Number != 0).Select(fact => fact.Other!.Value)
            .Where(spell => _perkAbilities.TryGetConstantModifiers(spell, out _))).Distinct();
    }

    /// <summary>What was asked for by a script but cannot act yet, so that it stays in sight instead of passing for done.</summary>
    internal IReadOnlyList<FalloutFormKey> SpellsWithoutEffect => [.. _scriptFacts.Values.Where(fact => fact.Kind == FalloutScriptFactKind.Spell && fact.Number != 0 &&
        !_perkAbilities.TryGetConstantModifiers(fact.Other!.Value, out _)).Select(fact => fact.Other!.Value).Distinct()];

    internal bool HasMagicEffect(FalloutFormKey actor, FalloutFormKey effect)
    {
        if (records.GetEffective(effect).Signature != "MGEF") throw new InvalidDataException("HasMagicEffect requires MGEF.");
        return LastingSpells(actor).Any(spell => SpellEffects(spell).Contains(effect));
    }

    internal IReadOnlyList<FalloutFormKey> SpellEffects(FalloutFormKey source)
    {
        var record = records.GetEffective(source);
        return [.. record.ReadSubrecords().Where(field => field.Signature == "EFID" && field.Data.Length == 4)
            .Select(field => record.Plugin.AdjustOptionalFormId(BinaryPrimitives.ReadUInt32LittleEndian(field.Data.Span))).OfType<FalloutFormKey>()];
    }

    /// <summary>A value a script gave to every item of a kind.</summary>
    internal int? ScriptedItemValue(FalloutFormKey item) => ScriptFact(FalloutScriptFactKind.ItemValue, item) is { } value ? (int)value.Number : null;

    internal void SetItemValue(FalloutFormKey item, double value)
    {
        if (!double.IsFinite(value) || value is < 0 or > int.MaxValue) throw new InvalidDataException("An item cannot have that value.");
        var source = records.GetEffective(item);
        var form = source.Signature is "REFR" or "ACHR" or "ACRE" ? Get(item).Base : source.FormKey;
        SetScriptFact(FalloutScriptFactKind.ItemValue, form, Math.Truncate(value));
    }

    /// <summary>The name a message or another record lends to somebody or somewhere.</summary>
    private string? LentName(FalloutScriptFactKind kind, FalloutFormKey subject) => _scriptFacts.Count != 0 &&
        ScriptFact(kind, subject)?.Form is { } from ? FalloutRecordDisplayName.Read(records.GetEffective(from)) : null;

    internal string? CellDisplayName(FalloutFormKey cell) => LentName(FalloutScriptFactKind.CellName, cell);

    /// <summary>Where somebody or something is at this moment, wherever they were first put or last sent.</summary>
    internal FalloutReferencePlacement PlacementNow(FalloutFormKey reference)
    {
        if (Get(reference).QuerySpatialPlacement is not { } live) return Placement(reference);
        var now = live();
        now.Validate();
        return now.Copy();
    }

    internal void SetAngle(FalloutFormKey reference, int axis, double degrees)
    {
        if (reference == records.RuntimeFormKey(0x14)) throw new NotSupportedException("The player's own heading belongs to the camera and cannot be set.");
        if (axis is < 0 or > 2 || !double.IsFinite(degrees)) throw new InvalidDataException("Reference angle axis or value is invalid.");
        if (Gone(reference)) return;
        var placement = PlacementNow(reference);
        placement.RotationRadians[axis] = (float)(degrees % 360 * Math.PI / 180);
        SetPlacement(reference, placement);
    }

    internal double Angle(FalloutFormKey reference, int axis, FalloutReferencePlacement? player, float unitsToMetres)
    {
        var turn = SpatialPlacement(reference, player, unitsToMetres, requireFacing: true).RotationRadians[axis] * 180d / Math.PI;
        return (turn % 360 + 360) % 360;
    }

    /// <summary>Puts one of a levelled actor into the world, as hard as asked (0 easy to 3 boss, 4 as the player is).</summary>
    internal uint PlaceLeveledActor(FalloutFormKey form, FalloutReferencePlacement at, double? difficulty)
    {
        // Scripts also throw dice for it, and any other number is as good as asking for none.
        if (difficulty is { } level)
        {
            if (!double.IsFinite(level)) throw new InvalidDataException("Levelled actor difficulty is not a number.");
            if (level is not (0 or 1 or 2 or 3 or 4))
            {
                Console.WriteLine($"OPENNV_LEVELED_DIFFICULTY_UNKNOWN form={form} value={level}");
                difficulty = null;
            }
        }
        if (records.GetEffective(form).Signature is not ("NPC_" or "CREA")) throw new NotSupportedException("A levelled actor to place is not NPC_ or CREA.");
        return Place(form, Beside(at, 0, 0, 0), difficulty is { } value ? (int)value : 4);
    }
}
