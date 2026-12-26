using Godot;
using OpenNV.Runtime.Campaigns.Tactics.Play;

namespace OpenNV.Runtime.Campaigns.Tactics.Screens;

/// <summary>The skills somebody uses on something, and how good whoever is chosen is at each. The mission goes on behind it.</summary>
internal sealed partial class TacticsSkilldex : TacticsPane
{
    private const float FirstSkill = 87, Step = 38;
    // In the order in which they stand there, by the names the keys have for them.
    private static readonly (string Name, TacticsSkill Skill)[] Skills =
    [
        ("sneak", TacticsSkill.Sneak), ("lockpick", TacticsSkill.Lockpick), ("steal", TacticsSkill.Steal), ("traps", TacticsSkill.Traps),
        ("firstAid", TacticsSkill.FirstAid), ("doctor", TacticsSkill.Doctor), ("science", TacticsSkill.Science), ("repair", TacticsSkill.Repair),
    ];

    private readonly TacticsWheels[] _wheels = new TacticsWheels[Skills.Length];

    /// <param name="use">Uses a skill, by its name.</param>
    internal TacticsSkilldex(TacticsPieces pieces, Action<string> use, Action done) : base(pieces, "back/Skilldex", 600, 0, done)
    {
        Put(new TacticsLine(pieces.Art.Type(TacticsFace.Large), new(24, 32, 152, 28), TacticsInks.Plate, HorizontalAlignment.Center) { Text = pieces.Text("skilldex") });
        for (var number = 0; number < Skills.Length; number++)
        {
            var (name, top) = (Skills[number].Name, FirstSkill + Step * number);
            var label = new TacticsLabel(pieces.Art.Type(TacticsFace.Lite), pieces.Text("skill", "name_" + name), new(44, 10), TacticsInks.Name, Centred: true);
            Put(pieces.Button("Skill", 17, top, "Skill", () => use(name), label)).Help = TacticsPieces.Filled(pieces.Help("useskill"), pieces.Text("skill", "name_" + name), number + 1);
            _wheels[number] = Put(new TacticsWheels(pieces.Art, "spin_large", new(114, top + 5), 3, 15));
        }
        Put(pieces.Knob("med", 17, 434, pieces.Text("genericGui_close"), done));
    }

    internal void Advance(TacticsSoldier? soldier)
    {
        for (var number = 0; number < Skills.Length; number++) _wheels[number].Show(soldier?.Sheet.Skill(Skills[number].Skill) ?? 0);
    }
}
