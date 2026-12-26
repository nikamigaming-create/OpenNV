using System.Buffers.Binary;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Content.Definitions;
using OpenNV.Runtime.Gameplay.State;

namespace OpenNV.Runtime.World.Cells;

/// <summary>Everything somebody has for sale: their counter, what stands in boxes of theirs about the place, and what lies there loose.</summary>
internal sealed class FalloutShop
{
    private readonly FalloutPluginStack _records;
    private readonly FalloutReferenceWorld _world;
    private readonly FalloutFormKey _money;
    private readonly FalloutTradeKinds _kinds;
    private readonly bool _pockets;
    private readonly int _level;
    private readonly FalloutGlobalState? _globals;
    private readonly List<FalloutPlayerInventory> _boxes = [];
    private readonly List<(FalloutFormKey Reference, FalloutFormKey Form, FalloutItemVariant Stack, FalloutPlayerInventory Shown)> _loose = [];

    internal FalloutShop(FalloutPluginStack records, FalloutReferenceWorld world, FalloutFormKey merchant, FalloutFormKey? counter, FalloutFormKey money,
        int level, FalloutGlobalState? globals = null)
    {
        _records = records;
        _world = world;
        _money = money;
        _level = level;
        _globals = globals;
        _pockets = counter is null;
        // Who has no box to sell from sells from their pockets.
        Counter = world.Inventory(counter ?? merchant, level, globals).Contents;
        var state = world.Get(merchant);
        FalloutPluginRecord From(FalloutActorTemplateGroup group) => FalloutActorTemplateOwner.Resolve(records, records.GetEffective(state.Base), (ushort)group, state.Templates);
        _kinds = FalloutTrades.Of(records, From(FalloutActorTemplateGroup.AiData), From(FalloutActorTemplateGroup.Traits));
        foreach (var (reference, box) in world.Wares(merchant, counter))
            if (box) _boxes.Add(world.Inventory(reference, level, globals).Contents);
            else
            {
                var form = world.Get(reference).Base;
                var stack = world.PlacedStack(reference) with { Owner = null, Global = null, FactionRank = null };
                var shown = new FalloutPlayerInventory();
                shown.Add(records, form, stack.Count, level, true, globals, stack);
                _loose.Add((reference, form, stack, shown));
            }
    }

    /// <summary>Where their money is and where all that is sold to them goes.</summary>
    internal FalloutPlayerInventory Counter { get; }

    internal int Money => Counter.Item(_money)?.Count ?? 0;

    /// <summary>What they offer, as one list.</summary>
    internal IReadOnlyList<FalloutCampaignItem> Items => [.. Stocks().SelectMany(stock => stock.Items).Select(item => item.FormKey).Distinct()
        .Where(form => form != _money && (FalloutTrades.Kind(_records, _records.GetEffective(form)) & _kinds) != 0).Select(Item).OfType<FalloutCampaignItem>()];

    /// <summary>All there is of a thing. What stands on the counter goes first, so the price of several is that of the ones handed over.</summary>
    internal FalloutCampaignItem? Item(FalloutFormKey form)
    {
        FalloutCampaignItem? all = null;
        foreach (var item in Stocks().Select(stock => stock.Item(form)).OfType<FalloutCampaignItem>())
            if (!Worn(item)) all = all is null ? item : all with { Count = checked(all.Count + item.Count), Variants = [.. all.Variants ?? [new(all.Count)], .. item.Variants ?? [new(item.Count)]] };
        return all;
    }

    /// <summary>Puts on the counter whatever of these is not there yet, so the trade itself is one exchange that succeeds or fails as a whole.</summary>
    internal void Fetch(IEnumerable<FalloutTradeTransfer> bought)
    {
        foreach (var row in bought)
        {
            var missing = row.Count - (Counter.Item(row.Form)?.Count ?? 0);
            foreach (var box in _boxes)
            {
                if (missing <= 0) break;
                if (box.Item(row.Form) is not { } held) continue;
                var taken = Math.Min(missing, held.Count);
                box.TransferTo(Counter, row.Form, taken);
                missing -= taken;
            }
            while (missing > 0 && _loose.FindIndex(thing => thing.Form == row.Form) is >= 0 and var index)
            {
                var thing = _loose[index];
                _world.TakeFromShelf(thing.Reference, Counter, thing.Stack, _level, _globals);
                _loose.RemoveAt(index);
                missing -= thing.Stack.Count;
            }
            if (missing > 0) throw new InvalidOperationException("What was to be bought is not there any more.");
        }
    }

    private bool Worn(FalloutCampaignItem item) => _pockets && item.FormKey != _money && Counter.Equipped.Contains(item.RuntimeFormId);

    private IEnumerable<FalloutPlayerInventory> Stocks() => [Counter, .. _boxes, .. _loose.Select(thing => thing.Shown)];
}

internal sealed partial class FalloutReferenceWorld
{
    /// <summary>The boxes and loose things in the place where somebody is that are theirs by name and that they can sell.</summary>
    internal IReadOnlyList<(FalloutFormKey Reference, bool Box)> Wares(FalloutFormKey merchant, FalloutFormKey? counter)
    {
        var who = Get(merchant);
        var place = ReferenceSpatialCell(who);
        var found = new List<(FalloutFormKey, bool)>();
        foreach (var thing in ResidentSnapshot())
        {
            if (thing.Reference == counter || !records.TryGetEffective(thing.Base, out var kind)) continue;
            var box = kind.Signature == "CONT";
            if (!box && !IsInventoryItem(kind.Signature) || !CanActivate(thing.Reference) || ReferenceSpatialCell(thing) != place) continue;
            if (Ownership(thing.Reference) is { Global: null } held && (held.Owner == who.Base || held.Owner == merchant)) found.Add((thing.Reference, box));
        }
        return found;
    }

    /// <summary>What is picked up with a thing that lies in the world: how many, in what state, and whose.</summary>
    internal FalloutItemVariant PlacedStack(FalloutFormKey reference)
    {
        var fields = records.GetEffective(reference).ReadSubrecords().ToArray();
        ReadOnlyMemory<byte> Field(string signature, string what)
        {
            var data = fields.SingleOrDefault(field => field.Signature == signature).Data;
            return data.Length is 0 or 4 ? data : throw new InvalidDataException($"Item {what} has an invalid extent.");
        }
        var count = Field("XCNT", "count");
        var health = Field("XHLP", "health");
        var ownership = Ownership(reference);
        var stack = new FalloutItemVariant(count.IsEmpty ? 1 : BinaryPrimitives.ReadInt32LittleEndian(count.Span),
            health.IsEmpty ? null : BinaryPrimitives.ReadSingleLittleEndian(health.Span) / 100, ownership.Owner, ownership.Global, ownership.FactionRank);
        return stack.Count == 1 ? stack with { ScriptState = Remembered(Get(reference)) } : stack;
    }

    /// <summary>Its owner takes a loose thing to sell it.</summary>
    internal void TakeFromShelf(FalloutFormKey reference, FalloutPlayerInventory counter, FalloutItemVariant stack, int level, FalloutGlobalState? globals)
    {
        var instance = Get(reference);
        if (instance.Taken || !CanActivate(reference)) throw new InvalidOperationException("What was to be bought is not there any more.");
        counter.Add(records, instance.Base, stack.Count, level, true, globals, stack);
        instance.Taken = true;
    }
}
