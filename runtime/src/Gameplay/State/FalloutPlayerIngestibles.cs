using OpenNV.Runtime.Content;
using OpenNV.Runtime.World.Actors;

namespace OpenNV.Runtime.Gameplay.State;

internal sealed record FalloutIngestibleActiveEffect(FalloutFormKey Item, int Index, string ItemHash,
    string EffectHash, float Magnitude, double Elapsed, double Duration, FalloutFormKey? Caster = null);
/// <summary>Something the player cannot do without any more: what being without it does, and what it was.</summary>
internal sealed record FalloutAddiction(FalloutFormKey Withdrawal, FalloutFormKey Cause);
/// <summary>A weapon with poison on it, which goes over to the next one it hits.</summary>
internal sealed record FalloutWeaponPoison(FalloutFormKey Weapon, FalloutFormKey Poison);
internal sealed record FalloutPlayerNeedLevels(float Dehydration = 0, float Hunger = 0, float SleepDeprivation = 0);
internal sealed record FalloutIngestiblesSnapshot(IReadOnlyList<FalloutIngestibleActiveEffect> Effects,
    IReadOnlyList<FalloutAddiction>? Addictions = null, FalloutWeaponPoison? Poison = null, FalloutPlayerNeedLevels? Needs = null);
internal sealed record FalloutIngestibleUseResult(FalloutFormKey Item, bool Consumed, float HealthBefore, float HealthAfter);
internal sealed record FalloutIngestibleUse(FalloutFormKey? Sound, Func<FalloutIngestibleUseResult> Commit);

/// <summary>What the effects on the player need of the rest of the game.</summary>
internal sealed record FalloutPlayerEffectHost(Func<FalloutCondition, float>? Condition = null,
    Func<FalloutIngestible, IReadOnlyList<FalloutIngestibleEffect>, Action>? Scripts = null, Func<float>? Random = null,
    Func<byte, float, float>? Perks = null, Action<string>? Notice = null, Func<FalloutFormKey?>? HeldWeapon = null);

// The same item transaction and gameplay clock serve flat and wrist UI input.
// Timers store magnitudes selected at consumption, never recomputed on reload.
internal sealed class FalloutPlayerIngestibles(FalloutPluginStack records, FalloutPlayerInventory inventory,
    FalloutPlayerVitals vitals, FalloutBodyPartData bodyParts, Func<int, float> actorValue,
    Func<FalloutFormKey, bool> hasPerk, Func<bool> hardcore, FalloutPlayerActorValues? pools = null, FalloutPlayerEffectHost? host = null)
{
    // Entries of perks, by the number that the games give them.
    private const byte HealingTaken = 12, AddictionChance = 23, ChemDuration = 25, DrunkRadiation = 26, TakenRadiation = 44;
    private readonly FalloutPlayerEffectHost _host = host ?? new();
    private readonly Dictionary<FalloutFormKey, FalloutIngestible> _definitions = [];
    private readonly List<FalloutIngestibleActiveEffect> _active = [];
    private readonly List<FalloutAddiction> _addictions = [];
    private readonly HashSet<FalloutFormKey> _suffering = [];
    internal FalloutWeaponPoison? Poison { get; private set; }
    internal FalloutPlayerNeedLevels Needs { get; private set; } = new();
    internal IReadOnlyList<FalloutAddiction> Addictions => _addictions;
    internal IReadOnlyList<FalloutIngestibleActiveEffect> Active => _active;

    internal FalloutIngestiblesSnapshot Capture() => new(_active.ToArray(), _addictions.Count == 0 ? null : _addictions.ToArray(), Poison, Needs == new FalloutPlayerNeedLevels() ? null : Needs);

    private FalloutIngestible Definition(FalloutFormKey form)
    {
        if (!_definitions.TryGetValue(form, out var value)) _definitions.Add(form, value = FalloutIngestible.ReadAny(records, form));
        return value;
    }

    /// <summary>What everything still at work adds to a value of the player, or takes from it.</summary>
    internal IEnumerable<FalloutAbilityModifier> Modifiers(int value)
    {
        foreach (var timer in _active)
        {
            var effect = Definition(timer.Item).Effects[timer.Index];
            if (FalloutIngestibleApplications.Lasting(effect) && effect.Value == value) yield return new(timer.Item, effect.Form, value, timer.Magnitude, Asks(timer.Item) ? effect.Conditions : []);
        }
    }

    /// <summary>Everything still at work, also what gives or takes a little every second.</summary>
    internal IEnumerable<(FalloutAbilityModifier Change, bool Steady)> Taken()
    {
        foreach (var timer in _active)
        {
            var effect = Definition(timer.Item).Effects[timer.Index];
            if (effect.Archetype is 1 or 33) continue;
            yield return (new(timer.Item, effect.Form, effect.Value, timer.Magnitude, Asks(timer.Item) ? effect.Conditions : []), !FalloutIngestibleApplications.Lasting(effect));
        }
    }

    /// <summary>Whether a blow to the head would now leave the player reeling.</summary>
    internal bool Concussed => _active.Any(timer => Definition(timer.Item).Effects[timer.Index].Archetype == 33);

    // A spell asks all the while whether what it depends on holds; what has been swallowed asked once.
    private bool Asks(FalloutFormKey source) => records.GetEffective(source).Signature == "SPEL";

    /// <summary>The lasting states that come from thirst, hunger, tiredness, radiation and doing without something.</summary>
    internal IEnumerable<FalloutFormKey> States()
    {
        if (FalloutBodilyStage.At(records, "RADS", vitals.RadiationRads)?.Spell is { } sick) yield return sick;
        if (hardcore())
            foreach (var (kind, level) in new[] { ("DEHY", Needs.Dehydration), ("HUNG", Needs.Hunger), ("SLPD", Needs.SleepDeprivation) })
                if (FalloutBodilyStage.At(records, kind, level)?.Spell is { } want) yield return want;
        foreach (var addiction in _addictions) if (Suffers(addiction)) yield return addiction.Withdrawal;
    }

    // One dose of anything with the same craving behind it keeps it quiet for as long as it works.
    private bool Suffers(FalloutAddiction addiction) => !_active.Any(timer => Definition(timer.Item).Withdrawal == addiction.Withdrawal);

    internal FalloutIngestibleUse Prepare(FalloutFormKey form) => PrepareItem(form, null, null);
    /// <summary>Uses something on one part of the body: what it would do for all of them then goes there.</summary>
    internal FalloutIngestibleUse PrepareLimb(FalloutFormKey form, int part) => TreatsLimbs(form) ? PrepareItem(form, null, null, part) : throw new InvalidOperationException("This does nothing for a limb.");
    internal bool TreatsLimbs(FalloutFormKey form) => Chosen(Definition(form)).Any(effect => effect.Archetype is 34 or 35);
    internal FalloutIngestibleUse Prepare(FalloutFormKey form, int variant, long expectedRevision) => PrepareItem(form, variant, expectedRevision);

    private FalloutIngestibleUse PrepareItem(FalloutFormKey form, int? variant, long? expectedRevision, int? limb = null)
    {
        if (variant is { } selected && inventory.Revision != expectedRevision) throw new InvalidOperationException("Selected Aid inventory revision is stale.");
        if (inventory.Item(form) is not { Count: > 0 }) throw new InvalidOperationException("Consumed item is absent from inventory.");
        if (variant is { } wanted && (wanted < 0 || wanted >= inventory.Instances(form).Count)) throw new InvalidOperationException("Selected Aid instance is no longer available.");
        if (records.GetEffective(form).Signature is not ("ALCH" or "INGR")) throw new InvalidDataException("Effect delivery differs from its source record type.");
        var source = Definition(form);
        if (source.Effects.Count > 0 && source.Effects.All(effect => (effect.Flags & 5) == 5)) return PreparePoison(source, variant);
        var gift = PrepareEffects(source, Chosen(source), consumed: true, limb);
        var revision = inventory.Revision;
        var used = false;
        return new(source.Sound, () =>
        {
            if (used || inventory.Revision != revision) throw new InvalidOperationException("Prepared Aid use is stale or already committed.");
            gift.Check();
            used = true;
            var before = vitals.State;
            inventory.ConsumeOne(form, new FalloutInventoryChangeLease(() =>
            {
                gift.Check();
                gift.Publish();
            }, gift.Undo), variant, revision);
            gift.Start?.Invoke();
            Crave(source);
            return new(form, true, before.ExactHitPoints, vitals.State.ExactHitPoints);
        });
    }

    /// <summary>What the player is given without anything being used up: a spell, a sting, the water of a spring.</summary>
    internal FalloutIngestibleUse PrepareActorEffect(FalloutFormKey form)
    {
        if (records.GetEffective(form).Signature != "SPEL") throw new InvalidDataException("Effect delivery differs from its source record type.");
        var source = Definition(form);
        return PrepareReceived(source, Chosen(source));
    }

    internal FalloutIngestibleUse PrepareReceived(FalloutIngestible source, IReadOnlyList<FalloutIngestibleEffect> chosen)
    {
        _definitions.TryAdd(source.Form, FalloutIngestible.ReadAny(records, source.Form));
        var gift = PrepareEffects(source, chosen, consumed: false);
        var used = false;
        return new(source.Sound, () =>
        {
            if (used) throw new InvalidOperationException("Prepared effect is already committed.");
            gift.Check();
            used = true;
            var before = vitals.State;
            try { gift.Publish(); }
            catch
            {
                gift.Undo();
                throw;
            }
            gift.Start?.Invoke();
            return new(source.Form, false, before.ExactHitPoints, vitals.State.ExactHitPoints);
        });
    }

    private IReadOnlyList<FalloutIngestibleEffect> Chosen(FalloutIngestible source) =>
        source.Effects.Where(effect => effect.EffectiveDuration > 0 && Asks(source.Form) || FalloutCondition.AllPass(effect.Conditions, Condition, evaluateRunOn: _host.Condition is not null)).ToArray();

    private sealed record Gift(Action Check, Action Publish, Action Undo, Action? Start);

    private Gift PrepareEffects(FalloutIngestible source, IReadOnlyList<FalloutIngestibleEffect> chosen, bool consumed, int? limb = null)
    {
        if (vitals.State.HitPoints == 0) throw new InvalidOperationException("A dead player cannot receive an effect.");
        var before = vitals.State;
        var after = before;
        var needs = Needs;
        var timers = new List<FalloutIngestibleActiveEffect>();
        var changes = new List<(int Value, float Amount)>();
        var scripts = chosen.Where(effect => effect.Archetype == 1 && effect.Script is not null).ToArray();
        foreach (var effect in chosen)
        {
            if (effect.Archetype == 1 || FalloutIngestibleApplications.OnlyWords(effect)) continue;
            FalloutIngestibleApplications.Validate(effect);
            var magnitude = FalloutIngestibleApplications.Magnitude(records, source, effect, actorValue);
            if (consumed && effect.ActorValue == 16 && magnitude > 0 && !FalloutIngestibleApplications.Lasting(effect)) magnitude = Perk(HealingTaken, magnitude);
            if (!consumed && effect.ActorValue == 54 && magnitude < 0) magnitude = Perk(DrunkRadiation, magnitude);
            if (consumed && effect.ActorValue == 54 && magnitude < 0) magnitude = Perk(TakenRadiation, magnitude);
            double duration = effect.EffectiveDuration;
            if (consumed && (source.Flags & 4) != 0 && (effect.Flags & 5) == 0 && FalloutIngestibleApplications.Lasting(effect)) duration = Perk(ChemDuration, (float)duration);
            if (duration > 0) timers.Add(new(source.Form, effect.Index, source.Hash, effect.Hash, magnitude, 0, duration));
            else if (effect.Archetype != 33 && !FalloutIngestibleApplications.Lasting(effect)) Apply(ref after, ref needs, changes, effect, magnitude, limb);
        }
        after.Validate();
        var start = scripts.Length == 0 ? null : (_host.Scripts ?? throw new NotSupportedException("Effect scripts have no running game."))(source, scripts);
        var activeBefore = _active.ToArray();
        var needsBefore = Needs;
        var valuesBefore = pools?.Capture();
        return new(() =>
        {
            if (!ReferenceEquals(vitals.State, before) || !_active.SequenceEqual(activeBefore) || Needs != needsBefore ||
                valuesBefore is not null && !pools!.Capture().Values.OrderBy(row => row.Key).SequenceEqual(valuesBefore.Values.OrderBy(row => row.Key)))
                throw new InvalidOperationException("Prepared Aid use is stale or already committed.");
        }, () =>
        {
            foreach (var (value, amount) in changes) Pools(value).Harm(value, amount);
            // The same thing taken twice lasts as long as both together, and what others do again starts over; neither does twice as much. Healing over time adds up.
            bool Same(FalloutIngestibleActiveEffect old, FalloutIngestibleActiveEffect timer) =>
                timer.Item == old.Item && timer.Index == old.Index && FalloutIngestibleApplications.Lasting(Definition(old.Item).Effects[old.Index]);
            var longer = timers.Select(timer => !consumed ? timer : timer with { Duration = timer.Duration + _active.Where(old => Same(old, timer)).Sum(old => old.Duration - old.Elapsed) }).ToArray();
            _active.RemoveAll(old => timers.Any(timer => Same(old, timer)));
            _active.AddRange(longer);
            Needs = needs;
            if (!ReferenceEquals(after, before)) vitals.Publish(after); else if (timers.Count != 0) vitals.Publish(before with { });
        }, () =>
        {
            if (valuesBefore is not null) pools!.Restore(valuesBefore);
            _active.Clear();
            _active.AddRange(activeBefore);
            Needs = needsBefore;
            vitals.Publish(before);
        }, start);
    }

    private FalloutPlayerActorValues Pools(int value) => pools ?? throw new NotSupportedException($"Player value {value} has no owner to change it.");
    private float Perk(byte entry, float value) => _host.Perks?.Invoke(entry, value) ?? value;

    private void Crave(FalloutIngestible source)
    {
        if (source.Withdrawal is not { } withdrawal || source.AddictionChance <= 0) return;
        if (_addictions.Any(row => row.Withdrawal == withdrawal)) return;
        // The files write the chance in some places as a part of one and in others as a part of a hundred.
        var chance = Perk(AddictionChance, source.AddictionChance > 1 ? source.AddictionChance / 100 : source.AddictionChance);
        if ((_host.Random ?? throw new NotSupportedException("Addiction has no random source."))() >= chance) return;
        _addictions.Add(new(withdrawal, source.Form));
        Say("sChemsAddicted", source.Form);
    }

    private void Say(string setting, FalloutFormKey about)
    {
        if (_host.Notice is not { } notice) return;
        var name = records.GetEffective(about).ReadSubrecords().FirstOrDefault(field => field.Signature == "FULL").Data;
        notice(FalloutGameSettingStrings.Read(records, setting).Replace("%s", name.IsEmpty ? "" : FalloutDialogueTopic.Text(name.Span), StringComparison.Ordinal));
    }

    /// <summary>Whether something taken, or one effect of it, is still at work.</summary>
    internal bool Holds(FalloutFormKey form, bool effect) => _active.Any(timer => effect ? Definition(timer.Item).Effects[timer.Index].Form == form : timer.Item == form) ||
        States().Any(state => effect ? FalloutIngestible.ReadAny(records, state).Effects.Any(value => value.Form == form) : state == form) ||
        !effect && _addictions.Any(row => row.Withdrawal == form);

    /// <summary>Ends what something taken is still doing, or everything when nothing is named. A craving goes when its name is said.</summary>
    internal void Dispel(FalloutFormKey? item)
    {
        if (_active.RemoveAll(timer => item is null || timer.Item == item) != 0) vitals.Publish(vitals.State with { });
        if (item is { } craving) Cure(craving);
    }

    internal void Cure(FalloutFormKey? craving = null)
    {
        foreach (var row in _addictions.Where(row => craving is null || row.Withdrawal == craving).ToArray())
        {
            _addictions.Remove(row);
            _suffering.Remove(row.Withdrawal);
        }
    }

    internal void Advance(double seconds)
    {
        if (!double.IsFinite(seconds) || seconds < 0) throw new ArgumentOutOfRangeException(nameof(seconds));
        if (seconds == 0 || vitals.State.HitPoints == 0) return;
        foreach (var addiction in _addictions)
            if (!Suffers(addiction)) _suffering.Remove(addiction.Withdrawal);
            else if (_suffering.Add(addiction.Withdrawal)) Say("sChemsWithdrawal", addiction.Cause);
        if (_active.Count == 0) return;
        var before = vitals.State;
        var state = before;
        var needs = Needs;
        var changes = new List<(int Value, float Amount)>();
        var next = new List<FalloutIngestibleActiveEffect>();
        var over = new HashSet<FalloutFormKey>();
        foreach (var timer in _active)
        {
            var effect = Definition(timer.Item).Effects[timer.Index];
            var elapsed = Math.Min(timer.Duration, timer.Elapsed + seconds);
            if (effect.Archetype != 33 && !FalloutIngestibleApplications.Lasting(effect) && (!Asks(timer.Item) || FalloutCondition.AllPass(effect.Conditions, Condition, evaluateRunOn: _host.Condition is not null))) Apply(ref state, ref needs, changes, effect, timer.Magnitude * (float)(elapsed - timer.Elapsed));
            if (elapsed < timer.Duration) next.Add(timer with { Elapsed = elapsed }); else over.Add(timer.Item);
        }
        state.Validate();
        foreach (var (value, amount) in changes) Pools(value).Harm(value, amount);
        _active.Clear();
        _active.AddRange(next);
        Needs = needs;
        vitals.Publish(ReferenceEquals(state, before) ? before with { } : state);
        foreach (var item in over)
            if (!_active.Any(timer => timer.Item == item) && (Definition(item).Flags & 4) != 0 && Definition(item).Effects.Any(FalloutIngestibleApplications.Lasting)) Say("sChemsWornOff", item);
    }

    /// <summary>Lets something that always works do its share: how much a second it gives to a value, or takes.</summary>
    internal void Steady(IEnumerable<FalloutAbilityModifier> changes, double seconds)
    {
        if (seconds <= 0 || vitals.State.HitPoints == 0) return;
        var before = vitals.State;
        var state = before;
        var needs = Needs;
        var values = new List<(int Value, float Amount)>();
        foreach (var change in changes) Apply(ref state, ref needs, values, change.ActorValue, change.Amount * (float)seconds, limbs: false);
        state.Validate();
        foreach (var (value, amount) in values) Pools(value).Harm(value, amount);
        Needs = needs;
        if (state != before) vitals.Publish(state);
    }

    /// <summary>
    /// Time makes one thirsty, hungry and tired. The game writes how many seconds a point of each takes while its clock runs <paramref name="timeScale"/>
    /// times as fast as a real one, and how many points an hour of sleep gives back.
    /// </summary>
    internal void Want(double gameHours, bool asleep, double timeScale)
    {
        if (!hardcore() || gameHours <= 0 || vitals.State.HitPoints == 0) return;
        var before = Needs;
        Needs = After(gameHours, asleep, timeScale);
        foreach (var (kind, was, now) in new[] { ("DEHY", before.Dehydration, Needs.Dehydration), ("HUNG", before.Hunger, Needs.Hunger), ("SLPD", before.SleepDeprivation, Needs.SleepDeprivation) })
            if (FalloutBodilyStage.At(records, kind, now) is { } stage && now > was && stage != FalloutBodilyStage.At(records, kind, was) && stage.Spell is { } spell &&
                records.GetEffective(spell).ReadSubrecords().FirstOrDefault(field => field.Signature == "FULL").Data is { IsEmpty: false } name) _host.Notice?.Invoke(FalloutDialogueTopic.Text(name.Span));
        if (Kills(Needs)) vitals.Damage(vitals.State.ExactHitPoints);
    }

    private FalloutPlayerNeedLevels After(double gameHours, bool asleep, double timeScale)
    {
        if (!(timeScale > 0) || !double.IsFinite(timeScale)) return Needs;
        float Points(string setting) => (float)(gameHours * 3600 / timeScale / Math.Max(1e-3, records.NumericSettings.Float(setting)));
        return new(Needs.Dehydration + Points("fHCDehydrationRate"), Needs.Hunger + Points("fHCStarvationRate"),
            asleep ? Math.Max(0, Needs.SleepDeprivation - (float)gameHours * records.NumericSettings.Float("fHCSleepRestorationMod")) : Needs.SleepDeprivation + Points("fHCSleepDeprivationRate"));
    }

    // Nobody lives past the last stage.
    private bool Kills(FalloutPlayerNeedLevels needs) => new[] { ("DEHY", needs.Dehydration), ("HUNG", needs.Hunger), ("SLPD", needs.SleepDeprivation) }
        .Any(row => FalloutBodilyStage.Last(records, row.Item1) is { } last && row.Item2 >= last.Threshold);

    /// <summary>Whether going without for so long would be the death of the player.</summary>
    internal bool Outlives(double gameHours, bool asleep, double timeScale) => !hardcore() || gameHours <= 0 || !Kills(After(gameHours, asleep, timeScale));

    internal double Need(int value) => value switch { 73 => Needs.Dehydration, 74 => Needs.Hunger, 75 => Needs.SleepDeprivation, _ => throw new ArgumentOutOfRangeException(nameof(value)) };
    internal void SetNeed(int value, float level)
    {
        if (!float.IsFinite(level)) throw new InvalidDataException("A need is not finite.");
        level = Math.Max(0, level);
        Needs = value switch { 73 => Needs with { Dehydration = level }, 74 => Needs with { Hunger = level }, 75 => Needs with { SleepDeprivation = level }, _ => throw new ArgumentOutOfRangeException(nameof(value)) };
    }

    private FalloutIngestibleUse PreparePoison(FalloutIngestible source, int? variant)
    {
        FalloutIngestibleUse Refuse(string setting) => new(null, () =>
        {
            _host.Notice?.Invoke(FalloutGameSettingStrings.Read(records, setting));
            return new(source.Form, false, vitals.State.ExactHitPoints, vitals.State.ExactHitPoints);
        });
        if (_host.HeldWeapon?.Invoke() is not { } weapon || !TakesPoison(weapon)) return Refuse("sPoisonNoWeaponMessage");
        if (Poison?.Weapon == weapon) return Refuse("sPoisonAlreadyPoisonedMessage");
        var revision = inventory.Revision;
        return new(source.Sound, () =>
        {
            var old = Poison;
            inventory.ConsumeOne(source.Form, new FalloutInventoryChangeLease(() => Poison = new(weapon, source.Form), () => Poison = old), variant, revision);
            return new(source.Form, true, vitals.State.ExactHitPoints, vitals.State.ExactHitPoints);
        });
    }

    // Blades, clubs and fists, which touch what they hit.
    private bool TakesPoison(FalloutFormKey weapon) => records.GetEffective(weapon) is { Signature: "WEAP" } record &&
        record.ReadSubrecords().Single(field => field.Signature == "DNAM").Data.Span[0] <= 2;

    /// <summary>The poison that goes over to somebody hit with this weapon, once.</summary>
    internal FalloutIngestible? TakePoison(FalloutFormKey weapon)
    {
        if (Poison is not { } poison || poison.Weapon != weapon) return null;
        Poison = null;
        return Definition(poison.Poison);
    }

    internal void Restore(FalloutIngestiblesSnapshot snapshot)
    {
        if (_active.Count != 0 || _addictions.Count != 0) throw new InvalidOperationException("Ingestible restoration needs a fresh owner.");
        Validate(snapshot);
        foreach (var timer in snapshot.Effects)
        {
            var source = Definition(timer.Item);
            if (timer.Index >= source.Effects.Count || timer.ItemHash != source.Hash || timer.EffectHash != source.Effects[timer.Index].Hash ||
                Math.Sign(timer.Magnitude) != 0 && Math.Sign(timer.Magnitude) != ((source.Effects[timer.Index].Flags & 4) == 0 ? 1 : -1))
                throw new InvalidDataException("Saved ingestible effect differs from its winning source.");
            FalloutIngestibleApplications.Validate(source.Effects[timer.Index]);
        }
        _active.AddRange(snapshot.Effects);
        _addictions.AddRange(snapshot.Addictions ?? []);
        Poison = snapshot.Poison;
        Needs = snapshot.Needs ?? new();
        foreach (var addiction in _addictions) if (Suffers(addiction)) _suffering.Add(addiction.Withdrawal);
    }

    internal static void Validate(FalloutIngestiblesSnapshot snapshot)
    {
        if (snapshot.Effects is null || snapshot.Effects.Any(effect => effect is null || effect.Index < 0 ||
            effect.ItemHash is null || effect.EffectHash is null || effect.ItemHash.Length != 64 || effect.EffectHash.Length != 64 ||
            !effect.ItemHash.All(Uri.IsHexDigit) || !effect.EffectHash.All(Uri.IsHexDigit) || !float.IsFinite(effect.Magnitude) ||
            !double.IsFinite(effect.Elapsed) || !double.IsFinite(effect.Duration) || effect.Elapsed < 0 || effect.Elapsed >= effect.Duration))
            throw new InvalidDataException("Saved ingestible timers are invalid.");
        if (snapshot.Addictions?.Any(row => row is null || row.Withdrawal.ObjectId == 0 || row.Cause.ObjectId == 0) == true ||
            snapshot.Poison is { } poison && (poison.Weapon.ObjectId == 0 || poison.Poison.ObjectId == 0) ||
            snapshot.Needs is { } needs && new[] { needs.Dehydration, needs.Hunger, needs.SleepDeprivation }.Any(level => !float.IsFinite(level) || level < 0))
            throw new InvalidDataException("Saved cravings, poison or needs are invalid.");
    }

    private float Condition(FalloutCondition condition) => condition.Function switch
    {
        586 when condition.Argument1 == 0 && condition.Argument2 == 0 => hardcore() ? 1 : 0,
        449 when condition.Argument2 == 0 && condition.RunOn == 0 => hasPerk(condition.FormArgument1) ? 1 : 0,
        _ => (_host.Condition ?? throw new NotSupportedException($"Ingestible condition {condition.Function} has no owner."))(condition)
    };

    private void Apply(ref GameplayVitals state, ref FalloutPlayerNeedLevels needs, List<(int, float)> values, FalloutIngestibleEffect effect, float amount, int? limb = null) =>
        Apply(ref state, ref needs, values, effect.Archetype == 35 ? -1 : effect.ActorValue, amount, effect.Archetype is 34 or 35, limb);

    // Above nothing it gives back, below it takes. For radiation and the needs, giving back is having less of them.
    private void Apply(ref GameplayVitals state, ref FalloutPlayerNeedLevels needs, List<(int, float)> values, int value, float amount, bool limbs, int? limb = null)
    {
        if (!float.IsFinite(amount)) throw new InvalidDataException("Ingestible effect increment is invalid.");
        switch (value)
        {
            case -1: break;
            case 54:
                var radiation = state.RadiationRads - amount;
                if (!float.IsFinite(radiation)) throw new InvalidDataException("Ingestible radiation overflowed.");
                state = state with { RadiationRads = Math.Max(0, radiation) };
                break;
            case 73:
                needs = needs with { Dehydration = Math.Max(0, needs.Dehydration - amount) };
                break;
            case 74:
                needs = needs with { Hunger = Math.Max(0, needs.Hunger - amount) };
                break;
            case 75:
                needs = needs with { SleepDeprivation = Math.Max(0, needs.SleepDeprivation - amount) };
                break;
            case 12:
                var action = Math.Clamp(state.ExactActionPoints + amount, 0, state.MaximumActionPoints);
                var shown = (int)MathF.Ceiling(action);
                state = state with { ActionPoints = shown, ActionPointFraction = shown - action };
                break;
            case >= 25 and <= 31:
                state = state with { LimbDamage = FalloutAnatomicalActorValues.Change(bodyParts, value, state.MaximumHitPoints, state.LimbDamage, amount < 0 ? FalloutActorValueOperation.Damage : FalloutActorValueOperation.Restore, Math.Abs(amount)) };
                break;
            case 16:
                var health = Math.Clamp(state.ExactHitPoints + amount, 0, state.MaximumHitPoints);
                var displayed = (int)MathF.Ceiling(health);
                state = state with { HitPoints = displayed, HitPointFraction = displayed - health };
                break;
            default:
                values.Add((value, amount));
                break;
        }
        if (!limbs) return;
        var hurt = new Dictionary<byte, float>(state.LimbDamage ?? new Dictionary<byte, float>());
        var parts = bodyParts.Parts.Where(part => part.ActorValue is >= 25 and <= 30 && part.HealthPercent > 0).ToArray();
        if (limb is not null) amount *= parts.Length;
        foreach (var part in parts.Where(part => limb is null || part.ActorValue == limb))
        {
            var capacity = state.MaximumHitPoints * part.HealthPercent / 100;
            hurt[part.Type] = Math.Clamp(Math.Clamp(hurt.GetValueOrDefault(part.Type), 0, capacity) - capacity * amount / 100, 0, capacity);
        }
        state = state with { LimbDamage = hurt };
    }
}
