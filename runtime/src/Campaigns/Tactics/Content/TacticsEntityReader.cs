using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Content;

/// <summary>
/// Makes people and things of what the files say. In a mission one entity links to another by its slot;
/// a file of its own holds everything that belongs to it written out inside.
/// </summary>
internal sealed class TacticsEntityReader(IReadOnlyDictionary<int, TacticsEntity> bySlot)
{
    private readonly List<string> _notUnderstood = [];
    private readonly HashSet<int> _given = [];

    /// <summary>What was not understood in things that have no record of their own: bags and minds.</summary>
    internal IReadOnlyList<string> NotUnderstood => _notUnderstood;

    /// <summary>The linked entity, unless something else has its slot by now.</summary>
    internal TacticsEntity? Find(TacticsLink link)
    {
        if (!bySlot.TryGetValue(link.Slot, out var entity) || entity.Use != link.Use) return null;
        _given.Add(link.Slot);
        return entity;
    }

    /// <summary>Whether somebody or something has asked for it as their own.</summary>
    internal bool IsSomebodys(TacticsEntity entity) => _given.Contains(entity.Slot);

    internal TacticsItem? Item(TacticsForm form, string name)
    {
        if (Belonging(form, name) is not { } entity) return null;
        if (TacticsItem.Kinds.Contains(entity.Kind)) return TacticsItem.Read(entity, this);
        _notUnderstood.Add($"{name} holds a {entity.Kind}");
        return null;
    }

    internal IReadOnlyList<TacticsCarried> Inventory(TacticsForm form, string name)
    {
        if (Belonging(form, name) is not { } bag) return [];
        var content = new TacticsForm(bag.Values);
        TacticsPlaced.Read(bag, content);
        var things = new List<TacticsCarried>();
        for (var number = 0; number < (content.Whole("IListSz") ?? 0); number++)
        {
            var count = content.Whole($"ILinkCnt{number}") ?? 1;
            if (Item(content, $"ILink{number}") is { } item) things.Add(new(item, count));
        }
        _notUnderstood.AddRange(content.NotUnderstood().Select(field => $"{bag.Kind}: {field}"));
        return things;
    }

    internal TacticsMind? Mind(TacticsForm form, string name)
    {
        if (Belonging(form, name) is not { Kind: "BaseAI" } entity) return null;
        var (mind, notUnderstood) = TacticsMind.Read(entity, this);
        _notUnderstood.AddRange(notUnderstood.Select(field => $"{entity.Kind}: {field}"));
        return mind;
    }

    private TacticsEntity? Belonging(TacticsForm form, string name) => form.IsWrittenOut(name) ? form.Carried(name) : form.Link(name) is { } link ? Find(link) : null;
}
