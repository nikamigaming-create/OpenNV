using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.Presentation.Ui;

namespace OpenNV.Runtime.Campaigns.NewVegas.Opening;

internal partial class RuntimeNativeOpeningStageDriver
{
    private FalloutPlayerAdvancement? _advancement;
    private CanvasLayer? _levelUpLayer;
    private NativeOwnedLevelUpMenu? _levelUpMenu;
    private Action? _releaseLevelUpInput;
    private IReadOnlyList<FalloutLevelUpSkillPresentation> _levelUpSkills = [];
    private IReadOnlyList<FalloutLevelUpPerkSource> _levelUpPerks = [];
    internal string? PlayerAdvancementSaveBlocker => _advancement?.SaveBlocker;

    // The allocation rules and healing policy are supplied explicitly. The
    // recovered menu is not authority for either game rule.
    internal void ConfigurePlayerAdvancement(FalloutPlayerAdvancementSource source,
        Func<int, int, int> skillPointBudget,
        Func<GameplayVitals, GameplayVitals, GameplayVitals> applyLevelEffects,
        FalloutPlayerAdvancementSnapshot? restore = null)
    {
        ArgumentNullException.ThrowIfNull(skillPointBudget);
        ArgumentNullException.ThrowIfNull(applyLevelEffects);
        if (_advancement is not null) throw new InvalidOperationException("Player advancement is already configured.");
        source.Validate();
        var actor = _playerActorValues.Source;
        if (source.Player != actor.Player || source.PlayerSha256 != actor.PlayerSha256 ||
            source.StatsOwner != actor.StatsOwner || source.StatsSha256 != actor.StatsSha256)
            throw new InvalidDataException("Player advancement differs from the active player source.");
        var rules = FalloutLevelUpRules.Read(_pluginStack, source.SkillRate);
        _advancement = new(source, new(() => _vitals.Level, () => _vitals.State.ExperiencePoints,
            _vitals.ExperienceThreshold, level => _vitals.AdvanceLevel(level, applyLevelEffects),
            PermanentLevelUpIntelligence,
            () => FalloutLevelUpRules.Read(_pluginStack, source.SkillRate), ReadLevelUpAdmission,
            level => BindLevelUpMenu(level, rules), PresentLevelUpMenu, CloseLevelUpMenu, skillPointBudget), restore);
        _experience.ExperienceChanged += _advancement.EarnedExperience;
        _vitals.BindLevelUpOwner(_advancement.RequestEligibility);
    }

    private int PermanentLevelUpIntelligence()
    {
        var value = _playerActorValues.ReadPermanent(9);
        if (!float.IsFinite(value) || value != MathF.Truncate(value) || value < int.MinValue || (double)value > int.MaxValue)
            throw new NotSupportedException("Fractional or exceptional level-up Intelligence requires its conversion policy.");
        return checked((int)value);
    }

    private FalloutLevelUpAdmission ReadLevelUpAdmission() => new(
        !GetTree().Paused && _vitals.State.ExactHitPoints > 0 && !_moviePlaying &&
        !_player.FurnitureActive && !_player.ModalInput && _conversation?.Active != true && // Others may go on talking to each other.
        _nameEntry is null && _raceSexEntry is null && _vigorEntry is null && _specialBookEntry is null &&
        _tagSkillEntry is null && _traitEntry is null && _recipeMenu is null && _barterMenu is null &&
        TerminalSaveBlocker is null && !_scripts.References!.PlayerMoves.Pending);

    private FalloutLevelUpMenuBinding BindLevelUpMenu(int level, FalloutLevelUpRules rules)
    {
        _levelUpSkills = _skillCatalog.Select(skill =>
        {
            var record = _pluginStack.GetEffective(_pluginStack.RuntimeFormKey(skill.RuntimeFormId));
            string? Text(string name)
            {
                var fields = record.ReadSubrecords().Where(field => field.Signature == name).ToArray();
                if (fields.Length > 1) throw new InvalidDataException("Level-up skill text is ambiguous.");
                return fields.Length == 0 ? null : FalloutDialogueTopic.Text(fields[0].Data.Span);
            }
            return new FalloutLevelUpSkillPresentation(FalloutPlayerSkills.SkillActorValue(
                FalloutPlayerSkills.SkillName(_pluginStack, skill)), skill, Text("DESC") ?? "", Text("ICON"));
        }).ToArray();
        if (!_levelUpSkills.Select(skill => skill.ActorValue).Order().SequenceEqual(_playerSkills.SkillOrder.Order()))
            throw new NotSupportedException("Level-up rows differ from the current skill catalog.");
        _levelUpPerks = _pluginStack.EffectiveRecords("PERK")
            .Select(record => FalloutLevelUpPerkSource.Read(_pluginStack, record.FormKey))
            // The perks that are only ever a reward name no level at all.
            .Where(perk => !perk.Trait && perk.Playable && !perk.Hidden && perk.MinimumLevel > 0)
            .OrderBy(perk => perk.Name ?? perk.EditorId, StringComparer.Ordinal).ToArray();
        var world = _scripts.References!;
        var player = _pluginStack.RuntimeFormKey(0x14);
        int Rank(FalloutFormKey perk) => world.AcquiredPerkRank(player, perk);
        FalloutLevelUpPerkSource Perk(FalloutFormKey form) => _levelUpPerks.Single(perk => perk.Form == form);
        void Acquire(FalloutFormKey form, int rank)
        {
            if (Rank(form) + 1 != rank || rank > Perk(form).MaximumRank) throw new InvalidOperationException("A perk is taken one rank at a time.");
            _ = world.ChangePerk(player, form, true);
            foreach (var (quest, stage) in FalloutAbilityModifiers.PerkStages(_pluginStack.GetEffective(form), rank)) _scriptHost.PrepareSetStage(quest, stage)();
        }
        return new(_levelUpSkills.Select(skill => skill.ActorValue).ToArray(), _playerSkills.ReadSkillBase,
            _playerSkills.WriteSkillBase, _playerSkills.DisplayedSkill, _playerSkills.IsTagged,
            requested => _playerSkills.LevelUpSkillBudget(requested, rules.TaggedSkillMultiplier),
            _levelUpPerks.Select(perk => new FalloutLevelUpPerkChoice(perk.Form, perk.SourceSha256, perk.MaximumRank)).ToArray(),
            form => Perk(form).Enabled(level, Rank(form), PlayerExperienceCondition), Rank,
            Acquire);
    }

    private int _levelUpWaited;
    private void AdvancePlayerAdvancement(bool waits)
    {
        if (_advancement is null) return;
        if (_advancement.FinishMenu()) return;
        if (_advancement.Active)
        {
            if (_levelUpMenu is null) _advancement.ReopenMenu();
            return;
        }
        if (!waits && _advancement.TryOpen(_scripts.Session.InCharGen))
        {
            _levelUpWaited = 0;
            return;
        }
        if (!_advancement.Waits)
        {
            _levelUpWaited = 0;
            return;
        }
        // A level that is due and does not come is said once, with what is in its way.
        if (_levelUpWaited < 900 && ++_levelUpWaited == 900)
            GD.Print($"OPENNV_LEVEL_UP_WAITS level={_vitals.State.Level} experience={_vitals.State.ExperiencePoints} meter={waits} birth={_scripts.Session.InCharGen} paused={GetTree().Paused} " +
                $"movie={_moviePlaying} seat={_player.FurnitureActive} modal={_player.ModalInput} talk={_conversation?.Active == true} speech={_speech?.Active == true} terminal={TerminalSaveBlocker} " +
                $"entries={_nameEntry is not null},{_raceSexEntry is not null},{_vigorEntry is not null},{_specialBookEntry is not null},{_tagSkillEntry is not null},{_traitEntry is not null},{_recipeMenu is not null},{_barterMenu is not null} " +
                $"moves={_scripts.References!.PlayerMoves.Pending}");
    }

    private void PresentLevelUpMenu(FalloutLevelUpMenuSession session)
    {
        if (_levelUpMenu is not null) throw new InvalidOperationException("A level-up menu is already active.");
        var layer = new CanvasLayer { Layer = 98, ProcessMode = ProcessModeEnum.Always };
        NativeOwnedLevelUpMenu? menu = null;
        try
        {
            var player = _pluginStack.RuntimeFormKey(0x14);
            var world = _scripts.References!;
            bool Ready(FalloutFormKey form)
            {
                var perk = _levelUpPerks.First(perk => perk.Form == form);
                try { return perk.Enabled(session.Level, world.AcquiredPerkRank(player, form), PlayerExperienceCondition); }
                catch (NotSupportedException error)
                {
                    GD.PushWarning($"OPENNV_PERK_CONDITION_UNBOUND perk={form} reason={error.Message}");
                    return false;
                }
            }
            menu = new NativeOwnedLevelUpMenu(_pluginStack, session, _levelUpSkills, FalloutPerkWords.Sort(_levelUpPerks, Ready),
                () => _advancement!.FinishMenu(), FailLevelUpMenu);
            var tree = GetTree();
            var paused = tree.Paused;
            _levelUpLayer = layer;
            _levelUpMenu = menu;
            var release = AcquireInteractionInput();
            _releaseLevelUpInput = () =>
            {
                try { tree.Paused = paused; }
                finally { release(); }
            };
            layer.TreeExiting += CloseLevelUpMenu;
            menu.TreeExiting += CloseLevelUpMenu;
            OpenNV.Runtime.Presentation.OpenXR.NativeXrCanvas.Show(this, layer);
            layer.AddChild(menu);
            if (menu.Error is { } error) throw new InvalidOperationException("Level-up presentation failed: " + error);
            tree.Paused = true;
        }
        catch
        {
            CloseLevelUpMenu();
            if (menu is not null && GodotObject.IsInstanceValid(menu) && menu.GetParent() is null) menu.Free();
            if (!layer.IsInsideTree()) layer.Free();
            throw;
        }
    }

    private void FailLevelUpMenu(Exception error)
    {
        try { RetainDriverFailure(error); }
        finally { CloseLevelUpMenu(); }
    }

    private void CloseLevelUpMenu()
    {
        if (_levelUpLayer is not { } layer) return;
        _levelUpLayer = null;
        _levelUpMenu = null;
        var release = _releaseLevelUpInput;
        _releaseLevelUpInput = null;
        try { release?.Invoke(); }
        finally
        {
            if (!layer.IsQueuedForDeletion()) layer.QueueFree();
        }
    }
}
