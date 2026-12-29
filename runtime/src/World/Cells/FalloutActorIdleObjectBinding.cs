using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;

namespace OpenNV.Runtime.World.Cells;

/// <summary>
/// What somebody holds while a movement plays. It is built again from its source, and its place in the hand belongs to the saved movement.
/// Something that also moves by itself, such as a scribbling pencil or a glass, starts its own motion over.
/// </summary>
internal sealed record FalloutActorIdleObjectBinding(FalloutFormKey Form, string RecordSha256,
    string Resource, string Sha256)
{
    internal void Validate()
    {
        if (!FalloutActorFurnitureContinuation.ValidKey(Form) ||
            !FalloutActorFurnitureContinuation.ValidHash(RecordSha256) ||
            !FalloutActorFurnitureContinuation.ValidHash(Sha256) || string.IsNullOrWhiteSpace(Resource))
            throw new InvalidDataException("Saved idle animation object has invalid source ownership.");
    }

    internal void ValidateModel(FalloutNifFile source)
    {
        Validate();
        if (!Sha256.Equals(source.Sha256, StringComparison.OrdinalIgnoreCase))
            throw new InvalidDataException("Saved idle animation object differs from its winning NIF.");
    }

    internal static void ValidateSources(FalloutPluginStack records, FalloutActorIdleSource source,
        IReadOnlyList<FalloutActorIdleObjectBinding>? saved)
    {
        var bindings = saved ?? [];
        if (bindings.Count != source.Objects.Count || bindings.Any(value => value is null) ||
            bindings.Select(value => value.Form).Distinct().Count() != bindings.Count)
            throw new InvalidDataException("Saved idle animation objects differ from the winning attachment set.");
        for (var index = 0; index < bindings.Count; ++index)
        {
            var binding = bindings[index];
            var expected = source.Objects[index];
            binding.Validate();
            var record = records.GetEffective(expected.Form);
            if (binding.Form != expected.Form || record.Signature != "ANIO" ||
                FalloutActorFurnitureContinuation.RecordHash(record) != binding.RecordSha256 ||
                !binding.Resource.Equals(expected.ModelPath, StringComparison.OrdinalIgnoreCase))
                throw new InvalidDataException("Saved idle animation object differs from its winning ANIO declaration.");
        }
    }
}
