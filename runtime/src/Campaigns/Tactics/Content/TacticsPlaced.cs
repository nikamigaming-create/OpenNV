using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Content;

/// <summary>Where something stands and which way it looks. In metres, with Y up and Z into the picture.</summary>
internal readonly record struct TacticsStand(TacticsTriple Place, TacticsTriple Ahead);

/// <summary>What everything in a mission has.</summary>
/// <param name="Slot">Its number in the mission. Something from a file of its own has none and says 0.</param>
/// <param name="Kind">What the game calls this kind of thing.</param>
/// <param name="Name">The key of its name and its description in the texts: name_... and desc_...</param>
/// <param name="Tag">What the triggers call it. Several may have the same one.</param>
/// <param name="File">The file it was made from.</param>
/// <param name="Player">The number of the side it belongs to.</param>
/// <param name="Stand">Nothing for what is carried by somebody.</param>
/// <param name="Trap">The trap that is fastened to it.</param>
/// <param name="NotUnderstood">Every value that is written for it and that nobody reads yet.</param>
internal sealed record TacticsPlaced(int Slot, string Kind, string? Name, string? InnerName, string? Tag, string? File, string? Type, string? Sprite, int Sequence, int? Turn,
    int? Player, TacticsStand? Stand, TacticsLink? Attached, TacticsLink? Trap, TacticsLink? Vehicle)
{
    internal IReadOnlyList<string> NotUnderstood { get; init; } = [];

    /// <summary>Reads what everything has. The rest of the form is then read by its own kind.</summary>
    internal static TacticsPlaced Read(TacticsEntity entity, TacticsForm form)
    {
        form.Pass("ImageRect", "Next Engine Think", "Next Game Think", "NextGameThinkLo", "motileflags", "sequenceFrame", "animationFrame", "gsid", "seed", "NLCount", "bound");
        var stand = form.Reader("frame", TacticsFieldKind.Frame) is null ? (TacticsStand?)null : new(Triple(entity.Place), Triple(entity.Ahead));
        return new(entity.Slot, entity.Kind, form.Text("Display Name"), form.Text("Internal Name"), form.Text("Tag Name"), form.Text("EntPath"), form.Text("Item Type"),
            form.Text("Sprite"), form.Whole("sequenceIndex") ?? 0, form.Whole("animationRotation"), form.Whole("Player Index"), stand, Fastened(form, "Attached"), Fastened(form, "Trap"), Fastened(form, "Vehicle"));
    }

    private static TacticsTriple Triple((float X, float Y, float Z) numbers) => new(numbers.X, numbers.Y, numbers.Z);

    /// <summary>Files of their own write out here what is fastened, and that is read elsewhere.</summary>
    private static TacticsLink? Fastened(TacticsForm form, string name) => form.IsWrittenOut(name) ? null : form.Link(name);
}

/// <summary>The four colours a sprite is dyed with. Nothing where the usual one is meant.</summary>
internal sealed record TacticsDyes(TacticsDyed? Base, TacticsDyed? Skin, TacticsDyed? Hair, TacticsDyed? Team)
{
    internal static TacticsDyes Read(TacticsForm form) => new(One(form, "Base"), One(form, "Skin"), One(form, "Hair"), One(form, "Team"));

    private static TacticsDyed? One(TacticsForm form, string name) =>
        form.Reader(name, TacticsFieldKind.Dye) is { } reader ? new(reader.Triple(), reader.Float(), reader.Float()) : null;
}

/// <param name="First">Two more numbers of the dye, which only the painting of the sprites uses.</param>
internal sealed record TacticsDyed(TacticsTriple Colour, float First, float Second);
