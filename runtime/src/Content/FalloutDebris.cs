namespace OpenNV.Runtime.Content;

/// <summary>The pieces that fly off when something breaks or bursts, each with how likely it is.</summary>
internal sealed record FalloutDebris(FalloutFormKey Form, IReadOnlyList<(byte Percent, string Model, byte Flags)> Pieces)
{
    internal static FalloutDebris Read(FalloutPluginStack records, FalloutFormKey form)
    {
        var record = records.GetEffective(form);
        if (record.Signature != "DEBR") throw new InvalidDataException("Debris is not a DEBR.");
        var pieces = new List<(byte, string, byte)>();
        foreach (var data in record.ReadSubrecords().Where(field => field.Signature == "DATA").Select(field => field.Data))
        {
            if (data.Length < 3 || data.Span[^2] != 0) throw new InvalidDataException("Debris piece extent is invalid.");
            var model = FalloutPlugin.DecodeZeroTerminated(data.Span[1..^1], "debris model").Replace('\\', '/');
            if (model.Length == 0) continue;
            if (model.Contains(':') || model.StartsWith('/') || model.Split('/').Any(part => part is ".." or ".")) throw new InvalidDataException("Debris model leaves the owned namespace.");
            pieces.Add((data.Span[0], model.StartsWith("meshes/", StringComparison.OrdinalIgnoreCase) ? model : "meshes/" + model, data.Span[^1]));
        }
        return new(form, pieces);
    }

    /// <summary>One piece, by a number between nothing and one; those that are likelier come up oftener.</summary>
    internal string? Pick(float unit)
    {
        var all = Pieces.Sum(piece => piece.Percent);
        if (Pieces.Count == 0) return null;
        if (all == 0) return Pieces[(int)(unit * Pieces.Count)].Model;
        var left = unit * all;
        foreach (var piece in Pieces)
        {
            if (left < piece.Percent) return piece.Model;
            left -= piece.Percent;
        }
        return Pieces[^1].Model;
    }
}
