using Godot;
using OpenNV.Runtime.Presentation.Rendering;
using OpenNV.Runtime.Presentation.Ui;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime.Tools;

// Puts both field consoles through their paces without a game: at rest, at work, and every key pressed in turn.
// Arguments: <output folder> [panel width in dots] [capital sheet metal .dds] [mojave sheet metal .dds]
public sealed partial class FieldConsoleAudit : Node
{
    public override async void _Ready()
    {
        var arguments = OS.GetCmdlineUserArgs();
        var folder = arguments[0];
        var width = arguments.Length > 1 ? int.Parse(arguments[1], System.Globalization.CultureInfo.InvariantCulture) : 1920;
        try
        {
            foreach (var amber in new[] { false, true })
            {
                var name = amber ? "mojave" : "capital";
                var sheet = arguments.Length > 3 ? new TacticalMetal(NativeDdsTexture.Load(System.IO.File.ReadAllBytes(arguments[amber ? 3 : 2]), arguments[amber ? 3 : 2]), amber ? new Rect2(.03f, .06f, .38f, .88f) : new Rect2(.53f, .04f, .38f, .92f)) : null;
                var console = new NativeTacticalHardware(amber, sheet);
                AddChild(console);
                console.Fill(width);
                foreach (var page in new[] { console.MainScreen, console.WeaponScreen })
                    page.AddChild(new Label { Text = page == console.MainScreen ? "\nGoodsprings\nFind the men who shot you." : "9mm Pistol", Modulate = amber ? new Color("f3b850") : new Color("84ef50"), Position = new(12, 4) }.Also(label => label.AddThemeFontSizeOverride("font_size", 15)));
                var all = Enum.GetValues<TacticalAction>().Where(action => action != TacticalAction.Grid).ToHashSet();
                var rest = new TacticalReadings(200, 1, 80, 0, 0, false);
                console.Show(rest, all);
                console.Paint();
                await Wait(1.6);
                await Keep(console, folder, name + "-rest");
                console.Show(new(68, .45f, 36, 420, 1.2f, true), all);
                console.Press(TacticalAction.Vats, null);
                await Wait(1.8);
                await Keep(console, folder, name + "-work");
                foreach (var action in all)
                {
                    console.Press(action, action);
                    await Wait(.09);
                    if (action is TacticalAction.Use or TacticalAction.Vats or TacticalAction.Eye) await Keep(console, folder, $"{name}-press-{action}");
                    console.Press(null, null);
                    await Wait(.05);
                }
                await Wait(1.2);
                var found = new Dictionary<TacticalAction, int>();
                var solid = 0;
                for (var y = 0; y < 22; ++y) for (var x = 0; x < 128; ++x)
                {
                    var at = new Vector2((x + .5f) / 128, (y + .5f) / 22);
                    if (console.Solid(at)) ++solid;
                    if (console.Under(at) is { } hit) found[hit] = found.GetValueOrDefault(hit) + 1;
                }
                GD.Print($"OPENNV_FIELD_CONSOLE {name} resting={!console.IsProcessing()} solid={solid * 100 / (22 * 128)}% parts={string.Join(' ', all.Select(action => $"{action}:{found.GetValueOrDefault(action)}"))}");
                if (console.IsProcessing() || solid > 22 * 128 * .97f) throw new InvalidOperationException($"{name} never comes to rest, or has no skyline.");
                foreach (var action in all) if (found.GetValueOrDefault(action) < 6) throw new InvalidOperationException($"{name}: {action} is too small to hit.");
                console.QueueFree();
            }
            GD.Print("OPENNV_FIELD_CONSOLE_PASS");
            GetTree().Quit(0);
        }
        catch (Exception error)
        {
            GD.PushError($"OPENNV_FIELD_CONSOLE_FAIL {error}");
            GetTree().Quit(1);
        }
    }

    private async Task Wait(double seconds) => await ToSignal(GetTree().CreateTimer(seconds), SceneTreeTimer.SignalName.Timeout);

    private async Task Keep(NativeTacticalHardware console, string folder, string name)
    {
        await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
        var error = console.GetTexture().GetImage().SavePng(System.IO.Path.Combine(folder, name + ".png"));
        if (error != Error.Ok) throw new IOException($"{name}: {error}");
    }
}

file static class LabelSetting
{
    internal static Label Also(this Label label, Action<Label> set)
    {
        set(label);
        return label;
    }
}
