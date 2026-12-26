using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime.Tools;

// The same player without a headset: every weapon there is, drawn, struck or fired, loaded and put away, by ordinary keys.
public sealed partial class NativeGunHandsAudit
{
    private async Task Flat(FalloutPluginStack records, string[] share, HashSet<string>? only, RuntimeConfiguration config)
    {
        var keys = config.Player.DesktopInput;
        var refused = new List<string>();
        var done = 0;
        var weapons = records.EffectiveRecords("WEAP").Where(record => !record.IsDeleted).Select(record => (Name: Text(record, "EDID"), record.FormKey)).Where(row => only?.Contains(row.Name) != false)
            .Select(row =>
            {
                try
                {
                    return (row.Name, Weapon: FalloutWeaponPresentation.Read(records, row.FormKey));
                }
                catch (Exception error) when (error is InvalidDataException or NotSupportedException)
                {
                    return (row.Name, Weapon: null!);
                }
            })
            .Where(row => row.Weapon is { Embedded: false, Model.ModelPath: not null })
            .DistinctBy(row => (row.Weapon.Model!.ModelPath, row.Weapon.AnimationGroup, row.Weapon.ReloadAnimation, row.Weapon.AttackAnimation, row.Weapon.Automatic)).OrderBy(row => row.Name, StringComparer.Ordinal)
            .Where((_, index) => index % int.Parse(share[1]) == int.Parse(share[0])).ToArray();
        Require(weapons.Length > 0, "No such weapon.");
        // This room has no world a mine could stay in. That it leaves the hand is what is asked here.
        var laid = 0u;
        _player.PrepareMineDeployment = shot =>
        {
            RuntimeNativePlacedMine.RequireSource(shot.Projectile);
            RuntimeNativeDynamicMines.Build(shot.Projectile, RuntimeLiveContentSource.Current!, config.World.GameUnitsToMeters).Free();
        };
        _player.DeployMine = (_, _, _, _) => ++laid;
        void Key(string action, bool pressed)
        {
            using var input = new InputEventAction { Action = action, Pressed = pressed };
            Godot.Input.ParseInputEvent(input);
        }
        async Task Tap(string action, int frames)
        {
            Key(action, true);
            await Frames(frames);
            Key(action, false);
            await Frames(2);
        }
        // Whatever went wrong is written on the player.
        string Wrong()
        {
            var state = _player.HandState;
            string Part(string name) => state.Split(name + "=")[1].Split(new[] { " refused=", " prepared=", " trigger=" }, StringSplitOptions.None)[0].Trim();
            return (Part("shown") + " " + Part("refused") + " " + Part("prepared")).Trim();
        }
        bool Busy() => !_player.HandState.Contains("action= ", StringComparison.Ordinal);
        foreach (var (name, weapon) in weapons)
        {
            var at = "equipping";
            try
            {
                if (_bag.Item(weapon.Form) is null) _bag.Add(records, weapon.Form, 3, 1, true);
                foreach (var kind in weapon.Ammunition.Distinct().Take(2)) _bag.Add(records, kind, Math.Max(weapon.ClipSize, 1) * 3, 1, true);
                _bag.Equip(records, weapon.Form);
                await Frames(8);
                Require(Wrong() == "", Wrong());
                async Task Rest(string what)
                {
                    at = what;
                    for (var frame = 0; frame < 900 && Busy() && Wrong() == ""; frame++) await Frames(1);
                    Require(Wrong() == "", Wrong());
                    Require(!Busy(), "It never ends.");
                }
                await Rest("drawing");
                if (!_player.CaptureWeaponHandling()!.Drawn)
                {
                    await Tap(keys.Reload.Action, 3);
                    await Rest("drawing");
                    Require(_player.CaptureWeaponHandling()!.Drawn, "It is not drawn.");
                }
                await Tap(keys.Reload.Action, 3);
                await Rest("loading");
                await Tap(keys.Fire.Action, 4);
                await Rest("attacking");
                await Tap(keys.Fire.Action, 40);
                await Rest("attacking hard");
                await Frames(10);
                Require(Wrong() == "", Wrong());
                if (weapon.IsMine)
                {
                    Require(laid > 0, "No mine left the hand.");
                    laid = 0;
                }
                done++;
            }
            catch (Exception error) when (error is InvalidOperationException or InvalidDataException or NotSupportedException or FileNotFoundException)
            {
                refused.Add($"{name} {at}: {error.Message}");
                GD.Print($"  FAILED {name} {at}: {error.Message}");
                Key(keys.Fire.Action, false);
                Key(keys.Reload.Action, false);
                await Frames(3);
            }
        }
        GD.Print($"OPENNV_WEAPONS_IN_HAND_{(refused.Count == 0 ? "PASS" : "FAIL")} share={share[0]}/{share[1]} worked={done} of={weapons.Length}" + string.Concat(refused.Select(row => "\n  " + row)));
        GetTree().Quit(refused.Count == 0 ? 0 : 1);
    }
}
