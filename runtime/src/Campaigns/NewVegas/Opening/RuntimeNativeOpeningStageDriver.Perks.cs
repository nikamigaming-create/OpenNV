using System.Buffers.Binary;
using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime.Campaigns.NewVegas.Opening;

internal partial class RuntimeNativeOpeningStageDriver
{
    // Who came to help in a fight, whom against, and for how much longer they stay.
    private (FalloutFormKey Helper, FalloutFormKey Foe, double Seconds)? _helper;

    private void BindPlayerPerks()
    {
        var world = _scripts.References!;
        _playerSkills.PerkRank = perk => world.AcquiredPerkRank(PlayerKey, perk);
        world.PlayerPerkEntries = () => _playerSkills.PerkEntries;
        world.PlayerValue = _playerSkills.Value;
        world.PlayerSneaking = () => _player.Activity.Sneaking;
        world.ReceiveSpell = (target, caster, spell) => PrepareReceivedEffects(target, caster, FalloutIngestible.ReadActorEffect(_pluginStack, spell))();
        world.SayOfHit = SayPlainly;
        world.KilledByAim = () => _vitals.RestoreActionPoints(Math.Min(_vitals.State.MaximumActionPoints, world.Perks.Apply(FalloutPerkPoint.KillActionPoints, 0, PlayerKey)));
        _player.StandsOutdoors = () => !IsInInterior(PlayerKey);
        _player.LightThere = () => !_player.Outdoors ? 20 : _gameTime is { } clock ? 10 + 35 * Math.Max(0, MathF.Sin((clock.Hour - 6) / 12 * MathF.PI)) : 25;
        _player.AimedShotsDone = SendHelp;
    }

    // Now and then somebody steps out of nowhere to finish whoever is still standing, and is gone again.
    private void SendHelp(FalloutFormKey foe)
    {
        var world = _scripts.References!;
        if (_helper is not null || world.IsDead(foe) || world.Health(foe).Current > FalloutGameSettingIntegers.Read(_pluginStack, "iVATSStrangerMaxHP")) return;
        var odds = world.Perks.Apply(FalloutPerkPoint.HelperChance, _pluginStack.NumericSettings.Float("fVATSStrangerOdds"), PlayerKey);
        foreach (var (point, name) in new[] { (FalloutPerkPoint.MysteriousStranger, "MysteriousStranger"), (FalloutPerkPoint.MissFortune, "MissFortune") })
        {
            if (!world.Perks.Has(point, PlayerKey) || _cravings.Randf() >= odds || HelperForm(name) is not { } form) continue;
            var stands = world.SpatialPlacement(foe, PlayerStands, _player.UnitsToMeters);
            var at = _pluginStack.RuntimeFormKey(world.Place(form, FalloutReferenceWorld.Beside(stands, 0, _pluginStack.NumericSettings.Float("fVATSStrangerDistance"), _cravings.RandiRange(0, 3))));
            _helper = (at, foe, 12);
            Tally(name == "MissFortune" ? "Miss Fortunate Occurrences" : "Mysterious Stranger Visits");
            GD.Print($"OPENNV_HELPER_ARRIVES who={name} reference={at} against={foe}");
            return;
        }
    }

    private FalloutFormKey? HelperForm(string name)
    {
        if (name == "MissFortune" && DefaultObject(22) is { } miss) return miss;
        return _pluginStack.EffectiveRecords("NPC_").FirstOrDefault(record => record.ReadSubrecords().FirstOrDefault(field => field.Signature == "EDID").Data is { IsEmpty: false } id &&
            FalloutDialogueTopic.Text(id.Span).Equals(name, StringComparison.OrdinalIgnoreCase))?.FormKey;
    }

    private FalloutFormKey? DefaultObject(int index)
    {
        var source = _pluginStack.EffectiveRecords("DOBJ").FirstOrDefault();
        var data = source?.ReadSubrecords().FirstOrDefault(field => field.Signature == "DATA").Data ?? default;
        return source is null || data.Length < (index + 1) * 4 ? null : source.Plugin.AdjustOptionalFormId(BinaryPrimitives.ReadUInt32LittleEndian(data.Span[(index * 4)..]));
    }

    private void AdvanceHelper(double seconds)
    {
        if (_helper is not { } helper) return;
        var world = _scripts.References!;
        var left = helper.Seconds - seconds;
        if (left <= 0 || world.IsDead(helper.Foe) && left < 10)
        {
            _helper = null;
            world.SetEnabled(helper.Helper, false, true);
            return;
        }
        if (!world.IsDead(helper.Foe) && world.Get(helper.Helper).Engagement is null && !world.IsDead(helper.Helper)) world.StartCombat(helper.Helper, helper.Foe);
        _helper = helper with { Seconds = left };
    }

    /// <summary>What a perk lets the player do with whatever is in front of them, instead of what one does with it otherwise.</summary>
    internal FalloutPerkAction? PerkActionOn(FalloutFormKey target) => _playerSkills.PerkActions.FirstOrDefault(action => action is { Entry: FalloutPerkAction.Activate, Words: not null } &&
        PerkAllows(action, target));

    private bool PerkAllows(FalloutPerkAction action, FalloutFormKey target)
    {
        try
        {
            return action.Conditions.All(group => FalloutCondition.AllPass(group.Value, condition =>
                group.Key == 0 ? EffectCondition(PlayerKey, target, condition) : EffectCondition(target, PlayerKey, condition), evaluateRunOn: true));
        }
        catch (NotSupportedException error)
        {
            // Of some there is no telling whether they are asleep or an enemy. That is a no.
            if (_perkActionsUnanswered.Add(action.Owner.FormKey)) GD.Print($"OPENNV_PERK_UNBOUND perk={action.Owner.FormKey} target={target} {error.Message}");
            return false;
        }
    }

    private readonly HashSet<FalloutFormKey> _perkActionsUnanswered = [];

    /// <summary>The kind of service that somebody last opened: none, trade or repair.</summary>
    internal int LastService { get; private set; }

    /// <summary>Reads a book that teaches a skill. The book is used up.</summary>
    internal void ReadBook(FalloutFormKey form)
    {
        var skill = FalloutSkillBook.Skill(_pluginStack, form) ?? throw new NotSupportedException($"Book {form} teaches nothing.");
        if (_inventory.Item(form) is not { Count: > 0 }) throw new InvalidOperationException("The book to be read is not carried.");
        if (IsInCombat(PlayerKey))
        {
            SayPlainly(FalloutGameSettingStrings.Read(_pluginStack, "sCanNotReadBook"));
            return;
        }
        var points = (int)_scripts.References!.Perks.Apply(FalloutPerkPoint.BookPoints, FalloutSkillBook.Points(_pluginStack), PlayerKey);
        var before = _playerSkills.ReadSkillBase(skill);
        var after = Math.Min(100, before + points);
        _playerSkills.WriteSkillBase(skill, after);
        _inventory.Remove(form, 1, silent: true);
        var row = _skillCatalog.FirstOrDefault(row => FalloutPlayerSkills.SkillActorValue(FalloutPlayerSkills.SkillName(_pluginStack, row)) == skill);
        var name = row is null ? skill.ToString() : FalloutRecordDisplayName.ReadOrMissing(_pluginStack, _pluginStack.GetEffective(_pluginStack.RuntimeFormKey(row.RuntimeFormId)));
        SayPlainly(FalloutGameSettingStrings.Read(_pluginStack, "sSkillIncreasedNum").Replace("%s", name, StringComparison.Ordinal).Replace("%d", ((int)(after - before)).ToString(), StringComparison.Ordinal));
        Tally("Books Read");
        Achieve(new(FalloutDeedKind.Use, What: form));
        Achieve(new(FalloutDeedKind.UseAny, What: form));
        GD.Print($"OPENNV_BOOK_READ form={form} skill={skill} {before:R}->{after:R}");
    }
}
