using System.Globalization;
using System.Text;
using System.Xml.Linq;
using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;

namespace OpenNV.Runtime.Presentation.Ui;

internal sealed partial class NativeOwnedHudMessages : Control
{
    // The message queue's default mood selects this owned resource when no
    // explicit MICN icon is supplied. A null INAM does not suppress the icon.
    private const string DefaultMessageIcon = "Interface/Icons/Message Icons/glow_message_vaultboy_very_happy.dds";
    private readonly FalloutPluginStack _records;
    private readonly FalloutHudNotifications _queue;
    private readonly FalloutScriptSounds? _noteSounds;
    private readonly Func<FalloutInputControls?> _controls;
    private FalloutInputControls? _displayedControlOwner;
    private long _controlRevision = -1;
    internal long AdvanceCount { get; private set; }
    internal double AdvancedSeconds { get; private set; }
    private readonly Func<bool> _shown;
    private readonly Func<bool> _loading;
    private readonly FalloutHudMessageLayout _declaration;
    private FalloutHudMessageDeclarations? _itemDeclaration;
    private FalloutEquipmentItemNotice? _unequipItemNotice, _equipItemNotice;
    private readonly FalloutInstallationSettings _settings;
    private readonly NativeOwnedMenuTree _tiles;
    private readonly XElement _messages, _icon, _text, _bracket;
    private readonly XElement _quest, _objective, _questTitle, _checkbox, _filledCheckbox;
    private readonly FalloutQuestState _quests;
    private readonly double _questFadeIn, _questHold, _questFadeOut;
    private readonly Dictionary<FalloutHudEvent, (string Text, string? Icon, double Seconds)> _resolved = [];
    private long _displayed;
    private string? _displayIcon;
    private FalloutChallengeHudDeclaration? _challengeDeclaration;
    private FalloutRadioHudDeclaration? _radioDeclaration;
    private FalloutCaravanMinimumNotice? _caravanMinimumNotice;
    private FalloutQuickSaveNotice? _quickSaveNotice;
    private IReadOnlyDictionary<string, FalloutKarmaNotice>? _karmaNotices;
    internal string? Error { get; private set; }
    internal object State => new
    {
        current = _queue.Current,
        noteSound = _noteSounds?.LastRequest,
        visible = Visible,
        elapsed = _queue.Elapsed,
        advances = AdvanceCount,
        advancedSeconds = AdvancedSeconds,
        text = _tiles.String(IsObjective(_queue.Current?.Event) ? _objective : _text),
        icon = _displayIcon,
        error = Error,
        source = "owned-HUDMainMenu-templates-fonts-declarations",
        unbound = "native-fade-clock,glow,event-alignment,note-feedback-readiness,cross-kind-tail-dedup,retail-control-glyph-and-plain-minus-format"
    };

    internal NativeOwnedHudMessages(FalloutPluginStack records, FalloutHudNotifications queue, Func<bool>? shown = null,
        FalloutQuestState? quests = null, Func<bool>? loading = null, FalloutScriptSounds? noteSounds = null,
        Func<FalloutInputControls?>? controls = null)
    {
        Name = "HUDMainMenuMessages";
        MouseFilter = MouseFilterEnum.Ignore;
        ProcessMode = ProcessModeEnum.Always;
        _records = records;
        _queue = queue;
        _noteSounds = noteSounds;
        _controls = controls ?? (() => null);
        _quests = quests ?? new(records);
        _shown = shown ?? (() => true);
        _loading = loading ?? (() => false);
        _questFadeIn = FalloutGameSettingFloats.ReadRetained(records, "fQuestCinematicObjectiveFadeIn", nameof(NativeOwnedHudMessages));
        _questHold = FalloutGameSettingFloats.ReadRetained(records, "fQuestCinematicObjectivePauseTime", nameof(NativeOwnedHudMessages));
        _questFadeOut = FalloutGameSettingFloats.ReadRetained(records, "fQuestCinematicObjectiveFadeOut", nameof(NativeOwnedHudMessages));
        if (_questFadeIn <= 0 || _questHold <= 0 || _questFadeOut <= 0)
            throw new NotSupportedException("Quest reminder has an unsupported fade/hold clock.");
        var source = RuntimeLiveContentSource.Current ?? throw new InvalidOperationException("Owned HUD source is absent.");
        _settings = FalloutInstallationSettings.Read(source);
        _declaration = FalloutExecutableStringTable.ReadHudMessageLayout(
            source.FalloutExecutablePath);
        var sourceMenu = FalloutMenuXml.Expand(FalloutMenuXml.Read("menus/main/hud_main_menu.xml")).Elements("menu").Single();
        var menu = new XElement(sourceMenu.Name, sourceMenu.Attributes(),
            sourceMenu.Elements().Where(element => element.Attribute("name") is null).Select(element => new XElement(element)));
        _messages = new XElement(sourceMenu.Elements().Single(element => (string?)element.Attribute("name") == "Messages"));
        menu.Add(_messages);
        XElement Template(string name)
        {
            var tile = new XElement(sourceMenu.Elements("template").Single(element => (string?)element.Attribute("name") == name).Elements().Single());
            _messages.Add(tile);
            return tile;
        }
        _bracket = Template("template_message_bracket");
        _icon = Template("template_message_icon");
        _text = Template("template_justify_left_text");
        _quest = new XElement(sourceMenu.Elements().Single(element => (string?)element.Attribute("name") == "QuestReminder"));
        menu.Add(_quest);
        var stages = _quest.Elements().Single(element => (string?)element.Attribute("name") == "QuestStages");
        XElement QuestTemplate(string name)
        {
            var tile = new XElement(_quest.Elements("template").Single(element => (string?)element.Attribute("name") == name).Elements().Single());
            stages.Add(tile);
            return tile;
        }
        _checkbox = QuestTemplate("template_checkbox");
        _filledCheckbox = QuestTemplate("template_filled_checkbox");
        _objective = new XElement(_text);
        stages.Add(_objective);
        _questTitle = new XElement(_text);
        _quest.Add(_questTitle);
        foreach (var template in _quest.Elements("template").ToArray()) template.Remove();
        InitializeDiscoveryTiles();
        _tiles = new(menu);
        _tiles.Bind(menu, "visible", 1);
        foreach (var (id, value) in _declaration.TextTraits)
            _tiles.Bind(_text, id switch
            {
                4001 => "x",
                4002 => "y",
                4003 => "visible",
                4009 => "alpha",
                4013 => "depth",
                4026 => "wrapwidth",
                _ => throw new NotSupportedException($"HUD text trait {id} is unbound."),
            }, value);
        _tiles.Bind(_messages, "visible", 0);
        _tiles.Bind(_quest, "visible", 0);
        foreach (var tile in new[] { _objective, _questTitle })
        {
            _tiles.Bind(tile, "visible", 1);
            _tiles.Bind(tile, "alpha", 255);
            _tiles.Bind(tile, "x", 0);
            _tiles.Bind(tile, "y", 0);
            _tiles.Bind(tile, "wrapwidth", _tiles.Number(_quest, "width"));
        }
        foreach (var tile in new[] { _checkbox, _filledCheckbox }) _tiles.Bind(tile, "alpha", 255);
        SetMeta("opennv_ui_source", "menus/main/hud_main_menu.xml;menus/prefabs/HUDTemplates.xml");
        SetMeta("opennv_ui_unbound", "native-fade-clock,glow,event-alignment,remaining-HUD-branches");
    }

    public override void _Ready()
    {
        Layout();
    }
    private NativeViewportLayout? _viewportLayout;
    public override void _EnterTree() => _viewportLayout = new(this, Layout);
    public override void _ExitTree() => _viewportLayout?.Dispose();
    private void Layout()
    {
        var size = GetViewportRect().Size;
        var scale = size.Y / 960;
        Scale = Vector2.One * scale;
        Size = _tiles.Screen = size / scale;
        _tiles.ResolutionConverter = 1 / scale;
        var wide = size.X / size.Y >= 16f / 9;
        _tiles.Bind(_messages, "x", _declaration.XInset + _declaration.SafeZoneScale *
            _settings.Number("Interface", wide ? "iSafeZoneXWide" : "iSafeZoneX"));
        _tiles.Bind(_messages, "y", _declaration.YInset + _declaration.SafeZoneScale *
            _settings.Number("Interface", wide ? "iSafeZoneYWide" : "iSafeZoneY"));
        _tiles.Bind(_quest, "x", (Size.X - _tiles.Number(_quest, "width")) / 2);
        _tiles.Bind(_quest, "y", (Size.Y - _tiles.Number(_quest, "height")) / 2);
        LayoutDiscovery();
        QueueRedraw();
    }
    public override void _Process(double delta)
    {
        if (Error is not null) return;
        try
        {
            var loading = _loading();
            if (_queue.ConsumeQuestUpdateCancellation(loading))
            {
                _tiles.Bind(_quest, "visible", 0);
                if (IsObjective(_queue.Current?.Event) || _queue.Current?.Event.Kind == FalloutHudEventKind.LocationDiscovered || _queue.Current is null) _displayed = 0;
                QueueRedraw();
            }
            Visible = !loading && _shown();
            if (!Visible) return; // Hidden menus must not consume unseen notifications.
            var controls = _controls();
            if (!ReferenceEquals(_displayedControlOwner, controls) || _controlRevision != (controls?.Revision ?? -1))
            {
                _displayedControlOwner = controls;
                _controlRevision = controls?.Revision ?? -1;
                _resolved.Clear();
                _displayed = 0;
            }
            _queue.Advance(delta, value => Resolve(value).Seconds);
            AdvanceCount++;
            AdvancedSeconds += delta;
            var current = _queue.Current;
            var objective = IsObjective(current?.Event);
            var discovery = current?.Event.Kind == FalloutHudEventKind.LocationDiscovered;
            if (discovery && _displayed == current!.Ordinal) AdvanceDiscovery();
            if (objective)
            {
                var elapsed = _queue.Elapsed;
                var alpha = elapsed < _questFadeIn ? elapsed / _questFadeIn :
                    elapsed < _questFadeIn + _questHold ? 1 : 1 - (elapsed - _questFadeIn - _questHold) / _questFadeOut;
                _tiles.Bind(_quest, "alpha", (float)(255 * Math.Clamp(alpha, 0, 1)));
                QueueRedraw();
            }
            if ((current?.Ordinal ?? 0) == _displayed) return;
            _displayed = current?.Ordinal ?? 0;
            Layout();
            _displayIcon = null;
            _tiles.Bind(_messages, "visible", current is not null && !objective && !discovery ? 1 : 0);
            _tiles.Bind(_quest, "visible", objective || discovery ? 1 : 0);
            _tiles.Bind(_discoveryBranch!, "visible", discovery ? 1 : 0);
            _tiles.Bind(_questTitle, "visible", objective ? 1 : 0);
            _tiles.Bind(_objective.Parent!, "visible", objective ? 1 : 0);
            if (current is not null)
            {
                var value = Resolve(current.Event);
                if (discovery) PresentDiscovery(current);
                _displayIcon = value.Icon;
                _tiles.Text[_text] = value.Text;
                if (objective)
                {
                    _tiles.Text[_objective] = value.Text;
                    var record = _records.GetEffective(current.Event.Source);
                    _tiles.Text[_questTitle] = FalloutDialogueTopic.Text(record.ReadSubrecords().Single(field => field.Signature == "FULL").Data.Span);
                    // A title of two lines grows upward, away from what is asked beneath it.
                    _tiles.Bind(_questTitle, "y", Math.Min(0, _tiles.Number(_objective.Parent!, "y") - _tiles.Number(_questTitle, "height")));
                    _tiles.Bind(_checkbox, "visible", current.Event.Kind == FalloutHudEventKind.ObjectiveDisplayed ? 1 : 0);
                    _tiles.Bind(_filledCheckbox, "visible", current.Event.Kind == FalloutHudEventKind.ObjectiveCompleted ? 1 : 0);
                }
                _tiles.Bind(_text, "alpha", 255);
                _tiles.Bind(_bracket, "alpha", 255);
                _tiles.Bind(_icon, "alpha", value.Icon is null ? 0 : 255);
                if (value.Icon is not null) _tiles.SetFilename(_icon, value.Icon);
                _tiles.ValidateDrawing();
                if (current.Event.Kind == FalloutHudEventKind.NoteAdded && !current.Presented)
                {
                    var sound = FalloutSoundRecordReader.Find(_records, "UIItemGenericUp");
                    // Reuse the existing world sound selector/finite voice owner,
                    // including folder variants and its retained random stream.
                    (_noteSounds ?? throw new NotSupportedException("Note HUD sound has no world voice owner."))
                        .Play(_records.RuntimeFormKey(0x14), sound.FormKey, systemSound: true);
                    _queue.MarkPresented(current.Ordinal);
                }
                GD.Print($"OPENNV_HUD_NOTICE ordinal={current.Ordinal} source={current.Event.Source} kind={current.Event.Kind} seconds={value.Seconds:R} presentation=owned-tiles parity=unverified");
            }
            QueueRedraw();
        }
        catch (Exception error)
        {
            Error = error.Message;
            Hide();
            GD.PushError($"OPENNV_HUD_NOTICE_UNBOUND {error.Message}");
        }
    }
    public override void _Draw()
    {
        if (Error is null) _tiles.Draw(this);
    }

    private (string Text, string? Icon, double Seconds) Resolve(FalloutHudEvent value)
    {
        // Plain words are about nothing that a file declares.
        if (value.Kind == FalloutHudEventKind.Words) return (value.Text!, null, 5);
        if (_resolved.TryGetValue(value, out var result)) return result;
        var record = _records.GetEffective(value.Source);
        if (FalloutKarma.IsNotice(value.Kind))
        {
            if (record.Signature != "NPC_" || value.Text is null) throw new InvalidDataException("Karma HUD event lost its player source/caption.");
            var descriptor = FalloutKarma.Notice(value.Kind);
            _karmaNotices ??= FalloutExecutableStringTable.ReadKarmaNotices(
                (RuntimeLiveContentSource.Current ?? throw new InvalidOperationException("Karma HUD source is absent.")).FalloutExecutablePath, _records.IsStandaloneFallout3);
            var declaration = _karmaNotices[descriptor.Text];
            result = (value.Text, FalloutGameSettingStrings.Read(_records, declaration.ImageSetting), declaration.Seconds);
        }
        else if (value.Kind == FalloutHudEventKind.NoteAdded)
        {
            if (record.Signature != "NOTE" || value.Text is null) throw new InvalidDataException("Note HUD event has no NOTE text.");
            result = (value.Text, DefaultMessageIcon, 2);
        }
        else if (value.Kind == FalloutHudEventKind.ItemEquipped)
        {
            if (record.Signature is not ("ARMO" or "WEAP" or "ALCH" or "INGR") || value.Text is null)
                throw new InvalidDataException("Equip HUD event lost its source item/text.");
            _equipItemNotice ??= FalloutExecutableStringTable.ReadEquipItemNotice(
                (RuntimeLiveContentSource.Current ?? throw new InvalidOperationException("Equip HUD source is absent.")).FalloutExecutablePath);
            result = (value.Text, _equipItemNotice.Icon, _equipItemNotice.Seconds);
        }
        else if (value.Kind == FalloutHudEventKind.ItemUnequipped)
        {
            if (record.Signature is not ("ARMO" or "WEAP") || value.Text is null)
                throw new InvalidDataException("Unequip HUD event lost its source equipment/text.");
            _unequipItemNotice ??= FalloutExecutableStringTable.ReadUnequipItemNotice(
                (RuntimeLiveContentSource.Current ?? throw new InvalidOperationException("Unequip HUD source is absent.")).FalloutExecutablePath);
            result = (value.Text, _unequipItemNotice.Icon, _unequipItemNotice.Seconds);
        }
        else if (value.Kind is FalloutHudEventKind.ItemAdded or FalloutHudEventKind.ItemRemoved)
        {
            // Bind a reached notice independently of the common HUD layout.
            // An unsupported item consumer remains a visible HUD failure; it
            // must not prevent unrelated startup scripts or messages from running.
            _itemDeclaration ??= FalloutExecutableStringTable.ReadHudMessageDeclarations(
                (RuntimeLiveContentSource.Current ?? throw new InvalidOperationException("Item HUD source is absent.")).FalloutExecutablePath);
            var name = FalloutRecordDisplayName.Read(record);
            var added = FalloutGameSettingStrings.Read(_records, value.Kind == FalloutHudEventKind.ItemAdded ? "sAddItemtoInventory" : "sRemoveItemfromInventory");
            result = (value.Count == 1
                ? Format(_itemDeclaration.SingleItemFormat, [name, added])
                : Format(_itemDeclaration.MultipleItemFormat, [value.Count.ToString(CultureInfo.InvariantCulture), name,
                    FalloutGameSettingStrings.Read(_records, "sPlural"), added]), _itemDeclaration.ItemIcon, _itemDeclaration.ItemSeconds);
        }
        else if (value.Kind == FalloutHudEventKind.Message)
        {
            var message = FalloutSourceMessage.Read(record);
            if (message.AutomaticTime || message.DisplaySeconds is null or 0)
                throw new NotSupportedException($"HUD message {value.Source} automatic lifetime needs an owner.");
            var icon = DefaultMessageIcon;
            if (message.Icon is { } key)
            {
                var iconRecord = _records.GetEffective(key);
                if (iconRecord.Signature != "MICN") throw new InvalidDataException("Message icon is not MICN.");
                icon = FalloutDialogueTopic.Text(iconRecord.ReadSubrecords().Single(field => field.Signature == "ICON").Data.Span);
            }
            result = (FalloutMessageControlTokens.Resolve(value.Text ?? message.Text, ControlLabel), icon, message.DisplaySeconds.Value);
        }
        else if (value.Kind == FalloutHudEventKind.LocationDiscovered)
        {
            var marker = FalloutMapMarker.Read(record);
            EnsureDiscoveryProfile();
            result = (marker.Name, null, DiscoveryDuration(marker.Name));
        }
        else if (value.Kind == FalloutHudEventKind.RadioDiscovered)
        {
            var station = FalloutRadioStation.Read(_records, record);
            var name = FalloutDialogueTopic.Text(_records.GetEffective(station.Base).ReadSubrecords().Single(field => field.Signature == "FULL").Data.Span);
            var source = RuntimeLiveContentSource.Current ?? throw new InvalidOperationException("Radio HUD has no owned source.");
            _radioDeclaration ??= FalloutExecutableStringTable.ReadRadioHudDeclaration(source.FalloutExecutablePath);
            result = (Format(FalloutGameSettingStrings.Read(_records, "sRadioStationDiscovered"), [name]), _radioDeclaration.Icon, _radioDeclaration.Seconds);
        }
        else if (value.Kind == FalloutHudEventKind.ExecutableNotice && value.Text == "sQuickSaving")
        {
            var source = RuntimeLiveContentSource.Current ?? throw new InvalidOperationException("Quicksave notice source is absent.");
            _quickSaveNotice ??= FalloutExecutableStringTable.ReadQuickSaveNotice(source.FalloutExecutablePath);
            result = (FalloutGameSettingStrings.Read(_records, _quickSaveNotice.Setting), _quickSaveNotice.Icon, _quickSaveNotice.Seconds);
        }
        else if (value.Kind == FalloutHudEventKind.ExecutableNotice)
        {
            var source = RuntimeLiveContentSource.Current ?? throw new InvalidOperationException("Executable notice source is absent.");
            _caravanMinimumNotice ??= FalloutExecutableStringTable.ReadCaravanMinimumNotice(source.FalloutExecutablePath);
            // Why nobody can sleep or wait here is said plainly, without a picture.
            if (value.Text != _caravanMinimumNotice.Setting) result = (FalloutGameSettingStrings.Read(_records, value.Text!), null, 4);
            else result = (FalloutMessageControlTokens.Resolve(FalloutGameSettingStrings.Read(_records, value.Text), ControlLabel),
                _caravanMinimumNotice.Icon, _caravanMinimumNotice.Seconds);
        }
        else if (IsObjective(value))
            result = (_quests.ObjectiveText(value.Source, value.ObjectiveIndex!.Value), null, _questFadeIn + _questHold + _questFadeOut);
        else if (value.Kind is FalloutHudEventKind.ChallengeProgress or FalloutHudEventKind.ChallengeCompleted)
        {
            var challenge = FalloutChallengeDefinition.Read(record);
            var source = RuntimeLiveContentSource.Current ?? throw new InvalidOperationException("Challenge HUD source is absent.");
            _challengeDeclaration ??= FalloutExecutableStringTable.ReadChallengeHudDeclaration(
                source.FalloutExecutablePath);
            result = (Format(_challengeDeclaration.Format, [challenge.Name, value.Count.ToString(CultureInfo.InvariantCulture),
                challenge.Threshold.ToString(CultureInfo.InvariantCulture), challenge.Description]), challenge.Icon, _challengeDeclaration.Seconds);
        }
        else throw new NotSupportedException($"HUD event {value.Kind} has no presentation owner.");
        _resolved.Add(value, result);
        return result;
    }
    private string ControlLabel(uint control)
    {
        var controls = _controls() ?? throw new NotSupportedException("NativeOwnedHudMessages has no live profile control owner.");
        var code = controls.Get(control);
        if (code == -1) code = controls.Get(control, 1);
        if (code == -1) throw new NotSupportedException($"NativeOwnedHudMessages control {control} is unbound in both desktop input lanes.");
        using var input = InputSystem.NativeScriptKeys.Create(code);
        return input is InputEventKey key ? key.AsTextPhysicalKeycode() : input.AsText();
    }
    private static bool IsObjective(FalloutHudEvent? value) => value?.Kind is FalloutHudEventKind.ObjectiveDisplayed or FalloutHudEventKind.ObjectiveCompleted;
    private static string Format(string format, IReadOnlyList<string> arguments)
    {
        var result = new StringBuilder();
        var argument = 0;
        for (var index = 0; index < format.Length; index++)
        {
            if (format[index] != '%')
            {
                result.Append(format[index]);
                continue;
            }
            if (++index == format.Length) throw new InvalidDataException("HUD format is incomplete.");
            if (format[index] == '%')
            {
                result.Append('%');
                continue;
            }
            if (format[index] is not ('s' or 'i' or 'd') || argument == arguments.Count)
                throw new NotSupportedException("HUD format has an unbound conversion.");
            result.Append(arguments[argument++]);
        }
        if (argument != arguments.Count) throw new InvalidDataException("HUD format did not consume its source arguments.");
        return result.ToString();
    }
}
