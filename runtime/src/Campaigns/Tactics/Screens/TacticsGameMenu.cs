using Godot;

namespace OpenNV.Runtime.Campaigns.Tactics.Screens;

/// <summary>The menu within a mission.</summary>
internal sealed partial class TacticsGameMenu : TacticsPane
{
    private const float Step = 56;

    /// <param name="perform">Does what a line asks for, by the name the keys have for it.</param>
    internal TacticsGameMenu(TacticsPieces pieces, Action<string> perform, Action done) : base(pieces, "back/Menu", 242, 28, done)
    {
        Put(new TacticsLine(pieces.Art.Type(TacticsFace.Large), new(82, 16, 152, 28), TacticsInks.Plate, HorizontalAlignment.Center) { Text = pieces.Text("mainMenu_menu") });
        var top = 62f;
        foreach (var (word, pressed) in new (string, Action)[]
        {
            ("gameMenu_keysHelp", () => perform("help")), ("gameMenu_saveGame", () => perform("save")), ("gameMenu_loadGame", () => perform("load")),
            ("gameMenu_options", () => perform("options")), ("gameMenu_exit", () => perform("leave")), ("gameMenu_done", done),
        })
        {
            Put(pieces.BigKnob(38, top, pieces.Text(word), pressed));
            top += Step;
        }
    }
}
