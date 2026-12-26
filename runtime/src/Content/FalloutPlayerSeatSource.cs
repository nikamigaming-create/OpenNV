using OpenNV.Runtime.Formats.Gamebryo;

namespace OpenNV.Runtime.Content;

/// <summary>How the player sits down, sits, and gets up again: the movement the game's own records choose for a kind of seat.</summary>
internal static class FalloutPlayerSeatSource
{
    internal sealed record Movement(FalloutActorIdleSource Idle, FalloutNifFile File, FalloutNifControllerSequence Sequence, FalloutNifControllerLink? Root, string? Camera);

    /// <param name="state">2 sitting down, 1 sitting, 4 getting up.</param>
    internal static Movement Read(FalloutPluginStack records, FalloutFurnitureIdleTree tree, FalloutFormKey furniture, int marker, int state,
        Func<FalloutCondition, float?> person, Func<string, FalloutNifFile> file, Action<string> told)
    {
        var eyes = false;
        var idle = FalloutActorIdleSource.Resolve(records, tree.Select(Answer));
        if (idle.Objects.Count != 0) told($"held things are not drawn, {idle.Form}");
        var nif = file(idle.AnimationPath);
        var sequence = nif.Roots.Select(nif.ReadObject).OfType<FalloutNifControllerSequence>().First(); // the first belongs to whoever sits, any other to what they hold
        if (!float.IsFinite(sequence.Frequency) || sequence.Frequency <= 0 || sequence.StopTime <= sequence.StartTime) throw new NotSupportedException("Player furniture source clock is unsupported.");
        var root = sequence.ControlledBlocks.SingleOrDefault(link => link.NodeName == sequence.TargetName && link.ControllerType == "NiTransformController");
        string? camera = null;
        if (state == 1)
        {
            eyes = true;
            var seen = FalloutActorIdleSource.Resolve(records, tree.Select(Answer));
            if (seen.Form != idle.Form) camera = seen.AnimationPath;
        }
        return new(idle, nif, sequence, root, camera);

        float Answer(FalloutCondition condition) => condition.Function switch
        {
            159 => state,
            143 => state == 4 ? 21 : 48, // Get Up or Sitting in this physical furniture procedure.
            160 => marker,
            163 => condition.FormArgument1 == furniture ? 1 : 0,
            247 => 0, // This furniture activation has no acquired/used item.
            392 => eyes ? 1 : 0,
            _ => person(condition) ?? Unknown(condition),
        };
        float Unknown(FalloutCondition condition)
        {
            told($"condition {condition.Function} of {condition.Owner.FormKey} is not answered");
            return 0;
        }
    }
}
