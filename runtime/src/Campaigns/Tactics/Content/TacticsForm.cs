using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Content;

/// <summary>
/// The filled-in form of one thing. It remembers what it was asked for, so that in the end it can name whatever nobody has understood.
/// A question about something that is not filled in gets no answer: then the thing has the game's usual value, which stands in no file.
/// </summary>
internal sealed class TacticsForm(TacticsFields fields)
{
    private readonly HashSet<string> _asked = new(StringComparer.Ordinal);
    private readonly List<string> _within = [];

    internal bool? Switch(string name) => IsFilled(name) ? fields.Switch(name) : null;
    internal int? Whole(string name) => IsFilled(name) ? fields.Whole(name) : null;
    internal float? Number(string name) => IsFilled(name) ? fields.Number(name) : null;
    internal TacticsLink? Link(string name) => IsFilled(name) ? fields.Link(name) : null;

    /// <summary>Whether something is linked or written out there. That does not count as a question about it.</summary>
    internal bool Holds(string name) => IsWrittenOut(name) || fields.Link(name) is not null;

    /// <summary>A text, or nothing where it is missing or empty.</summary>
    internal string? Text(string name) => IsFilled(name) && fields.Text(name) is { Length: > 0 } text ? text : null;

    /// <summary>Anything else, whose bytes are read by whoever asks for it.</summary>
    internal TacticsReader? Reader(string name, TacticsFieldKind kind) => IsFilled(name) ? fields.Reader(name, kind) : null;

    internal bool IsWrittenOut(string name) => fields.Has(name) && fields.Carried(name) is not null;

    /// <summary>An entity that is written out within this one, as files do that hold no others.</summary>
    internal TacticsEntity? Carried(string name) => IsFilled(name) && fields.Carried(name) is { } reader ? TacticsEntity.ReadOne(reader) : null;

    internal TacticsAttributes Attributes(string name)
    {
        if (!IsFilled(name) || fields.Table(name) is not { } table) return TacticsAttributes.None;
        var attributes = TacticsAttributes.Read(table);
        Keep(name, attributes.NotUnderstood);
        return attributes;
    }

    /// <summary>Reads a form within this one. What is not understood in there counts as not understood here.</summary>
    internal T? Within<T>(string name, Func<TacticsForm, T> read)
        where T : class
    {
        if (!IsFilled(name) || fields.Table(name) is not { } table) return null;
        var form = new TacticsForm(table);
        var inside = read(form);
        Keep(name, form.NotUnderstood());
        return inside;
    }

    /// <summary>Notes that the running game takes for itself, and that say nothing about the thing.</summary>
    internal void Pass(params ReadOnlySpan<string> names)
    {
        foreach (var name in names) _asked.Add(name);
    }

    internal IReadOnlyList<string> NotUnderstood() =>
        [.. fields.All.Where(field => !_asked.Contains(field.Name) && !IsEmpty(field)).Select(field => $"{field.Name} ({field.Kind})").Distinct(), .. _within.Distinct()];

    private bool IsFilled(string name)
    {
        _asked.Add(name);
        return fields.Has(name);
    }

    private void Keep(string name, IReadOnlyList<string> notUnderstood) => _within.AddRange(notUnderstood.Select(inner => $"{name}: {inner}"));

    private static bool IsEmpty(TacticsField field) => field.Kind == TacticsFieldKind.Table && field.Bytes.Length == sizeof(int);
}
