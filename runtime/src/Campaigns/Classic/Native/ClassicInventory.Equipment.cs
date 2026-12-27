namespace OpenNV.Runtime.Campaigns.Classic.Native;

internal sealed partial class ClassicInventory
{
    internal ClassicShotPlan PrepareShot(long actionSequence, int rounds)
    {
        var entry = Held ?? throw new InvalidOperationException("A shot requires the actual held weapon.");
        CheckItem(entry);
        var weapon = entry.Definition.Weapon ?? throw new InvalidOperationException("The held item is not a weapon.");
        if (actionSequence < 0 || _expenditures.Count != 0 && actionSequence <= _expenditures[^1].ActionSequence ||
            rounds <= 0 || entry.Amount != 1 || weapon.Capacity <= 0 || entry.Object.InstanceValues.Count != 2)
            throw new InvalidOperationException("Shot identity, quantity or magazine is invalid.");
        var loaded = entry.Object.InstanceValues[0];
        var pid = weapon.Rounds(entry.Object.InstanceValues[1]);
        if (loaded < rounds || loaded > weapon.Capacity || !Holds(entry.Origin, pid))
            throw new InvalidOperationException("The held magazine lacks compatible rounds.");
        return new(actionSequence, entry.Id, entry.Origin, pid, loaded, rounds);
    }

    // Called only after the shared action owner has prepared all HP/AP/RNG
    // effects. Notifications are separate so observers cannot see half a shot.
    internal void CommitShot(ClassicShotPlan plan)
    {
        if (PrepareShot(plan.ActionSequence, plan.Rounds) != plan)
            throw new InvalidOperationException("The held weapon or magazine changed before the action committed.");
        var before = State;
        try
        {
            var stacks = Touch(plan.Origin);
            var gun = stacks.Single(row => row.Id == plan.WeaponId);
            stacks[stacks.IndexOf(gun)] = gun with { InstanceValues = [plan.BeforeRounds - plan.Rounds, plan.AmmoPid] };
            Set(plan.Origin, stacks);
            _expenditures.Add(new(plan.ActionSequence, plan.WeaponId, plan.Origin, plan.AmmoPid, plan.Rounds));
            ValidateOwnership();
        }
        catch
        {
            RestoreUnchecked(before);
            throw;
        }
    }

    // A weapon also keeps whatever rounds its map put in it, right caliber or not.
    private bool Holds(ClassicItemOrigin origin, int rounds)
    {
        var weapon = Definition(origin.Pid).Weapon!;
        return rounds < 0 ? weapon.Charged : weapon.Takes(Definition(rounds).Ammo) || rounds == weapon.Rounds(Initial(origin).InstanceValues[1]);
    }

    internal void PublishShot() => Changed?.Invoke();

    internal void Equip(string? id, string slot)
    {
        if (player.Moving) throw new InvalidOperationException("Stop walking before changing equipment.");
        if (slot is not ("left" or "right" or "armor")) throw new ArgumentException("Unknown equipment slot.");
        if (id is not null)
        {
            var entry = Carried.Single(row => row.Id == id);
            CheckItem(entry);
            if (slot == "armor" && entry.Definition.Armor is null) throw new InvalidOperationException("That item is not armor.");
            if (slot != "armor" && entry.Definition.Armor is not null) throw new InvalidOperationException("Put armor in the armor slot.");
            if (LeftHand == id) LeftHand = null;
            if (RightHand == id) RightHand = null;
            if (Armor == id) Armor = null;
        }
        switch (slot)
        {
            case "left":
                LeftHand = id;
                break;
            case "right":
                RightHand = id;
                break;
            case "armor":
                Armor = id;
                break;
        }
        Changed?.Invoke();
        EquipmentChanged?.Invoke();
    }
    internal void SwitchHand()
    {
        ActiveHand = 1 - ActiveHand;
        Changed?.Invoke();
        EquipmentChanged?.Invoke();
    }

    /// <summary>Puts the loaded rounds back into the bag, all but <paramref name="keep"/> of them.</summary>
    internal int Unload(string weaponId, int keep = 0)
    {
        var entry = Carried.Single(row => row.Id == weaponId);
        CheckItem(entry);
        var weapon = entry.Definition.Weapon ?? throw new InvalidOperationException("That item is not a weapon.");
        if (weapon.Capacity <= 0 || weapon.Charged) throw new InvalidOperationException("That weapon does not use ammunition.");
        if (entry.Amount != 1) throw new InvalidOperationException("Separate one weapon from the stack before unloading.");
        var values = entry.Object.InstanceValues.ToArray();
        if (values.Length != 2 || values[0] < 0 || values[0] > weapon.Capacity) throw new InvalidDataException("Weapon magazine is invalid.");
        values[1] = weapon.Rounds(values[1]);
        ArgumentOutOfRangeException.ThrowIfNegative(keep);
        if (values[0] <= keep) return 0;
        var definition = Definition(values[1]);
        if (!Holds(entry.Origin, values[1])) throw new InvalidDataException("Weapon ammunition is incompatible.");
        var before = State;
        var rounds = values[0] - keep;
        try
        {
            var stacks = Touch(entry.Origin);
            var gun = stacks.Single(row => row.Id == entry.Id);
            stacks[stacks.IndexOf(gun)] = gun with { InstanceValues = [keep, values[1]] };
            var ammunition = stacks.FirstOrDefault(row => row.AmmoPid == values[1] && row.Location == ClassicItemLocation.Player);
            if (ammunition is null) stacks.Add(new(NewId(entry.Origin), entry.Origin, ClassicItemLocation.Player, rounds, [0], values[1]));
            else stacks[stacks.IndexOf(ammunition)] = ammunition with { Amount = checked(ammunition.Amount + rounds) };
            Set(entry.Origin, stacks);
            ValidateOwnership();
            if (Weight > Capacity) throw new InvalidOperationException("You cannot carry the unloaded ammunition.");
        }
        catch
        {
            RestoreUnchecked(before);
            throw;
        }
        Changed?.Invoke();
        return rounds;
    }

    internal int Reload(string weaponId, string? ammunitionId = null, int most = int.MaxValue)
    {
        var entry = Carried.Single(row => row.Id == weaponId);
        CheckItem(entry);
        var weapon = entry.Definition.Weapon ?? throw new InvalidOperationException("That item is not a weapon.");
        if (weapon.Capacity <= 0 || weapon.Charged) throw new InvalidOperationException("That weapon does not use ammunition.");
        if (entry.Amount != 1) throw new InvalidOperationException("Separate one weapon from the stack before reloading.");
        var values = entry.Object.InstanceValues.ToArray();
        if (values.Length != 2 || values[0] < 0 || values[0] > weapon.Capacity) throw new InvalidDataException("Weapon magazine is invalid.");
        values[1] = weapon.Rounds(values[1]);
        if (values[0] == weapon.Capacity) return 0;
        var candidates = Carried.Where(row => weapon.Takes(row.Definition.Ammo) &&
            (ammunitionId is null || row.Id == ammunitionId) && (values[0] == 0 || row.Object.Pid == values[1])).ToArray();
        if (candidates.Length == 0) throw new InvalidOperationException("No compatible ammunition is available; loaded ammunition types cannot be mixed.");
        var before = State;
        var loaded = 0;
        try
        {
            var ammunitionPid = candidates[0].Object.Pid;
            foreach (var ammunition in candidates.Where(row => row.Object.Pid == ammunitionPid))
            {
                if (values[0] == weapon.Capacity || loaded >= most) break;
                CheckItem(ammunition);
                var rounds = Math.Min(Math.Min(ammunition.Amount, weapon.Capacity - values[0]), most - loaded);
                var ammoStacks = Touch(ammunition.Origin);
                var source = ammoStacks.Single(row => row.Id == ammunition.Id);
                if (source.Amount == rounds) ammoStacks.Remove(source);
                else ammoStacks[ammoStacks.IndexOf(source)] = source with { Amount = source.Amount - rounds };
                Set(ammunition.Origin, ammoStacks);
                values[0] += rounds;
                values[1] = ammunitionPid;
                loaded += rounds;
            }
            var weaponStacks = Touch(entry.Origin);
            var target = weaponStacks.Single(row => row.Id == entry.Id);
            weaponStacks[weaponStacks.IndexOf(target)] = target with { InstanceValues = values };
            Set(entry.Origin, weaponStacks);
            ValidateOwnership();
            ClearAbsentEquipment();
        }
        catch
        {
            RestoreUnchecked(before);
            throw;
        }
        Changed?.Invoke();
        if (LeftHand != before.LeftHand || RightHand != before.RightHand) EquipmentChanged?.Invoke();
        return loaded;
    }
}
