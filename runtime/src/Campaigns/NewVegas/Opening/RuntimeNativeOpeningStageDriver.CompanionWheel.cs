using System.Globalization;
using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.Presentation.Ui;
using OpenNV.Runtime.World.Actors;

namespace OpenNV.Runtime.Campaigns.NewVegas.Opening;

// What the player can ask of those who travel with them, without a long talk.
internal partial class RuntimeNativeOpeningStageDriver
{
    /// <summary>
    /// Opens the wheel for somebody who travels with the player. False when it is not for them, so that they are spoken to as anybody else is:
    /// the older game has no wheel at all.
    /// </summary>
    internal bool OpenCompanionWheel(FalloutFormKey companion, RuntimeNativeActorCombat? body, Action openInventory)
    {
        var world = _scripts.References!;
        if (_pluginStack.IsStandaloneFallout3 || AnotherMenuOpen || _speech is not { Error: null } speech || _conversation is not { } conversation ||
            !world.Get(companion).PlayerTeammate || world.IsDead(companion)) return false;
        try
        {
            var standing = CompanionStanding(companion);
            var awake = !world.IsUnconscious(companion);
            var stimpak = FalloutDefaultObjects.Read(_pluginStack, FalloutDefaultObject.Stimpak);
            var orders = Enum.GetValues<FalloutCompanionOrder>().ToDictionary(order => order, order => FalloutCompanionWheel.Topic(order, standing) is { } name ? CompanionTopic(name) : null);
            var possible = Enum.GetValues<FalloutCompanionOrder>().Where(order => order switch
            {
                FalloutCompanionOrder.Stimpak => stimpak is { } item && _inventory.Item(item) is { Count: > 0 } && CompanionHurt(companion),
                FalloutCompanionOrder.BackUp => body?.CanMakeRoom == true,
                FalloutCompanionOrder.Inventory => true,
                FalloutCompanionOrder.Talk => awake && FalloutDialogueSpeaker.AllowsPlayerDialogue(_pluginStack, world.Get(companion).Base, world.Get(companion).Templates),
                _ => awake && orders[order] is { } topic && speech.Answers(companion, topic),
            }).ToHashSet();
            OpenServiceMenu(close => new NativeOwnedCompanionWheelMenu(_pluginStack, standing, possible.Contains, Remark, Give, close));
            // A wheel that cannot be drawn must not come between the player and their companion.
            if (ServiceMenu is not null || ServiceMenuError is null)
            {
                GD.Print($"OPENNV_COMPANION_WHEEL reference={companion} {standing}");
                return true;
            }

            string Remark(FalloutCompanionOrder order) => order != FalloutCompanionOrder.Stimpak || stimpak is not { } item ? "" :
                FalloutRecordDisplayName.Read(_pluginStack.GetEffective(item)) + " (" + (_inventory.Item(item)?.Count ?? 0).ToString(CultureInfo.CurrentCulture) + ")";
            void Give(FalloutCompanionOrder order)
            {
                GD.Print($"OPENNV_COMPANION_ORDER reference={companion} order={order} topic={orders[order]}");
                try
                {
                    switch (order)
                    {
                        case FalloutCompanionOrder.Talk:
                            conversation.Request(companion, _pluginStack.RuntimeFormKey(0x14), null);
                            return;
                        case FalloutCompanionOrder.Inventory:
                            openInventory();
                            return;
                        case FalloutCompanionOrder.BackUp:
                            body?.MakeRoom(_player.GlobalPosition);
                            break;
                        case FalloutCompanionOrder.Stimpak:
                            if (stimpak is { } item) TreatCompanion(companion, item);
                            break;
                        default:
                            if (orders[order] is { } topic) speech.SayTo(companion, _pluginStack.RuntimeFormKey(0x14), topic);
                            return;
                    }
                    if (awake && CompanionTopic(FalloutCompanionWheel.Acknowledgement) is { } yes && speech.Answers(companion, yes)) speech.SayTo(companion, _pluginStack.RuntimeFormKey(0x14), yes);
                }
                catch (Exception error) when (error is InvalidDataException or NotSupportedException or InvalidOperationException or KeyNotFoundException)
                { GD.PushError($"OPENNV_COMPANION_ORDER_FAIL reference={companion} order={order}: {error.Message}"); }
            }
        }
        catch (Exception error) when (error is InvalidDataException or NotSupportedException or InvalidOperationException or KeyNotFoundException or FileNotFoundException)
        { GD.PushError($"OPENNV_COMPANION_WHEEL_FAIL reference={companion}: {error.Message}"); }
        return false;
    }

    private FalloutFormKey? CompanionTopic(string name) => _pluginStack.EffectiveRecords("DIAL").FirstOrDefault(record =>
        record.ReadSubrecords().FirstOrDefault(field => field.Signature == "EDID").Data is { IsEmpty: false } id && FalloutDialogueTopic.Text(id.Span).Equals(name, StringComparison.OrdinalIgnoreCase))?.FormKey;

    private FalloutCompanionStanding CompanionStanding(FalloutFormKey companion)
    {
        var instance = _scripts.References!.Get(companion);
        return FalloutCompanionStanding.Read(name => instance.Script?.Declarations.TryGetValue(name, out var variable) == true ? instance.Read(variable.Index) : null);
    }

    private bool CompanionHurt(FalloutFormKey companion) => _scripts.References!.Health(companion).Damage < 0 ||
        _scripts.References.Get(companion).Injury?.LimbDamage is { } limbs && limbs.Values.Any(damage => damage != 0);

    // One of the player's own, given with the player's hands.
    private void TreatCompanion(FalloutFormKey companion, FalloutFormKey stimpak)
    {
        if (_inventory.Item(stimpak) is not { Count: > 0 }) return;
        var heal = PrepareReceivedEffects(companion, _pluginStack.RuntimeFormKey(0x14), FalloutIngestible.ReadAny(_pluginStack, stimpak));
        _inventory.Remove(stimpak, 1, silent: false);
        heal();
    }
}
