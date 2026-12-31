using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.Bots;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.Presentation.Ui;

public partial class NativeRenderedMenuAudit
{
    // The player's own level-up menu, with a level that brings a perk, gone through by nothing but the buttons it offers.
    private async Task LevelUpMenu(string root)
    {
        RuntimeLiveContentSource.Configure(root, RuntimeLiveContentSource.FalloutNewVegasGame);
        NativeOwnedLevelUpMenu? menu = null;
        try
        {
            using var records = FalloutPluginStack.Load(RuntimeLiveContentSource.Current!.PluginSources);
            var rules = FalloutLevelUpRules.Read(records, FalloutLevelUpSkillRate.NewVegas);
            var skills = FalloutNativeTagSkillResolver.ResolveSkills(records).Select(skill => new FalloutLevelUpSkillPresentation(
                FalloutPlayerSkills.SkillActorValue(FalloutPlayerSkills.SkillName(records, skill)), skill, "", null)).ToArray();
            var perks = records.EffectiveRecords("PERK").Select(record => FalloutLevelUpPerkSource.Read(records, record.FormKey))
                .Where(perk => !perk.Trait && perk.Playable && !perk.Hidden && perk.MinimumLevel is > 0 and <= 2).ToArray();
            var values = skills.ToDictionary(skill => skill.ActorValue, _ => 15f);
            var taken = new Dictionary<FalloutFormKey, int>();
            var hash = new string('0', 64);
            var player = records.RuntimeFormKey(7);
            const int budget = 11;
            var completed = false;
            Exception? failed = null;
            var session = new FalloutLevelUpMenuSession(new(player, hash, player, hash, FalloutLevelUpSkillRate.NewVegas, hash), 1,
                rules.LevelsPerPerk, budget, rules, new(skills.Select(skill => skill.ActorValue).ToArray(), skill => values[skill],
                    (skill, value) => values[skill] = value, skill => (int)values[skill], _ => false, requested => requested,
                    perks.Select(perk => new FalloutLevelUpPerkChoice(perk.Form, perk.SourceSha256, perk.MaximumRank)).ToArray(),
                    _ => true, perk => taken.GetValueOrDefault(perk), (perk, rank) => taken[perk] = rank), () => { });
            menu = new(records, session, skills, perks, () => completed = true, error => failed = error);
            AddChild(menu);
            var bot = new ReactiveCampaignBot();
            bot.Start();
            for (var sample = 1; !completed; sample++)
            {
                await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
                if (failed is not null || menu.Error is not null) throw new InvalidDataException("The level-up menu failed: " + menu.Error, failed);
                var buttons = menu.GetChildren().OfType<BaseButton>().Where(button => button.IsVisibleInTree() && !button.Disabled &&
                    button.HasMeta("opennv_source_choice_kind")).ToDictionary(button => button.Name.ToString());
                var choices = ReactiveCampaignBot.SourceMenuChoices(buttons.Select(pair => new BotCampaignControl(pair.Key, pair.Key, pair.Key,
                    pair.Value.GetMeta("opennv_source_choice_kind").AsString(), pair.Value.GetMeta("opennv_source_choice_id").AsString(),
                    pair.Value.GetMeta("opennv_source_choice_menu").AsString(), pair.Value.GetMeta("opennv_source_choice_goodbye").AsBool())).ToArray()).ToArray();
                var press = bot.Tick(new(new("build", "source", "flat", "player"), sample, "cell", 1, false, true, true, false, false, [], choices),
                    new(false, "idle", null, null), .2f);
                if (press.Path is { } name) buttons[name].EmitSignal(BaseButton.SignalName.Pressed);
                else if (!completed && sample > 100) throw new InvalidDataException($"The menu offers no way on from its {session.Page} page.");
            }
            if (values.Values.Sum() != skills.Length * 15 + budget || taken.Count != 1)
                throw new InvalidDataException("The level did not bring its points and its perk.");
            GD.Print($"OPENNV_LEVEL_UP_MENU_PASS points={budget} perks={taken.Count} offeredButtonsOnly=true");
        }
        finally
        {
            menu?.Free();
            RuntimeLiveContentSource.Clear();
        }
    }
}
