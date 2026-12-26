using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Fallout1.Native;
using OpenNV.Runtime.Campaigns.Fallout2.Native;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Tools;

/// <summary>
/// Continues a copy of a saved classic campaign and opens every player menu through ordinary key presses,
/// then the trade screen and the closing slides that this save's own history selects.
/// Arguments: install, New Vegas data or "-", campaign, save, private output directory or "-".
/// </summary>
public sealed partial class ClassicMenuAudit : Node
{
    public override async void _Ready()
    {
        var temporary = Path.Combine(Path.GetTempPath(), "opennv-classic-menus-" + Guid.NewGuid().ToString("N"));
        try
        {
            var args = OS.GetCmdlineUserArgs();
            if (args.Length != 5) throw new ArgumentException("Provide install, New Vegas Data or -, campaign, save and private output directory or -.");
            Directory.CreateDirectory(temporary);
            var save = Path.Combine(temporary, "campaign.json");
            File.Copy(args[3], save);
            IFalloutClassicOwnedSource source = args[2] == "fallout-2" ? Fo2NativeOwnedSource.LoadInstall(args[0]) : Fallout1OwnedContentSource.LoadInstall(args[0]);
            var browser = new ClassicWorldBrowser { ShowsFilms = false };
            AddChild(browser);
            browser.Configure(source, save, args[1] == "-" ? null : args[1], args[2]);
            async Task Settle(int frames = 6)
            {
                for (var frame = 0; frame < frames; frame++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
            }
            void Press(Key key)
            {
                foreach (var pressed in new[] { true, false })
                    GetViewport().PushInput(new InputEventKey { Keycode = key, PhysicalKeycode = key, Pressed = pressed }, true);
            }
            var shots = 0;
            async Task Shoot(string name)
            {
                await Settle();
                if (args[4] == "-" || DisplayServer.GetName() == "headless") return;
                await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
                Directory.CreateDirectory(args[4]);
                using var image = GetViewport().GetTexture().GetImage();
                if (image.SaveJpg(Path.Combine(args[4], $"{args[2]}-{++shots:00}-{name}.jpg"), .8f) != Error.Ok) throw new IOException("Menu capture failed.");
            }
            ClassicChoiceScreen? List() => FindChildren("*", "", true, false).OfType<ClassicChoiceScreen>().SingleOrDefault(row => !row.IsQueuedForDeletion());
            await Settle();
            // With a screen the last campaign opens by itself; without one it waits for Continue.
            if (browser.PlayerController is null)
            {
                var resume = FindChild("ClassicContinue", true, false) as Button ?? throw new InvalidOperationException("Continue is absent.");
                if (resume.Disabled) throw new InvalidOperationException("The save cannot be continued.");
                resume.EmitSignal(BaseButton.SignalName.Pressed);
            }
            await Settle(30);
            var controller = browser.PlayerController ?? throw new InvalidOperationException("The saved campaign did not open.");
            var player = controller.Player;
            await Shoot("world");
            foreach (var (key, name) in new[] { (Key.K, "skills"), (Key.U, "items"), (Key.P, "pipboy"), (Key.L, "improve"), (Key.Z, "rest") })
            {
                Press(key);
                await Shoot(name);
                if (List() is null) throw new InvalidOperationException($"The {name} list did not open.");
                Press(Key.Escape);
                await Settle();
                if (List() is not null || GetTree().Paused) throw new InvalidOperationException($"The {name} list did not close.");
            }
            // Pip-Boy, first line: the quest list.
            Press(Key.P);
            await Settle();
            Press(Key.Enter);
            await Shoot("quests");
            if (List() is null) throw new InvalidOperationException("The quest list did not follow the Pip-Boy.");
            while (List() is not null)
            {
                Press(Key.Escape);
                await Settle();
            }
            // Resting an hour through the list moves the campaign clock by that hour.
            var before = player.Doors.CurrentGameTime ?? 0;
            Press(Key.Z);
            await Settle();
            Press(Key.Key3);
            await Settle();
            var passed = (player.Doors.CurrentGameTime ?? 0) - before;
            if (passed < 36000) throw new InvalidOperationException($"An hour's rest passed {passed} ticks.");
            Press(Key.Escape);
            await Settle();
            if (List() is not null) Press(Key.Escape);
            await Settle();
            var art = new ClassicArtCache(path => source.Read(path, out _));
            if (player.Level.Objects.TopLevelObjects.FirstOrDefault(row => row.Prototype.ObjectType == 1 && player.Combat.IsLivingTarget(row.Serial) && player.Inventory.Pockets(row.Serial).Count > 0) is { } trader)
            {
                var trade = ClassicTradeScreen.Open(this, art, player, trader.Serial);
                await Shoot("trade");
                Press(Key.Escape);
                await Settle();
                if (IsInstanceValid(trade) && !trade.IsQueuedForDeletion()) throw new InvalidOperationException("The trade screen did not close.");
            }
            var slides = ClassicEndings.Choose(player);
            var finished = false;
            _ = ClassicEndingScreen.Open(this, art, player, slides, () => finished = true);
            for (var index = 0; index < slides.Length; index++)
            {
                await Shoot("ending-" + slides[index].Picture);
                Press(Key.Space);
            }
            await Settle();
            if (!finished || slides.Length < 2) throw new InvalidOperationException("The closing slides did not run to their end.");
            GD.Print($"OPENNV_CLASSIC_MENUS_PASS campaign={args[2]} map={player.MapPath} lists=6 slides={slides.Length} journey=false");
            GetTree().Quit();
        }
        catch (Exception error)
        {
            GD.PushError(error.ToString());
            GetTree().Quit(1);
        }
        finally
        {
            if (Directory.Exists(temporary)) Directory.Delete(temporary, true);
        }
    }
}
