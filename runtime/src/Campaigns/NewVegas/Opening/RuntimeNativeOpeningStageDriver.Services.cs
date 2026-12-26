using System.Globalization;
using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.Presentation.Ui;

namespace OpenNV.Runtime.Campaigns.NewVegas.Opening;

// The menus that stop the world while somebody sleeps, waits, has something mended or plays at a table. One is open at a time.
internal partial class RuntimeNativeOpeningStageDriver
{
    private CanvasLayer? _serviceLayer;
    private NativeOwnedServiceMenu? _serviceMenu;
    private Action? _releaseService;
    internal NativeOwnedServiceMenu? ServiceMenu => _serviceMenu;
    internal string? ServiceMenuError { get; private set; }

    /// <summary>Whether something else has the player's attention, so that no menu may open over it.</summary>
    internal bool AnotherMenuOpen => _serviceMenu is not null || _moviePlaying || _recipeMenu is not null || _barterMenu is not null ||
        _levelUpMenu is not null || _nameEntry is not null || _raceSexEntry is not null || _vigorEntry is not null || _specialBookEntry is not null ||
        _tagSkillEntry is not null || _traitEntry is not null || TerminalSaveBlocker is not null;

    internal void OpenServiceMenu(Func<Action, NativeOwnedServiceMenu> build)
    {
        if (AnotherMenuOpen) throw new InvalidOperationException("Another menu is open.");
        ServiceMenuError = null;
        var menu = build(CloseServiceMenu);
        var layer = new CanvasLayer { Name = "NativeServiceLayer", Layer = 98, ProcessMode = ProcessModeEnum.Always };
        _serviceLayer = layer;
        _serviceMenu = menu;
        try
        {
            var paused = GetTree().Paused;
            var release = AcquireInteractionInput();
            _releaseService = () =>
            {
                try { release(); }
                finally
                {
                    if (IsInsideTree()) GetTree().Paused = paused;
                }
            };
            GetTree().Paused = true;
            layer.TreeExiting += CloseServiceMenu;
            OpenNV.Runtime.Presentation.OpenXR.NativeXrCanvas.Show(this, layer);
            layer.AddChild(menu);
        }
        catch
        {
            CloseServiceMenu();
            if (!layer.IsInsideTree()) layer.Free();
            if (IsInstanceValid(menu) && menu.GetParent() is null) menu.Free();
            throw;
        }
        GD.Print($"OPENNV_NATIVE_SERVICE_MENU_OPEN menu={menu.MenuId} kind={menu.Name}");
    }

    private void CloseServiceMenu()
    {
        if (_serviceMenu is not { } menu) return;
        ServiceMenuError = menu.Error;
        var layer = _serviceLayer;
        _serviceLayer = null;
        _serviceMenu = null;
        var release = _releaseService;
        _releaseService = null;
        try { release?.Invoke(); }
        finally
        {
            if (layer is not null && IsInstanceValid(layer) && !layer.IsQueuedForDeletion()) layer.QueueFree();
        }
        GD.Print($"OPENNV_NATIVE_SERVICE_MENU_CLOSE menu={menu.MenuId} error={menu.Error}");
    }

    /// <summary>
    /// What a trader's hands can do is as good as their skill: a skill of 60 mends to six tenths of new. They ask for the value that this gives
    /// back to the thing, times the game's own factor.
    /// </summary>
    internal void OpenRepairServices(FalloutFormKey vendor)
    {
        // Said of the player, it is about whoever they are talking to.
        if (_pluginStack.RuntimeFormId(vendor) == 0x14 && PresentedConversationSpeaker is { } speaker) vendor = speaker;
        var skill = Math.Clamp((int)(_pluginStack.RuntimeFormId(vendor) == 0x14 ? _playerSkills.Value("Repair") : _scripts.References!.ActorValue(vendor, "Repair")), 0, 100);
        var caps = FalloutDialogueTopic.Find(_pluginStack, "MISC", "Caps001").FormKey;
        var pricing = new FalloutBarterPricing(_pluginStack, _scripts.References!.ScriptedItemValue);
        var factor = _pluginStack.NumericSettings.Float("fItemRepairCostMult");
        LastService = 2;
        OpenServiceMenu(close => new NativeOwnedRepairServicesMenu(_pluginStack, skill, Offers, () => _inventory.Item(caps)?.Count ?? 0, Mend, close));

        IReadOnlyList<NativeRepairOffer> Offers() => [.. _inventory.Items.Where(item => item.RecordType is "WEAP" or "ARMO").SelectMany(item => _inventory.Instances(item.FormKey)
            .Where(instance => instance.Extra.Condition is < 1).Select(instance => Offer(item, instance))).OrderBy(offer => offer.Name, StringComparer.CurrentCultureIgnoreCase)];
        NativeRepairOffer Offer(FalloutCampaignItem item, FalloutInventoryInstance instance)
        {
            var record = _pluginStack.GetEffective(item.FormKey);
            var fields = record.ReadSubrecords().ToArray();
            var condition = instance.Extra.Condition ?? 1;
            var mended = Math.Max(condition, skill / 100f);
            string? Field(string signature) => fields.FirstOrDefault(field => field.Signature == signature).Data is { IsEmpty: false } data ? FalloutDialogueTopic.Text(data.Span) : null;
            var (title, now, then) = item.RecordType == "WEAP" ? ("DAM", Damage(condition), Damage(mended)) : (_pluginStack.IsStandaloneFallout3 ? "DR" : "DT", Armor(condition), Armor(mended));
            return new(item.FormKey, instance.Variant, Field("FULL") ?? Field("EDID") ?? item.FormKey.ToString(), condition, mended,
                mended > condition ? Math.Max(1, (int)Math.Round(pricing.ConditionGain(item, condition, mended) * factor, MidpointRounding.AwayFromZero)) : 0,
                instance.Variant == 0 && _inventory.Equipped.Contains(item.RuntimeFormId), title, now, then, Field("ICON"), Math.Max(1, instance.Extra.Count));
            string Damage(float at)
            {
                try
                {
                    return _player.InventoryDamageText(item.FormKey, instance.Extra with { Condition = at });
                }
                catch (Exception error) when (error is NotSupportedException or InvalidDataException)
                {
                    return "--";
                }
            }
            string Armor(float at)
            {
                var full = FalloutArmorDefense.Read(record);
                var value = _pluginStack.IsStandaloneFallout3 ? full.Resistance : full.Threshold;
                return MathF.Round(value * FalloutArmorDefense.ConditionShare(_pluginStack, at), 1).ToString("0.#", CultureInfo.InvariantCulture);
            }
        }
        void Mend(NativeRepairOffer offer)
        {
            _inventory.RepairForMoney(offer.Form, offer.Variant, offer.Mended, caps, offer.Cost, _inventory.Revision);
            GD.Print($"OPENNV_REPAIR_SERVICE item={offer.Form} from={offer.Condition:f2} to={offer.Mended:f2} cost={offer.Cost} vendor={vendor} skill={skill}");
        }
    }

    internal bool Hardcore => _scripts.Session.Hardcore;

    /// <summary>Whether the player would live through so many hours of the game without food, water or sleep.</summary>
    internal bool Outlives(double hours, bool asleep) => _gameTime is not { } clock || _ingestibles.Outlives(hours, asleep, clock.TimeScale);

    /// <summary>What an hour does to the player: what they have taken goes on working or wears off.</summary>
    internal void PassHour(float seconds, bool asleep)
    {
        AdvanceEffects(seconds, asleep);
    }

    /// <summary>A night's rest heals everything, unless the player has asked for the hard way.</summary>
    internal void WakeRested()
    {
        Tally("Times Slept");
        if (Hardcore || Vitals.HitPoints <= 0) return;
        _vitals.Publish(Vitals with { HitPoints = Vitals.MaximumHitPoints, HitPointFraction = 0, ActionPoints = Vitals.MaximumActionPoints, ActionPointFraction = 0, LimbDamage = null });
    }
}
