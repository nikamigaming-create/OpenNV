using OpenNV.Runtime.Content.Definitions;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.World.Cells;
using OpenNV.Runtime.World.Actors;
using OpenNV.Runtime.Formats.Gamebryo;

namespace OpenNV.Runtime.Campaigns.NewVegas.Opening;

internal partial class RuntimeNativeOpeningStageDriver
{
    private RuntimeNativeConversation? _conversation;
    private FalloutBodyPartData? _dialoguePlayerBodyParts;
    private FalloutReferenceScripts? _resultScripts;
    /// <summary>Everything that a script can ask of the running game or have it do.</summary>
    internal FalloutReferenceScriptHost? GameplayHost { get; private set; }
    private FalloutQuestStages? _stageResults;
    private OpenNV.Runtime.Gameplay.State.FalloutPipBoyState? _pipBoy;
    internal Func<RuntimeNativeReferencePresentation> ReferencePresentation { get; set; } =
        () => throw new InvalidOperationException("Reference presentation has no current cell owner.");
    /// <summary>What happens to the things of the place the player is in.</summary>
    internal Func<RuntimeNativeReferenceEvents> PlaceEvents { get; set; } =
        () => throw new NotSupportedException("There is no place here whose things could do anything.");
    internal object? ConversationState => _conversation?.State;
    internal object? StageResultState => _stageResults?.State;
    internal FalloutFormKey? PresentedConversationSpeaker => _conversation?.PresentedSpeaker;
    internal FalloutFormKey? PendingConversationSpeaker => _conversation?.PendingSpeaker;
    internal void ExecutePackageEvent(FalloutPackageEvent program, FalloutFormKey actor) =>
        (_resultScripts ?? throw new InvalidOperationException("Package results have no shared script owner."))
            .ExecutePackageEvent(program, actor);
    private void ExecuteUnloadedPackageEvent(FalloutPackageEvent program, FalloutFormKey actor)
    {
        var local = (_resultScripts ?? throw new InvalidOperationException("Package results have no shared script owner."))
            .ExecuteUnloadedPackageEvent(program, actor);
        if (local is { } topic)
            Godot.GD.Print($"OPENNV_NATIVE_PACKAGE_TOPIC_UNLOADED reference={actor} package={program.Package.FormKey} event={program.Kind} topic={topic} resident=false");
    }
    internal void DispatchSpeechCompletion(FalloutSpeechCompletionReceipt receipt)
    {
        var result = (_resultScripts ?? throw new InvalidOperationException("Speech completion has no shared script owner."))
            .DispatchSpeechCompletion(receipt);
        if (result.Error is { } error)
            throw new NotSupportedException($"Source SayToDone actor {receipt.Speaker} failed: {error}");
    }
    internal OpenNV.Runtime.Gameplay.State.FalloutPipBoyState PipBoy => _pipBoy ?? throw new InvalidOperationException("Pip-Boy state is absent.");
    internal FalloutQuestState Quests => _quests;
    internal IReadOnlyList<FalloutNativeSkillIdentity> Skills => _skillCatalog;

    internal void AttachBootstrapPlayerPackage(FalloutReferenceScriptEffect effect)
    {
        if (effect.Kind != FalloutReferenceEffectKind.ScriptPackage || effect.Target != _pluginStack.RuntimeFormKey(0x14))
            throw new InvalidDataException("Startup handoff is not a typed player package assignment.");
        ApplyReferenceEffect(effect);
    }
    internal IReadOnlyList<FalloutNativeSkillIdentity> Tags => _tagSkills.Selection;
    internal FalloutPlayerTagSkills PlayerTagSkills => _tagSkills;
    internal IReadOnlyList<FalloutNativeTraitIdentity> Traits => _traits;
    internal FalloutRadioStations Radio => _scripts.Radio ?? throw new InvalidOperationException("Radio station owner is absent.");

    private void RefreshRadioStations(bool force = false)
    {
        var position = _player.GlobalPosition / _player.UnitsToMeters;
        Radio.ReadLinksAhead();
        Radio.Refresh(new(_activeCell, [position.X, -position.Z, position.Y], [0, 0, 0]), force);
    }

    internal bool IsInSameCell(FalloutFormKey caller, FalloutFormKey target)
    {
        var position = _player.GlobalPosition / _player.UnitsToMeters;
        return _scripts.References!.InSameCell(caller, target,
            new(_activeCell, [position.X, -position.Z, position.Y], [0, 0, 0]), _player.UnitsToMeters);
    }

    internal float ReferenceDistance(FalloutFormKey caller, FalloutFormKey target)
    {
        var position = _player.GlobalPosition / _player.UnitsToMeters;
        return _scripts.References!.Distance(caller, target,
            new(_activeCell, [position.X, -position.Z, position.Y], [0, 0, 0]), _player.UnitsToMeters);
    }

    internal bool ReferenceInZone(FalloutFormKey caller, FalloutFormKey zone)
    {
        var position = _player.GlobalPosition / _player.UnitsToMeters;
        return _scripts.References!.IsInZone(caller, zone,
            new(_activeCell, [position.X, -position.Z, position.Y], [0, 0, 0]), _player.UnitsToMeters);
    }

    internal float ReferenceHeadingAngle(FalloutFormKey caller, FalloutFormKey target)
    {
        FalloutReferencePlacement? Live(FalloutFormKey reference)
        {
            var node = reference == _pluginStack.RuntimeFormKey(0x14) ? _player :
                ReferencePresentation().Nodes.GetValueOrDefault(reference);
            if (node is null) return null;
            var position = node.GlobalPosition / _player.UnitsToMeters;
            var rotation = GamebryoCoordinate.ReferenceEuler(node.GlobalBasis);
            var cell = reference == _pluginStack.RuntimeFormKey(0x14) ? _activeCell : _scripts.References!.Placement(reference).Cell;
            return new(cell, [position.X, -position.Z, position.Y], [rotation.X, rotation.Y, rotation.Z]);
        }
        return _scripts.References!.HeadingAngle(caller, target, Live(_pluginStack.RuntimeFormKey(0x14)), _player.UnitsToMeters, Live);
    }

    internal bool IsInInterior(FalloutFormKey reference) => _scripts.References!.IsInInterior(reference, _activeCell);

    internal bool IsInCell(FalloutFormKey reference, FalloutFormKey cell) => _scripts.References!.IsInCell(reference, cell, _activeCell);

    private int ActorSitting(FalloutFormKey reference) => _pluginStack.RuntimeFormId(reference) == 0x14
        ? _player.SittingState : _scripts.References!.GetSitting(reference);

    private void ConfigureConversation()
    {
        _pipBoy = new(_pluginStack, _inventory);
        Radio.SignalDiscovered = () =>
        {
            var source = RuntimeLiveContentSource.Current ?? throw new InvalidOperationException("Radio discovery has no owned content source.");
            _radioHudDeclaration ??= FalloutExecutableStringTable.ReadRadioHudDeclaration(
                Path.Combine(Path.GetDirectoryName(source.ContentRoot)!,
                    source.Game == RuntimeLiveContentSource.Fallout3Game ? "Fallout3.exe" : "FalloutNV.exe"));
            _scripts.Sounds.Play(_pluginStack.RuntimeFormKey(0x14),
                FalloutDialogueTopic.Find(_pluginStack, "SOUN", _radioHudDeclaration.SoundEditorId).FormKey);
        };
        var host = new FalloutReferenceScriptHost(SitsOn, ApplyReferenceEffect,
                _scripts.MessageResults.Take, actor => _speech!.IsTalking(actor), ActorValue, IsPlayerTagSkill, _globals,
                ApplyNativeSourceCommand, IsInCombat, IsInSameCell, _scripts.Events, ReferenceDistance, IsInInterior,
                (reference, group, initialization) => ReferencePresentation().PlayGroup(reference, group, initialization),
                (reference, group) => ReferencePresentation().IsAnimPlaying(reference, group), () => SourcePlayerLevel,
                () => _scripts.Session.LocationSpecificLoadScreensOnly, () => _scripts.Session.InCharGen,
                reference => ReferencePresentation().GetOpenState(reference),
                ReadActorValue: ReadActorValue, ChangeActorValue: ChangeActorValue, Inventory: InventoryCommands, Challenges: _scripts.Challenges,
                HeadingAngle: ReferenceHeadingAngle, ResetPlayerHealth: _vitals.ResetHealth,
                CurrentPackage: CurrentActorPackage, Sitting: ActorSitting, TagSkills: _tagSkills, IsInCell: IsInCell, IsHardcore: () => _scripts.Session.Hardcore,
                RewardXp: value => _experience.Reward(value), RewardKarma: RewardPlayerKarma, GameTime: _gameTime,
                IsDead: DialogueActorDead, HealthPercentage: ActorHealthPercentage,
                MiscStatistic: name => _scripts.MiscStatistics.Read(FalloutMiscStatisticNames.Index(
                    RuntimeLiveContentSource.Current ?? throw new InvalidOperationException("Statistic declarations have no owned source."), name)),
                IsSneaking: actor => _pluginStack.RuntimeFormId(actor) == 0x14 ? _player.Activity.Sneaking :
                    _scripts.References!.ForcedSneak(actor), Engine: ScriptEngine, CountStatistic: name => _scripts.MiscStatistics.Increment(FalloutMiscStatisticNames.Index(
                    RuntimeLiveContentSource.Current ?? throw new InvalidOperationException("Statistic declarations have no owned source."), name)),
                PlayerPlacement: () => PlayerStands, UnitsToMetres: () => _player.UnitsToMeters);
        GameplayHost = host;
        var results = new FalloutReferenceScripts(_pluginStack, _scripts.References!, _quests, host);
        _resultScripts = results;
        _scripts.References!.Selecting = (() => SourcePlayerLevel, _globals);
        _stageResults = new(_pluginStack, _quests, results.StageSteps,
            EvaluateMessageCondition, () => !_moviePlaying, evaluateRunOn: true);
        RestoreStageResults();
        _ = InventoryAcquisition;
        _scriptHost = _scriptHost with
        {
            ExecuteProgram = results.ExecuteProgram,
            CanRetryPlayerDeathRead = results.CanRetryPlayerDeathRead,
            InvokeFunction = results.InvokeFunction,
            TagSkills = _tagSkills,
            IsInCell = IsInCell
        };
        _scripts.Host = _scriptHost;
        _speech!.ExecuteResults = results.ExecuteResult;
        _conversation = new() { Prepared = BindPersuasion };
        _conversation.Configure(_pluginStack, _quests, _player, _speech!, ConversationConditionContext(), results.ExecuteResult, _scripts.SaidInfos, (speaker, condition) => condition.RunOn switch
        {
            0 => _scripts.References!.Placement(speaker).Cell,
            1 => _activeCell,
            2 => condition.Owner.Plugin.AdjustOptionalFormId(condition.Reference) is { } reference
                ? _pluginStack.RuntimeFormId(reference) == 0x14 ? _activeCell : _scripts.References!.Placement(reference).Cell
                : null,
            _ => null,
        }, ActorHealthPercentage, DialogueActorValue, actor => _scripts.References!.Get(actor).Templates,
            actor => _scripts.References!.Get(actor).TalkedToPlayer = true,
            actor => _scripts.References!.Get(actor).TalkedToPlayer,
            actor => _scripts.References!.ActorFactions(actor), () => _character.Female,
            actor => _scripts.References!.ActorRace(actor), _scripts.ScriptValues.RandomBounded, CurrentActorPackage,
            _scripts.ActorQueries.GetVampire, InventoryCommands.ItemCount, ReferenceDistance, ReferenceInZone, ActorSitting,
            _scripts.References!.GetDeadCount, DialogueActorDead, _scripts.AddedTopics, _scripts.References!.GetSleeping,
            world: _scripts.References);
        AddChild(_conversation);
    }

    private Func<FalloutCondition, float> ConversationConditionContext() => EvaluateMessageCondition;

    private bool DialogueActorDead(FalloutFormKey actor)
    {
        if (actor == _pluginStack.RuntimeFormKey(0x14)) return Vitals.HitPoints == 0;
        var world = _scripts.References!;
        world.InitializeSourceCorpse(actor);
        return world.IsDead(actor);
    }

    private float ActorHealthPercentage(FalloutFormKey actor)
    {
        if (_pluginStack.RuntimeFormId(actor) == 0x14)
            return Vitals.MaximumHitPoints <= 0 ? 0 : Math.Clamp(Vitals.ExactHitPoints / Vitals.MaximumHitPoints, 0, 1);
        var health = _scripts.References!.Health(actor);
        var maximum = health.Base + health.Permanent + health.Temporary;
        return maximum <= 0 ? 0 : Math.Clamp(health.Current / maximum, 0, 1);
    }

    private float DialogueActorValue(FalloutFormKey actor, int value)
    {
        var id = (FalloutActorValueId)value;
        if (FalloutActorValueNames.IsUser(id))
            return _scripts.References!.ActorValue(actor, FalloutActorValue.UserSlot(value));
        if (_pluginStack.RuntimeFormId(actor) == 0x14)
        {
            if (id == FalloutActorValueId.Health) return Vitals.ExactHitPoints;
            if (id == FalloutActorValueId.ActionPoints) return Vitals.ActionPoints;
            if (id == FalloutActorValueId.RadiationRads) return Vitals.RadiationRads;
            if (FalloutActorValueNames.IsLimb(id))
            {
                _dialoguePlayerBodyParts ??= FalloutBodyPartData.Read(_pluginStack.GetEffective(_pluginStack.RuntimeFormKey(0x1d)));
                return Vitals.LimbCondition(_dialoguePlayerBodyParts, value);
            }
            return FalloutPlayerActorValues.HasPool(value) ? _playerActorValues.ReadCurrent(value) : _playerSkills.Value(value);
        }
        var world = _scripts.References!;
        if (id == FalloutActorValueId.Health) return world.Health(actor).Current;
        if (FalloutActorValueNames.IsLimb(id))
            return world.LimbCondition(actor, value);
        return world.ActorValue(actor, FalloutActorValueNames.Name(id));
    }
    private (FalloutNativeRaceSexSelection Of, bool Young, FalloutActorAppearanceState State)? _playerCreation;
    /// <summary>The player as they were made. Every ability asks for their race, so it is only put together again once they are made anew.</summary>
    private FalloutActorAppearanceState PlayerCreationState
    {
        get
        {
            var young = _scripts.Session.PlayerYoung;
            if (_playerCreation is { } known && ReferenceEquals(known.Of, _character) && known.Young == young) return known.State;
            var state = FalloutNativeCharacterCreation.ActorState(_pluginStack, _raceSexContract.Player, _character) with { PlayerYoung = young };
            _playerCreation = (_character, young, state);
            return state;
        }
    }

    private FalloutActorAppearanceState PlayerActorState
    {
        get
        {
            var player = _pluginStack.RuntimeFormKey(0x14);
            var original = PlayerCreationState;
            var changed = _scripts.References!.ActorAppearanceOverride(player);
            return original with
            {
                Race = _scripts.References.ActorRace(player),
                Height = _scripts.References.ActorHeight(player),
                Hair = changed?.HairOverridden == true ? changed.Hair : original.Hair,
                HairOverridden = changed?.HairOverridden == true,
            };
        }
    }

    internal FalloutNpcAppearance PlayerAppearance => FalloutNpcAppearanceResolver.Resolve(_pluginStack, _raceSexContract.Player,
        equippedArmor: _inventory.Equipped.Select(_pluginStack.RuntimeFormKey).Where(key => _pluginStack.GetEffective(key).Signature == "ARMO").ToArray(),
        appearanceState: _scripts.Session.PlayerToddler ? FalloutPlayerAge.Toddler(_pluginStack, PlayerActorState) : PlayerActorState,
        formLists: _scripts.References!.FormLists);

    internal int TakeMessageButton(FalloutFormKey caller) => _scripts.MessageResults.Take(caller);
    internal bool IsTalking(FalloutFormKey actor) => _speech?.IsTalking(actor) ??
        throw new InvalidOperationException("Actor speech owner is absent.");
    internal bool IsDialogueBusy(FalloutFormKey actor) => _speech?.IsDialogueBusy(actor) ??
        throw new InvalidOperationException("Actor speech owner is absent.");
    internal bool IsNpcDialogueActive(FalloutFormKey actor) => _speech?.IsNpcDialogueActive(actor) ??
        throw new InvalidOperationException("Actor speech owner is absent.");
    internal bool TryAmbientConversation(FalloutFormKey actor, FalloutFormKey target) =>
        (_speech ?? throw new InvalidOperationException("Actor speech owner is absent."))
            .TryStartNpcConversation(actor, target, null);
    internal bool IsInCombat(FalloutFormKey actor) => _scripts.References!.IsInCombat(actor,
        _scripts.References.PlayerInCombat);
    /// <summary>Begins the conversation a routine asks for. Two people begin only when neither is still talking; until then the answer is no.</summary>
    internal bool TryBeginPackageDialogue(FalloutFormKey speaker, FalloutDialoguePackage package, Action completed)
    {
        var withPlayer = _pluginStack.RuntimeFormId(package.Target) == 0x14;
        if (IsDialogueBusy(speaker) || package.Type != 1 && !withPlayer && IsDialogueBusy(package.Target)) return false;
        if (package.Type == 1)
            (_speech ?? throw new InvalidOperationException("Speech owner is absent.")).StartPackageSpeech(speaker, package.Target,
                package.Topic ?? throw new InvalidDataException("SayTo dialogue package has no source topic."), completed);
        else if (!withPlayer)
            (_speech ?? throw new InvalidOperationException("Speech owner is absent.")).StartNpcConversation(speaker, package.Target,
                package.Topic, completed);
        else (_conversation ?? throw new InvalidOperationException("Conversation owner is absent.")).Request(speaker, package.Target, package.Topic, completed);
        return true;
    }
    internal double ActorValue(FalloutFormKey actor, string name) => _pluginStack.RuntimeFormId(actor) == 0x14 ?
        _scriptHost.PlayerActorValue(name) : _scripts.References!.ActorValue(actor, name);
    private static bool IsSpecial(string name) => FalloutNativeVigorResolver.AttributeNames.Any(value => value.Equals(name, StringComparison.OrdinalIgnoreCase));
    private double ReadPlayerActorValue(string name, FalloutActorValueRead kind) => FalloutPlayerActorValues.HasPool(name)
        ? _playerActorValues.Read(FalloutPlayerActorValues.PoolValue(name), kind)
        : _playerSkills.IsSkill(name) ? _playerSkills.ReadSkill(name, kind)
        : kind == FalloutActorValueRead.Current ? _scriptHost.PlayerActorValue(name) :
            throw new NotSupportedException($"Player base/permanent value {name} has no pool/formula owner.");
    internal double ReadActorValue(FalloutFormKey actor, string name, FalloutActorValueRead kind) => _pluginStack.RuntimeFormId(actor) == 0x14
        ? ReadPlayerActorValue(name, kind) : _scripts.References!.ActorValue(actor, name, kind);
    internal void ChangeActorValue(FalloutFormKey actor, string name, string operation, double value)
    {
        if (_pluginStack.RuntimeFormId(actor) == 0x14) ChangePlayerActorValue(name, operation, value);
        else _scripts.References!.ChangeActorValue(actor, name, operation, value);
    }
    internal bool IsPlayerTagSkill(string name) => _tagSkills.IsTagged(name);
    internal float PlayerSkillValue(string name) => _playerSkills.Value(name);
    internal float PlayerCombatValue(int value) => _playerSkills.Value(value);
    internal IReadOnlyList<FalloutPerkEntry> PlayerPerkEntries => _playerSkills.PerkEntries;
    internal float PlayerMineTriggerChance => FalloutPlayerPerkNumericEffects.Apply(4, 100,
        _playerSkills.PerkEntries, PlayerExperienceCondition);
    internal bool PlayerJuryRigging => FalloutPlayerPerkNumericEffects.Apply(48, 0, _playerSkills.PerkEntries, PlayerExperienceCondition) > 0;
    private int SourcePlayerLevel
    {
        get
        {
            // ACBS is only the bootstrap level. Progression and restored vitals
            // own the current value used by scripts, recipes and leveled lists.
            if (_vitals is not null) return _vitals.Level;
            var data = _pluginStack.GetEffective(_raceSexContract.Player).ReadSubrecords().Single(subrecord => subrecord.Signature == "ACBS").Data;
            if (data.Length != 24) throw new InvalidDataException("Player ACBS extent is invalid.");
            var level = System.Buffers.Binary.BinaryPrimitives.ReadInt16LittleEndian(data.Span[8..]);
            return level >= 1 ? level : throw new InvalidDataException("Initial player level is not positive.");
        }
    }

    internal void ApplyReferenceEffect(FalloutReferenceScriptEffect effect)
    {
        switch (effect.Kind)
        {
            case FalloutReferenceEffectKind.PipBoyReset:
                (_pipBoy ?? throw new InvalidOperationException("Pip-Boy state owner is absent.")).Reset();
                break;
            case FalloutReferenceEffectKind.ScriptActivate:
                PlaceEvents().ScriptActivate(effect.Target!.Value, effect.Argument!.Value, effect.Enable);
                break;
            case FalloutReferenceEffectKind.Hardcore:
                _scripts.Session.Hardcore = effect.Enable;
                break;
            case FalloutReferenceEffectKind.AutoDisplayObjectives:
                _scripts.Session.AutoDisplayObjectives = effect.Enable;
                break;
            case FalloutReferenceEffectKind.LoadingScreenPolicy:
                _scripts.Session.LocationSpecificLoadScreensOnly = effect.Enable;
                break;
            case FalloutReferenceEffectKind.CharacterGeneration:
                _scripts.Session.SetInCharGen(effect.Enable, _vitals.RequireLevelUpOwner);
                break;
            case FalloutReferenceEffectKind.PlayerToddler:
                _scripts.Session.SetPlayerToddler(effect.Enable);
                break;
            case FalloutReferenceEffectKind.PlayerScale:
                _scripts.Session.SetPlayerScale(effect.Scale);
                _player.ApplySourceScale(_scripts.Session.PlayerScale);
                break;
            case FalloutReferenceEffectKind.PlayerYouth:
                _scripts.Session.SetPlayerYoung(effect.Enable);
                break;
            case FalloutReferenceEffectKind.Achievement:
                _scripts.Session.AddAchievement(effect.Value);
                break;
            case FalloutReferenceEffectKind.AddItem or FalloutReferenceEffectKind.EquipItem or FalloutReferenceEffectKind.RemoveItem:
                InventoryCommands.Execute(new(effect.Kind switch
                {
                    FalloutReferenceEffectKind.AddItem => FalloutInventoryCommandKind.Add,
                    FalloutReferenceEffectKind.RemoveItem => FalloutInventoryCommandKind.Remove,
                    _ => FalloutInventoryCommandKind.Equip
                }, effect.Target!.Value, Item: effect.Argument!.Value, Count: effect.Value,
                    Silent: effect.Kind == FalloutReferenceEffectKind.EquipItem || effect.Enable));
                break;
            case FalloutReferenceEffectKind.AddNote:
                var note = _pluginStack.GetEffective(effect.Target!.Value);
                if (note.Signature != "NOTE") throw new InvalidDataException("AddNote target is not NOTE.");
                // The source duplicate path passes null feedback and has no
                // acquisition, popup or sound to replay.
                _scripts.References!.AcquirePlayerNote(note.FormKey, _inventory.Notifications);
                break;
            case FalloutReferenceEffectKind.RemoveNote:
                _scripts.References!.RemovePlayerNote(effect.Target!.Value, _pipBoy is null ? null : _pipBoy.InvalidateNote);
                // The optional source console diagnostic is not a removal HUD
                // event. Its console eligibility remains presentation divergence.
                break;
            case FalloutReferenceEffectKind.SayTo:
                _speechStage = $"{QuestEditorId}:{Stage}";
                _speech!.SayTo(effect.Target!.Value, effect.Argument!.Value, effect.Topic!.Value, effect.ForceSubtitles);
                break;
            case FalloutReferenceEffectKind.Say:
                _speechStage = $"{QuestEditorId}:{Stage}";
                _speech!.Say(effect.Target!.Value, effect.Topic!.Value, effect.ForceSubtitles);
                break;
            case FalloutReferenceEffectKind.PackageEventTopic:
                _speechStage = $"{QuestEditorId}:{Stage}";
                _speech!.StartPackageEventTopic(effect.Target!.Value, effect.Argument!.Value,
                    effect.PackageEvent!, effect.Topic!.Value);
                break;
            case FalloutReferenceEffectKind.HeadTracking:
                ApplyLookCommand(new(0, effect.Target!.Value, effect.Argument, effect.Enable));
                break;
            case FalloutReferenceEffectKind.EvaluatePackages:
                EvaluateActorPackages(effect.Target!.Value, effect.Enable);
                break;
            case FalloutReferenceEffectKind.ScriptPackage:
                if (_pluginStack.RuntimeFormId(effect.Target!.Value) != 0x14)
                {
                    if (_scripts.References!.HandScriptPackage(effect.Target.Value, effect.Argument))
                    {
                        Godot.GD.Print($"OPENNV_SCRIPT_PACKAGE reference={effect.Target} package={effect.Argument}");
                        EvaluateActorPackages(effect.Target.Value, false);
                    }
                }
                else _playerPackage!.Apply(effect.Argument);
                break;
            case FalloutReferenceEffectKind.ImageSpace:
                if (effect.Enable) _imageSpaceState.Apply(FalloutImageSpaceModifierReader.Read(_pluginStack.GetEffective(effect.Target!.Value)));
                else _imageSpaceState.Remove(effect.Target!.Value);
                break;
            case FalloutReferenceEffectKind.Texture or FalloutReferenceEffectKind.ReferenceEnable:
                if (!_scripts.References!.IsResident(effect.Target!.Value)) break;
                ReferencePresentation().Apply(effect);
                break;
            case FalloutReferenceEffectKind.DoorOpenState:
                ReferencePresentation().Apply(effect);
                break;
            case FalloutReferenceEffectKind.Conversation:
                var talks = effect.Target ?? throw new InvalidDataException("Conversation speaker is absent.");
                var hears = effect.Argument ?? throw new InvalidDataException("Conversation target is absent.");
                if (_pluginStack.RuntimeFormId(talks) == 0x14) (talks, hears) = (hears, talks); // the player speaks to somebody: that one answers
                if (_pluginStack.RuntimeFormId(hears) != 0x14)
                    (_speech ?? throw new InvalidOperationException("Speech owner is absent.")).TellToTalk(talks, hears, effect.Topic);
                else (_conversation ?? throw new InvalidOperationException("Conversation owner is absent.")).Request(talks, hears, effect.Topic);
                break;
            case FalloutReferenceEffectKind.SetStage:
                Godot.GD.Print($"OPENNV_NATIVE_REFERENCE_SET_STAGE source={effect.Source} quest={effect.Target} stage={effect.Stage}");
                _scriptHost.PrepareSetStage(effect.Target ?? throw new InvalidDataException("SetStage target is absent."), effect.Stage)();
                break;
            case FalloutReferenceEffectKind.PlayerControls:
                var controls = new FalloutPlayerControlCommand(effect.Enable, effect.Controls ?? throw new InvalidDataException("Player controls are absent."));
                if (_machine is not null) _machine.ApplyControls(controls);
                else _sourceControls = controls.Apply(_sourceControls);
                _player.ApplySourceControls(PlayerControls);
                break;
            case FalloutReferenceEffectKind.Message:
                var messageOwner = _pluginStack.GetEffective(effect.Source);
                var script = messageOwner.Signature == "QUST" ? FalloutScriptLocals.AttachedScript(_pluginStack, messageOwner)?.FormKey :
                    _scripts.References?.Get(effect.Source).Script?.Record.FormKey;
                _scripts.ShowMessage(effect.Target ?? throw new InvalidDataException("ShowMessage target is absent."), script,
                    messageOwner.Signature == "QUST" ? null : effect.Source, effect.Words);
                break;
            case FalloutReferenceEffectKind.DefaultActivate:
                // Somebody out of sight, a quest or a conversation switches something: it does what it does when it is switched.
                PlaceEvents().DefaultActivate(effect.Target ?? effect.Source, effect.Argument);
                break;
            case FalloutReferenceEffectKind.SpecialMenu:
                OpenVigorMenu(effect.Value);
                break;
            default:
                throw new NotSupportedException($"Reference effect {effect.Kind} from {effect.Source} has no ordinary runtime owner.");
        }
    }
}
