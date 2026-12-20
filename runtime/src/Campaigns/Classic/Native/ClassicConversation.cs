namespace OpenNV.Runtime.Campaigns.Classic.Native;

internal sealed record ClassicSpokenReply(int List, int Id, ClassicMessageLine Line);
internal sealed record ClassicResponse(ClassicIntDialogueOption Source, ClassicMessageLine Line);

/// <summary>One actual script turn, including the interpreter frames waiting at gsay_end or gsay_message.</summary>
internal sealed record ClassicConversation(int Serial, ClassicIntDialogueStart Start, bool Entered, bool Overrides,
    ClassicSpokenReply[] Replies, ClassicResponse[] Options, ClassicIntDialogueFrame[] Frames)
{
    internal static bool Eligible(int requirement, int intelligence) =>
        requirement >= 0 ? intelligence >= requirement : intelligence <= -(long)requirement;

    internal int? Selection(int? choice)
    {
        if (choice is null && Options.Length == 0) return null;
        if (choice is not { } index || (uint)index >= Options.Length)
            throw new InvalidOperationException("Choose a response from the current turn.");
        var target = Options[index].Source.TargetProcedureIndex;
        return target == 0 ? null : target;
    }

    internal static (ClassicIntProcedureResult Result, ClassicConversation? Next) Execute(
        int serial, string campaign, ClassicIntProgram program, ClassicIntProcedureState state,
        ClassicIntExpressionContext context, ClassicIntWorldObjectState world, ClassicRetailRandomContract? random,
        ClassicNativeScriptMessages messages, int intelligence, ClassicConversation? previous, int? choice)
    {
        if (previous is not null && previous.Serial != serial || previous is null && choice is not null)
            throw new InvalidOperationException("The source actor no longer owns this conversation.");
        var frames = new Stack<ClassicIntDialogueFrame>(previous?.Frames ?? []);
        var target = previous?.Selection(choice);
        if (previous is not null)
        {
            world = world with
            {
                DialogueStart = previous.Start,
                DialogueSystemEntered = previous.Entered,
                DialogueReady = true,
                ScriptOverrides = previous.Overrides
            };
        }
        var procedure = previous is null ? ClassicIntEvents.Procedure(program, campaign, 11)
            : target is { } index ? program.ProcedureOrder[index].Name : null;
        var remaining = 100000;
        var text = new List<ClassicIntMessageEffect>();
        var sound = new List<string>();
        context = context with { ScriptAction = 11, VoidCritterAddTrait = campaign == "fallout-1" };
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
            if (world.DialogueReplies.Count > 0)
            {
                if (!world.DialogueReady || world.DialogueStart is not { } start || start.ObjectHandle != serial + 1 ||
                    frames.Count == 0) throw new InvalidDataException("Reply has no matching actor or continuation.");
                var replies = world.DialogueReplies.Select(r =>
                    new ClassicSpokenReply(r.MessageList, r.MessageId, messages.Spoken(r.MessageList, r.MessageId, r.ComposedText))).ToArray();
                var options = world.DialogueOptions.Where(o => Eligible(o.Intelligence, intelligence))
                    .Select(o => new ClassicResponse(o, messages.Spoken(o.MessageList, o.MessageId, o.ComposedText))).ToArray();
                next = new(serial, start, world.DialogueSystemEntered, world.ScriptOverrides, replies, options, frames.Reverse().ToArray());
            }
            else if (world.DialogueOptions.Count > 0) throw new InvalidDataException("Options have no source reply.");
            else if (frames.Count > 0)
            {
                // The selected callback returned without another menu. Resume
                // its waiting parent within this same effect transaction.
                context = context with { ExternalVariables = run.ExternalVariables, ExternalOwners = run.ExternalOwners };
                procedure = null;
                continue;
            }
            else if (world.DialogueStart is not null || world.DialogueSystemEntered)
                throw new NotSupportedException("The actor script did not close its dialogue.");
            return (run with
            {
                ExecutedInstructions = 100000 - remaining,
                MessageEffects = text,
                SoundEffects = sound,
                DialogueFrame = null,
                WorldObjects = world with
                {
                    DialogueReady = false,
                    DialogueSystemEntered = false,
                    DialogueStart = null,
                    DialogueOptions = [],
                    DialogueReplies = []
                }
            }, next);
        }
    }
}
