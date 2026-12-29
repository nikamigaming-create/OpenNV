using OpenNV.Runtime.Gameplay.Bots;
using System.Numerics;
using System.Text.Json;

internal static class CampaignBotContracts
{
    private static readonly BotSkillBinding Binding = new("build", "source", "flat", "player");
    private static readonly BotCampaignSkill Idle = new(false, "idle", null, null);
    private static BotCampaignObservation State(long sample = 1, long progress = 1) =>
        new(Binding, sample, "cell-a", progress, false, false, false, false, false,
            [new("quest:10:0:cell-a", "quest", 10, "target", "door-a", "interact", 100)], []);

    internal static void Run()
    {
        SourceGoalSelection();
        SourceMenus();
        RecipeMenus();
        ObjectiveRecipes();
        ActiveSkillMenus();
        WrittenCheckpoint();
        StartupAndSafety();
        AttemptOwnedSkills();
        LooksAfterThePlayer();
        Console.WriteLine("Campaign bot: source goal/portal selection, no fake primitive completion, offered paused menus during owned skills, bounded recipe/quantity input, bounded modal waits, real save receipts, startup, binding/fault/stale/missing-objective refusal PASS.");
    }

    private static void LooksAfterThePlayer()
    {
        var walking = new BotCampaignSkill(true, "approaching", null, null);
        var firing = new BotCampaignSkill(true, "combat-awaiting-shot", null, null);
        BotPocketNeed gun = new("pistol", 0), medicine = new("stimpak", 2);
        BotCampaignChoice Page(string page) => new(page, "page-" + page, "", "inventory-page", "");
        BotCampaignChoice Row(string item) => new(item + ":variant:0", "row-" + item, "", "inventory-item", "bag");
        var sample = 1L;
        var bot = new ReactiveCampaignBot();
        BotCampaignCommand Step(BotPocketNeed? need, BotCampaignSkill skill, params BotCampaignChoice[] open) =>
            bot.Tick(State(++sample) with { Need = need, Pockets = open, Paused = open.Length != 0 }, skill, .2f);
        bot.Start();
        Require(bot.Tick(State(), Idle, .2f).Reference == "door-a", "The player had no errand to be called away from.");

        Require(Step(gun, firing).Kind == BotCampaignCommandKind.None, "The Pip-Boy came out while a shot was in the air.");
        Require(Step(gun, walking).Kind == BotCampaignCommandKind.OpenPockets, "The player kept an empty gun in hand with a loaded one in the bag.");
        Require(Step(gun, walking, Page("0"), Page("2"), Row("spear"), Row("pistol")).Path == "row-pistol", "The loaded gun was not picked from the list.");
        Require(Step(null, walking, Page("0"), Page("2"), Row("pistol")).Kind == BotCampaignCommandKind.ClosePockets, "The Pip-Boy was left open.");
        Require(Step(null, walking).Kind == BotCampaignCommandKind.None && bot.Active && bot.Phase == "executing-skill", "The errand was lost over a change of guns.");

        for (var wait = 0f; wait < BotPockets.RestSeconds; wait += .2f) _ = Step(null, walking);
        Require(Step(medicine, walking).Kind == BotCampaignCommandKind.OpenPockets, "A badly hurt player with medicine did not reach for it.");
        Require(Step(medicine, walking, Page("0"), Page("2"), Row("pistol")).Path == "page-2", "The player did not turn to the page with the medicine.");
        Require(Step(medicine, walking, Page("0"), Page("2"), Row("stimpak")).Path == "row-stimpak", "The medicine was not taken.");
        Require(Step(medicine, walking, Page("0"), Page("2"), Row("stimpak")).Kind == BotCampaignCommandKind.ClosePockets, "More than one was taken without looking how it helped.");

        void Rest()
        {
            for (var wait = 0f; wait < BotPockets.RestSeconds; wait += .2f) _ = Step(null, walking);
        }
        BotCampaignChoice further = new("scrollbar_vert_down", "further", "", "list-further", "");
        Rest();
        Require(Step(medicine, walking).Kind == BotCampaignCommandKind.OpenPockets &&
            Step(medicine, walking, Page("0"), Page("2"), Row("stimpak"), further).Path == "row-stimpak" &&
            Step(gun, walking, Page("0"), Page("2"), Row("stimpak"), further).Path == "page-0",
            "The Pip-Boy went away between tending a wound and changing an empty gun.");
        Require(Step(gun, walking, Page("0"), Page("2"), Row("spear"), Row("razor"), further).Path == "further" &&
            Step(gun, walking, Page("0"), Page("2"), Row("razor"), Row("pistol"), further).Path == "row-pistol",
            "A gun below the frame of the list was never found.");
        Require(Step(null, walking, Page("0"), Page("2"), Row("razor"), Row("pistol"), further).Kind == BotCampaignCommandKind.ClosePockets,
            "The Pip-Boy was left open after the second thing.");
        Rest();
        Require(Step(gun, walking).Kind == BotCampaignCommandKind.OpenPockets &&
            Step(gun, walking, Page("0"), Row("spear"), further).Path == "page-0" &&
            Step(gun, walking, Page("0"), Row("spear"), further).Kind == BotCampaignCommandKind.ClosePockets,
            "The list was scrolled past its end.");
        Rest();

        var openings = 0;
        for (var tick = 0; tick < 400; tick++)
            if (Step(medicine, walking).Kind == BotCampaignCommandKind.OpenPockets) openings++;
        Require(openings == BotPockets.MaximumOpenings, "Something that does not help was taken out for ever.");
    }

    private static void ObjectiveRecipes()
    {
        const string owner = "RecipeMenu:source-category:instance";
        BotCampaignControl[] controls =
        [
            new("wrong-accept", "Craft", "accept", "recipe-accept", "source:meat", owner, SourceNames: ["Grilled Meat"]),
            new("wrong-row", "Grilled Meat (3)", "row", "recipe-row", "source:meat", owner, SourceNames: ["Grilled Meat"]),
            new("wanted-row", "Arbitrary rendered label (2)", "row", "recipe-row", "source:remedy", owner,
                SourceNames: ["Remedy recipe", "Healing Powder"]),
            new("close", "Close", "close", "recipe-back", "close", owner, true)
        ];
        var menu = State(2) with
        {
            Paused = true,
            ModalInput = true,
            Goals = [],
            Choices = ReactiveCampaignBot.SourceMenuChoices(controls).ToArray()
        };
        ReactiveCampaignBot Begin(string? objective)
        {
            var bot = new ReactiveCampaignBot();
            bot.Start();
            var start = State();
            Require(bot.Tick(start with { Goals = [start.Goals[0] with { ObjectiveText = objective }] }, Idle, .2f).Reference == "door-a",
                "Recipe objective fixture did not begin an ordinary source action.");
            return bot;
        }
        var named = Begin("Use the station to make HEALING POWDER.");
        Require(named.Tick(menu, Idle, .2f).Path == "wanted-row",
            "A source-named recipe was displaced by the first/default craftable recipe or its decorated label.");
        var selected = Begin("Make Healing Powder.");
        Require(selected.Tick(menu with
        {
            Choices = [.. menu.Choices.Where(choice => choice.Kind != "recipe-accept"),
            new("source:remedy", "wanted-accept", "Craft", "recipe-accept", owner, SourceNames: ["Remedy recipe", "Healing Powder"])]
        }, Idle, .2f).Path == "wanted-accept",
            "Two controls for one matching source recipe became ambiguous or ignored the selected accept action.");
        var localized = Begin("Fabriquez la poudre de guérison.");
        Require(localized.Tick(menu with { Choices = [menu.Choices[2] with { SourceNames = ["Poudre de guérison"] }, menu.Choices[3]] }, Idle, .2f).Path == "wanted-row",
            "Recipe matching depended on English verbs or rendered captions instead of shared localized source names.");
        foreach (var objective in new string?[] { null, "Go to the station.", "Make Healing Powdered mixture.", "Make Unhealing Powder." })
        {
            var refused = Begin(objective);
            Require(refused.Tick(menu, Idle, .2f).Kind == BotCampaignCommandKind.None && !refused.Active &&
                refused.FailureKind == "bot-policy" && refused.Error!.Contains("manual recipe selection", StringComparison.Ordinal),
                "An unnamed or partial-word recipe intention silently crafted the default recipe.");
        }
        var ambiguous = Begin("Make Healing Powder.");
        Require(ambiguous.Tick(menu with
        {
            Choices = [.. menu.Choices,
            new("source:another-remedy", "another-row", "Different recipe", "recipe-row", owner, SourceNames: ["Healing Powder"])]
        }, Idle, .2f).Kind ==
            BotCampaignCommandKind.None && ambiguous.FailureKind == "bot-policy", "Two recipes naming the same output were guessed instead of refused.");
        var multiple = Begin("Make Healing Powder and Grilled Meat.");
        Require(multiple.Tick(menu, Idle, .2f).Kind == BotCampaignCommandKind.None && multiple.FailureKind == "bot-policy",
            "An objective naming several offered recipes selected one arbitrarily.");
    }

    private static void RecipeMenus()
    {
        const string owner = "RecipeMenu:source-category:instance";
        BotCampaignControl[] controls =
        [
            new("under", "Dialogue", "topic", "dialogue", "topic", "conversation"),
            new("row", "Other recipe", "row", "recipe-row", "source:other", owner),
            new("accept", "Localized action", "accept", "recipe-accept", "source:selected", owner),
            new("close", "Localized close", "close", "recipe-back", "close", owner, true)
        ];
        var recipe = State() with
        {
            Paused = true,
            ModalInput = true,
            Goals = [],
            Choices = ReactiveCampaignBot.SourceMenuChoices(controls).ToArray()
        };
        Require(recipe.Choices.Count == 3 && recipe.Choices.All(choice => choice.Menu == owner),
            "Recipe observation lost source identities or admitted underlying dialogue.");
        BotCampaignObservation Quantity(long sample, int amount) => recipe with
        {
            Sample = sample,
            Choices = ReactiveCampaignBot.SourceMenuChoices([.. controls,
                new("quantity", "Localized quantity action", "quantity",
                    amount == 1 ? "recipe-quantity-confirm" : "recipe-quantity-decrease", "source:selected:" + amount, owner),
                new("cancel", "Localized cancel", "cancel", "recipe-quantity-cancel", "cancel:" + amount, owner, true)]).ToArray()
        };
        var bot = new ReactiveCampaignBot();
        bot.Start();
        Require(bot.Tick(recipe, Idle, .2f).Path == "accept", "Recipe policy ignored the actual selected craftable recipe.");
        Require(bot.Tick(recipe with { Sample = 2 }, Idle, .2f).Kind == BotCampaignCommandKind.None,
            "Recipe activation repeated without an observed quantity dialog.");
        var quantity = Quantity(3, 3);
        Require(quantity.Choices.Count == 2 && quantity.Choices.All(choice => choice.Kind.StartsWith("recipe-quantity", StringComparison.Ordinal)),
            "Quantity overlay admitted an underlying recipe or dialogue button.");
        Require(ReactiveCampaignBot.SourceMenuChoices([.. controls,
            new("quantity-under", "Quantity", "quantity", "recipe-quantity-confirm", "source:selected:1", owner),
            new("message", "Source result", "message", "message", "0", "source-message")]).Single().Path == "message",
            "A source message over crafting admitted an underlying recipe or quantity button.");
        Require(bot.Tick(quantity, Idle, .2f).Path == "quantity", "Recipe quantity did not begin ordinary decrease input.");
        Require(bot.Tick(quantity with { Sample = 4 }, Idle, .2f).Kind == BotCampaignCommandKind.None,
            "Quantity decrease repeated without observing a changed amount.");
        Require(bot.Tick(Quantity(5, 2), Idle, .2f).Path == "quantity" &&
            bot.Tick(Quantity(6, 1), Idle, .2f).Path == "quantity", "Quantity did not reach the offered one-item confirmation.");
        var refreshed = recipe with
        {
            Sample = 7,
            Progress = 2,
            Choices = [.. recipe.Choices,
            new("source:new", "new-row", "Newly available", "recipe-row", owner)]
        };
        Require(bot.Tick(refreshed, Idle, .2f).Path == "close", "Inventory/quest changes caused another craft in the same menu.");
        Require(bot.Tick(State(8, 2), Idle, .2f).Reference == "door-a", "Closing recipe input did not resume ordinary source goals.");

        var single = new ReactiveCampaignBot();
        single.Start();
        single.Tick(recipe, Idle, .2f);
        Require(single.Tick(Quantity(2, 1), Idle, .2f).Path == "quantity", "Default one-item quantity was decreased or cancelled.");
        var message = recipe with
        {
            Sample = 3,
            Choices = ReactiveCampaignBot.SourceMenuChoices([.. controls,
            new("message", "Source result", "message", "message", "0", "source-message")]).ToArray()
        };
        Require(single.Tick(message, Idle, .2f).Path == "message" &&
            single.Tick(recipe with { Sample = 4, Progress = 2 }, Idle, .2f).Path == "close",
            "A source result message displaced recipe ownership or caused a repeated craft.");
        var fallback = new ReactiveCampaignBot();
        fallback.Start();
        Require(fallback.Tick(recipe with { Choices = recipe.Choices.Where(choice => choice.Kind != "recipe-accept").ToArray() }, Idle, .2f).Path == "row",
            "A displayed craftable recipe row was not selectable when the selected recipe was unavailable.");
        var empty = new ReactiveCampaignBot();
        empty.Start();
        Require(empty.Tick(recipe with { Choices = recipe.Choices.Where(choice => choice.Kind == "recipe-back").ToArray() }, Idle, .2f).Path == "close",
            "A recipe menu without an offered craftable recipe invented a crafting action.");
        var foreign = new ReactiveCampaignBot();
        foreign.Start();
        Require(foreign.Tick(Quantity(1, 1), Idle, .2f).Kind == BotCampaignCommandKind.None && foreign.FailureKind == "input-owner",
            "An unowned quantity dialog was confirmed.");
        var mismatched = new ReactiveCampaignBot();
        mismatched.Start();
        mismatched.Tick(recipe, Idle, .2f);
        Require(mismatched.Tick(Quantity(2, 1) with { Choices = [new("other", "other", "Other", "recipe-quantity-confirm", "different-owner")] }, Idle, .2f).Kind ==
            BotCampaignCommandKind.None && mismatched.FailureKind == "input-owner", "A different recipe's quantity dialog was confirmed.");
        var failed = new ReactiveCampaignBot();
        failed.Start();
        failed.Tick(recipe, Idle, .2f);
        Require(failed.Tick(Quantity(2, 1) with { Error = "Actual craft/quantity owner failure." }, Idle, .2f).Kind ==
            BotCampaignCommandKind.None && failed.Error == "Actual craft/quantity owner failure.", "A recipe owner fault was hidden by offered controls.");
        var bounded = new ReactiveCampaignBot();
        bounded.Start();
        bounded.Tick(recipe, Idle, .2f);
        for (var amount = 1000; amount > 900 && bounded.Active; amount--) bounded.Tick(Quantity(1002 - amount, amount), Idle, 1);
        Require(!bounded.Active && bounded.FailureKind == "bot-policy" && bounded.Error!.Contains("quantity input exceeded", StringComparison.Ordinal),
            "Changing quantity observations reset the total quantity-input bound indefinitely.");
        try
        {
            _ = ReactiveCampaignBot.SourceMenuChoices([controls[1] with { Identity = null }]).ToArray();
            throw new InvalidOperationException("A recipe choice without source identity was admitted.");
        }
        catch (InvalidDataException) { }
        try
        {
            _ = ReactiveCampaignBot.SourceMenuChoices([controls[1] with { Menu = null }]).ToArray();
            throw new InvalidOperationException("A recipe choice without its owning menu was admitted.");
        }
        catch (InvalidDataException) { }
    }

    private static void AttemptOwnedSkills()
    {
        var priorFailure = new BotCampaignSkill(false, "stopped", "Earlier manual activation had no result.", "bot-policy");
        var bot = new ReactiveCampaignBot();
        bot.Start();
        Require(bot.Tick(State(), priorFailure, .2f).Reference == "door-a" && bot.Active && bot.Error is null,
            "A stale failed manual skill blocked a campaign before it issued any reference action.");
        Require(bot.Tick(State(2), priorFailure, .2f).Kind == BotCampaignCommandKind.Pause && !bot.Active &&
            bot.Error == priorFailure.Error,
            "An error after the campaign issued its own reference action was ignored.");
        bot.Start();
        Require(bot.Tick(State(3), priorFailure, .2f).Reference == "door-a" && bot.Active,
            "Restarting a stopped campaign retained ownership of its earlier skill.");

        var foreign = new ReactiveCampaignBot();
        foreign.Start();
        Require(foreign.Tick(State(), new(true, "approaching", null, null), .2f).Kind == BotCampaignCommandKind.Pause &&
            foreign.FailureKind == "input-owner",
            "An already active unowned reference skill was adopted or replaced by a new campaign.");
        var engine = new ReactiveCampaignBot();
        engine.Start();
        Require(engine.Tick(State() with { Error = "Actual source execution fault." }, priorFailure, .2f).Kind ==
            BotCampaignCommandKind.Pause && engine.Error == "Actual source execution fault.",
            "Ignoring stale skill feedback waived a current authoritative engine fault.");
    }

    private static void SourceGoalSelection()
    {
        Require(ReactiveCampaignBot.RequestsConversation("Talk to an actor about your reward.") &&
            !ReactiveCampaignBot.RequestsConversation("Follow an actor.") &&
            !ReactiveCampaignBot.RequestsConversation("Return to the well.") &&
            ReactiveCampaignBot.RequestsFollow("Follow the actor.") &&
            !ReactiveCampaignBot.RequestsFollow("Bring the ingredients to the actor.") &&
            ReactiveCampaignBot.RequestsDefeat("Kill the creatures at the wells.") &&
            ReactiveCampaignBot.RequestsDefeat("Defeat the raiders.") &&
            ReactiveCampaignBot.RequestsDefeat("Use the gun to kill the creature.") &&
            !ReactiveCampaignBot.RequestsDefeat("Use the computer to open the door.") &&
            !ReactiveCampaignBot.RequestsDefeat("Talk to an actor about the creatures."),
            "Displayed conversation intent did not remain distinct from follow/travel goals.");
        Require(ReactiveCampaignBot.NearbyUnselectedQuestBonus(20) > ReactiveCampaignBot.NearbyUnselectedQuestBonus(200) &&
            ReactiveCampaignBot.NearbyUnselectedQuestBonus(float.NaN) == 0,
            "Unselected quest proximity did not prefer nearby finite source goals.");
        Require(ReactiveCampaignBot.SourceTargetMode(false, true, false, false, false) == "interact" &&
            ReactiveCampaignBot.SourceTargetMode(false, true, false, false, true) == "interact" &&
            ReactiveCampaignBot.SourceTargetMode(false, true, false, true, false) == "interact" &&
            ReactiveCampaignBot.SourceTargetMode(false, true, false, true, true) == "shoot" &&
            ReactiveCampaignBot.SourceTargetMode(true, false, false, false, false) == "travel",
            "A quest marker attacked an actor without both defeat intent and observed hostility.");
        Require(ReactiveCampaignBot.RequestsShooting("Shoot all three targets.") &&
            !ReactiveCampaignBot.RequestsShooting("Exit the room."),
            "An objective without a target was played by shooting though it does not ask for that.");
        Require(ReactiveCampaignBot.SourceTargetMode(false, false, false, false, false, shooting: true) == "shoot" &&
            ReactiveCampaignBot.SourceTargetMode(false, true, false, false, false, shooting: true) == "interact",
            "Targets that the objective asks to shoot were used by hand, or somebody peaceful was shot at.");
        Require(ReactiveCampaignBot.SourceTargetMode(false, true, false, true, false, creature: true) == "shoot" &&
            ReactiveCampaignBot.SourceTargetMode(false, true, false, false, false, creature: true) == "interact",
            "A harmless animal was not killed though the objective asks for it, or one was attacked without being asked.");
        Require(ReactiveCampaignBot.RequestsArrival("Walk to the actor.") &&
            ReactiveCampaignBot.RequestsArrival("Stand next to the actor for the picture.") &&
            !ReactiveCampaignBot.RequestsArrival("Talk to the actor.") &&
            ReactiveCampaignBot.SourceTargetMode(false, true, true, false, false) == "travel" &&
            ReactiveCampaignBot.SourceTargetMode(false, false, true, false, false) == "interact",
            "An objective to stand beside somebody was played by talking to them from metres away.");
        var bot = new ReactiveCampaignBot();
        bot.Start();
        var first = bot.Tick(State(), Idle, .2f);
        Require(first.Kind == BotCampaignCommandKind.Reference && first.Reference == "door-a",
            "Campaign did not choose its own source objective action.");
        var completion = new BotCampaignSkill(false, "interaction-observed", null, null);
        Require(bot.Tick(State(2), completion, .2f).Kind == BotCampaignCommandKind.None &&
            bot.Phase == "awaiting-source-progress", "Input or interaction delivery fabricated campaign completion.");
        var next = State(3) with
        {
            Scene = "cell-b",
            Goals = [new("quest:10:0:cell-b", "quest", 10, "target", "target", "interact", 100)]
        };
        Require(bot.Tick(next, completion, .2f).Reference == "target",
            "A genuine portal transition did not advance the same objective's action hierarchy.");
        var busy = new BotCampaignSkill(true, "approaching", null, null);
        Require(bot.Tick(next with { Sample = 4 }, busy, .2f).Kind == BotCampaignCommandKind.None,
            "Campaign replaced an active receipt-verified combat/navigation skill.");
        var movingScene = next with
        {
            Sample = 5,
            Scene = "cell-c",
            Goals =
        [new("other", "quest", 10, "other", "other", "interact", 100),
         new("quest:10:0:cell-c", "quest", 10, "target", "target", "interact", 101)]
        };
        Require(bot.Tick(movingScene, busy, .2f).Kind == BotCampaignCommandKind.None,
            "A scene identity change or equal-priority candidate displaced the still-available active target.");
        var objectiveAdvanced = State(6, 2) with
        {
            Scene = "cell-b",
            Goals = [new("quest:20:0:cell-b", "quest", 20, "next-target", "next-target", "shoot", 100)]
        };
        Require(bot.Tick(objectiveAdvanced, new(true, "combat-awaiting-shot", null, null), .2f).Kind == BotCampaignCommandKind.None,
            "A quest change replaced an in-flight shot before its impact could settle.");
        var advancedCommand = bot.Tick(objectiveAdvanced with { Sample = 7 }, new(true, "approaching", null, null), .2f);
        Require(advancedCommand.Kind == BotCampaignCommandKind.Reference && advancedCommand.Reference == "next-target" &&
            advancedCommand.Mode == "shoot" && advancedCommand.Distance == 6f,
            "An active skill was not preempted when its objective completed and a new equal-priority objective appeared.");
        var higher = State(8, 2) with
        {
            Goals = [new("side", "side-quest", 1, "side", "side", "travel", 10),
                new("active", "active-quest", 2, "active", "active", "interact", 1000)]
        };
        Require(bot.Tick(higher, Idle, .2f).Reference == "active", "Source active-quest priority was ignored.");
        var travelOnly = State(9, 3) with
        {
            Goals = [new("side-travel", "side-quest", 1, "marker", "marker", "travel", 10)]
        };
        var travelCommand = bot.Tick(travelOnly, Idle, .2f);
        Require(travelCommand.Kind == BotCampaignCommandKind.Reference && travelCommand.Mode == "travel" && travelCommand.Distance == .5f,
            "Campaign travel goal did not request close destination standoff.");
        var follow = State(10, 4) with { Goals = [new("follow", "quest", 3, "actor", "actor", "follow", 100)] };
        var followCommand = bot.Tick(follow, Idle, .2f);
        Require(followCommand.Mode == "follow" && followCommand.Distance == 1.5f,
            "Campaign follow left the player outside ordinary actor interaction distance.");

        LeavesPeopleToGetOn();
        FinishesOneEnemyFirst();
        CountsTheWholeWay();
        LeavesAnOptionalErrandUndone();

        var alternatives = new ReactiveCampaignBot();
        alternatives.Start();
        var sites = State() with
        {
            Goals = [new("first", "quest", 10, "site-a", "site-a", "interact", 100),
            new("second", "quest", 10, "site-b", "site-b", "travel", 100)]
        };
        Require(alternatives.Tick(sites, Idle, .2f).Reference == "site-a", "Multi-target fixture did not choose its first source site.");
        var noResponse = new BotCampaignSkill(false, "blocked", "Activation had no observed gameplay response.", "bot-policy");
        Require(alternatives.Tick(sites with { Sample = 2 }, noResponse, .2f).Reference == "site-b" && alternatives.Active,
            "A no-response source site prevented exploring the remaining objective target.");
        var crossedCell = sites with
        {
            Sample = 3,
            Scene = "another-cell",
            Goals =
            [sites.Goals[0] with { Identity = "first-in-another-cell" }, sites.Goals[1]]
        };
        Require(alternatives.Tick(crossedCell, new(true, "approaching", null, null), .2f).Kind == BotCampaignCommandKind.None &&
            alternatives.Phase == "executing-skill", "Crossing a cell retried a failed target and interrupted its alternative.");
        Require(alternatives.Tick(crossedCell with { Sample = 4 }, noResponse, .2f).Kind == BotCampaignCommandKind.Pause && !alternatives.Active,
            "Exhausting objective targets hid the actual no-response failure.");
    }

    private static void LeavesPeopleToGetOn()
    {
        var bot = new ReactiveCampaignBot();
        bot.Start();
        BotCampaignObservation Seen(int sample, float walked, string occupation = "walking") => State(sample) with
        {
            Goals = [new("friend", "active-quest", 5, "friend", "friend", "interact", 1000,
                    Whereabouts: new(walked, 0, 0), Occupation: occupation),
                new("road", "other-quest", 1, "road", "road", "travel", 10)]
        };
        var done = new BotCampaignSkill(false, "interaction-observed", null, null);
        var walking = new BotCampaignSkill(true, "approaching", null, null);
        Require(bot.Tick(Seen(1, 0), Idle, .2f).Reference == "friend", "The active quest's person was not visited first.");
        Require(bot.Tick(Seen(2, 0), done, .2f).Reference == "road", "A spoken-to person was visited again without having moved.");
        Require(bot.Tick(Seen(3, 2), walking, .2f).Kind == BotCampaignCommandKind.None,
            "Somebody just spoken to called the player back from the next goal.");
        Require(bot.Tick(Seen(4, 20), walking, .2f).Reference == "friend", "Somebody who had walked on was not followed up.");
        Require(bot.Tick(Seen(5, 20), done, .2f).Reference == "road", "An errand broken off for a second visit was not taken up again.");
        Require(bot.Tick(Seen(6, 21, "waiting"), walking, .2f).Reference == "friend",
            "Somebody who had arrived and now waited for the player was not visited again.");
    }

    // A quest lists each gecko as its marker and again, a little more
    // urgently, as an enemy it can see.
    private static void FinishesOneEnemyFirst()
    {
        var bot = new ReactiveCampaignBot();
        bot.Start();
        BotCampaignObservation Seen(int sample) => State(sample) with
        {
            Goals = [new("marker-a", "hunt", 30, "gecko-a", "gecko-a", "shoot", 1000),
                new("marker-b", "hunt", 30, "gecko-b", "gecko-b", "shoot", 1000),
                new("enemy-a", "hunt", 30, "gecko-a", "gecko-a", "shoot", 1001),
                new("enemy-b", "hunt", 30, "gecko-b", "gecko-b", "shoot", 1001)]
        };
        var hunting = new BotCampaignSkill(true, "planning", null, null);
        Require(bot.Tick(Seen(1), Idle, .2f).Reference == "gecko-a", "The first enemy was not chosen.");
        Require(bot.Tick(Seen(2), hunting, .2f).Kind == BotCampaignCommandKind.None,
            "An equally urgent enemy pulled the player off the one it was hunting.");
    }

    // Trudy waits inside a saloon across the street and a canyon lies far off in the open.
    private static void CountsTheWholeWay()
    {
        static int Bonus(Vector3 player, Vector3 target, params BotCampaignDoor[] doors) =>
            ReactiveCampaignBot.NearbyUnselectedQuestBonus(ReactiveCampaignBot.WayMetres(player, doors, target));
        var street = new Vector3(80, 0, 0);
        var bar = new Vector3(3, 0, 3);
        var trudy = new Vector3(3, 0, 13);
        var canyon = new Vector3(400, 0, 0);
        var into = new BotCampaignDoor(street, bar);
        var outOf = new BotCampaignDoor(bar, street);
        Require(Bonus(Vector3.Zero, trudy, into) == 910 && Bonus(Vector3.Zero, canyon) == 600,
            "Somebody indoors nearby counted for less than a place far off in the open.");
        Require(Bonus(bar, trudy) == 990 && Bonus(bar, canyon, outOf) == 680,
            "The door out counted as the end of a long way, so the player left before meeting anybody.");
    }

    // Asking the barkeeper to help is optional; talking to the man who needs the help is not.
    private static void LeavesAnOptionalErrandUndone()
    {
        var unreachable = new BotCampaignSkill(false, "blocked", "No way to the barkeeper.", "bot-policy");
        var barkeeper = new BotCampaignGoal("barkeeper", "quest", 20, "barkeeper", "barkeeper", "interact", 101,
            ObjectiveText: "(Optional) Enlist the barkeeper.");
        var trader = new BotCampaignGoal("trader", "quest", 50, "trader", "trader", "interact", 100, ObjectiveText: "Talk to the trader.");

        var bot = new ReactiveCampaignBot();
        bot.Start();
        Require(bot.Tick(State() with { Goals = [barkeeper, trader] }, Idle, .2f).Reference == "barkeeper", "The first errand was not tried.");
        Require(bot.Tick(State(2) with { Goals = [barkeeper, trader] }, unreachable, .2f).Reference == "trader" && bot.Active,
            "An optional errand that could not be done ended the whole game.");
        Require(JsonSerializer.Serialize(bot.State).Contains("No way to the barkeeper.", StringComparison.Ordinal),
            "An errand left undone was not recorded.");
        Require(bot.Tick(State(3) with { Goals = [barkeeper, trader] }, unreachable, .2f).Kind == BotCampaignCommandKind.Pause && !bot.Active,
            "An errand the quest requires was passed over.");

        bot = new();
        bot.Start();
        bot.Tick(State() with { Goals = [barkeeper] }, Idle, .2f);
        Require(bot.Tick(State(2) with { Goals = [barkeeper] }, unreachable, .2f).Kind == BotCampaignCommandKind.Pause && !bot.Active,
            "A failed errand was hidden although nothing else was left to do.");

        // Somebody who was heard out and would not help is not asked again from the next place, whatever they do next.
        bot = new();
        bot.Start();
        var elsewhere = barkeeper with { Identity = "barkeeper-from-outside", Reference = "saloon-door", Occupation = "sweeping" };
        bot.Tick(State() with { Goals = [barkeeper, trader] }, Idle, .2f);
        var heard = new BotCampaignSkill(false, "interaction-observed", null, null);
        Require(bot.Tick(State(2) with { Goals = [elsewhere, trader] }, heard, .2f).Reference == "trader",
            "Somebody who would not help was asked again before what the quest requires.");
        Require(bot.Tick(State(3, 2) with { Goals = [elsewhere, trader] }, heard, .2f).Reference == "saloon-door",
            "Somebody who would not help was never asked again after the quest had moved on.");
    }

    private static void SourceMenus()
    {
        var conversation = new ReactiveCampaignBot();
        conversation.Start();
        var firstTopics = State() with
        {
            ModalInput = true,
            Goals = [],
            Choices =
            [new("a", "a-path", "First topic", "dialogue", "greeting"),
             new("b", "b-path", "Second topic", "dialogue", "greeting"),
             new("bye", "bye-path", "Goodbye", "dialogue", "greeting", true)]
        };
        Require(conversation.Tick(firstTopics, Idle, .2f).Path == "a-path", "Conversation did not choose its first offered topic.");
        var afterResponse = firstTopics with
        {
            Sample = 2,
            Choices =
            [new("a", "a-path", "First topic", "dialogue", "response-a"),
             new("b", "b-path", "Second topic", "dialogue", "response-a"),
             new("bye", "bye-path", "Goodbye", "dialogue", "response-a", true)]
        };
        Require(conversation.Tick(afterResponse, Idle, .2f).Path == "b-path", "A changed response identity replayed a topic in the same conversation.");
        var afterSecond = afterResponse with
        {
            Sample = 3,
            Choices =
            [new("a", "a-path", "First topic", "dialogue", "response-b"),
             new("b", "b-path", "Second topic", "dialogue", "response-b"),
             new("bye", "bye-path", "Goodbye", "dialogue", "response-b", true)]
        };
        Require(conversation.Tick(afterSecond, Idle, .2f).Path == "bye-path", "Exhausted conversation topics did not reach the offered goodbye.");
        var newResponse = new ReactiveCampaignBot();
        newResponse.Start();
        Require(newResponse.Tick(firstTopics, Idle, .2f).Path == "a-path", "Dialogue response fixture did not start.");
        var revisedTopic = firstTopics with
        {
            Sample = 2,
            Choices =
            [new("a:new-info", "new-path", "Changed source response", "dialogue", "response-a")]
        };
        Require(newResponse.Tick(revisedTopic, Idle, .2f).Path == "new-path",
            "A genuinely different offered response for the same topic was suppressed.");
        BotCampaignControl[] layered = [new("under", "Topic", "topic", "dialogue", "topic", "dialogue"),
            new("top", "Cancel", "cancel", "barter-back", "cancel", "barter")];
        Require(ReactiveCampaignBot.ActiveMenuControls(layered).Select(control => control.Path).SequenceEqual(["top"]) &&
            ReactiveCampaignBot.ActiveMenuControls([layered[0]]).Single().Path == "under",
            "Barter overlay allowed a click through to its underlying dialogue or failed to restore dialogue.");
        var barter = new ReactiveCampaignBot();
        barter.Start();
        Require(barter.Tick(firstTopics, Idle, .2f).Path == "a-path", "Barter fixture did not enter dialogue.");
        var barterMenu = firstTopics with { Sample = 2, Choices = [new("cancel", "cancel-path", "Cancel", "barter-back", "barter", true)] };
        Require(barter.Tick(barterMenu, Idle, .2f).Path == "cancel-path", "Campaign did not leave the observed barter menu.");
        Require(barter.Tick(afterResponse with { Sample = 3 }, Idle, .2f).Path == "b-path", "Returning from barter lost dialogue choice history.");
        Require(barter.Tick(barterMenu with { Sample = 4 }, Idle, .2f).Path == "cancel-path", "Campaign could not leave a shop that opened a second time.");
        BotCampaignControl[] cards = [layered[0], new("exit", "Exit", "exit", "caravan-back", "exit", "caravan", true)];
        Require(ReactiveCampaignBot.SourceMenuChoices(cards).Select(choice => choice.Path).SequenceEqual(["exit"]),
            "A card table over the talk was not left through its own exit.");
        BotCampaignControl[] shuffled = [new("own", "Goodbye.", "own", "dialogue", "own", "talk", Top: 90),
            new("second", "Who took it?", "second", "dialogue", "second", "talk", Top: 60),
            new("first", "What was strange about it?", "first", "dialogue", "first", "talk", Top: 30)];
        Require(ReactiveCampaignBot.SourceMenuChoices(shuffled).Select(choice => choice.Path).SequenceEqual(["first", "second", "own"]),
            "Lines were not read from the top of the list down.");
        var farewell = new ReactiveCampaignBot();
        farewell.Start();
        var ownFarewell = firstTopics with { Choices = [new("own", "own-path", "Goodbye.", "dialogue", "talk"), firstTopics.Choices[1]] };
        Require(farewell.Tick(ownFarewell, Idle, .2f).Path == "b-path", "Somebody's own goodbye was said while there was still something to ask.");
        // A line that ends the talk must not be all that the next talk gets to.
        var again = new ReactiveCampaignBot();
        again.Start();
        Require(again.Tick(firstTopics, Idle, .2f).Path == "a-path", "Repeated talk fixture did not start.");
        again.Tick(firstTopics with { Sample = 2, Paused = false, ModalInput = false, Choices = [] }, Idle, .2f);
        Require(again.Tick(firstTopics with { Sample = 3 }, Idle, .2f).Path == "b-path",
            "The next talk repeated a line while another had not been said yet.");
        var tutorial = new ReactiveCampaignBot();
        tutorial.Start();
        var tutorialMenu = State() with
        {
            Paused = true,
            ModalInput = true,
            Goals = [],
            Choices = [new("end", "end-path", "[END TUTORIAL] I have learned enough.", "dialogue", "lesson"),
                new("continue", "continue-path", "Okay, I'm in.", "dialogue", "lesson")]
        };
        Require(tutorial.Tick(tutorialMenu, Idle, .2f).Path == "continue-path",
            "The input driver abandoned an offered tutorial while a continuation choice was available.");
        var bot = new ReactiveCampaignBot();
        bot.Start();
        var offered = State() with
        {
            Paused = true,
            ModalInput = true,
            Goals = [],
            Choices = [new("back", "back-path", "BACK", "terminal-back", "page", true),
                new("entry", "entry-path", "Source entry", "terminal", "page")]
        };
        Require(bot.Tick(offered, Idle, .2f).Path == "entry-path", "Paused terminal input selected unrelated UI or left before source choices.");
        Require(bot.Tick(offered with { Sample = 2 }, Idle, .2f).Kind == BotCampaignCommandKind.None,
            "Unchanged source menu replayed a consumed choice.");
        var result = offered with
        {
            Sample = 3,
            Choices = [new("back", "back-path", "BACK", "terminal-back", "result", true)]
        };
        Require(bot.Tick(result, Idle, .2f).Path == "back-path", "Observed source result did not navigate its actual offered Back action.");
        var closed = State(4);
        Require(bot.Tick(closed, Idle, .2f).Reference == "door-a", "Closed menu did not return to the source campaign objective.");
    }

    private static void WrittenCheckpoint()
    {
        var bot = new ReactiveCampaignBot();
        bot.Start();
        bot.Tick(State(), Idle, .2f);
        var blockedProgress = State(2, 2) with { CanSave = false, Goals = [] };
        Require(bot.Tick(blockedProgress, Idle, .2f).Kind == BotCampaignCommandKind.None,
            "Observed quest progress requested a save while saving was blocked.");
        var progressed = blockedProgress with { Sample = 3, CanSave = true };
        Require(bot.Tick(progressed, Idle, .2f).Kind == BotCampaignCommandKind.Save,
            "Observed quest progress did not request an ordinary complete save.");
        Require(bot.Tick(progressed with { Sample = 4 }, Idle, .2f).Kind == BotCampaignCommandKind.None,
            "A save input without a new receipt was acknowledged or repeated.");
        var pending = progressed with { Sample = 5, Save = new(1, "pending", null, null) };
        Require(bot.Tick(pending, Idle, .2f).Kind == BotCampaignCommandKind.None &&
            bot.Phase == "awaiting-complete-checkpoint", "Finite-source save waiting was replaced with a partial checkpoint.");
        var completed = pending with { Sample = 6, Save = new(1, "completed", "complete-slot", null) };
        Require(bot.Tick(completed, Idle, .2f).Kind == BotCampaignCommandKind.None &&
            bot.Phase == "awaiting-source-objective", "Actual matching complete writer receipt was not retained.");
        var another = State(7, 3) with { CanSave = true, Save = completed.Save, Goals = [] };
        Require(bot.Tick(another, Idle, .2f).Kind == BotCampaignCommandKind.Save, "New semantic progress did not request a separate checkpoint.");
        var failed = another with { Sample = 8, Save = new(2, "failed", null, "unowned actor pose") };
        Require(bot.Tick(failed, Idle, .2f).Kind == BotCampaignCommandKind.Pause && !bot.Active &&
            bot.Error!.Contains("unowned actor pose", StringComparison.Ordinal),
            "A complete-save refusal became success or lost its exact engine owner.");

        var listening = new ReactiveCampaignBot();
        listening.Start();
        listening.Tick(State() with { Goals = [] }, Idle, .2f);
        var spokenTo = State(2, 2) with { CanSave = false, SpeechActive = true };
        Require(listening.Tick(spokenTo, Idle, .2f).Kind == BotCampaignCommandKind.None &&
            listening.Phase == "listening-before-saving", "The next errand began over somebody's words and left progress unsaved.");
        Require(listening.Tick(State(3, 2) with { CanSave = true }, Idle, .2f).Kind == BotCampaignCommandKind.Save,
            "Progress was not saved once the talking had stopped.");
        var underThreat = new ReactiveCampaignBot();
        underThreat.Start();
        underThreat.Tick(State() with { Goals = [] }, Idle, .2f);
        Require(underThreat.Tick(spokenTo with { Goals = [spokenTo.Goals[0] with { Mode = "shoot" }] }, Idle, .2f).Mode == "shoot",
            "The player stood listening instead of shooting.");

        var racing = new ReactiveCampaignBot();
        racing.Start();
        racing.Tick(State(), Idle, .2f);
        var ready = State(2, 2) with { CanSave = true, Goals = [] };
        Require(racing.Tick(ready, Idle, .2f).Kind == BotCampaignCommandKind.Save, "Race fixture did not request a save.");
        var speaking = ready with { Sample = 3, CanSave = false, SpeechActive = true, Save = new(1, "failed", null, "speech") };
        Require(racing.Tick(speaking, Idle, .2f).Kind == BotCampaignCommandKind.None && racing.Active &&
            racing.Phase == "awaiting-save-admission", "A speech admission race stopped the campaign or claimed a save.");
        Require(racing.Tick(speaking with { Sample = 4 }, Idle, .2f).Kind == BotCampaignCommandKind.None &&
            racing.Tick(ready with { Sample = 5, Save = speaking.Save }, Idle, .2f).Kind == BotCampaignCommandKind.Save,
            "A refused save was not retried after speech cleared and save admission returned.");

        var procedureRace = new ReactiveCampaignBot();
        procedureRace.Start();
        procedureRace.Tick(State(), Idle, .2f);
        procedureRace.Tick(ready, Idle, .2f);
        var procedure = ready with
        {
            Sample = 3,
            CanSave = false,
            Save = new(1, "failed", null, "actor-procedure-initialization")
        };
        Require(procedureRace.Tick(procedure, Idle, .2f).Kind == BotCampaignCommandKind.None && procedureRace.Active &&
            procedureRace.Tick(procedure with { Sample = 4 }, Idle, .2f).Kind == BotCampaignCommandKind.None &&
            procedureRace.Tick(ready with { Sample = 5, Save = procedure.Save }, Idle, .2f).Kind == BotCampaignCommandKind.Save,
            "A transient actor procedure save refusal did not wait for fresh admission before retrying.");

        var interrupted = new ReactiveCampaignBot();
        interrupted.Start();
        interrupted.Tick(State(), Idle, .2f);
        Require(interrupted.Tick(ready, Idle, .2f).Kind == BotCampaignCommandKind.Save, "Menu race did not request a save.");
        var message = ready with
        {
            Sample = 3,
            CanSave = false,
            Paused = true,
            ModalInput = true,
            Choices = [new("ok", "message-path", "OK", "message", "message-form")]
        };
        Require(interrupted.Tick(message, Idle, .2f).Path == "message-path" && interrupted.Active,
            "A message that consumed the save pulse was starved while waiting for a nonexistent receipt.");
        Require(interrupted.Tick(ready with { Sample = 4 }, Idle, .2f).Kind == BotCampaignCommandKind.Save,
            "An unreceipted save was credited or not retried after its source message closed.");

        var pendingMenu = new ReactiveCampaignBot();
        pendingMenu.Start();
        pendingMenu.Tick(State(), Idle, .2f);
        pendingMenu.Tick(ready, Idle, .2f);
        Require(pendingMenu.Tick(message with { Save = new(1, "pending", null, null) }, Idle, .2f).Kind ==
            BotCampaignCommandKind.None && pendingMenu.Phase == "awaiting-complete-checkpoint",
            "An actually pending save was abandoned when a source menu appeared.");
    }

    private static void ActiveSkillMenus()
    {
        foreach (var kind in new[] { "message", "terminal", "dialogue" })
        {
            var bot = new ReactiveCampaignBot();
            bot.Start();
            Require(bot.Tick(State(), Idle, .2f).Reference == "door-a", "Menu fixture did not start its own reference skill.");
            var active = new BotCampaignSkill(true, "awaiting-interaction", null, null);
            var offered = State(2) with
            {
                Paused = true,
                ModalInput = true,
                CanSave = true,
                Goals = [],
                Choices = [new("0", "offered-path", "Localized source caption", kind, "source-form")]
            };
            Require(bot.Tick(offered, active, .2f).Path == "offered-path" && bot.Active,
                "An owned reference skill starved an actual offered source menu.");
            Require(bot.Tick(offered with { Sample = 3 }, active, .2f).Kind == BotCampaignCommandKind.None &&
                bot.Phase == "awaiting-menu-result", "An unchanged menu replayed its consumed choice during a skill.");
            var next = offered with
            {
                Sample = 4,
                Choices = [new(kind == "dialogue" ? "another-topic-and-info" : "0",
                    "next-path", "Another source caption", kind, "next-source-form")]
            };
            Require(bot.Tick(next, active, .2f).Path == "next-path",
                "A source menu handoff did not deliver its actually offered next control during a skill.");
            var closed = State(5, 2) with { CanSave = true, Goals = [] };
            Require(bot.Tick(closed, active, .2f).Kind == BotCampaignCommandKind.None &&
                bot.Phase == "executing-skill", "Closing a source menu replaced an active skill or requested a save.");
            Require(bot.Tick(closed with { Sample = 6 }, Idle, .2f).Kind == BotCampaignCommandKind.Save,
                "A genuinely completed skill did not return to normal checkpoint policy.");

            var foreign = new ReactiveCampaignBot();
            foreign.Start();
            Require(foreign.Tick(offered, active, .2f).Kind == BotCampaignCommandKind.None &&
                foreign.FailureKind == "input-owner" && !foreign.Active,
                "An offered menu adopted a foreign active reference skill.");
            var failed = new ReactiveCampaignBot();
            failed.Start();
            failed.Tick(State(), Idle, .2f);
            Require(failed.Tick(offered, active with { Error = "Original skill fault.", FailureKind = "engine-owner" },
                .2f).Kind == BotCampaignCommandKind.None && failed.Error == "Original skill fault." && !failed.Active,
                "An offered source choice hid an owned skill failure.");
            var faulted = new ReactiveCampaignBot();
            faulted.Start();
            faulted.Tick(State(), Idle, .2f);
            Require(faulted.Tick(offered with { Error = "Current source fault." }, active, .2f).Kind ==
                BotCampaignCommandKind.None && faulted.Error == "Current source fault." && !faulted.Active,
                "A paused source menu waived a current authoritative execution fault.");
        }

        foreach (var choices in new IReadOnlyList<BotCampaignChoice>[]
        {
            [new("0", "stalled-path", "Unchanged source caption", "message", "source-form")], []
        })
        {
            var bot = new ReactiveCampaignBot();
            bot.Start();
            bot.Tick(State(), Idle, .2f);
            var active = new BotCampaignSkill(true, "waiting-for-player-control", null, null);
            for (var sample = 2; sample <= 94 && bot.Active; ++sample)
                bot.Tick(State(sample) with { Paused = true, ModalInput = true, Choices = choices }, active, 1);
            Require(!bot.Active && bot.FailureKind == "bot-policy" &&
                bot.Error!.Contains("progress", StringComparison.Ordinal),
                "A stalled or unoffered modal became an unbounded active-skill wait.");
        }
    }

    private static void StartupAndSafety()
    {
        var bot = new ReactiveCampaignBot();
        bot.Start();
        var title = State() with
        {
            Binding = null,
            Goals = [],
            Choices = [new("sNew", "new-path", "New", "startup", "opening-menu")]
        };
        Require(bot.Tick(title, Idle, .2f).Path == "new-path", "Brand-new entry did not use its actual observed New control.");
        Require(bot.Tick(title with { Sample = 2 }, Idle, .2f).Kind == BotCampaignCommandKind.None,
            "Starting a new owned game repeated its input.");
        var confirmation = title with { Sample = 3, Choices = [new("sYes", "yes-path", "Yes", "startup", "opening-menu")] };
        Require(bot.Tick(confirmation, Idle, .2f).Path == "yes-path" &&
            bot.Tick(confirmation with { Sample = 4 }, Idle, .2f).Kind == BotCampaignCommandKind.None,
            "New-game confirmation was not delivered exactly once after the observed menu changed.");
        Require(bot.Tick(State(3) with { Loading = true }, Idle, .2f).Kind == BotCampaignCommandKind.None,
            "Loading injected gameplay or invented a ready source binding.");
        Require(bot.Tick(State(4), Idle, .2f).Reference == "door-a", "Real new-game source binding did not admit source goals.");
        Require(bot.Tick(State(5) with { Binding = Binding with { Source = "different-stack" } }, Idle, .2f).Kind ==
            BotCampaignCommandKind.Pause && bot.FailureKind == "observation-loss", "Changed owned graph replayed old campaign decisions.");

        foreach (var state in new[]
        {
            State() with { Error = "source query failed" },
            State() with { Goals = [new("bad", "quest", 10, "target", "target", "interact", 100, "unowned source target")] },
            State() with { Defeated = true },
            State() with { Binding = Binding with { InputMode = "physical-xr" } }
        })
        {
            var refused = new ReactiveCampaignBot();
            refused.Start();
            refused.Tick(state, Idle, .2f);
            Require(!refused.Active && refused.Error is not null, "A missing engine/input owner fabricated campaign progress.");
        }
        var waiting = new ReactiveCampaignBot();
        waiting.Start();
        for (var index = 1; index <= 100; index++)
            waiting.Tick(State(index) with { Goals = [] }, Idle, 1);
        Require(!waiting.Active && waiting.Phase == "blocked" && waiting.Error!.Contains("progress", StringComparison.Ordinal),
            "No source objective became game completion or an unbounded polling loop.");
        var speaking = new ReactiveCampaignBot();
        speaking.Start();
        for (var index = 1; index <= 100; index++)
            speaking.Tick(State(index) with { Goals = [], SpeechActive = true }, Idle, 1);
        Require(speaking.Active && speaking.Phase == "awaiting-source-objective",
            "Active dialogue speech was treated as an unprogressed stall.");
        var stale = new ReactiveCampaignBot();
        stale.Start();
        stale.Tick(State(), Idle, .2f);
        stale.Tick(State(), Idle, 3);
        Require(!stale.Active && stale.FailureKind == "observation-loss", "Stale game state advanced a campaign.");
    }

    private static void Require(bool value, string message)
    {
        if (!value) throw new InvalidOperationException(message);
    }
}
