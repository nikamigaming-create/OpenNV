using System.Buffers.Binary;
using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.World.Actors;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime.Campaigns.NewVegas.Opening;

/// <summary>What comes of the things that the player does: experience, a better or worse name, challenges, and trouble.</summary>
internal partial class RuntimeNativeOpeningStageDriver
{
    private static readonly string[] Tiers = ["VeryEasy", "Easy", "Average", "Hard", "VeryHard"];
    private readonly HashSet<string> _deedsUnanswered = [];
    private readonly Queue<(FalloutChallengeDefinition Challenge, FalloutFormKey Script)> _rewards = [];
    // How much of somebody's wounds is the player's doing or that of a companion, and whether they had done nothing to deserve it.
    private readonly Dictionary<FalloutFormKey, (float Damage, bool Unprovoked)> _wounded = [];
    private Action<FalloutPluginRecord, FalloutGameModeProgram> _runOnPlayer = null!;
    private Dictionary<FalloutFormKey, int>? _carriedBefore;
    private long _carriedRevision = -1, _questRevision = -1;
    private int _questsDone = -1;
    private int _uselessLimbs = -1;
    private double _nextLook;
    private (FalloutFormKey Who, FalloutFormKey Blast, double Seconds)? _planted;

    internal bool Greets(FalloutFormKey who) => _speech!.Greets(who);
    internal string Hello(FalloutFormKey who) => _speech!.WhySilent(who, "HELLO");
    internal bool Busy(FalloutFormKey who) => _speech!.IsDialogueBusy(who);
    internal string Judge(FalloutDialogueInfo line, FalloutFormKey who) => _speech!.Judge(line, who);
    internal float Worth(FalloutCondition asked, FalloutFormKey who) => _speech!.Worth(asked, who);
    internal void Conclude(FalloutDialogueInfo line, FalloutFormKey who, bool begin) => _speech!.ExecuteResults!(line, who, begin);
    internal RuntimeNativeConversation? PlayTalk => _conversation;
    internal bool BroughtUp(FalloutFormKey topic) => _scripts.AddedTopics.Contains(topic);
    internal string Pick(string words) => _conversation?.Pick(words) ?? "nobody talks";
    internal string Tune(string? words)
    {
        if (words is not null)
        {
            var wanted = Radio.Available.FirstOrDefault(station => Name(station).Contains(words, StringComparison.OrdinalIgnoreCase));
            if (wanted is null) return "no such station; " + string.Join(", ", Radio.Reception.Select(row => $"{Name(row.Station)}:{(row.Enabled ? row.Available ? "heard" : row.Error ?? "far" : "off")}"));
            Radio.SelectPipBoy(wanted.Reference);
        }
        return $"tuned={_scripts.References!.PipBoyRadio.CurrentStation} " + _speech!.OnTheAir;
        string Name(FalloutRadioStation station) => FalloutDialogueTopic.Text(_pluginStack.GetEffective(station.Base).ReadSubrecords().Single(field => field.Signature == "EDID").Data.Span);
    }
    internal string Talk => _conversation?.Offered ?? "nobody talks";
    /// <summary>What the player has done so far, in a line, for tools.</summary>
    internal string DeedState
    {
        get
        {
            var counts = _scripts.MiscStatistics;
            var names = FalloutMiscStatisticNames.All(RuntimeLiveContentSource.Current!);
            return $"experience={Vitals.ExperiencePoints} karma={_scripts.References!.PlayerValue!(23):f0} challenges={_scripts.Challenges.ChallengesCompleted} " +
                string.Join(", ", names.Select((name, index) => (name, Count: counts.TryRead(index))).Where(row => row.Count is null or > 0).Select(row => $"{row.name}={row.Count?.ToString() ?? "?"}"));
        }
    }

    private bool _deedsBound;
    private void BindDeeds()
    {
        var world = _scripts.References!;
        _deedsBound = true;
        world.Struck = Struck;
        world.Slain = Slain;
        world.Tally = (name, amount) => Tally(name, amount);
        world.ClaimEnded = ClaimEnded;
        _inventory.Tally = (name, amount) =>
        {
            Tally(name, amount);
            if (name == "Items Repaired") Achieve(new(FalloutDeedKind.UseSkill) { Skill = 39 });
        };
        // The script of a finished challenge runs on the player a moment later, when whatever finished it is over and done with.
        _scripts.Challenges.Reward = (challenge, script) => _rewards.Enqueue((challenge, script));
    }

    private void Unanswered(string what, Exception error)
    {
        if (_deedsUnanswered.Add(what)) GD.PushError($"OPENNV_DEED_UNBOUND {what} {error.Message}");
    }

    /// <summary>Counts something the player did. What a game does not count is passed over.</summary>
    internal void Tally(string name, int amount = 1)
    {
        if (amount < 1) return;
        int index;
        try
        {
            index = FalloutMiscStatisticNames.Index(RuntimeLiveContentSource.Current ?? throw new NotSupportedException("The player's deeds have no owned list."), name);
        }
        catch (NotSupportedException) { return; }
        try { _ = _scripts.MiscStatistics.TryIncrement(index, amount); }
        catch (Exception error) when (error is NotSupportedException or InvalidDataException or InvalidOperationException)
        {
            Unanswered(name, error);
        }
    }

    private void Achieve(FalloutDeed deed)
    {
        try { _scripts.Challenges.Report(deed); }
        catch (Exception error) when (error is NotSupportedException or InvalidDataException) { Unanswered("challenge " + deed.Kind, error); }
    }

    // ---- blows and deaths

    private (uint Kind, int Skill) WeaponKind(FalloutFormKey? weapon)
    {
        if (weapon is not { } held || _pluginStack.GetEffective(held) is not { Signature: "WEAP" } record) return (1, 45);
        var data = record.ReadSubrecords().Single(field => field.Signature == "DNAM").Data.Span;
        return (BinaryPrimitives.ReadUInt32LittleEndian(data) + 1, BinaryPrimitives.ReadInt32LittleEndian(data[104..]));
    }

    private void Struck(FalloutBlow blow)
    {
        try
        {
            var world = _scripts.References!;
            var mine = blow.Attacker == PlayerKey;
            if (blow.Victim == PlayerKey || !mine && !(_pluginStack.GetEffective(blow.Attacker).Signature is "ACHR" or "ACRE" && world.Get(blow.Attacker).PlayerTeammate)) return;
            var (damage, unprovoked) = _wounded.GetValueOrDefault(blow.Victim, (0, blow.Unprovoked));
            _wounded[blow.Victim] = (damage + blow.Damage, unprovoked);
            if (mine)
            {
                var (kind, skill) = WeaponKind(blow.Weapon);
                var victim = world.Get(blow.Victim).Base;
                Achieve(new(FalloutDeedKind.Hit, 1, victim, blow.Weapon)
                { WeaponKind = kind, Skill = skill, Part = blow.Limb, Critical = blow.Critical, KnockedDown = blow.KnockedDown, Crippled = blow.Crippled });
                Achieve(new(FalloutDeedKind.Damage, (int)MathF.Round(blow.Damage), victim, blow.Weapon) { WeaponKind = kind, Skill = skill, Part = blow.Limb });
            }
            if (mine && unprovoked && (blow.Died || damage == 0)) Outcry(blow.Victim, blow.Died);
            if (blow.Died) Killed(blow.Victim, blow.Weapon, mine);
        }
        catch (Exception error) when (error is NotSupportedException or InvalidDataException or KeyNotFoundException) { Unanswered("blow", error); }
    }

    // Whoever is set upon for no reason says so, and whoever sees somebody die that way does.
    private void Outcry(FalloutFormKey victim, bool died)
    {
        var world = _scripts.References!;
        if (!died)
        {
            _ = world.Shout?.Invoke(victim, "Assault", PlayerKey, 3);
            return;
        }
        foreach (var witness in Onlookers(victim)) if (world.Shout?.Invoke(witness, "Murder", PlayerKey, 3) == true) return;
    }

    private void Slain(FalloutFormKey victim, FalloutFormKey? killer)
    {
        try
        {
            if (killer == PlayerKey) Killed(victim, null, true);
        }
        catch (Exception error) when (error is NotSupportedException or InvalidDataException or KeyNotFoundException) { Unanswered("death", error); }
    }

    private void Killed(FalloutFormKey victim, FalloutFormKey? weapon, bool mine)
    {
        var world = _scripts.References!;
        var state = world.Get(victim);
        var record = _pluginStack.GetEffective(state.Base);
        var person = record.Signature == "NPC_";
        _ = _wounded.Remove(victim, out var wound);
        var health = world.Health(victim);
        var whole = Math.Max(1, health.Base + health.Permanent + health.Temporary);
        var share = weapon is null ? 100 : wound.Damage * 100 / whole;
        var earned = 0;
        if (!state.PlayerTeammate && share >= FalloutGameSettingIntegers.Read(_pluginStack, "iXPDeathRewardHealthThreshold"))
        {
            var level = world.ActorLevel(victim);
            var tier = 0;
            for (var index = 0; index < Tiers.Length; index++)
                if (level >= (int)FalloutGameSettingIntegers.Read(_pluginStack, (person ? "iXPLevelKillNPC" : "iXPLevelKillCreature") + Tiers[index])) tier = index;
            earned = _pluginStack.Difficulty.ForKill((int)FalloutGameSettingIntegers.Read(_pluginStack, (person ? "iXPRewardKillNPC" : "iXPRewardKillOpponent") + Tiers[tier]));
            RewardExperience(earned);
        }
        GD.Print($"OPENNV_KILL victim={victim} base={state.Base} experience={earned} share={share:f0} mine={mine} unprovoked={wound.Unprovoked}");
        if (!mine) return;
        Tally(person ? "People Killed" : "Creatures Killed");
        Tally("Total Things Killed");
        var (kind, skill) = WeaponKind(weapon);
        var creature = person ? 0 : record.ReadSubrecords().FirstOrDefault(field => field.Signature == "DATA").Data is { Length: 17 } data ? data.Span[0] + 1 : 0;
        foreach (var deed in new[] { FalloutDeedKind.Kill, FalloutDeedKind.KillOne, FalloutDeedKind.KillKind })
            Achieve(new(deed, 1, state.Base, weapon) { WeaponKind = kind, Skill = skill, Creature = creature });
        if (wound.Unprovoked) world.RememberMurder(victim, Onlookers(victim).Any());
        Judge(victim, state, person, wound.Unprovoked);
    }

    // To rid the world of a wicked person is a good deed; a beast is only a beast. Killing somebody good is a bad one, whoever began it, and killing
    // anybody else is one only if they had done nothing.
    private void Judge(FalloutFormKey victim, FalloutReferenceInstance state, bool person, bool unprovoked)
    {
        var karma = FalloutKarmaSource.Read(_pluginStack, state.Base, state.Templates).Initial;
        var alignment = FalloutKarma.Alignment(_pluginStack, karma);
        var older = _pluginStack.IsStandaloneFallout3;
        var setting = alignment switch
        {
            FalloutKarmaAlignment.VeryEvil or FalloutKarmaAlignment.Evil when !person => null,
            FalloutKarmaAlignment.VeryEvil when !older => "fKarmaModKillingVeryEvilActor",
            FalloutKarmaAlignment.VeryEvil or FalloutKarmaAlignment.Evil => "fKarmaModKillingEvilActor",
            _ when !unprovoked && !(person && alignment is FalloutKarmaAlignment.Good or FalloutKarmaAlignment.VeryGood) => null,
            _ when !person => "fKarmaModMurderingNonEvilCreature",
            FalloutKarmaAlignment.VeryGood when !older => "fKarmaModMurderingVeryGoodNPC",
            FalloutKarmaAlignment.Good when !older => "fKarmaModMurderingGoodNPC",
            _ => "fKarmaModMurderingNonEvilNPC",
        };
        if (setting is not null) ChangeName(_pluginStack.NumericSettings.Float(setting));
        if (unprovoked) Disgrace(victim, "fReputationMajorCrimeNeg");
    }

    private void ChangeName(float karma)
    {
        if (karma == 0) return;
        try { RewardPlayerKarma(karma); }
        catch (Exception error) when (error is NotSupportedException or InvalidDataException) { Unanswered("karma", error); }
    }

    // Those who belong together hold it against whoever does one of them wrong, if one of them saw it.
    private void Disgrace(FalloutFormKey wronged, string setting)
    {
        if (_pluginStack.IsStandaloneFallout3) return;
        var world = _scripts.References!;
        var seen = Onlookers(wronged).ToArray();
        foreach (var faction in world.ActorFactions(wronged).Where(faction => faction.Value >= 0).Select(faction => faction.Key))
        {
            var source = _pluginStack.GetEffective(faction);
            var field = source.ReadSubrecords().FirstOrDefault(field => field.Signature == "WMI1").Data;
            if (field.Length != 4 || source.Plugin.AdjustOptionalFormId(BinaryPrimitives.ReadUInt32LittleEndian(field.Span)) is not { } reputation ||
                !seen.Any(other => world.ActorFactions(other).TryGetValue(faction, out var rank) && rank >= 0)) continue;
            world.MoveReputation(reputation, 0, _pluginStack.NumericSettings.Float(setting));
            GD.Print($"OPENNV_REPUTATION_LOST faction={faction} reputation={reputation} infamy={world.Reputation(reputation, 0):f0}");
        }
    }

    private IEnumerable<FalloutFormKey> Onlookers(FalloutFormKey? except)
    {
        var world = _scripts.References!;
        return RuntimeNativeActorCombat.Onlookers(PlayerKey).Select(actor => actor.Who).Where(actor => actor != except && !world.Get(actor).PlayerTeammate);
    }

    // ---- other people's things

    /// <summary>Whose something is, if taking it is stealing.</summary>
    internal FalloutFormKey? StolenFrom(FalloutFormKey reference)
    {
        var world = _scripts.References!;
        var ownership = world.Ownership(reference);
        if (ownership.Owner is not { } owner || _pluginStack.RuntimeFormId(owner) is 7 or 0x14) return null;
        if (ownership.Global is { } allowed && _globals?.Get(allowed) is { } value && value != 0) return null;
        return _pluginStack.GetEffective(owner).Signature switch
        {
            "FACT" => world.ActorFactions(PlayerKey).TryGetValue(owner, out var rank) && rank >= Math.Max(0, ownership.FactionRank ?? 0) ? null : owner,
            "NPC_" or "CREA" => world.GetDeadCount(owner) > 0 ? null : owner,
            "ACHR" => world.IsDead(owner) ? null : owner,
            _ => null,
        };
    }

    /// <summary>What comes of taking things that belong to somebody else.</summary>
    internal void Steal(FalloutFormKey owner, IReadOnlyList<(FalloutFormKey Form, int Count)> things)
    {
        var world = _scripts.References!;
        var group = _pluginStack.GetEffective(owner).Signature == "FACT";
        // Nobody thinks the worse of whoever robs robbers.
        if (!group || !world.WickedFaction(owner)) ChangeName(_pluginStack.NumericSettings.Float("fKarmaModStealing") * things.Count);
        var witnesses = Caught(owner, "stealing", out var before);
        if (witnesses.Count == 0) return;
        if (!_stolen.TryGetValue(owner, out var goods)) _stolen.Add(owner, goods = []);
        goods.AddRange(things);
        // At first they only want it back. Who has had to ask too often does not ask any more.
        if (before < FalloutGameSettingIntegers.Read(_pluginStack, "iStealWarnings") && witnesses.Any(who => RuntimeNativeActorCombat.SendAfterThief(who, owner))) return;
        TurnAgainst(owner, witnesses, "Steal");
    }

    // What was taken from whom, for as long as somebody might come to ask for it.
    private readonly Dictionary<FalloutFormKey, List<(FalloutFormKey Form, int Count)>> _stolen = [];

    private void ClaimEnded(FalloutFormKey who, FalloutFormKey owner, bool reached)
    {
        try
        {
            var world = _scripts.References!;
            var back = 0;
            if (reached && _stolen.Remove(owner, out var goods))
            {
                var theirs = world.Inventory(who, PlayerLevel, _globals).Contents;
                foreach (var thing in goods.GroupBy(row => row.Form))
                    if (Math.Min(thing.Sum(row => row.Count), _inventory.Item(thing.Key)?.Count ?? 0) is > 0 and var count)
                    {
                        _inventory.TransferTo(theirs, thing.Key, count, force: true);
                        back += count;
                    }
            }
            GD.Print($"OPENNV_CLAIM who={who} owner={owner} reached={reached} back={back}");
            if (back == 0)
            {
                TurnAgainst(owner, [who], "Steal");
                return;
            }
            _ = world.Shout?.Invoke(who, "Steal", PlayerKey, 3);
            SayPlainly($"{world.ActorDisplayName(who)} has taken back what you stole.");
        }
        catch (Exception error) when (error is NotSupportedException or InvalidDataException or InvalidOperationException or KeyNotFoundException)
        {
            Unanswered("claim", error);
        }
    }

    private void TurnAgainst(FalloutFormKey owner, IReadOnlyList<FalloutFormKey> witnesses, string line)
    {
        var world = _scripts.References!;
        _ = _stolen.Remove(owner);
        _ = world.Shout?.Invoke(witnesses[0], line, PlayerKey, 3);
        Disgrace(witnesses[0], "fReputationMinorCrimeNeg");
        foreach (var witness in witnesses) world.RaiseAlarm(witness, PlayerKey, _pluginStack.GetEffective(owner).Signature == "FACT" ? owner : null, false, counted: witness == witnesses[0]);
    }

    /// <summary>Told when a lock that is somebody else's has been picked.</summary>
    internal void Picked(FalloutFormKey reference)
    {
        Tally("Locks Picked");
        Achieve(new(FalloutDeedKind.UseSkill) { Skill = 36 });
        BrokeInto(reference);
    }

    // Nobody who sees their own lock or computer being opened stops to talk about it.
    private void BrokeInto(FalloutFormKey reference)
    {
        if (StolenFrom(reference) is { } owner && Caught(owner, "breaking in", out _) is { Count: > 0 } witnesses) TurnAgainst(owner, witnesses, "Steal");
    }

    // Whoever it belongs to, or one of their own, and saw it. Remembers how often that has happened.
    private IReadOnlyList<FalloutFormKey> Caught(FalloutFormKey owner, string how, out int before)
    {
        var world = _scripts.References!;
        var faction = _pluginStack.GetEffective(owner).Signature == "FACT";
        var witnesses = Onlookers(null).Where(actor => !world.IgnoresCrime(actor) && (faction ? world.ActorFactions(actor).TryGetValue(owner, out var rank) && rank >= 0 :
            actor == owner || world.Get(actor).Base == owner)).ToArray();
        before = (int)(world.ScriptFact(FalloutScriptFactKind.CaughtStealing, owner)?.Number ?? 0);
        if (witnesses.Length == 0) return witnesses;
        world.SetScriptFact(FalloutScriptFactKind.CaughtStealing, owner, before + 1);
        world.CountCrime(witnesses[0], false);
        GD.Print($"OPENNV_CAUGHT how={how} owner={owner} by={witnesses[0]} times={before + 1}");
        SayPlainly($"{world.ActorDisplayName(witnesses[0])} has seen you {how}.");
        return witnesses;
    }

    internal void Say(string words) => SayPlainly(words);

    /// <summary>Whether the player could reach into somebody's pockets: crouched, and with nothing between them yet.</summary>
    internal bool CanPickPocket(FalloutFormKey who)
    {
        if (!_player.Activity.Sneaking || !_pluginStack.TryGetEffective(who, out var placed) || placed.Signature != "ACHR") return false;
        var world = _scripts.References!;
        var state = world.Get(who);
        return !state.PlayerTeammate && !world.IsDead(who) && state.Engagement is null;
    }

    internal string? CaughtBefore(FalloutFormKey who) => _scripts.References!.ScriptFact(FalloutScriptFactKind.CaughtPocket, who) is null ? null :
        _scripts.References.ActorDisplayName(who) + " " + FalloutGameSettingStrings.Read(_pluginStack, "sNoPickPocketAgain");

    /// <summary>How likely it is that nobody notices, in parts of a hundred.</summary>
    internal float PocketChance(FalloutFormKey who, FalloutFormKey item, int count)
    {
        float Setting(string name) => _pluginStack.NumericSettings.Float(name);
        var worth = count * (float)(_scripts.References!.ScriptedItemValue(item) ?? _scripts.References.Inventory(who, PlayerLevel, _globals).Contents.Item(item)?.Value ??
            _inventory.Item(item)?.Value ?? 0);
        var chance = Setting("fPickPocketActorSkillBase") + Setting("fPickPocketActorSkillMult") * _playerSkills.Value(42) +
            Setting("fPickPocketTargetSkillBase") + Setting("fPickPocketTargetSkillMult") * _scripts.References!.ActorValue(who, "sneak") +
            Setting("fPickPocketAmountBase") + Setting("fPickPocketAmountMult") * worth;
        return Math.Clamp(chance, Setting("fPickPocketMinChance"), Setting("fPickPocketMaxChance"));
    }

    /// <summary>Tries to move something in or out of somebody's pocket. False when they notice.</summary>
    internal bool PicksPocket(FalloutFormKey who, FalloutFormKey item, int count)
    {
        var world = _scripts.References!;
        var chance = PocketChance(who, item, count);
        var works = _cravings.Randf() * 100 < chance;
        GD.Print($"OPENNV_POCKET who={who} item={item} count={count} chance={chance:f0} works={works}");
        ChangeName(_pluginStack.NumericSettings.Float("fKarmaModStealing"));
        if (works)
        {
            Tally("Pockets Picked");
            return true;
        }
        world.SetScriptFact(FalloutScriptFactKind.CaughtPocket, who, 1);
        SayPlainly(FalloutGameSettingStrings.Read(_pluginStack, "sPickpocketFail"));
        _ = world.Shout?.Invoke(who, "Pickpocket", PlayerKey, 3);
        Disgrace(who, "fReputationMinorCrimeNeg");
        world.RaiseAlarm(who, PlayerKey, null, false);
        return false;
    }

    /// <summary>Whether something goes off by itself once it is left with somebody: a grenade or a mine.</summary>
    internal bool IsBlast(FalloutFormKey item) => BlastOf(item) is not null;

    private FalloutFormKey? BlastOf(FalloutFormKey item)
    {
        if (_pluginStack.GetEffective(item) is not { Signature: "WEAP" } weapon) return null;
        var data = weapon.ReadSubrecords().Single(field => field.Signature == "DNAM").Data.Span;
        return BinaryPrimitives.ReadUInt32LittleEndian(data) is < 10 or > 12 || weapon.Plugin.AdjustOptionalFormId(BinaryPrimitives.ReadUInt32LittleEndian(data[36..])) is not { } projectile ? null :
            FalloutProjectile.Read(_pluginStack, projectile).Explosion;
    }

    /// <summary>Leaves something in somebody's pocket that will not stay quiet for long.</summary>
    internal void PlantOn(FalloutFormKey who, FalloutFormKey item)
    {
        var blast = BlastOf(item) ?? throw new NotSupportedException($"{item} does not go off by itself.");
        _inventory.Remove(item, 1, silent: false);
        _planted = (who, blast, 3);
        Tally("Pants Exploded");
        GD.Print($"OPENNV_POCKET_PLANTED who={who} item={item} blast={blast}");
    }

    private void AdvancePlanted(double seconds)
    {
        if (_planted is not { } planted) return;
        var world = _scripts.References!;
        var left = planted.Seconds - seconds;
        if (left > 0)
        {
            _planted = planted with { Seconds = left };
            return;
        }
        _planted = null;
        if (!world.StillThere(planted.Who) || world.IsDead(planted.Who)) return;
        _ = world.TransientExplosions.Function(() => planted.Who).InvokeValue([new(FalloutScriptValue.Form(_pluginStack.RuntimeFormId(planted.Blast)))]);
        // Nobody lives through one of these in their own pocket, and it is plain whose doing it was.
        if (!world.IsDead(planted.Who)) _ = world.KillActor(planted.Who, PlayerKey, PlayerLevel, _globals);
    }

    // ---- everything else that is counted

    internal void Discovered(FalloutFormKey marker)
    {
        Tally("Locations Discovered");
        Achieve(new(FalloutDeedKind.Discover, What: marker));
        _scripts.References?.LocationDiscovered(marker);
    }

    private void Crafted(FalloutRecipe recipe, int quantity)
    {
        Tally("Items Crafted", quantity);
        _scripts.References?.Crafted(recipe, quantity);
        foreach (var part in recipe.Ingredients) Achieve(new(FalloutDeedKind.Craft, quantity * part.Count, part.Form));
    }

    private void Taken(FalloutFormKey form, FalloutIngestibleUseResult result, int cravings)
    {
        _scripts.References?.AidTaken(PlayerKey, form);
        FalloutFormKey? Known(FalloutDefaultObject what) => FalloutDefaultObjects.Read(_pluginStack, what);
        var healed = (int)MathF.Round(Math.Max(0, result.HealthAfter - result.HealthBefore));
        var stimpak = form == Known(FalloutDefaultObject.Stimpak);
        if (stimpak)
        {
            Tally("Stimpaks Taken");
            Tally("Health From Stimpaks", healed);
        }
        else if (form == Known(FalloutDefaultObject.RadX)) Tally("Rad-X Taken");
        else if (form == Known(FalloutDefaultObject.RadAway)) Tally("RadAway Taken");
        else if (form == DefaultObject((int)FalloutDefaultObject.DoctorsBag)) Tally("Doctor Bags Used");
        else if (_pluginStack.GetEffective(form).Signature is "ALCH" or "INGR")
        {
            var source = FalloutIngestible.ReadAny(_pluginStack, form);
            if (source.Withdrawal is not null) Tally("Chems Taken");
            else if ((source.Flags & 2) != 0 || source.Effects.Any(effect => effect.Value == 74)) Tally("Health From Food", healed);
            if (source.Effects.Any(effect => effect.Value == 73) && !source.Effects.Any(effect => effect.Value == 74)) Tally("Water Consumed");
        }
        if (cravings > 0) Tally("Times Addicted", cravings);
        Achieve(new(FalloutDeedKind.Use, What: form));
        Achieve(new(FalloutDeedKind.UseAny, What: form));
    }

    private void AdvanceDeeds(double seconds)
    {
        if (!_deedsBound) return;
        AdvancePlanted(seconds);
        // Not more than were there to begin with: what one script gives can finish the next challenge.
        for (var count = _rewards.Count; count > 0 && _rewards.TryDequeue(out var reward); count--)
            try
            {
                var script = _pluginStack.GetEffective(reward.Script);
                if (FalloutDeliveredEffects.ReadBlocks(script).TryGetValue("ScriptEffectStart", out var program)) _runOnPlayer(script, program);
                GD.Print($"OPENNV_CHALLENGE_REWARD challenge={reward.Challenge.Record.FormKey} script={reward.Script}");
            }
            catch (Exception error) when (error is NotSupportedException or InvalidDataException or InvalidOperationException or KeyNotFoundException)
            {
                Unanswered($"reward {reward.Script}", error);
            }
        if ((_nextLook -= seconds) > 0) return;
        _nextLook = .5;
        if (_gameTime is not null) _scripts.BeginDay((long)Math.Floor(_gameTime.DaysPassed));
        CountCarried();
        CountQuests();
        CountLimbs();
    }

    // What is new among the player's things was come by, whichever way.
    private void CountCarried()
    {
        if (_inventory.Revision == _carriedRevision) return;
        _carriedRevision = _inventory.Revision;
        var before = _carriedBefore;
        _carriedBefore = _inventory.Items.ToDictionary(item => item.FormKey, item => item.Count);
        if (before is null) return;
        foreach (var (form, count) in _carriedBefore)
            if (count - before.GetValueOrDefault(form) is > 0 and var more)
            {
                Achieve(new(FalloutDeedKind.Acquire, more, form));
                Achieve(new(FalloutDeedKind.AcquireAny, more, form));
            }
    }

    private void CountQuests()
    {
        if (_quests.ProgressRevision == _questRevision) return;
        _questRevision = _quests.ProgressRevision;
        var done = _quests.CompletedCount;
        if (_questsDone >= 0) Tally("Quests Completed", done - _questsDone);
        _questsDone = done;
    }

    private void CountLimbs()
    {
        var useless = 0;
        for (var value = 25; value <= 30; value++) if (_playerSkills.Value(value) <= 0) useless |= 1 << value;
        if (_uselessLimbs >= 0) Tally("Have Limbs Crippled", System.Numerics.BitOperations.PopCount((uint)(useless & ~_uselessLimbs)));
        _uselessLimbs = useless;
    }

    // ---- words

    private const int SpeechSkill = 43;

    private void BindPersuasion(FalloutConversation conversation, Func<FalloutFormKey> speaker)
    {
        conversation.Heard = _scripts.HeardInfos;
        conversation.Odds = CheckTag;
        if (_pluginStack.IsStandaloneFallout3) BindLuckWithWords(conversation, speaker);
        // The newer game asks for so much skill in a condition, and has another line for whoever has less.
        conversation.Chosen = info =>
        {
            foreach (var condition in info.Conditions)
            {
                if (condition.Length < 20 || BinaryPrimitives.ReadUInt16LittleEndian(condition.AsSpan(8)) != 14 || BinaryPrimitives.ReadInt32LittleEndian(condition.AsSpan(12)) != SpeechSkill) continue;
                Tally((condition[0] >> 5) is 2 or 3 ? "Speech Successes" : "Speech Failures");
                return;
            }
        };
    }

    private void BindLuckWithWords(FalloutConversation conversation, Func<FalloutFormKey> speaker)
    {
        conversation.Odds = info => info.IsChallenge ? $"[{SkillLabel(SpeechSkill)} {SpeechChance(info.Difficulty) * 100:f0}%]" : CheckTag(info);
        conversation.Verdict = works => FalloutGameSettingStrings.Read(_pluginStack, works ? "sSpeechChallengeSuccess" : "sSpeechChallengeFailure");
        conversation.Persuade = info =>
        {
            var chance = SpeechChance(info.Difficulty);
            var works = _cravings.Randf() < chance;
            GD.Print($"OPENNV_SPEECH speaker={speaker()} info={info.Record.FormKey} difficulty={info.Difficulty} chance={chance:f2} works={works}");
            Tally(works ? "Speech Successes" : "Speech Failures");
            if (works) RewardExperience((int)FalloutGameSettingIntegers.Read(_pluginStack, "iXPRewardSpeechChallenge" + Tiers[info.Difficulty - 1]));
            return works;
        };
    }

    private string SkillLabel(int value) =>
        _skillCatalog.FirstOrDefault(row => FalloutPlayerSkills.SkillActorValue(FalloutPlayerSkills.SkillName(_pluginStack, row)) == value) is { } skill
            ? FalloutRecordDisplayName.ReadOrMissing(_pluginStack, _pluginStack.GetEffective(_pluginStack.RuntimeFormKey(skill.RuntimeFormId))) : "Speech";

    /// <summary>
    /// How likely somebody is to be talked round. Twice the skill is twice the chance, and each point of charisma adds nine parts of a hundred, as players
    /// have measured it. How much each kind of difficulty takes away is worked out from the game's own numbers for them, in a way of our own.
    /// </summary>
    internal float SpeechChance(uint difficulty)
    {
        var hard = (int)FalloutGameSettingIntegers.Read(_pluginStack, "iSpeechChallengeDifficulty" + Tiers[difficulty - 1]);
        var chance = _playerSkills.Value(SpeechSkill) / 100 * _pluginStack.NumericSettings.Float("fSpeechChallengeMultiplier") * (100 - hard) / 100 *
            (1 + .09f * Math.Max(0, _playerSkills.Value(8) - 1));
        return chance >= _pluginStack.NumericSettings.Float("fSpeechAutoSuccessThreshold") ? 1 : Math.Clamp(chance, 0, 1);
    }
}
