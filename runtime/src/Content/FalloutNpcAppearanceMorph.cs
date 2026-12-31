using OpenNV.Runtime.Formats.FaceGen;

namespace OpenNV.Runtime.Content;

internal sealed record FalloutNpcAppearanceMorphSource(string LogicalPath, string ResourceOwner,
    FalloutEgmFile Geometry);

internal static class FalloutNpcAppearanceMorph
{
    // A combined installation can supply an older optional equipment morph with no
    // matching NIF. Never apply a shorter table to the winning armor's vertex order.
    // Required head, body and expression inputs retain the strict geometry checks.
    internal static bool IsForeignArmorTable(string role, string model, string table,
        int vertices, int basis, bool expressions)
    {
        if (role is not ("armor" or "armor-addon") || expressions || basis <= 0 || vertices <= basis)
            return false;
        int a = model.IndexOf("::", StringComparison.Ordinal);
        int b = table.IndexOf("::", StringComparison.Ordinal);
        return a > 0 && b > 0 && !model.AsSpan(0, a).Equals(table.AsSpan(0, b), StringComparison.OrdinalIgnoreCase);
    }

    /// <summary>
    /// Statistical morphs are a companion resource of the selected source model.
    /// MODD identifies model body regions, not the presence of an EGM file.
    /// </summary>
    internal static FalloutNpcAppearanceMorphSource? Resolve(RuntimeLiveContentSource source,
        FalloutNpcAppearancePart part, string? selectedShape = null)
    {
        if (part.ModelPath is not { } model || !model.EndsWith(".nif", StringComparison.OrdinalIgnoreCase))
            throw new InvalidDataException("NPC morph resolution requires the selected source NIF model.");
        if (part.Role == "hair" && selectedShape is null)
            throw new InvalidDataException("Hair EGM resolution requires the equipped shape selection.");
        var path = selectedShape is null ? Path.ChangeExtension(model, ".egm") :
            model[..^4] + selectedShape.ToLowerInvariant() + ".egm";
        return source.TryRead(path, null, out var bytes, out var owner)
            ? new FalloutNpcAppearanceMorphSource(path, owner, FalloutEgmFile.Read(bytes))
            : null;
    }
}
