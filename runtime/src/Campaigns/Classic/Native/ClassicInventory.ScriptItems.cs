using System.Buffers.Binary;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>An item a source script brought into the world, with its complete instance.</summary>
internal sealed record ClassicGrantedItem(ClassicItemOrigin Origin, ClassicItemLocation Location, int Quantity, uint Flags, int[] InstanceValues,
    [property: System.Text.Json.Serialization.JsonIgnore(Condition = System.Text.Json.Serialization.JsonIgnoreCondition.WhenWritingNull)] int? Program = null);

internal sealed partial class ClassicInventory
{
    // Opening items use small negative serials. Later grants use their own
    // range, so neither can take the identity of an authored MAP object.
    private const int FirstGrant = 1_000_000;
    internal const int CurrencyPid = 41;
    private readonly List<ClassicGrantedItem> _grants = [];

    private int NextGrant => _grants.Count == 0 ? -FirstGrant : checked(_grants.Min(row => row.Origin.Serial) - 1);
    private IReadOnlySet<int> _expected = new HashSet<int>();

    private string GrantId(int serial) => player.MapPath + ":" + serial + ":source";

    /// <summary>Creates items for one unpublished event. Their handles stay valid once the event commits.</summary>
    internal sealed class ScriptItems(ClassicInventory inventory, ClassicPlayerSession session) : IClassicIntObjectFactory
    {
        private readonly ClassicCampaignInitialization.ItemFactory _items = new(session.Catalog, session.Level, true, inventory._definitions) { Scripted = pid => inventory._silentItems.Add(pid) };
        private readonly Dictionary<int, (int Item, int Serial)> _created = [];

        public int Create(ClassicIntObjectCreationRequest request)
        {
            if ((uint)request.Source.Pid >> 24 != 0)
                throw new NotSupportedException($"Source creation for type {(uint)request.Source.Pid >> 24} requires a world owner.");
            var serial = checked(inventory.NextGrant - _created.Count);
            var handle = StackHandle(inventory.GrantId(serial));
            if (!_created.TryAdd(handle, (_items.Create(request), serial)))
                throw new InvalidDataException("INT inventory stack identities collide.");
            return handle;
        }

        public ClassicIntItemInstance? DescribeItem(int handle) => _items.DescribeItem(_created[handle].Item);
        internal int? Serial(int handle) => _created.TryGetValue(handle, out var row) ? row.Serial : null;
        internal ClassicGrantedItem Grant(int handle, int quantity, ClassicIntItemInstance instance, ClassicItemLocation location)
        {
            var item = _items.Item(_created[handle].Item, quantity, instance);
            return new(item.Origin with { Serial = _created[handle].Serial }, location, quantity, item.Object.Flags, item.Object.InstanceValues.ToArray(),
                _items.Requests[_created[handle].Item].Source.ScriptId is > 0 and var script ? script - 1 : null);
        }
    }

    /// <summary>Prototypes of created items that carry a program of their own, which does not run yet.</summary>
    internal IReadOnlyCollection<int> SilentItems => _silentItems;
    private readonly HashSet<int> _silentItems = [];

    internal ScriptItems CreateScriptItems() => new(this, player);

    /// <summary>
    /// Settles every item effect of one event against a copy of the ledger.
    /// Nothing is published until the caller commits the whole event.
    /// </summary>
    internal Action? PrepareScriptItems(ClassicIntWorldObjectState world, ScriptItems? created, IReadOnlySet<int>? born = null)
    {
        var currency = world.CurrencyGrants.Where(row => row.Value != 0).ToArray();
        var births = created is null ? [] : world.ItemInstances.Where(row => created.Serial(row.Key) is not null).OrderByDescending(row => created.Serial(row.Key)).ToArray();
        if (world.HeldItems.Count == 0 && currency.Length == 0 && births.Length == 0) return null;
        var view = new EquipmentView(this, player);
        var before = State;
        ClassicInventoryState after;
        try
        {
            _expected = born ?? new HashSet<int>();
            foreach (var (handle, owners) in world.HeldItems) Settle(view.Entry(handle), owners);
            foreach (var (handle, instance) in births)
            {
                var carried = world.Inventory.SingleOrDefault(row => row.ObjectHandle == handle);
                var placed = world.Objects[handle];
                // A created item that was neither given nor placed has no location to be found at.
                if (carried is null && placed.Tile is < 0 or >= ClassicHexGrid.Count) continue;
                var location = carried is null ? ClassicItemLocation.Ground(player.MapPath, placed.Tile, placed.Elevation)
                    : created!.Serial(carried.OwnerHandle) is { } container ? ClassicItemLocation.Container(player.MapPath, container) : Owner(carried.OwnerHandle);
                // Something handed to a crate of scenery is out of everyone's reach.
                if (location.Kind == "removed" || carried?.Quantity <= 0) continue;
                Admit(created!.Grant(handle, carried?.Quantity ?? 1, instance, location));
            }
            foreach (var (owner, amount) in currency) GrantCurrency(Owner(owner), amount);
            ValidateOwnership();
            ClearAbsentEquipment();
            after = State;
        }
        finally
        {
            RestoreUnchecked(before);
            _expected = new HashSet<int>();
        }
        return () =>
        {
            RestoreUnchecked(after);
            Changed?.Invoke();
            if (LeftHand != before.LeftHand || RightHand != before.RightHand || Armor != before.Armor) EquipmentChanged?.Invoke();
        };
    }

    private ClassicItemLocation Owner(int handle)
    {
        if (handle == int.MaxValue) return ClassicItemLocation.Player;
        if (_expected.Contains(handle)) return ClassicItemLocation.Container(player.MapPath, handle - 1);
        var host = player.Level.Objects.TopLevelObjects.SingleOrDefault(row => row.Serial == handle - 1);
        // What is handed to somebody who has left goes with them.
        if (host is null) return ClassicItemLocation.Removed;
        if (host.Prototype.ObjectType != 1 && (host.Prototype.ObjectType != 0 || Definition(host).Subtype != 1)) return ClassicItemLocation.Removed;
        return ClassicItemLocation.Container(player.MapPath, host.Serial);
    }

    private ClassicItemLocation Below(ClassicInventoryEntry entry)
    {
        if (entry.Location == ClassicItemLocation.Player) return ClassicItemLocation.Ground(player.MapPath, player.Tile, player.Elevation);
        var carrier = player.Level.Objects.TopLevelObjects.Single(row => row.Serial == entry.Location.Host);
        return ClassicItemLocation.Ground(player.MapPath, player.ActorMotion.CurrentTile(carrier), carrier.Elevation);
    }

    private void Settle(ClassicInventoryEntry entry, IReadOnlyDictionary<int, int> owners)
    {
        var retained = owners.Where(row => (row.Key > 0 ? Owner(row.Key) : row.Key == 0 ? ClassicItemLocation.Removed : null) == entry.Location).Sum(row => row.Value);
        if (owners.Values.Any(value => value < 0) || owners.Values.Sum() != entry.Object.Quantity)
            throw new InvalidDataException("A script event did not conserve an item stack.");
        if (retained == entry.Object.Quantity) return;
        // Ammunition is counted in rounds. The open box leaves first and every
        // box that stays behind is full.
        var pack = entry.Definition.Ammo?.PackSize ?? 1;
        var open = entry.Amount - (entry.Object.Quantity - 1) * pack;
        var stacks = Touch(entry.Origin);
        var current = stacks.Single(row => row.Id == entry.Id);
        stacks.Remove(current);
        if (retained != 0) stacks.Add(current with { Amount = retained * pack });
        var whole = retained == 0;
        foreach (var (owner, count) in owners.OrderBy(row => row.Key).Where(row => row.Value != 0))
        {
            var location = owner == 0 ? ClassicItemLocation.Removed : owner == ClassicIntScriptEffects.Ground ? Below(entry) : Owner(owner);
            if (location == entry.Location) continue;
            var amount = checked((count - 1) * pack + (open != 0 ? open : pack));
            open = 0;
            // A stack that moves whole keeps its identity, so a script that
            // retained its reference still names the same object.
            stacks.Add(current with { Id = whole && count == entry.Object.Quantity ? current.Id : NewId(entry.Origin), Location = location, Amount = amount });
        }
        Set(entry.Origin, stacks);
    }

    private void GrantCurrency(ClassicItemLocation location, int amount)
    {
        if (amount < 0) throw new InvalidDataException("A currency grant is negative.");
        // Coins for something that can hold none are lost with it.
        if (location == ClassicItemLocation.Removed) return;
        // Add to coins this ledger already created for the same owner.
        var existing = At(location).FirstOrDefault(row => row.Object.Pid == CurrencyPid && _grants.Any(grant => grant.Origin == row.Origin));
        if (existing is null)
        {
            var definition = Definition(CurrencyPid);
            if (definition.Ammo is not null || definition.Weapon is not null || definition.Script != -1)
                throw new InvalidDataException("The currency prototype is not a plain item.");
            var level = player.Level;
            var prototype = Fallout1NativeObjectGraphReader.ResolvePrototype(player.Catalog, CurrencyPid);
            Admit(new(new(level.Path, level.Sha256, NextGrant, CurrencyPid), location, amount,
                BinaryPrimitives.ReadUInt32BigEndian(player.Catalog.Read(prototype.LogicalPath!, out _).AsSpan(20)),
                definition.Misc is { } misc ? [misc.Charges] : []));
            return;
        }
        var index = _grants.FindIndex(grant => grant.Origin == existing.Origin);
        var grown = _grants[index] with { Quantity = checked(_grants[index].Quantity + amount) };
        var changed = _changes.ContainsKey(Key(existing.Origin)) ? Touch(existing.Origin) : null;
        _grants[index] = grown;
        _originals[Key(grown.Origin)] = (Build(grown), grown.Location);
        if (changed is null) return;
        var at = changed.FindIndex(row => row.Id == existing.Id);
        changed[at] = changed[at] with { Amount = checked(changed[at].Amount + amount) };
        Set(existing.Origin, changed);
    }

    /// <summary>One of a stack becomes another kind of thing, such as an explosive whose timer now runs. Returns the new item's name.</summary>
    internal string Exchange(ClassicInventoryEntry entry, int pid)
    {
        var before = State;
        var level = player.Level;
        var definition = Definition(pid);
        var prototype = Fallout1NativeObjectGraphReader.ResolvePrototype(player.Catalog, pid);
        try
        {
            var stacks = Touch(entry.Origin);
            var at = stacks.FindIndex(row => row.Id == entry.Id);
            var current = stacks[at];
            if (current.Amount == 1) stacks[at] = current with { Location = ClassicItemLocation.Removed };
            else
            {
                stacks[at] = current with { Amount = current.Amount - 1 };
                stacks.Add(current with { Id = NewId(entry.Origin), Amount = 1, Location = ClassicItemLocation.Removed });
            }
            Set(entry.Origin, stacks);
            var origin = new ClassicItemOrigin(level.Path, level.Sha256, NextGrant, pid);
            Admit(new(origin, ClassicItemLocation.Player, 1, BinaryPrimitives.ReadUInt32BigEndian(player.Catalog.Read(prototype.LogicalPath!, out _).AsSpan(20)),
                definition.Misc is { } misc ? [misc.Charges] : []));
            ClearAbsentEquipment();
            Changed?.Invoke();
            return Initial(origin).Id;
        }
        catch
        {
            RestoreUnchecked(before);
            throw;
        }
    }

    /// <summary>Puts a new thing into the bag, for trials. Ammunition is counted in rounds and a gun comes empty.</summary>
    internal string Give(int pid, int amount)
    {
        var definition = Definition(pid);
        var pack = definition.Ammo?.PackSize ?? 1;
        var boxes = (amount + pack - 1) / pack;
        int[] values = definition.Subtype switch { 3 => [0, definition.Weapon!.AmmoPid], 4 => [amount - (boxes - 1) * pack], 5 or 6 => [0], _ => [] };
        var origin = new ClassicItemOrigin(player.Level.Path, player.Level.Sha256, NextGrant, pid);
        Admit(new(origin, ClassicItemLocation.Player, boxes, 0, values));
        Changed?.Invoke();
        return Carried.Single(row => row.Origin == origin).Id;
    }

    private void Admit(ClassicGrantedItem grant)
    {
        var level = player.Residents.Load(grant.Origin.Map);
        if (grant.Origin.Map != level.Path || grant.Origin.Sha256 != level.Sha256 || grant.Origin.Serial > NextGrant || grant.Quantity <= 0)
            throw new InvalidDataException("A script-created item has an invalid identity or quantity.");
        if (grant.Location.Kind == "ground" ? grant.Location.Map is null || grant.Location.Host is not null || grant.Location.Tile is not (>= 0 and < ClassicHexGrid.Count) || grant.Location.Elevation is null
            : grant.Location.Kind == "container" ? grant.Location.Map is null || grant.Location.Host is null || grant.Location.Tile is not null || grant.Location.Elevation is not null
            : grant.Location != ClassicItemLocation.Player)
            throw new InvalidDataException($"Created item {grant.Origin.Pid} has an invalid location: {grant.Location}.");
        if (!_originals.TryAdd(Key(grant.Origin), (Build(grant), grant.Location)))
            throw new InvalidDataException("Created source item identity collided.");
        _grants.Add(grant);
        _createdOrigins.Add(grant.Origin);
        Moved();
    }

    private Fallout1NativeMapObject Build(ClassicGrantedItem grant)
    {
        var prototype = Fallout1NativeObjectGraphReader.ResolvePrototype(player.Catalog, grant.Origin.Pid);
        var bytes = player.Catalog.Read(prototype.LogicalPath!, out _);
        var definition = Definition(grant.Origin.Pid);
        var payload = definition.Subtype switch { 3 => 2, 4 or 5 or 6 => 1, _ => 0 };
        if (grant.InstanceValues.Length != payload) throw new InvalidDataException("A script-created item has the wrong instance payload.");
        return new(grant.Origin.Serial, 0, "source-INT-created", grant.Origin.Serial, grant.Location.Tile ?? -1, 0, 0, 0, 0, prototype.Fid!.Value, grant.Flags,
            grant.Location.Elevation ?? 0, grant.Origin.Pid, uint.MaxValue, 0, 0, grant.InstanceValues, 0, prototype, [], grant.Quantity,
            BinaryPrimitives.ReadInt32BigEndian(bytes.AsSpan(12)), BinaryPrimitives.ReadInt32BigEndian(bytes.AsSpan(16)));
    }

    // Grants are part of the rollback state: an abandoned event must leave no
    // item identity behind.
    private void RestoreGrants(ClassicGrantedItem[] grants)
    {
        foreach (var grant in _grants)
        {
            _originals.Remove(Key(grant.Origin));
            _createdOrigins.Remove(grant.Origin);
            Moved();
        }
        _grants.Clear();
        _bound.Clear();
        foreach (var grant in grants) Admit(grant with { InstanceValues = (int[])grant.InstanceValues.Clone() });
    }
}
