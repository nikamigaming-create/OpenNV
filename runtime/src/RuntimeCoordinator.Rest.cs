using System.Globalization;
using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.Presentation.Ui;
using OpenNV.Runtime.World.Actors;

namespace OpenNV.Runtime;

// Sleeping in a bed and waiting on one's feet.
public partial class RuntimeCoordinator
{
    // The mark of a place, or of a whole land, where nobody can wait.
    private const uint NoWaitingFlag = 0x00080000;
    private bool _nativeSleeping;
    private int _nativeSleepHours;

    private void OpenNativeWait() => OpenNativeRest(null);

    // Whoever sleeps rough, by a perk or at a fire, has no bed and sleeps all the same.
    private void OpenNativeRest(FalloutFormKey? bed, bool rough = false)
    {
        if (_nativeOpeningStageDriver is not { } driver || _nativeGameTime is not { } clock || _nativePlayer is not { } player || _nativeDoorLoading ||
            driver.AnotherMenuOpen || GetTree().Paused || player.FurnitureActive) return;
        var sleep = bed is not null || rough;
        if (NativeRestRefusal(bed, sleep) is { } refusal)
        {
            _nativeInventory.Notifications.Publish([new(FalloutHudEventKind.ExecutableNotice, bed ?? NativePlayerReference, 0, Text: refusal)]);
            GD.Print($"OPENNV_REST_REFUSED bed={bed} reason={refusal}");
            return;
        }
        NativeOwnedSleepWaitMenu menu = null!;
        var start = clock.DaysPassed;
        driver.OpenServiceMenu(close => menu = new(_nativePluginStack!, sleep, NativeRestTime, () => PassNativeHour(sleep), slept =>
        {
            _nativeSleeping = false;
            _nativeSleepHours = 0;
            if (sleep && slept) driver.WakeRested();
            GD.Print($"OPENNV_REST sleep={sleep} finished={slept} days={clock.DaysPassed - start:f3}");
            if (clock.DaysPassed != start) Callable.From(SaveNativeInteraction).CallDeferred();
        }, close)
        {
            // Nobody waits themselves to death.
            Refusal = hours => driver.Outlives(hours, sleep) ? null : FalloutGameSettingStrings.Read(_nativePluginStack!, sleep ? "sNoSleepTakingHealthDamage" : "sNoWaitTakingHealthDamage")
        });
        // The script of the bed asks each frame whether the player sleeps.
        _nativeRestMenu = menu;
    }

    private NativeOwnedSleepWaitMenu? _nativeRestMenu;
    private bool NativeSleeping => _nativeSleeping;
    private int NativeSleepHours => _nativeRestMenu is { Counting: true } menu && IsInstanceValid(menu) && _nativeSleeping ? menu.Hours : _nativeSleepHours;

    private bool PassNativeHour(bool sleep)
    {
        var driver = _nativeOpeningStageDriver!;
        var clock = _nativeGameTime!;
        _nativeSleeping = sleep;
        clock.AdvanceFastTravel(1);
        driver.PassHour(3600 / Math.Max(1, clock.TimeScale), sleep);
        return driver.Vitals.HitPoints > 0 && !_nativeReferences!.PlayerInCombat();
    }

    // A script that sends the player to sleep for so long asks for no menu.
    private void SleepNativeByScript(int hours)
    {
        _nativeSleeping = true;
        _nativeSleepHours = Math.Clamp(hours, 0, 24 * 7);
        Callable.From(() =>
        {
            while (_nativeSleeping && _nativeSleepHours > 0)
            {
                if (!PassNativeHour(true)) break;
                _nativeSleepHours--;
            }
            if (_nativeSleeping && _nativeSleepHours == 0) _nativeOpeningStageDriver?.WakeRested();
            _nativeSleeping = false;
            _nativeSleepHours = 0;
        }).CallDeferred();
    }

    private void WakeNativePlayer()
    {
        _nativeSleeping = false;
        _nativeSleepHours = 0;
        if (_nativeRestMenu is { Counting: true } menu && IsInstanceValid(menu) && _nativeOpeningStageDriver?.ServiceMenu == menu) menu.End(false);
    }

    private string? NativeRestRefusal(FalloutFormKey? bed, bool sleep)
    {
        var world = _nativeReferences!;
        var player = _nativePlayer!;
        if (_nativeOpeningStageDriver!.Vitals.HitPoints <= 0) return "sNoWaitTakingHealthDamage";
        if (bed is { } place && !world.PlayerMayUse(place)) return "sNoSleepInOwnedBed";
        if (world.PlayerInCombat() || NativeFoesNear()) return sleep ? "sNoSleepHostileActorsNear" : "sNoWaitHostilActorsNear";
        if (!sleep && player.Activity.Swimming) return "sNoWaitUnderWater";
        if (!sleep && !player.IsOnFloor() && !player.HexWorldView) return "sNoWaitInAir";
        var cell = _nativeActiveCell!.Cell;
        var land = _nativePluginStack!.GetEffective(cell.Worldspace ?? cell.FormKey);
        // A script can forbid waiting, but nobody is kept from a bed.
        return (land.Flags & NoWaitingFlag) != 0 || !sleep && !_nativeOpeningStageDriver.FastTravel.State.CanWait ? "sNoWaitInCell" : null;
    }

    // Somebody close by who is after the player, or who would be and has just noticed them. Whoever sleeps or looks the other way troubles nobody.
    private bool NativeFoesNear()
    {
        var world = _nativeReferences!;
        var player = _nativePlayer!;
        var self = NativePlayerReference;
        var reach = _nativePluginStack!.NumericSettings.Float(_nativeActiveCell!.Cell.Worldspace is null ? "fHostileActorInteriorDistance" : "fHostileActorExteriorDistance") * player.UnitsToMeters;
        bool Near(FalloutFormKey who) => _nativeReferencePresentation?.Nodes.GetValueOrDefault(who) is { } body && IsInstanceValid(body) && body.GlobalPosition.DistanceTo(player.GlobalPosition) <= reach;
        return RuntimeNativeActorCombat.PlayerMeleeTargets(player).Any(foe => !foe.Dead && foe.FightsPlayer && Near(foe.Who)) ||
            RuntimeNativeActorCombat.Onlookers(self).Any(foe => !world.Get(foe.Who).PlayerTeammate && Near(foe.Who) && world.WouldAttack(foe.Who, self));
    }

    private string NativeRestTime()
    {
        var clock = _nativeGameTime!;
        var time = clock.ScheduleTime();
        var hour = (int)time.Hour;
        var minute = (int)((time.Hour - hour) * 60);
        string Text(string setting) => FalloutGameSettingStrings.Read(_nativePluginStack!, setting);
        var day = Text(new[] { "sDaySunday", "sDayMonday", "sDayTuesday", "sDayWednesday", "sDayThursday", "sDayFriday", "sDaySaturday" }[time.Weekday]);
        return string.Format(CultureInfo.InvariantCulture, "{0}, {1}.{2}.{3:00}, {4}:{5:00} {6}", day, time.Month + 1, time.Date, clock.Year % 100,
            hour % 12 == 0 ? 12 : hour % 12, minute, Text(hour < 12 ? "sAMTime" : "sPMTime"));
    }
}
