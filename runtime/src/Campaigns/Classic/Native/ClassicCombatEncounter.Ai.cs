namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>What residents do with their turns, following their authored combat personality.</summary>
internal sealed partial class ClassicCombatEncounter
{
    private Dictionary<int, ClassicAiPacket>? _packets;
    internal ClassicAiPacket? Packet(int handle) => handle != PlayerHandle && Fighter(handle) is { } fighter ? Packet(fighter) : null;
    private ClassicAiPacket Packet(ClassicFighter fighter) => (_packets ??= ClassicAiPacket.Read(_player.Catalog.Read("data/ai.txt", out _)))
        .GetValueOrDefault(fighter.AiPacket) ?? new ClassicAiPacket([]);

    /// <summary>One decision: flee, heal, step closer, reload, attack or pass. The next one waits for its animation.</summary>
    private void Think()
    {
        var member = _order[_turn];
        var self = Fighter(member.Handle);
        if (!self.Conscious || member.ActionPoints <= 0)
        {
            NextTurn();
            return;
        }
        var packet = Packet(self);
        if (_player.Actors.Trait(_player.MapPath, member.Handle - 1, ClassicIntScriptEffects.FleeTrait, 0) != 0 ||
            self.HitPoints < packet.Number("min_hp") || (self.Results & packet.Unbearable) != 0)
        {
            Flee(self, member, packet);
            return;
        }
        if (Mend(self, member, packet)) return;
        if (Choose(self, member, packet) is not { } target)
        {
            Update(member.Handle, row => row with { Fighting = false, Target = 0 });
            NextTurn();
            return;
        }
        Update(member.Handle, row => row with { Target = target.Handle, Fighting = true });
        Fight(self, _order[_turn], target, packet);
    }

    private ClassicFighter? Choose(ClassicFighter self, ClassicFightMember member, ClassicAiPacket packet)
    {
        bool Enemy(ClassicFightMember row) => row.Handle != self.Handle && Fighter(row.Handle) is { Living: true } other && other.Team != self.Team &&
            (row.Handle == member.Target || row.Target != 0 && (row.Target == self.Handle || Fighter(row.Target).Team == self.Team));
        var enemies = _order.Where(Enemy).Select(row => Fighter(row.Handle)).ToList();
        if (member.Target != 0 && enemies.All(row => row.Handle != member.Target) && Fighter(member.Target) is { Living: true } sworn) enemies.Add(sworn);
        var seen = enemies.Where(row => Notices(self, row) || row.Handle == member.Target).ToArray();
        if (seen.Length == 0) return null;
        int Near(ClassicFighter row) => ClassicHexGrid.Distance(self.Tile, row.Tile);
        int Strength(ClassicFighter row) => row.HitPoints + 10 * row.Stat(11) + (row.Held?.Definition.Weapon?.MaximumDamage ?? 0);
        return packet.Text("attack_who") switch
        {
            "strongest" => seen.OrderByDescending(Strength).ThenBy(Near).First(),
            "weakest" => seen.OrderBy(Strength).ThenBy(Near).First(),
            "closest" => seen.MinBy(Near),
            _ => seen.FirstOrDefault(row => row.Handle == member.Target) ?? seen.MinBy(Near),
        };
    }

    private void Fight(ClassicFighter self, ClassicFightMember member, ClassicFighter target, ClassicAiPacket packet)
    {
        var distance = ClassicHexGrid.Distance(self.Tile, target.Tile);
        var clear = !Sheltered(self.Tile, target.Tile, self.Elevation);
        var held = self.Held;
        var arm = Arm(self, target, packet, distance);
        if (arm?.Id != held?.Id)
        {
            _player.Inventory.WieldResident(self.Handle - 1, arm?.Id);
            self = Fighter(self.Handle);
        }
        var options = self.Options(self.Held).ToArray();
        if (options.Length == 0) options = [.. self.Options(null)];
        if (options.Length == 0)
        {
            Flee(self, member, packet);
            return;
        }
        if (options.All(row => !row.Loaded))
        {
            if (member.ActionPoints < 2)
            {
                NextTurn();
                return;
            }
            if (!_player.Inventory.ReloadResident(self.Handle - 1, self.Held!))
            {
                _player.Inventory.WieldResident(self.Handle - 1, null);
                return;
            }
            Update(member.Handle, row => row with { ActionPoints = row.ActionPoints - (options[0].Perk == 65 ? 1 : 2) });
            return;
        }
        var usable = options.Where(row => row.Loaded && row.Range >= distance && row.Cost <= member.ActionPoints).ToArray();
        var reach = options.Where(row => row.Loaded).Max(row => row.Range);
        var stays = packet.Text("distance") == "stay";
        if (usable.Length == 0 || !clear)
        {
            // Out of points for an attack at this range means the turn is over.
            if (clear && distance <= reach || stays || !Approach(self, member, target, reach)) NextTurn();
            return;
        }
        var dice = new ClassicDice(_player);
        var option = usable[0];
        if (usable.Length > 1 && usable[1].Type is ClassicAttackOption.BurstFire or ClassicAttackOption.Throw or ClassicAttackOption.Flame or ClassicAttackOption.Kick or ClassicAttackOption.Swing &&
            dice.Roll(1, Math.Max(1, packet.Number("secondary_freq", 1)), "mode") == 1 && !(usable[1].Type == ClassicAttackOption.BurstFire && Endangers(self, target))) option = usable[1];
        var location = Uncalled;
        if (option.Type is not (ClassicAttackOption.BurstFire or ClassicAttackOption.Flame) && self.Stat(4) >= 5 && option.Cost < member.ActionPoints &&
            dice.Roll(1, Math.Max(1, packet.Number("called_freq", 1)), "aim") == 1) location = dice.Roll(0, Uncalled, "location");
        dice.Commit();
        var minimum = packet.Number("min_to_hit");
        if (location != Uncalled && Chance(self, target, option, location) < minimum) location = Uncalled;
        // A poor shot is worth walking for while there are steps to spend.
        if (Chance(self, target, option, location) < minimum && distance > 1 && !stays && packet.Text("distance") != "snipe" &&
            member.ActionPoints > option.Cost && Approach(self, member, target, distance - 1)) return;
        Strike(self, target, option, location, option.Cost + (location == Uncalled ? 0 : 1));
    }

    private bool Endangers(ClassicFighter self, ClassicFighter target)
    {
        var line = ClassicSight.Line(self.Tile, target.Tile).ToHashSet();
        return Bodies(self.Elevation).Any(row => row.Handle != self.Handle && row.Handle != target.Handle && row.Team == self.Team && line.Contains(row.Tile));
    }

    /// <summary>The best thing this character carries for the present distance; null means bare hands.</summary>
    private ClassicInventoryEntry? Arm(ClassicFighter self, ClassicFighter target, ClassicAiPacket packet, int distance)
    {
        // Creatures without hands and characters told to never use weapons fight as they are.
        var preference = packet.Text("best_weapon");
        if ((self.Flags & 0x80) != 0 || preference == "never") return self.Held;
        var carried = self.Carried;
        bool Ready(ClassicInventoryEntry row) => row.Definition.Weapon is { } gun && self.Options(row).Any() &&
            (gun.Capacity <= 0 || row.Object.InstanceValues is [> 0, _] || row.Amount == 1 && carried.Any(ammo => ammo.Definition.Ammo?.Caliber == gun.Caliber));
        int Rank(ClassicInventoryEntry? row)
        {
            var type = row is null ? ClassicAttackOption.Punch : self.Options(row).First().Type;
            var kind = type switch { <= 2 => 'u', <= 4 => 'm', 5 => 't', _ => 'r' };
            var order = preference switch
            {
                "melee" or "melee_over_ranged" => "mrtu",
                "ranged" or "ranged_over_melee" => "rtmu",
                "unarmed" => "umtr",
                "unarmed_over_thrown" => "utmr",
                _ => "rtmu",
            };
            return order.IndexOf(kind);
        }
        double Worth(ClassicInventoryEntry? row) => (row is null ? self.Options(null) : self.Options(row)).Max(option =>
            (option.Minimum + option.Maximum) / 2.0 * Math.Max(1, option.Burst / 3) * (option.Blast > 0 ? 3 : 1));
        var candidates = carried.Where(Ready).Cast<ClassicInventoryEntry?>().Append(null)
            // A blast this close would catch the thrower too.
            .Where(row => row is null || self.Options(row).First() is not { Blast: > 0 } option || distance > option.Blast).ToArray();
        return candidates.OrderBy(Rank).ThenByDescending(Worth).ThenByDescending(row => row is not null && row.Id == self.Held?.Id).First();
    }

    private bool Approach(ClassicFighter self, ClassicFightMember member, ClassicFighter target, int reach)
    {
        var steps = member.ActionPoints / StepCost(self.Results);
        if (steps <= 0) return false;
        var clearance = _player.ActorMotion.Clearance(self.Source!);
        var route = ClassicHexGrid.Neighbors(target.Tile).Where(clearance).Select(tile => ClassicHexGrid.Path(self.Tile, tile, clearance))
            .Where(path => path.Length != 0).MinBy(path => path.Length);
        if (route is null) return false;
        // Stop at the first hex that can already make the attack.
        var end = Array.FindIndex(route, tile => ClassicHexGrid.Distance(tile, target.Tile) <= reach && !Sheltered(tile, target.Tile, self.Elevation));
        return Walk(self, member, route[..Math.Min(steps, end < 0 ? route.Length : end + 1)]);
    }

    private bool Walk(ClassicFighter self, ClassicFightMember member, int[] route)
    {
        if (route.Length == 0) return false;
        _lastDeed = _round;
        _player.ActorMotion.March(self.Handle - 1, route);
        Update(member.Handle, row => row with { ActionPoints = row.ActionPoints - route.Length * StepCost(self.Results) });
        return true;
    }

    private void Flee(ClassicFighter self, ClassicFightMember member, ClassicAiPacket packet)
    {
        var threat = member.Target != 0 ? Fighter(member.Target) : Fighter(PlayerHandle);
        var distance = ClassicHexGrid.Distance(self.Tile, threat.Tile);
        if (distance >= Math.Max(1, packet.Number("max_dist", 10)) && !Notices(threat, self))
        {
            Update(member.Handle, row => row with { Fighting = false, Target = 0 });
            NextTurn();
            return;
        }
        var clearance = _player.ActorMotion.Clearance(self.Source!);
        var steps = member.ActionPoints / StepCost(self.Results);
        var away = ClassicMapProjection.RotationToward(threat.Tile, self.Tile);
        foreach (var turn in new[] { 0, 1, 5, 2, 4 })
            for (var length = steps; length > 0; length--)
            {
                var goal = self.Tile;
                for (var step = 0; step < length && goal >= 0; step++) goal = ClassicHexGrid.Neighbor(goal, (away + turn) % 6);
                if (goal < 0 || !clearance(goal) || ClassicHexGrid.Distance(goal, threat.Tile) <= distance) continue;
                var route = ClassicHexGrid.Path(self.Tile, goal, clearance);
                if (route.Length != 0 && route.Length <= steps && Walk(self, member, route)) return;
            }
        // Cornered. Fight if anything is within reach.
        var option = self.Options(self.Held).Concat(self.Options(null)).FirstOrDefault(row => row.Loaded && row.Range >= distance && row.Cost <= member.ActionPoints);
        if (option is null || !threat.Living || Sheltered(self.Tile, threat.Tile, self.Elevation)) NextTurn();
        else Strike(self, threat, option, Uncalled, option.Cost);
    }

    private bool Mend(ClassicFighter self, ClassicFightMember member, ClassicAiPacket packet)
    {
        var limit = packet.Text("chem_use") switch { "stims_when_hurt_little" or "always" => 60, "stims_when_hurt_lots" or "sometimes" or "anytime" => 30, "clean" => 0, _ => 30 };
        if (member.ActionPoints < 2 || self.HitPoints * 100 >= limit * self.Stat(7)) return false;
        var medicine = self.Carried.FirstOrDefault(row => row.Definition.Drug is { } drug && drug.Stats is [-2, 35, ..] && drug.Immediate[1] > 0);
        if (medicine is null) return false;
        var dice = new ClassicDice(_player);
        var healed = Math.Min(self.Stat(7), self.HitPoints + dice.Roll(medicine.Definition.Drug!.Immediate[0], medicine.Definition.Drug.Immediate[1], "medicine"));
        dice.Commit();
        _player.Inventory.Move(medicine, ClassicItemLocation.Removed);
        SetBody(self.Handle, healed, self.Results, 0);
        Update(member.Handle, row => row with { ActionPoints = row.ActionPoints - 2 });
        ActionChanged?.Invoke($"{self.Name} used {medicine.Definition.Name}.");
        return true;
    }
}
