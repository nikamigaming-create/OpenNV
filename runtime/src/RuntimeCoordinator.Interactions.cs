using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.Presentation.Ui;
using OpenNV.Runtime.World.Cells;
using OpenNV.Runtime.World.Actors;

namespace OpenNV.Runtime;

public partial class RuntimeCoordinator
{
    private Presentation.OpenXR.NativeXrRig? _nativeXr;
    private CanvasLayer? _nativeContainerLayer;
    private FalloutFormKey? _nativeContainerReference;
    private NativeOwnedGameplayHud? _nativeGameplayHud;
    private NativeTacticalConsole? _nativeTacticalConsole;
    private NativeOwnedHudMessages? _nativeHudMessages;
    private NativeOwnedSubtitles? _nativeSubtitles;
    private CanvasLayer? _nativePipBoyLayer;
    private NativeOwnedPipBoy? _nativePipBoy;
    private void AddNativeGameplayHud()
    {
        if (_nativeXr is null) _nativeQuestScripts!.RetireBootstrapHud();
        var layer = new CanvasLayer { Name = "NativeGameplayHud", Layer = 2 };
        _nativeGameplayHud = new(_nativePluginStack!, _configuration.Player.DesktopInput.Activate.PhysicalKey,
            NativeAimedTarget, () => _nativeXr is null && _nativePlayer is { ModalInput: false, HexWorldView: false } &&
                !_nativeDoorLoading && !GetTree().Paused, () => _nativeOpeningStageDriver!.Vitals,
            () => _nativePlayer?.AmmunitionHud, () => _nativePlayer?.WeaponActionNotice, _nativeUi,
            () => _nativePlayer!.SourceControls, NativeCompass, () => _nativePlayer?.WeaponConditionHud, status: NativeHudStatus)
        { Breath = () => _nativePlayer?.BreathLeft };
        layer.AddChild(_nativeGameplayHud);
        _nativeGameplayHud.BindExperience(() => _nativeOpeningStageDriver?.ExperienceShown);
        _nativeOpeningStageDriver!.ExperienceSeen = () => _nativeXr is not null || _nativePlayer is not { HexWorldView: false } ||
            !IsInstanceValid(_nativeGameplayHud) ? null : _nativeGameplayHud!.ExperienceSeen;
        _nativePlayer!.HexAction = ResolveTacticalAction;
        _nativePlayer.HexSpeaker = () => _nativeOpeningStageDriver?.SpeakingActor as CharacterBody3D;
        if (_nativeXr is null)
        {
            _nativeTacticalConsole = new(_nativePlayer!, _nativePluginStack!, () => !_nativeDoorLoading && !GetTree().Paused,
                () => _nativeOpeningStageDriver!.Vitals, () => _nativePlayer.HexBoard?.PointedAction?.Prompt ?? NativeAimedTarget(), () => _nativeActiveCell?.Cell.FormKey,
                () => _nativeQuestState!, TacticalNorth, TacticalBodyNow);
            layer.AddChild(_nativeTacticalConsole);
            _nativeSubtitles!.TacticalVisible = () => _nativeTacticalConsole.Visible;
            _nativeSubtitles.MapLine = key =>
            {
                if (!_nativePlayer.HexWorldView || _nativeOpeningStageDriver!.PresentedConversationSpeaker is not null)
                    return null;
                var speaker = _nativeReferencePresentation?.Nodes.GetValueOrDefault(key);
                if (!GodotObject.IsInstanceValid(speaker) || !speaker!.IsVisibleInTree()) return null;
                return speaker switch
                {
                    RuntimeNativeNpc npc => npc.HeadTargetPoint ?? npc.GlobalPosition + Vector3.Up * 1.55f,
                    RuntimeNativeCreature creature => creature.Combat?.DialogueTargetPoint,
                    _ => null
                };
            };
        }
        _nativeHudMessages = new(_nativePluginStack!, _nativeInventory.Notifications,
            () => _nativeXr is null && _nativePlayer is { ModalInput: false } && !_nativeDoorLoading && !GetTree().Paused, _nativeQuestState,
            () => _nativeLoadingScreens is not null || _nativeLoadingLayer is not null, _nativeQuestScripts!.Scripts.Sounds,
            controls: () => _nativeScriptStorage?.Controls);
        layer.AddChild(_nativeHudMessages);
        layer.AddChild(_nativeSubtitles ?? throw new InvalidOperationException("Source subtitles were not prepared with the player."));
        AddChild(layer);
        var stack = new Presentation.Ui.HexStackFan(RuntimeLiveContentSource.Current!.Game == RuntimeLiveContentSource.FalloutNewVegasGame);
        layer.AddChild(stack);
        _nativePlayer!.StackPicker = stack;
        if (_nativeXr is not null) _nativeXr.StackSelectionVisible = () => stack.Visible;
        _nativePlayer.OpenPipBoy += OpenNativePipBoy;
        _nativePlayer.OpenWait += OpenNativeWait;
        _nativePlayer.PlacedAround = () => _nativeActiveCell?.References;
        _nativePlayer.OpenBed = bed => OpenNativeRest(bed);
        _nativePlayer.OpenPipBoyPage += page =>
        {
            var state = _nativeOpeningStageDriver!.PipBoy;
            state.Select(page, state.SelectionFor(page));
            OpenNativePipBoy();
        };
        _nativePlayer.OpenCombatWheel += OpenNativeCombatWheel;
        if (_nativeXr is not null)
        {
            _nativePlayer.ResolveXrTarget = collider =>
            {
                if (_nativeDroppedItems?.Aimed(collider) is { } dropped)
                {
                    var item = _nativePluginStack!.GetEffective(dropped.Item.Base);
                    var label = item.ReadSubrecords().SingleOrDefault(field => field.Signature == "FULL").Data;
                    return new(dropped.Root, label.IsEmpty ? dropped.Item.Base.ToString() : FalloutDialogueTopic.Text(label.Span), true);
                }
                if (_nativeReferenceEvents?.AimedReference(collider) is not { } reference ||
                    _nativeReferenceEvents.AimedPresentation(collider) is not { } root) return null;
                var record = _nativePluginStack!.GetEffective(reference.Base);
                var full = record.ReadSubrecords().SingleOrDefault(field => field.Signature == "FULL").Data;
                var name = record.Signature == "DOOR" ? NativeDoorDestinationName(reference) : null;
                name ??= full.IsEmpty ? reference.FormKey.ToString() : FalloutDialogueTopic.Text(full.Span);
                return new(root, name,
                    FalloutReferenceWorld.IsInventoryItem(record.Signature));
            };
            _nativeXr.Modal = () => _nativePlayer.ModalInput || GetTree().Paused || _nativeDoorLoading;
            _nativeXr.SetPipBoyHeld = FocusNativeXrPipBoy;
            _nativeXr.CanFocusPipBoy = CanFocusNativeXrPipBoy;
            _nativeXr.OpenCombatWheel = OpenNativeCombatWheel;
            _nativeXr.CombatWheelOpen = () => _nativeCombatWheel is not null;
            _nativeXr.CloseCombatWheel = accept => _nativeCombatWheel?.Finish(accept);
            _nativeXr.SelectCombatWheel = direction => _nativeCombatWheel?.SelectDirection(direction);
            _nativeXr.PageCombatWheel = delta => _nativeCombatWheel?.ChangePage(delta);
            _nativePlayer.PresentationChanged += RebuildNativeXrPipBoy;
        }
    }

    private void OpenNativePipBoy()
    {
        if (_nativeXr is not null)
        {
            FocusNativeXrPipBoy(true);
            return;
        }
        if (_nativePipBoyLayer is not null || _nativePlayer is not { ModalInput: false } player || _nativeDoorLoading) return;
        var driver = _nativeOpeningStageDriver!;
        var state = driver.PipBoy;
        if (!state.Available) return;
        var wasPaused = GetTree().Paused;
        var menu = CreateNativePipBoyMenu(player);
        void Close()
        {
            state.SetOpen(false);
            _nativePipBoyLayer?.QueueFree();
            _nativePipBoyLayer = null;
            _nativePipBoy = null;
            GetTree().Paused = wasPaused;
            player.SetModalInput(false);
            Input.MouseMode = Input.MouseModeEnum.Captured;
            SaveNativeInteraction();
        }
        try
        {
            state.SetOpen(true);
            var appearance = driver.PlayerAppearance;
            var arms = new RuntimeNativePlayerActor(_nativePluginStack!, RuntimeLiveContentSource.Current!, appearance, null, true,
                1, NativeAmbient(_nativeActiveCell!.Cell));
            _nativePipBoy = new(menu, FalloutInstallationSettings.Read(RuntimeLiveContentSource.Current!), arms, appearance.Female, NativeAmbient(_nativeActiveCell.Cell),
                _configuration.Player.DesktopInput.PipBoy.Action, Close, worldCamera: player.Camera, worldUnits: player.UnitsToMeters);
            _nativePipBoyLayer = new CanvasLayer { Name = "NativePipBoyLayer", Layer = 100, ProcessMode = ProcessModeEnum.Always };
            AddChild(_nativePipBoyLayer);
            _nativePipBoyLayer.AddChild(_nativePipBoy);
            player.SetModalInput(true);
            Input.MouseMode = Input.MouseModeEnum.Visible;
            GetTree().Paused = true;
            GD.Print("OPENNV_NATIVE_PIPBOY_OPEN source=live-device-menus-map-state");
        }
        catch (Exception error)
        {
            Close();
            GD.PushError($"OPENNV_NATIVE_PIPBOY_FAIL {error.Message}");
        }
    }
    private NativeOwnedPipBoyMenu CreateNativePipBoyMenu(RuntimeNativePlayer player)
    {
        var driver = _nativeOpeningStageDriver!;
        var source = NativePipBoyMapContext(player);
        return new(_nativePluginStack!, driver.PipBoy, _nativeInventory, driver.Quests, _nativeReferences!,
            () => driver.Vitals, () => driver.Special, driver.PlayerName, driver.Skills, driver.Tags, driver.Traits,
            source.World, source.Position,
            MathF.Atan2(-player.GlobalBasis.Z.Z, -player.GlobalBasis.Z.X), driver.PlayerSkillValue, driver.UseAid, driver.Radio)
        {
            FastTravel = RequestNativeFastTravel,
            DropItem = DropNativeInventoryItem,
            UseAidInstance = driver.UseAid,
            RepairJuryRigging = () => driver.PlayerJuryRigging,
            LocalMap = color => CreateNativeLocalMap(player, color),
            EffectsAtWork = () => driver.EffectsAtWork,
            BodilyNeeds = () => driver.Needs,
            TreatLimb = driver.TreatLimb,
            DeedCounts = () => driver.DeedCounts,
            KarmaTitle = () => driver.KarmaTitle,
            Standings = () => driver.Standings,
            ChallengeRows = () => driver.ChallengeRows,
            ActiveEffects = () => driver.IngestibleState,
            InventoryCarryCapacity = player.InventoryCarryCapacity,
            InventoryDefense = driver.PlayerInventoryDefense,
            InventoryHardcore = () => driver.InventoryHardcore,
            InventoryDamage = player.InventoryDamageText,
            InventoryStrength = player.InventoryStrengthText,
            InventoryAmmo = player.InventoryAmmunitionText,
            DateTimeText = NativePipBoyDateTime,
            CurrentLocation = () => _nativeActiveCell!.Cell.Worldspace is null ? _nativeActiveCell.Cell.FormKey : source.World,
            PlayNote = driver.PlayPipBoyNote
        };
    }
    private static Vector3 NativePipBoyMapPosition(RuntimeNativePlayer player) =>
        new Vector3(player.GlobalPosition.X, -player.GlobalPosition.Z, player.GlobalPosition.Y) / player.UnitsToMeters;

    private NativeHexAction? ResolveTacticalAction(Node collider)
    {
        if (NativeTargetFor(collider) is not { } caption) return null;
        Node3D? root = _nativeDroppedItems?.Aimed(collider)?.Root ?? _nativeReferenceEvents?.AimedPresentation(collider);
        if (root is null) return null;
        bool hostile = RuntimeNativeActorCombat.Find(collider)?.EngagedWith(_nativePluginStack!.RuntimeFormKey(0x14)) == true;
        bool openDoor = false, stackable = _nativeDroppedItems?.Aimed(collider) is not null;
        if (_nativeReferenceEvents?.AimedReference(collider) is { } placed)
        {
            var signature = _nativePluginStack!.GetEffective(placed.Base).Signature;
            openDoor = signature == "DOOR" && _nativeReferences!.Get(placed.FormKey).DoorOpen;
            stackable = signature == "CONT" || FalloutReferenceWorld.IsInventoryItem(signature) ||
                signature is "NPC_" or "CREA" && _nativeReferences!.IsDead(placed.FormKey);
        }
        return new(root, hostile ? caption with { Action = "V.A.T.S." } : caption, hostile, openDoor, stackable && !hostile);
    }

    private NativeHudTarget? NativeAimedTarget() =>
        _nativePlayer is { VatsCameraActive: false } player && player.AimedObject() is { } collider ? NativeTargetFor(collider) : null;

    private NativeHudTarget? NativeTargetFor(Node collider)
    {
        if (_nativeDroppedItems?.Aimed(collider) is { } dropped)
        {
            var item = _nativePluginStack!.GetEffective(dropped.Item.Base);
            var label = item.ReadSubrecords().SingleOrDefault(field => field.Signature == "FULL").Data;
            return new(FalloutGameSettingStrings.Read(_nativePluginStack, "sTargetTypeTake"),
                label.IsEmpty ? dropped.Item.Base.ToString() : FalloutDialogueTopic.Text(label.Span), null);
        }
        if (RuntimeNativePlacedMine.Find(collider) is { Identity.RuntimeId: not null } dynamicMine)
        {
            if (!dynamicMine.CanInteract) return null;
            var projectile = _nativePluginStack!.GetEffective(dynamicMine.Source.Projectile.Form);
            var fullName = projectile.ReadSubrecords().SingleOrDefault(field => field.Signature == "FULL").Data;
            if (fullName.IsEmpty) return null;
            return new(FalloutGameSettingStrings.Read(_nativePluginStack, dynamicMine.ActionSetting), FalloutDialogueTopic.Text(fullName.Span), null);
        }
        if (_nativeReferenceEvents?.AimedReference(collider) is not { } reference) return null;
        var source = _nativePluginStack!.GetEffective(reference.Base);
        var mine = RuntimeNativePlacedMine.Find(collider);
        var full = source.ReadSubrecords().SingleOrDefault(field => field.Signature == "FULL").Data;
        var name = source.Signature == "DOOR" ? NativeDoorDestinationName(reference) : null;
        if (source.Signature is "NPC_" or "CREA")
        {
            name = _nativeReferences!.ActorDisplayName(reference.FormKey);
            if (name.Length == 0) return null;
            if (!_nativeReferences.IsDead(reference.FormKey) && !_nativeReferences.HearsPlayer(reference.FormKey)) return null;
        }
        if (name is null && full.IsEmpty) return null;
        name ??= FalloutDialogueTopic.Text(full.Span);
        var action = source.Signature switch
        {
            "PROJ" when mine is not null => mine.ActionSetting,
            "DOOR" => _nativeReferences!.Get(reference.FormKey).DoorOpen ? "sCloseButton" : "sTargetTypeOpenDoor",
            "CONT" => "sSearch",
            "FURN" => "sTargetTypeSit",
            "ACTI" when FalloutWaterDrink.From(_nativePluginStack, reference.Base) is not null => "sTargetTypeDrink",
            "NPC_" or "CREA" when _nativeReferences!.IsDead(reference.FormKey) => "sSearch",
            "NPC_" or "CREA" when FalloutDialogueSpeaker.AllowsPlayerDialogue(_nativePluginStack, reference.Base, _nativeReferences!.Get(reference.FormKey).Templates) => "sTargetTypeTalk",
            _ when FalloutReferenceWorld.IsInventoryItem(source.Signature) => "sTargetTypeTake",
            _ => "sTargetTypeActivate",
        };
        if (_nativeOpeningStageDriver is { } deeds && (source.Signature == "CONT" || FalloutReferenceWorld.IsInventoryItem(source.Signature)) && deeds.StolenFrom(reference.FormKey) is not null)
            action = "sSteal";
        if (source.Signature == "NPC_" && _nativeOpeningStageDriver?.CanPickPocket(reference.FormKey) == true) action = "sPickpocket";
        var locked = _nativeReferences!.Lock(reference.FormKey);
        if (source.Signature is "NPC_" or "CREA" && _nativeOpeningStageDriver?.PerkActionOn(reference.FormKey)?.Words is { } words) return new(words, name, null);
        return new(FalloutGameSettingStrings.Read(_nativePluginStack, action), name,
            locked is null ? null : FalloutGameSettingStrings.Read(_nativePluginStack, "sLocked"));
    }
    private void SaveNativeInteraction()
    {
        // The source owns creation autosaves. Later interactions update that
        // existing campaign save without manufacturing an earlier stage.
        if (_nativeOpeningStageDriver is { HasCampaignSave: true } driver && driver.Vitals.HitPoints > 0)
            driver.RequestWorldSave();
    }

    private void ActivateNativeObject(FalloutPlacedReference reference, Node3D? node, string type, FalloutFormKey actor)
    {
        var world = _nativeReferences!;
        var player = actor == _nativePluginStack!.RuntimeFormKey(0x14);
        if (player && type == "PROJ" && node is not null && RuntimeNativePlacedMine.Find(node) is { } mine)
        {
            mine.Activate(_nativeInventory, amount =>
            {
                _nativeOpeningStageDriver!.RewardExperience(amount);
                _nativeOpeningStageDriver.Tally("Mines Disarmed");
            });
            SaveNativeInteraction();
            return;
        }
        if (!player && (type != "DOOR" ||
            !world.CanNpcOpenDoor(reference.FormKey, actor) &&
            (reference.Teleport is not null || !world.CanSwitchOpenDoor(reference.FormKey, actor))))
            throw new NotSupportedException($"Default interaction by {actor} has no permitted door action.");
        var hacked = type == "TERM" && _nativeOpeningStageDriver!.TerminalHacked(reference.FormKey);
        if (player && type is "DOOR" or "CONT" or "TERM" && !hacked && !world.UnlockWithKey(reference.FormKey, _nativeInventory))
        {
            if (type is "DOOR" or "CONT")
            {
                OpenNativeLockpick(reference);
                return;
            }
            OpenNativeHacking(reference);
            return;
        }
        if (type == "DOOR")
        {
            if (!player && reference.Teleport is not null)
            {
                var npc = _nativeReferencePresentation!.Nodes.GetValueOrDefault(actor) as INativeActorPortal ??
                    throw new NotSupportedException("Portal has no current native actor owner.");
                npc.CommitPortal(reference.FormKey);
                _nativeReferencePresentation.RetireTransferredActor(actor, npc);
                return;
            }
            if (node?.GetChildren().OfType<RuntimeNativeDoorPortal>().SingleOrDefault() is { } portal) portal.Activate();
            else (node?.GetChildren().OfType<RuntimeNativeDoorMotion>().SingleOrDefault() ??
                throw new NotSupportedException("Door has no source animation owner.")).Activate();
            return;
        }
        if (type == "TERM")
        {
            OpenNativeTerminal(reference);
            return;
        }
        if (type == "ACTI" && world.ScriptFact(FalloutScriptFactKind.AshPile, reference.FormKey)?.Form is { } burnt)
        {
            OpenNativeInventory(burnt);
            return;
        }
        if (type == "ACTI")
        {
            if (player)
            {
                _nativeOpeningStageDriver!.Drink(reference.Base);
                SaveNativeInteraction();
            }
            return;
        }
        if (type == "CONT" || type is "NPC_" or "CREA" && world.IsDead(reference.FormKey))
        {
            OpenNativeInventory(reference.FormKey);
            return;
        }
        var wronged = _nativeOpeningStageDriver!.StolenFrom(reference.FormKey);
        var taken = (reference.Base, world.PlacedStack(reference.FormKey).Count);
        world.Take(reference.FormKey, _nativeInventory, _nativeOpeningStageDriver!.PlayerLevel, _nativeGlobals);
        if (wronged is { } owner) _nativeOpeningStageDriver.Steal(owner, [taken]);
        SaveNativeInteraction();
        GD.Print($"OPENNV_NATIVE_ITEM_TAKEN reference={reference.FormKey} base={reference.Base} retained=true");
    }

    /// <summary>Reaches into somebody's pockets, when the player goes crouched and they are not at odds yet.</summary>
    private bool TryPickPocket(FalloutFormKey who)
    {
        var driver = _nativeOpeningStageDriver;
        if (driver?.CanPickPocket(who) != true) return false;
        if (driver.CaughtBefore(who) is { } refusal)
        {
            driver.Say(refusal);
            return true;
        }
        OpenNativeInventory(who, pocket: true);
        return true;
    }

    /// <summary>Opens what a chest, a body or a companion carries.</summary>
    private void OpenNativeInventory(FalloutFormKey holder, bool pocket = false)
    {
        var world = _nativeReferences!;
        {
            if (_nativeContainerLayer is not null) return;
            var inventory = world.Inventory(holder, _nativeOpeningStageDriver!.PlayerLevel, _nativeGlobals).Contents;
            var record = _nativePluginStack!.GetEffective(world.Get(holder).Base);
            var title = record.Signature is "NPC_" or "CREA" && world.ActorDisplayName(holder) is { Length: > 0 } called ? called :
                FalloutDialogueTopic.Text(record.ReadSubrecords().Single(field => field.Signature == "FULL").Data.Span);
            var wasPaused = GetTree().Paused;
            var deeds = _nativeOpeningStageDriver;
            var wronged = record.Signature == "CONT" ? deeds.StolenFrom(holder) : null;
            void Move(int side, IReadOnlyList<FalloutInventoryTransfer> transfers)
            {
                var playerReference = _nativePluginStack!.RuntimeFormKey(0x14);
                deeds.InventoryAcquisition.Transfer(
                    side == 1 ? inventory : _nativeInventory, side == 1 ? _nativeInventory : inventory,
                    side == 1 ? holder : playerReference, side == 1 ? playerReference : holder, transfers);
            }
            Action shut = () => { };
            shut = () =>
                {
                    if (_nativeContainerLayer is null) return;
                    if (!pocket) world.Get(holder).Happen("OnClose", _nativePluginStack.RuntimeFormKey(0x14));
                    _nativeContainerLayer.QueueFree();
                    _nativeContainerLayer = null;
                    _nativeContainerReference = null;
                    GetTree().Paused = wasPaused;
                    _nativePlayer!.SetModalInput(false);
                    Input.MouseMode = Input.MouseModeEnum.Captured;
                    SaveNativeInteraction();
                };
            var menu = new NativeOwnedContainerMenu(_nativePluginStack, _nativeInventory, inventory, title, () => shut(), () => { }, () => _nativePlayer!.InventoryBurden,
                transferWithEvents: (side, transfers) =>
                {
                    if (!pocket)
                    {
                        Move(side, transfers);
                        if (side == 1 && wronged is { } owner) deeds.Steal(owner, [.. transfers.Select(transfer => (transfer.Item, transfer.Count))]);
                        return;
                    }
                    // One thing at a time, until somebody notices.
                    foreach (var transfer in transfers)
                    {
                        if (!deeds.PicksPocket(holder, transfer.Item, transfer.Count))
                        {
                            shut();
                            return;
                        }
                        if (side == 1)
                        {
                            Move(1, [transfer]);
                            continue;
                        }
                        deeds.PlantOn(holder, transfer.Item);
                        shut();
                        return;
                    }
                })
            {
                Offers = pocket ? (side, item) => side == 1 ? !inventory.Equipped.Contains(item.RuntimeFormId) : deeds.IsBlast(item.FormKey) : null,
                // The game's files hold the line that this is written on, but not the words.
                Warning = !pocket && record.Signature == "CONT" && world.LosesWhatIsKept(holder) ? "This container respawns and is unsafe to store your items." : null,
            };
            _nativePlayer!.SetModalInput(true);
            Input.MouseMode = Input.MouseModeEnum.Visible;
            _nativeContainerLayer = new CanvasLayer { Name = "NativeContainerLayer", Layer = 100, ProcessMode = ProcessModeEnum.Always };
            AddChild(_nativeContainerLayer);
            _nativeContainerLayer.AddChild(menu);
            _nativeContainerReference = holder;
            if (!pocket) world.Get(holder).Happen("OnOpen", _nativePluginStack.RuntimeFormKey(0x14));
            if (menu.Error is { } failure)
            {
                _nativeContainerLayer.QueueFree();
                _nativeContainerLayer = null;
                _nativeContainerReference = null;
                GetTree().Paused = wasPaused;
                _nativePlayer.SetModalInput(false);
                Input.MouseMode = Input.MouseModeEnum.Captured;
                throw new NotSupportedException(failure);
            }
            GetTree().Paused = _nativeXr is null;
            GD.Print($"OPENNV_NATIVE_CONTAINER_OPEN reference={holder} items={inventory.Items.Count} source=winning-CNTO-LVLI");
        }
    }
}
