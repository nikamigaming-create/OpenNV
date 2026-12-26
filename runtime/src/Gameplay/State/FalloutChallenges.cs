using System.Buffers.Binary;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Gameplay.State;

internal sealed record FalloutChallengeDefinition(FalloutPluginRecord Record, uint Type, int Threshold,
    uint Flags, uint Interval, ushort Value1, FalloutFormKey? Script, string Name, string Description, string? Icon)
{
    /// <summary>What else has to be so for something to count: a skill, a manner or a kind of creature, then a kind of weapon.</summary>
    internal ushort Value2 { get; init; }
    internal uint Value3 { get; init; }
    /// <summary>The one thing it is about, or a list of things, and a second one, mostly of weapons.</summary>
    internal FalloutFormKey? About { get; init; }
    internal FalloutFormKey? With { get; init; }
    /// <summary>A few ask for nothing in numbers, and are done the first time.</summary>
    internal int Needed => Math.Max(1, Threshold);
    internal bool StartDisabled => (Flags & 1) != 0;
    internal bool Recurring => (Flags & 2) != 0;
    internal string Sha256 => Record.ReadDataHash().ToLowerInvariant();

    internal static FalloutChallengeDefinition Read(FalloutPluginRecord record)
    {
        if (record.Signature != "CHAL") throw new InvalidDataException("Challenge target is not CHAL.");
        var fields = record.ReadSubrecords().ToArray();
        var data = fields.Single(field => field.Signature == "DATA").Data.Span;
        if (data.Length != 24) throw new InvalidDataException("Challenge DATA must contain 24 bytes.");
        var type = BinaryPrimitives.ReadUInt32LittleEndian(data);
        var threshold = BinaryPrimitives.ReadInt32LittleEndian(data[4..]);
        var flags = BinaryPrimitives.ReadUInt32LittleEndian(data[8..]);
        if (type > 13 || threshold < 0 || (flags & ~7u) != 0)
            throw new NotSupportedException("Challenge type, threshold or flags need another source contract.");
        string Text(string name)
        {
            var field = fields.SingleOrDefault(field => field.Signature == name).Data;
            return field.IsEmpty ? "" : FalloutDialogueTopic.Text(field.Span);
        }
        FalloutFormKey? Link(string name)
        {
            var field = fields.SingleOrDefault(field => field.Signature == name).Data;
            if (field.Length is not (0 or 4)) throw new InvalidDataException($"Challenge {name} link has an invalid extent.");
            return field.IsEmpty ? null : record.Plugin.AdjustOptionalFormId(BinaryPrimitives.ReadUInt32LittleEndian(field.Span));
        }
        return new(record, type, threshold, flags, BinaryPrimitives.ReadUInt32LittleEndian(data[12..]),
            BinaryPrimitives.ReadUInt16LittleEndian(data[16..]), Link("SCRI"),
            Text("FULL"), Text("DESC"), fields.Any(field => field.Signature == "ICON") ? Text("ICON") : null)
        {
            Value2 = BinaryPrimitives.ReadUInt16LittleEndian(data[18..]),
            Value3 = BinaryPrimitives.ReadUInt32LittleEndian(data[20..]),
            About = Link("SNAM"),
            With = Link("XNAM")
        };
    }
}

internal sealed record FalloutChallengeSnapshot(FalloutFormKey Form, string SourceSha256, bool Unlocked,
    int Progress, bool Completed, bool EverCompleted, string? Error = null, bool Recurs = true);
internal sealed record FalloutChallengesSnapshot(IReadOnlyList<FalloutChallengeSnapshot> Entries, int ChallengesCompleted)
{
    internal void Validate()
    {
        if (Entries is null || ChallengesCompleted < 0 || Entries.Any(value => value is null || value.Form.ObjectId == 0 ||
            string.IsNullOrWhiteSpace(value.Form.OwnerPlugin) || value.SourceSha256 is null || value.SourceSha256.Length != 64 ||
            !value.SourceSha256.All(Uri.IsHexDigit) || value.Progress < 0 || value.Completed && !value.EverCompleted ||
            value.Error is { Length: 0 }) || Entries.Select(value => value.Form).Distinct().Count() != Entries.Count)
            throw new InvalidDataException("Saved challenge state is invalid or duplicated.");
    }
}

/// <summary>The kinds of thing that a challenge counts, as the files number them.</summary>
internal enum FalloutDeedKind : uint
{
    Kill = 0, KillOne = 1, KillKind = 2, Hit = 3, Discover = 4, Use = 5, Acquire = 6, UseSkill = 7, Damage = 8, UseAny = 9, AcquireAny = 10,
    Statistic = 11, Craft = 12, Scripted = 13
}

/// <summary>Something that the player did, with everything that a challenge may ask about it.</summary>
internal sealed record FalloutDeed(FalloutDeedKind Kind, int Amount = 1, FalloutFormKey? What = null, FalloutFormKey? Weapon = null)
{
    internal uint WeaponKind { get; init; }
    internal int Skill { get; init; }
    /// <summary>The part of the body that was hit: 1 head, 2 trunk, 3 and 4 arms, 5 and 6 legs.</summary>
    internal int Part { get; init; }
    internal int Creature { get; init; }
    /// <summary>How somebody was hit: badly, off their feet, or so that a limb gave way.</summary>
    internal bool Critical { get; init; }
    internal bool KnockedDown { get; init; }
    internal bool Crippled { get; init; }
}

// CHAL progress is player state, shared by every script context. Completion
// faults retain the incremented prefix and cannot silently retry reward scripts.
internal sealed class FalloutChallenges(FalloutPluginStack records, FalloutHudNotifications notifications)
{
    private readonly Dictionary<FalloutFormKey, FalloutChallengeDefinition> _definitions = [];
    private readonly Dictionary<FalloutFormKey, FalloutChallengeSnapshot> _state = [];
    private FalloutChallengeDefinition[]? _completionStatistics;
    private readonly Dictionary<ushort, FalloutChallengeDefinition[]> _statistics = [];
    private readonly Dictionary<FalloutDeedKind, FalloutChallengeDefinition[]> _kinds = [];
    private readonly Dictionary<FalloutFormKey, HashSet<FalloutFormKey>> _lists = [];
    /// <summary>Lets the script that comes with a finished challenge do its work on the player.</summary>
    internal Action<FalloutChallengeDefinition, FalloutFormKey>? Reward { get; set; }
    /// <summary>Counts a finished challenge among the player's deeds. False when nobody keeps that count.</summary>
    internal Func<bool>? CountCompleted { get; set; }
    internal int ChallengesCompleted { get; private set; }
    internal FalloutChallengeDefinition Definition(FalloutFormKey form)
    {
        if (!_definitions.TryGetValue(form, out var result))
            _definitions.Add(form, result = FalloutChallengeDefinition.Read(records.GetEffective(form)));
        return result;
    }
    internal FalloutChallengeSnapshot State(FalloutFormKey form)
    {
        var definition = Definition(form);
        return _state.GetValueOrDefault(form) ?? new(form, definition.Sha256, false, 0, false, false);
    }
    internal bool Completed(FalloutFormKey form) => State(form) is { Completed: true } or { EverCompleted: true };
    internal bool Locked(FalloutFormKey form) => Definition(form).StartDisabled && !State(form).Unlocked;
    internal void Unlock(FalloutFormKey form) => _state[form] = State(form) with { Unlocked = true };
    private bool Recurring(FalloutChallengeDefinition definition) => definition.Recurring && State(definition.Record.FormKey).Recurs;
    internal void StopRecurring(FalloutFormKey form) => _state[form] = State(form) with { Recurs = false };
    internal void IncrementScripted(FalloutFormKey form)
    {
        var definition = Definition(form);
        // The native command searches only the scripted challenge bucket.
        if (definition.Type == 13) Increment(definition);
    }
    private FalloutChallengeDefinition[] Statistics(ushort index)
    {
        if (!_statistics.TryGetValue(index, out var definitions))
            _statistics.Add(index, definitions = records.EffectiveRecordsInRegistrationOrder("CHAL")
                .Select(record => Definition(record.FormKey)).Where(value => value.Type == 11 && value.Value1 == index).ToArray());
        return definitions;
    }
    /// <summary>Counts what the player did towards every challenge that asks for it.</summary>
    internal void Report(FalloutDeed deed)
    {
        if (deed.Amount < 1) return;
        if (!_kinds.TryGetValue(deed.Kind, out var definitions))
            _kinds.Add(deed.Kind, definitions = records.EffectiveRecordsInRegistrationOrder("CHAL").Select(record => Definition(record.FormKey))
                .Where(value => value.Type == (uint)deed.Kind).ToArray());
        List<Exception>? failures = null;
        foreach (var definition in definitions)
            if (Counts(definition, deed))
                try { Increment(definition, deed.Amount); }
                catch (NotSupportedException error) { (failures ??= []).Add(error); }
        if (failures is not null) throw new NotSupportedException(string.Join(" ", failures.Select(error => error.Message)));
    }

    internal bool Counts(FalloutChallengeDefinition definition, FalloutDeed deed)
    {
        bool Weapon() => (definition.Value3 == 0 || definition.Value3 == deed.WeaponKind) && Names(definition.With, deed.Weapon);
        bool Skill() => definition.Value2 == 0 || definition.Value2 == deed.Skill;
        bool Part() => definition.Value1 == 0 || definition.Value1 == deed.Part;
        return deed.Kind == (FalloutDeedKind)definition.Type && deed.Kind switch
        {
            FalloutDeedKind.Kill => Skill() && Weapon() && Names(definition.About, deed.What),
            FalloutDeedKind.KillOne => definition.About is not null && Names(definition.About, deed.What),
            FalloutDeedKind.KillKind => definition.Value2 == deed.Creature && Names(definition.With, deed.Weapon),
            FalloutDeedKind.Hit => Part() && Weapon() && Names(definition.About, deed.What) &&
                definition.Value2 switch { 0 => true, 1 => deed.Critical, 2 => deed.KnockedDown, 3 => deed.Crippled, _ => false },
            FalloutDeedKind.Damage => Part() && Skill() && Weapon(),
            FalloutDeedKind.Discover => (definition.About is not null || definition.With is not null) && Names(definition.About, deed.What) && Names(definition.With, deed.What),
            FalloutDeedKind.UseSkill => definition.Value1 == deed.Skill,
            FalloutDeedKind.Use or FalloutDeedKind.Acquire or FalloutDeedKind.UseAny or FalloutDeedKind.AcquireAny or FalloutDeedKind.Craft =>
                definition.About is not null && Names(definition.About, deed.What),
            _ => false,
        };
    }

    // Where nothing is named, anything will do.
    private bool Names(FalloutFormKey? wanted, FalloutFormKey? actual)
    {
        if (wanted is not { } form) return true;
        if (actual is not { } given) return false;
        if (form == given) return true;
        if (!_lists.TryGetValue(form, out var members))
        {
            members = [];
            _lists.Add(form, members);
            Gather(form, members, []);
        }
        return members.Contains(given);
    }

    private void Gather(FalloutFormKey list, HashSet<FalloutFormKey> members, HashSet<FalloutFormKey> seen)
    {
        if (!seen.Add(list) || !records.TryGetEffective(list, out var record) || record.Signature != "FLST") return;
        foreach (var field in record.ReadSubrecords().Where(field => field.Signature == "LNAM" && field.Data.Length == 4))
            if (record.Plugin.AdjustOptionalFormId(BinaryPrimitives.ReadUInt32LittleEndian(field.Data.Span)) is { } member)
            {
                members.Add(member);
                Gather(member, members, seen);
            }
    }

    internal void RequireStatisticIncrement(ushort index)
    {
        foreach (var definition in Statistics(index))
        {
            var state = State(definition.Record.FormKey);
            if (state.Error is not null) throw new NotSupportedException("Statistic challenge retains its completion failure.");
            if (Locked(definition.Record.FormKey) || state.Completed && !Recurring(definition)) continue;
            if (state.Progress == int.MaxValue) throw new OverflowException("Challenge progress is exhausted.");
            if (state.Progress + 1 >= definition.Needed)
            {
                if (definition.Script is not null && Reward is null)
                    throw new NotSupportedException("Statistic challenge completion requires its immediate player script owner.");
                if (index != 27)
                {
                    if (ChallengesCompleted == int.MaxValue) throw new OverflowException("Challenge completion count is exhausted.");
                    RequireStatisticIncrement(27);
                }
            }
        }
    }
    internal void IncrementStatistic(ushort index, int amount)
    {
        if (amount < 1) return;
        foreach (var definition in Statistics(index)) Increment(definition, amount);
    }
    private void Increment(FalloutChallengeDefinition definition, int amount = 1)
    {
        var form = definition.Record.FormKey;
        var previous = State(form);
        if (previous.Error is not null) throw new NotSupportedException($"Challenge {form} retains its completion failure: {previous.Error}");
        if (Locked(form) || previous.Completed && !Recurring(definition)) return;
        var next = previous with { Progress = (int)Math.Min(int.MaxValue, (long)previous.Progress + amount) };
        _state[form] = next;
        try
        {
            if (next.Progress >= definition.Needed)
            {
                if (definition.Script is not null && Reward is null)
                    throw new NotSupportedException($"Challenge {form} completion script requires an immediate player script owner.");
                // A great deed at once can finish one that starts over more than one time.
                var times = Recurring(definition) ? next.Progress / definition.Needed : 1;
                for (var time = 0; time < times; time++) Finish(definition);
                // The script of the last one can say that it does not start over.
                next = State(form) with
                {
                    Progress = Recurring(definition) ? next.Progress % definition.Needed : Math.Max(next.Progress, definition.Needed),
                    Completed = !Recurring(definition),
                    EverCompleted = true
                };
                _state[form] = next;
            }
            else if (next.Progress / Interval(definition) != previous.Progress / Interval(definition))
                Publish(definition, next.Progress, completed: false);
        }
        catch (Exception error) when (error is InvalidDataException or InvalidOperationException or NotSupportedException or KeyNotFoundException or OverflowException)
        {
            _state[form] = _state[form] with { Error = error.Message };
            throw;
        }
    }
    /// <summary>The challenges that the player may know of, in the order of their names.</summary>
    internal IReadOnlyList<FalloutChallengeRow> Rows(Action<FalloutFormKey, Exception>? unread = null)
    {
        var result = new List<FalloutChallengeRow>();
        foreach (var record in records.EffectiveRecordsInRegistrationOrder("CHAL"))
            try
            {
                var definition = Definition(record.FormKey);
                if (definition.Name.Length == 0 || Locked(record.FormKey)) continue;
                var state = State(record.FormKey);
                result.Add(new(record.FormKey, (FalloutDeedKind)definition.Type switch
                {
                    FalloutDeedKind.Hit or FalloutDeedKind.Damage => FalloutChallengeKind.Damage,
                    FalloutDeedKind.Kill or FalloutDeedKind.KillOne or FalloutDeedKind.KillKind => FalloutChallengeKind.Kill,
                    _ => FalloutChallengeKind.Other
                }, definition.Name, definition.Description, state.Progress, definition.Needed, state.Completed || state.EverCompleted, Recurring(definition), definition.Icon));
            }
            catch (Exception error) when (error is NotSupportedException or InvalidDataException) { unread?.Invoke(record.FormKey, error); }
        return [.. result.OrderBy(row => row.Name, StringComparer.CurrentCultureIgnoreCase)];
    }
    private static long Interval(FalloutChallengeDefinition definition) => definition.Interval == 0 ? 100 : definition.Interval;
    private void Finish(FalloutChallengeDefinition definition)
    {
        // Completing a statistic-27 challenge must not recursively
        // count itself as another completed challenge.
        if (definition.Type != 11 || definition.Value1 != 27)
        {
            ChallengesCompleted = checked(ChallengesCompleted + 1);
            if (CountCompleted?.Invoke() != true)
            {
                _completionStatistics ??= records.EffectiveRecordsInRegistrationOrder("CHAL")
                    .Select(record => Definition(record.FormKey)).Where(value => value.Type == 11 && value.Value1 == 27).ToArray();
                foreach (var statistic in _completionStatistics) Increment(statistic);
            }
        }
        Publish(definition, definition.Needed, completed: true);
        if (definition.Script is { } script) Reward!(definition, script);
    }
    private void Publish(FalloutChallengeDefinition definition, int progress, bool completed)
    {
        if (definition.Name.Length == 0 || definition.Description.Length == 0) return;
        notifications.Publish([new(completed ? FalloutHudEventKind.ChallengeCompleted : FalloutHudEventKind.ChallengeProgress,
            definition.Record.FormKey, progress)]);
    }
    internal FalloutChallengesSnapshot Capture() => new(_state.Values.OrderBy(value => records.RuntimeFormId(value.Form)).ToArray(), ChallengesCompleted);
    internal void Restore(FalloutChallengesSnapshot? snapshot)
    {
        if (_state.Count != 0 || ChallengesCompleted != 0) throw new InvalidOperationException("Challenges restore requires a fresh owner.");
        if (snapshot is null) return;
        snapshot.Validate();
        foreach (var entry in snapshot.Entries)
        {
            var definition = Definition(entry.Form);
            if (!definition.Sha256.Equals(entry.SourceSha256, StringComparison.OrdinalIgnoreCase) ||
                entry.Completed && Recurring(definition) || entry.Completed && entry.Progress < definition.Needed ||
                entry.Error is null && !entry.Completed && entry.Progress >= definition.Needed ||
                definition.StartDisabled && !entry.Unlocked && (entry.Progress != 0 || entry.EverCompleted))
                throw new InvalidDataException("Saved challenge progress differs from its winning source definition.");
        }
        foreach (var entry in snapshot.Entries) _state.Add(entry.Form, entry);
        ChallengesCompleted = snapshot.ChallengesCompleted;
    }
}
