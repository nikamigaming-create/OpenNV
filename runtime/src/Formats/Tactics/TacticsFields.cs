namespace OpenNV.Runtime.Formats.Tactics;

/// <summary>What a field holds. The numbers are the ones the files use.</summary>
internal enum TacticsFieldKind
{
    Switch = 1,
    Number = 2,
    Whole = 3,
    Text = 4,
    Colour = 5,
    Dye = 6,
    Sprite = 8,
    Choice = 9,
    Table = 11,
    Link = 12,
    Frame = 13,
    Box = 14,
    Side = 17,
    Amount = 18,
    Tagged = 19,
    Quality = 20,
    Zone = 21,
    Change = 22,
    MissionFile = 25,
    Sound = 26,
}

internal readonly record struct TacticsField(string Name, TacticsFieldKind Kind, byte[] Bytes);

/// <summary>Another entity of the same mission, by its slot. How often the slot had been used tells it from those before it.</summary>
internal readonly record struct TacticsLink(int Slot, int Use);

/// <summary>Everything a file says about one thing, by name. What is left at its usual value is not written at all.</summary>
internal sealed class TacticsFields
{
    /// <summary>Under this name the game keeps what it does not write field by field.</summary>
    internal const string Packed = "esbin";

    internal static readonly TacticsFields None = new([]);

    private readonly Dictionary<string, TacticsField> _byName;

    private TacticsFields(TacticsField[] all)
    {
        All = all;
        _byName = new(all.Length, StringComparer.Ordinal);
        // Written twice, the later one counts.
        foreach (var field in all) _byName[field.Name] = field;
    }

    /// <summary>All of them in the order of the file.</summary>
    internal IReadOnlyList<TacticsField> All { get; }

    internal byte[] this[string name] => _byName[name].Bytes;

    internal bool Has(string name) => _byName.ContainsKey(name);

    internal static TacticsFields Read(TacticsReader reader)
    {
        if (reader.Part("<esh>") != 1) throw reader.Wrong("the values have an unknown version");
        var fields = new TacticsField[reader.Count(12)];
        for (var number = 0; number < fields.Length; number++)
        {
            var name = reader.Text();
            var kind = (TacticsFieldKind)reader.Int();
            var bytes = reader.Take(reader.Count(1)).ToArray();
            if (!Fits(kind, bytes)) throw reader.Wrong($"{name} is of kind {(int)kind} and {bytes.Length} bytes long, which is unknown");
            fields[number] = new(name, kind, bytes);
        }
        return new(fields);
    }

    internal bool Switch(string name) => Of(name, TacticsFieldKind.Switch) is { } bytes && bytes[0] != 0;

    internal int Whole(string name, int otherwise = 0) => Reader(name, TacticsFieldKind.Whole)?.Int() ?? otherwise;

    internal float Number(string name, float otherwise = 0) => Reader(name, TacticsFieldKind.Number)?.Float() ?? otherwise;

    /// <summary>Text of any kind: free text, a choice from a list, or the name of a sprite, a sound, a zone or a tagged thing.</summary>
    internal string? Text(string name) => _byName.TryGetValue(name, out var field) && IsText(field.Kind) ? new TacticsReader(field.Bytes, name).Text() : null;

    internal TacticsLink? Link(string name) => Reader(name, TacticsFieldKind.Link) is { } reader ? ReadLink(reader) : null;

    /// <summary>A table within this one, or nothing where there is none or it is packed or empty.</summary>
    internal TacticsFields? Table(string name)
    {
        if (Inside(name, TacticsFieldKind.Table) is not { Left: > 0 } reader || !reader.IsAt("<esh>")) return null;
        var table = Read(reader);
        return reader.Left == 0 ? table : throw reader.Wrong("something follows the table");
    }

    /// <summary>What the game packed under this name, without its length.</summary>
    internal TacticsReader? Inside(string name) => Inside(name, TacticsFieldKind.Table);

    /// <summary>Entity files hold other entities whole, where missions only link to them.</summary>
    internal TacticsReader? Carried(string name) =>
        _byName.TryGetValue(name, out var field) && field.Kind == TacticsFieldKind.Text && Inside(name, TacticsFieldKind.Text) is { } reader && reader.IsAt("<entity>") ? reader : null;

    internal TacticsReader? Reader(string name, TacticsFieldKind kind) => Of(name, kind) is { } bytes ? new(bytes, name) : null;

    private TacticsReader? Inside(string name, TacticsFieldKind kind)
    {
        if (Reader(name, kind) is not { } reader) return null;
        reader.Int();
        return reader;
    }

    private byte[]? Of(string name, TacticsFieldKind kind)
    {
        if (!_byName.TryGetValue(name, out var field)) return null;
        return field.Kind == kind ? field.Bytes : throw new InvalidDataException($"{name} is a {field.Kind} and not a {kind}.");
    }

    /// <summary>The first slot stands for nothing at all.</summary>
    private static TacticsLink? ReadLink(TacticsReader reader) => new TacticsLink(reader.Short(), reader.Short()) is { Slot: > 0 } link ? link : null;

    private static bool IsText(TacticsFieldKind kind) => kind is TacticsFieldKind.Text or TacticsFieldKind.Choice or TacticsFieldKind.Sprite
        or TacticsFieldKind.Tagged or TacticsFieldKind.Zone or TacticsFieldKind.MissionFile or TacticsFieldKind.Sound;

    private static bool Fits(TacticsFieldKind kind, byte[] bytes) => kind switch
    {
        TacticsFieldKind.Switch => bytes.Length == 1,
        TacticsFieldKind.Side => bytes.Length == 2,
        TacticsFieldKind.Number or TacticsFieldKind.Whole or TacticsFieldKind.Link => bytes.Length == 4,
        TacticsFieldKind.Amount or TacticsFieldKind.Change => bytes.Length == 5,
        TacticsFieldKind.Colour => bytes.Length == 12,
        TacticsFieldKind.Box => bytes.Length == 16,
        TacticsFieldKind.Dye => bytes.Length == 20,
        TacticsFieldKind.Frame => bytes.Length == 48,
        TacticsFieldKind.Table => bytes.Length >= 4 && BitConverter.ToInt32(bytes) == bytes.Length - 4,
        TacticsFieldKind.Quality => IsTexts(bytes, 2),
        _ => IsText(kind) && IsTexts(bytes, 1),
    };

    private static bool IsTexts(byte[] bytes, int count)
    {
        var reader = new TacticsReader(bytes, "a text");
        try
        {
            for (var number = 0; number < count; number++) reader.Text();
        }
        catch (InvalidDataException)
        {
            return false;
        }
        return reader.Left == 0;
    }
}
