namespace OpenNV.Runtime.Campaigns.Classic.Native;

internal sealed record ClassicSpokenReply(int List, int Id, ClassicMessageLine Line, int Reaction = ClassicMoods.Indifferent);
internal sealed record ClassicResponse(ClassicIntDialogueOption Source, ClassicMessageLine Line);

/// <summary>One actual script turn, including the interpreter frames waiting at gsay_end or gsay_message.</summary>
internal sealed record ClassicConversation(int Serial, int Action, ClassicIntDialogueStart Start, bool Entered, bool Overrides,
    ClassicSpokenReply[] Replies, ClassicResponse[] Options, ClassicIntDialogueFrame[] Frames)
{
    internal static bool Eligible(int requirement, int intelligence) =>
        requirement >= 0 ? intelligence >= requirement : intelligence <= -(long)requirement;

    /// <summary>How the speaker feels about the player at this point.</summary>
    internal ClassicMood Mood => ClassicMoods.Read(Start.Mood);

    /// <summary>What the speaker can be asked about: from the list they are speaking from, or else the one they opened with.</summary>
    internal (int List, ClassicTopics Topics)? Topics(string campaign, ClassicNativeScriptMessages messages)
    {
        // The second game took the feature out, and what a few of its lists still hold of it is about the first game's world.
        if (campaign != "fallout-1") return null;
        foreach (var list in Replies.Select(reply => reply.List).Append(Start.MessageList).Where(list => list > 0).Distinct())
            if (messages.Topics(list) is { Topics.Count: > 0 } topics) return (list, topics);
        return null;
    }

    /// <summary>The mood after an answer, or after hearing something that leaves nothing to answer.</summary>
    private ClassicIntDialogueStart Answered(int? choice)
    {
        var reaction = choice is { } index ? Options[index].Source.Reaction : Replies.LastOrDefault()?.Reaction ?? ClassicMoods.Indifferent;
        return Start with { Mood = (int)ClassicMoods.After(Mood, reaction) };
    }

    internal int? Selection(int? choice)
    {
        if (choice is null && Options.Length == 0) return null;
        if (choice is not { } index || (uint)index >= Options.Length)
            throw new InvalidOperationException("Choose a response from the current turn.");
        var target = Options[index].Source.TargetProcedureIndex;
        return target == 0 ? null : target;
    }

    // Whoever in the first game forms an opinion of the player keeps how good it is beside the number it is worked out from.
    private static int? OpinionVariable(string campaign, ClassicIntProgram program) =>
        campaign == "fallout-1" && program.ProcedureOrder.Any(procedure => procedure.Name.Equals("ReactToLevel", StringComparison.OrdinalIgnoreCase)) ? 1 : null;

    internal static (ClassicIntProcedureResult Result, ClassicConversation? Next) Execute(
        int serial, string campaign, ClassicIntProgram program, ClassicIntProcedureState state,
        ClassicIntExpressionContext context, ClassicIntWorldObjectState world, ClassicRetailRandomContract? random,
        ClassicNativeScriptMessages messages, int intelligence, ClassicConversation? previous, int? choice, int action = 11, bool initializeModule = false)
    {
        if (previous is not null && (previous.Serial != serial || previous.Action != action) || previous is null && choice is not null)
            throw new InvalidOperationException("The source object no longer owns this conversation.");
        ClassicIntProcedureResult? initialized = null;
        if (initializeModule)
        {
            // FO1 runs its startup in place of the event. FO2 runs it first.
            if (campaign == "fallout-1")
                return (ClassicIntEvents.Execute(program, campaign, action, state, context, world, random, initializeModule: true), null);
            initialized = ClassicIntProcedureVm.Execute(program, program.StartupProcedure ?? throw new InvalidDataException("Classic module has no source startup entry."),
                state, context with { ScriptAction = 0 }, world, random, 100000, initializeModule: true);
            state = initialized.State;
            world = initialized.WorldObjects;
            context = context with { ExternalVariables = initialized.ExternalVariables, ExternalOwners = initialized.ExternalOwners };
        }
        var frames = new Stack<ClassicIntDialogueFrame>(previous?.Frames ?? []);
        var target = previous?.Selection(choice);
        if (previous is not null)
        {
            world = world with
            {
                DialogueStart = previous.Answered(choice),
                DialogueSystemEntered = previous.Entered,
                DialogueReady = true,
                ScriptOverrides = previous.Overrides
            };
        }
        var procedure = previous is null ? ClassicIntEvents.Procedure(program, campaign, action)
            : target is { } index ? program.ProcedureOrder[index].Name : null;
        var remaining = ClassicIntEvents.InstructionBudget - (initialized?.ExecutedInstructions ?? 0);
        var text = new List<ClassicIntMessageEffect>(initialized?.MessageEffects ?? []);
        var sound = new List<string>(initialized?.SoundEffects ?? []);
        context = context with { ScriptAction = action, VoidCritterAddTrait = campaign == "fallout-1", OpinionVariable = OpinionVariable(campaign, program) };
        if (procedure is null && frames.Count == 0)
            return (new ClassicIntProcedureResult(state, 0, 0, [], [], ClassicIntWorldObjectState.Empty with { Objects = world.Objects, Doors = world.Doors, Timers = world.Timers, CombatActive = world.CombatActive, ScriptOverrides = previous!.Overrides })
            { ExternalVariables = context.ExternalVariables!, ExternalOwners = context.ExternalOwners! }, null);
        while (true)
        {
            var resume = procedure is null ? frames.Pop() : null;
            var run = ClassicIntProcedureVm.Execute(program, procedure ?? resume!.Entry, state, context, world, random,
                remaining, yieldDialogue: true, resume: resume);
            remaining -= run.ExecutedInstructions;
            text.AddRange(run.MessageEffects);
            sound.AddRange(run.SoundEffects);
            state = run.State;
            world = run.WorldObjects;
            if (run.DialogueFrame is { } frame) frames.Push(frame);
            if (state.ValueStack.Count != 0) throw new InvalidDataException("Dialogue handler left an unbalanced value stack.");
            ClassicConversation? next = null;
            // Words an event leaves behind without closing its turn are never shown.
            if (world.DialogueReplies.Count > 0 && (frames.Count > 0 || previous is not null))
            {
                if (!world.DialogueReady || world.DialogueStart is not { } start)
                    throw new InvalidDataException("Reply has no conversation or continuation.");
                var replies = world.DialogueReplies.Select(r =>
                    new ClassicSpokenReply(r.MessageList, r.MessageId, messages.Spoken(r.MessageList, r.MessageId, r.Composed), r.Reaction)).ToArray();
                var options = world.DialogueOptions.Where(o => Eligible(o.Intelligence, intelligence))
                    // Nobody recorded the player. A script that offers one of a character's own lines as an answer lends the words only.
                    .Select(o => new ClassicResponse(o, new(messages.Spoken(o.MessageList, o.MessageId, o.Composed).Text, null))).ToArray();
                next = new(serial, action, start, world.DialogueSystemEntered, world.ScriptOverrides, replies, options, frames.Reverse().ToArray());
            }
            else if (frames.Count > 0)
            {
                // The selected callback returned without another menu. Resume
                // its waiting parent within this same effect transaction.
                context = context with { ExternalVariables = run.ExternalVariables, ExternalOwners = run.ExternalOwners };
                procedure = null;
                continue;
            }
            // A script that returns without closing its dialogue has still finished talking.
            // One that only asked for the dialogue system wants its own talk event next.
            return (run with
            {
                ExecutedInstructions = ClassicIntEvents.InstructionBudget - remaining,
                MessageEffects = text,
                SoundEffects = sound,
                DialogueFrame = null,
                ModuleInitializationInstructions = initialized?.ModuleInitializationInstructions ?? run.ModuleInitializationInstructions,
                WorldObjects = world with
                {
                    DialogueReady = false,
                    DialogueSystemEntered = action != 11 && previous is null && next is null && world is { DialogueSystemEntered: true, DialogueStart: null },
                    DialogueStart = null,
                    DialogueOptions = [],
                    DialogueReplies = []
                }
            }, next);
        }
    }
}
