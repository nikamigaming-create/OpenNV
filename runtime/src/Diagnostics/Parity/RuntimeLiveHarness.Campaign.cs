using OpenNV.Runtime.SceneGraph;
using System.Text.Json;
using Godot;
using OpenNV.Runtime.Gameplay.Bots;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime.Diagnostics.Parity;

internal sealed partial class RuntimeLiveHarness
{
    private readonly ReactiveCampaignBot _campaignBot = new();
    private Func<IReadOnlyList<BotCampaignControl>, string, BotCampaignObservation>? _observeCampaign;
    private string _campaignEntry = "continue", _campaignSaveAction = "", _campaignPauseAction = "", _campaignPipBoyAction = "";
    private float _campaignElapsed;
    private string? _lastCampaignPhase;

    internal void ConfigureCampaign(
        Func<IReadOnlyList<BotCampaignControl>, string, BotCampaignObservation> observe,
        string saveAction, string pauseAction, string pipBoyAction)
    {
        if (string.IsNullOrWhiteSpace(saveAction) || string.IsNullOrWhiteSpace(pauseAction) || string.IsNullOrWhiteSpace(pipBoyAction))
            throw new ArgumentException("Campaign input requires the actual save, pause and Pip-Boy bindings.");
        _observeCampaign = observe;
        _campaignSaveAction = saveAction;
        _campaignPauseAction = pauseAction;
        _campaignPipBoyAction = pipBoyAction;
    }

    // The game's own key for going straight to what the player carries.
    private const Key InventoryKey = Key.F2;

    private void DispatchCampaign(JsonElement command)
    {
        var action = command.GetProperty("action").GetString();
        if (action == "stop")
        {
            _campaignBot.Stop();
            _bot?.Stop();
            ReleaseAll();
            return;
        }
        if (action != "start") throw new ArgumentException("Campaign action must be start or stop.");
        if (_observeCampaign is null || _bot is null)
            throw new NotSupportedException("Campaign observation/input adapters are unavailable.");
        _campaignEntry = command.TryGetProperty("entry", out var entry) ? entry.GetString()! : "continue";
        if (_campaignEntry is not ("new" or "continue"))
            throw new ArgumentException("Campaign entry must be new or continue.");
        EnsureBotSkillLibrary();
        // Finding the way sooner changes nothing about the way.
        NativeNavigationWorkSchedule.BudgetMilliseconds = 10;
        _bot.Stop();
        _campaignBot.Start();
        _campaignElapsed = 0;
        _lastCampaignPhase = null;
        var resume = _controls.SingleOrDefault(button => button.Name.ToString() == "Resume" &&
            button.IsVisibleInTree() && !button.Disabled);
        if (resume is not null)
        {
            using var path = resume.GetPath();
            DeliverObservedButton(path.ToString());
        }
    }

    private BotCampaignControl[] ObserveCampaignControls() => _controls
        .Where(button => button.IsInsideTree() && button.IsVisibleInTree() && !button.Disabled)
        .Select(button =>
        {
            using var path = button.GetPath();
            return new BotCampaignControl(path.ToString(), ButtonText(button), button.Name.ToString(),
            button.HasMeta("opennv_source_choice_kind") ? button.GetMeta("opennv_source_choice_kind").AsString() : null,
            button.HasMeta("opennv_source_choice_id") ? button.GetMeta("opennv_source_choice_id").ToString() : null,
            button.HasMeta("opennv_source_choice_menu") ? button.GetMeta("opennv_source_choice_menu").AsString() : null,
            button.HasMeta("opennv_source_choice_goodbye") && button.GetMeta("opennv_source_choice_goodbye").AsBool(),
            button.HasMeta("opennv_source_choice_names") ? button.GetMeta("opennv_source_choice_names").AsStringArray() : null,
            button.GlobalPosition.Y, button.GlobalPosition.X);
        })
        .ToArray();

    private void TickCampaign(float seconds)
    {
        if (!_campaignBot.Active) return;
        _campaignElapsed += seconds;
        if (_campaignElapsed < .2f) return;
        var elapsed = _campaignElapsed;
        _campaignElapsed = 0;
        try
        {
            var observation = (_observeCampaign ??
                throw new NotSupportedException("Campaign observation adapter retired."))(ObserveCampaignControls(), _campaignEntry);
            var skill = _bot?.CampaignSkill ?? throw new NotSupportedException("Campaign skill owner retired.");
            var command = _campaignBot.Tick(observation, skill, elapsed);
            if (command.Kind == BotCampaignCommandKind.Reference)
                _bot!.Start(command.Reference, command.Mode!, command.Distance, combatTakeover: true, pauseAfter: false);
            else if (command.Kind == BotCampaignCommandKind.Choice)
                DeliverObservedButton(command.Path!);
            else if (command.Kind == BotCampaignCommandKind.Save)
                PulseBotAction(_campaignSaveAction);
            else if (command.Kind == BotCampaignCommandKind.OpenPockets)
                PulseBotInput(new(InventoryKey, MouseButton.None));
            else if (command.Kind == BotCampaignCommandKind.ClosePockets)
                PulseBotAction(_campaignPipBoyAction);
            else if (command.Kind == BotCampaignCommandKind.Pause)
            {
                _bot?.Stop();
                ReleaseAll();
                if (!observation.Paused && !observation.ModalInput && !observation.Loading && !observation.Defeated)
                    PulseBotAction(_campaignPauseAction);
            }
            if (_lastCampaignPhase != _campaignBot.Phase)
            {
                _lastCampaignPhase = _campaignBot.Phase;
                GD.Print("OPENNV_CAMPAIGN_BOT " + JsonSerializer.Serialize(_campaignBot.State, Json));
            }
        }
        catch (Exception error) when (error is IOException or UnauthorizedAccessException or
            InvalidDataException or InvalidOperationException or NotSupportedException or ArgumentException or
            KeyNotFoundException or JsonException)
        {
            _campaignBot.Fail("engine-owner", error.Message, protect: false);
            _bot?.Stop();
            ReleaseAll();
            GD.PushError("OPENNV_CAMPAIGN_BOT_BLOCKED " + error.Message);
        }
    }

    /// <summary>Without a window the screen is a tiny square, and menus drawn for a wide one run off its sides. It gets the size a new window has.</summary>
    internal static void LayOutWithoutAWindow(Window root) => root.Size = new(
        ProjectSettings.GetSetting("display/window/size/viewport_width").AsInt32(),
        ProjectSettings.GetSetting("display/window/size/viewport_height").AsInt32());

    internal static bool HasClickableCenter(BaseButton button, out Vector2 center)
    {
        center = button.GetGlobalTransformWithCanvas() * (button.Size / 2);
        return button.GetViewport().GetVisibleRect().HasPoint(center);
    }

    private void DeliverObservedButton(string path, string? expectedCaption = null)
    {
        var button = GetTree().Root.GetNodeOrNull<BaseButton>(path);
        if (button is null || !button.IsVisibleInTree() || button.Disabled)
            throw new InvalidOperationException("Observed button is no longer visible and enabled.");
        var caption = ButtonText(button);
        if (expectedCaption is not null && caption != expectedCaption)
            throw new InvalidOperationException("Recorded button caption differs from the currently observed action.");
        var stateKey = _captureIdentity().StateKey;
        if (!HasClickableCenter(button, out var center))
            throw new InvalidOperationException("Observed button has no clickable center inside its viewport.");
        PushHarnessInput(button.GetViewport(), NativeHold.Keep(new InputEventMouseButton
        { Position = center, GlobalPosition = center, ButtonIndex = MouseButton.Left, Pressed = true }));
        PushHarnessInput(button.GetViewport(), NativeHold.Keep(new InputEventMouseButton
        { Position = center, GlobalPosition = center, ButtonIndex = MouseButton.Left, Pressed = false }));
        RecordInput(JsonSerializer.SerializeToElement(new { op = "button", path, text = caption }, Json), stateKey);
    }
}
