using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>What residents hold, fire, throw and lose.</summary>
internal sealed partial class ClassicInventory
{
    // Authored hands stay in the map. An entry here replaces them; an empty
    // name is a character that put its weapon away.
    private readonly Dictionary<string, string> _residentHands = new(StringComparer.Ordinal);
    private string HandKey(int serial) => player.MapPath + ":" + serial;

    internal ClassicInventoryEntry? ResidentHeld(int serial)
    {
        var carried = At(ClassicItemLocation.Container(player.MapPath, serial));
        if (_residentHands.TryGetValue(HandKey(serial), out var id)) return id.Length == 0 ? null : carried.SingleOrDefault(row => row.Id == id);
        return carried.FirstOrDefault(row => (row.Object.Flags & 0x02000000) != 0 && row.Definition.Weapon is not null) ??
            carried.FirstOrDefault(row => (row.Object.Flags & 0x01000000) != 0 && row.Definition.Weapon is not null);
    }

    internal void WieldResident(int serial, string? id)
    {
        if (id is not null && At(ClassicItemLocation.Container(player.MapPath, serial)).All(row => row.Id != id))
            throw new InvalidOperationException("A character cannot hold what it does not carry.");
        _residentHands[HandKey(serial)] = id ?? "";
        ResidentArmed?.Invoke(serial);
    }

    internal event Action<int>? ResidentArmed;

    /// <summary>Damage protection of armor a script put on a resident.</summary>
    internal ClassicArmorDefinition? ResidentArmor(int serial) => _residentHands.TryGetValue(HandKey(serial) + ":armor", out var id)
        ? At(ClassicItemLocation.Container(player.MapPath, serial)).SingleOrDefault(row => row.Id == id)?.Definition.Armor : null;

    internal void RequireWield(int actor, int item, IReadOnlySet<int>? born = null)
    {
        if (item == 0 || born?.Contains(actor) == true) return;
        // The item may have been created and handed over by this same event.
        if (actor != ClassicFighter.Player && !player.Level.Objects.TopLevelObjects.Any(row => row.Serial == actor - 1 && row.Prototype.ObjectType == 1))
            throw new NotSupportedException("A script arms a character without its runtime owner.");
    }

    internal void ScriptWield(int actor, int item)
    {
        var entry = item == 0 ? null : Carrying(actor).SingleOrDefault(row => StackHandle(row.Id) == item);
        // Taking up something the character does not have changes nothing.
        if (item != 0 && entry is null) return;
        if (actor != ClassicFighter.Player)
        {
            if (entry?.Definition.Armor is not null) _residentHands[HandKey(actor - 1) + ":armor"] = entry.Id;
            else WieldResident(actor - 1, entry?.Id);
            return;
        }
        if (entry is null)
        {
            if (ActiveHand == 0) RightHand = null; else LeftHand = null;
        }
        else if (entry.Definition.Armor is not null) Armor = entry.Id;
        else
        {
            if (LeftHand == entry.Id) LeftHand = null;
            RightHand = entry.Id;
        }
        Changed?.Invoke();
        EquipmentChanged?.Invoke();
    }

    private IReadOnlyList<ClassicInventoryEntry> Carrying(int handle) => handle == ClassicFighter.Player ? Carried
        : At(ClassicItemLocation.Container(player.MapPath, handle - 1));

    /// <summary>Everything a companion carries, holds and wears goes with it to another map.</summary>
    internal void Forget(string map)
    {
        foreach (var place in Placed.Keys.Where(place => place.Map == map).ToArray())
            foreach (var entry in At(place).ToArray()) Move(entry, ClassicItemLocation.Removed, entry.Amount);
    }

    internal void Succeed(string from, int serial, string to, int arrived)
    {
        foreach (var entry in At(ClassicItemLocation.Container(from, serial)).ToArray())
        {
            if (!_residentHands.ContainsKey($"{from}:{serial}") && (entry.Object.Flags & 0x03000000) != 0 && entry.Definition.Weapon is not null) _residentHands[$"{to}:{arrived}"] = entry.Id;
            Move(entry, ClassicItemLocation.Container(to, arrived), entry.Amount);
        }
        foreach (var kind in new[] { "", ":armor" })
            if (_residentHands.Remove($"{from}:{serial}{kind}", out var held)) _residentHands[$"{to}:{arrived}{kind}"] = held;
    }

    /// <summary>What a character carries besides what it holds or wears.</summary>
    internal IReadOnlyList<ClassicInventoryEntry> Pockets(int serial)
    {
        var held = ResidentHeld(serial)?.Id;
        _residentHands.TryGetValue(HandKey(serial) + ":armor", out var worn);
        return [.. At(ClassicItemLocation.Container(player.MapPath, serial)).Where(row => row.Id != held && row.Id != worn && (row.Object.Flags & 0x07000000) == 0)];
    }

    /// <summary>Finds an item by name wherever it is now, unless it is used up.</summary>
    internal ClassicInventoryEntry? Whereabouts(string id)
    {
        foreach (var stack in _changes.Values.SelectMany(row => row.Stacks).Where(row => row.Id == id))
            return stack.Location.Kind == "removed" || stack.Amount <= 0 ? null : Entry(stack);
        foreach (var origin in _createdOrigins)
            if (!_changes.ContainsKey(Key(origin)) && Initial(origin) is { Amount: > 0 } first && first.Id == id) return Entry(first);
        return null;
    }

    internal void Hand(ClassicInventoryEntry entry, ClassicItemLocation destination, int amount) => Transfer(entry, destination, amount);

    /// <summary>Both sides of a trade change hands together or not at all.</summary>
    internal bool Swap(IReadOnlyList<(ClassicInventoryEntry Entry, int Amount)> goods, IReadOnlyList<(ClassicInventoryEntry Entry, int Amount)> offer, ClassicItemLocation merchant)
    {
        var before = State;
        var weight = Weight;
        try
        {
            foreach (var (entry, amount) in offer) Move(entry, merchant, amount);
            foreach (var (entry, amount) in goods) Move(entry, ClassicItemLocation.Player, amount);
        }
        catch
        {
            RestoreUnchecked(before);
            throw;
        }
        if (Weight <= Capacity || Weight <= weight) return true;
        RestoreUnchecked(before);
        Changed?.Invoke();
        return false;
    }

    /// <summary>Hit points an item restores at once, or null when it is no medicine.</summary>
    internal (int Minimum, int Maximum)? Medicine(int pid) => Definition(pid).Drug is { } drug && drug.Stats is [-2, 35, ..] && drug.Immediate[1] > 0
        ? (drug.Immediate[0], drug.Immediate[1]) : null;

    /// <summary>Uses up one of a stack a script named. An item made only to be used is already gone.</summary>
    internal void Consume(int handle)
    {
        var view = new EquipmentView(this, player);
        if (view.Find(handle) is not null) Move(view.Entry(handle), ClassicItemLocation.Removed);
    }

    /// <summary>A resident's art with the weapon it took up or put away, when the game has that picture.</summary>
    internal uint ResidentArt(Fallout1NativeMapObject source)
    {
        if (!_residentHands.ContainsKey(HandKey(source.Serial))) return source.Fid;
        var weapon = (uint)(ResidentHeld(source.Serial)?.Definition.Weapon?.Animation ?? 0);
        var armed = source.Fid & ~0xf000u | weapon << 12;
        try
        {
            ClassicArtCache.ResolveCritter(path => player.Catalog.Read(path, out _), armed & ~0x00ff0000u, 0);
            return armed;
        }
        catch (Exception error) when (error is FileNotFoundException or NotSupportedException or InvalidDataException)
        {
            return source.Fid & ~0xf000u;
        }
    }

    /// <summary>Everything a character carries lands on the hex it stands on.</summary>
    internal void DropAll(int handle)
    {
        foreach (var entry in Carrying(handle).ToArray()) Move(entry, Below(entry), entry.Amount);
    }

    internal bool Rearmed(int serial) => _residentHands.ContainsKey(HandKey(serial));

    private void Edit(ClassicInventoryEntry entry, Func<ClassicItemStack, IEnumerable<ClassicItemStack>> change, Action? publish = null, bool deferred = false)
    {
        var before = State;
        var stacks = Touch(entry.Origin);
        var at = stacks.FindIndex(row => row.Id == entry.Id);
        if (at < 0) throw new InvalidOperationException("That item is no longer there.");
        var replaced = stacks[at];
        stacks.RemoveAt(at);
        try
        {
            stacks.InsertRange(at, change(replaced));
            Set(entry.Origin, stacks);
            publish?.Invoke();
            if (publish is not null || !deferred) ValidateOwnership();
            ClearAbsentEquipment();
        }
        catch
        {
            RestoreUnchecked(before);
            throw;
        }
        Changed?.Invoke();
        if (LeftHand != before.LeftHand || RightHand != before.RightHand || Armor != before.Armor) EquipmentChanged?.Invoke();
    }

    /// <summary>Moves items without asking whether a person could; combat drops, throws and destroys this way.</summary>
    internal void Move(ClassicInventoryEntry entry, ClassicItemLocation destination, int amount = 1) => Edit(entry, stack =>
    {
        if (amount <= 0 || amount > stack.Amount) throw new InvalidOperationException("The requested item quantity is unavailable.");
        return amount == stack.Amount ? [stack with { Location = destination }]
            : [stack with { Amount = stack.Amount - amount }, stack with { Id = NewId(entry.Origin), Amount = amount, Location = destination }];
    });

    internal void SpendRounds(ClassicInventoryEntry weapon, int rounds)
    {
        var loaded = weapon.Object.InstanceValues[0];
        rounds = Math.Min(rounds, loaded);
        if (rounds <= 0) return;
        var pid = weapon.Definition.Weapon!.Rounds(weapon.Object.InstanceValues[1]);
        Edit(weapon, stack => stack.Amount == 1 ? [stack with { InstanceValues = [loaded - rounds, pid] }]
            : [stack with { Amount = 1, InstanceValues = [loaded - rounds, pid] }, stack with { Id = NewId(weapon.Origin), Amount = stack.Amount - 1 }],
            () => _expenditures.Add(new(_expenditures.Count == 0 ? 0 : _expenditures[^1].ActionSequence + 1, weapon.Id, weapon.Origin, pid, rounds)));
    }

    internal ClassicAmmoDefinition? LoadedAmmunition(ClassicInventoryEntry? weapon)
    {
        if (weapon?.Definition.Weapon is not { Capacity: > 0 } gun || weapon.Object.InstanceValues.Count != 2) return null;
        var pid = gun.Rounds(weapon.Object.InstanceValues[1]);
        return pid < 0 ? null : Definition(pid).Ammo;
    }

    /// <summary>Loads a resident's weapon from what it carries. Returns false with nothing to load.</summary>
    internal bool ReloadResident(int serial, ClassicInventoryEntry weapon)
    {
        var gun = weapon.Definition.Weapon!;
        if (gun.Capacity <= 0 || weapon.Amount != 1 || weapon.Object.InstanceValues is not [0, _]) return false;
        var ammunition = At(ClassicItemLocation.Container(player.MapPath, serial)).FirstOrDefault(row => gun.Takes(row.Definition.Ammo));
        if (ammunition is null) return false;
        var rounds = Math.Min(ammunition.Amount, gun.Capacity);
        var pid = ammunition.Object.Pid;
        Edit(weapon, stack => [stack with { InstanceValues = [rounds, pid] }], deferred: true);
        Edit(At(ClassicItemLocation.Container(player.MapPath, serial)).Single(row => row.Id == ammunition.Id), stack => stack.Amount == rounds ? [] : [stack with { Amount = stack.Amount - rounds }]);
        return true;
    }
}
