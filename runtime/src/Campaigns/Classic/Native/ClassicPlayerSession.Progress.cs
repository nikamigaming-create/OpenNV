using OpenNV.Runtime.Campaigns.Classic.Films;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>Everything earned or suffered since character creation. Missing in older saves, which had none of it.</summary>
internal sealed record ClassicPlayerProgress(int Poison, int Radiation, int UnspentSkillPoints, int LevelHitPoints,
    int ScriptExperience, int[] SkillPoints, int[] Special, Dictionary<string, int> Areas, string[] JammedLocks, bool InterfaceDisabled)
{
    // Later additions keep a default, so earlier saves still load.
    public Dictionary<int, int> Perks { get; init; } = [];
    public int PerksTaken { get; init; }
    /// <summary>Permanent changes scripts made to values derived from the attributes, by stat number.</summary>
    public Dictionary<int, int> Bonuses { get; init; } = [];
    public Dictionary<string, int[]> ExitGrids { get; init; } = new(StringComparer.Ordinal);
    public Dictionary<int, int[]> AreaPositions { get; init; } = [];
    public Dictionary<string, int[]> MapStarts { get; init; } = new(StringComparer.Ordinal);
    public Dictionary<string, int[]> Lights { get; init; } = new(StringComparer.Ordinal);
    public int BarterModifier { get; init; }
    /// <summary>The town the car stands in, its fuel and its cargo; empty while the player has no car.</summary>
    public int[] Car { get; init; } = [];
    /// <summary>Rare places on the road and how often each has been met.</summary>
    [System.Text.Json.Serialization.JsonIgnore(Condition = System.Text.Json.Serialization.JsonIgnoreCondition.WhenWritingNull)]
    public Dictionary<string, int>? MetBefore { get; init; }
    [System.Text.Json.Serialization.JsonIgnore]
    internal Dictionary<string, int> Met { get => MetBefore ?? []; init => MetBefore = value; }
    /// <summary>Whether the player is in the car, on the way to somewhere.</summary>
    [System.Text.Json.Serialization.JsonIgnore(Condition = System.Text.Json.Serialization.JsonIgnoreCondition.WhenWritingDefault)]
    public bool Driving { get; init; }
    /// <summary>World map squares a script or a journey has shown.</summary>
    public string[] Revealed { get; init; } = [];
    /// <summary>World map squares the player has been through.</summary>
    public string[] Walked { get; init; } = [];
    /// <summary>Charges the player lit that have not gone off.</summary>
    public ClassicCharge[] Charges { get; init; } = [];
    /// <summary>First aid and doctoring of the last day, each as skill and tick.</summary>
    public long[][] Treatments { get; init; } = [];
    /// <summary>What drugs are doing to the attributes, and what they have yet to do.</summary>
    public int[] Drugged { get; init; } = new int[7];
    public ClassicDrugWave[] DrugWaves { get; init; } = [];
    /// <summary>Companions, each as map and object number.</summary>
    public string[] Party { get; init; } = [];
    /// <summary>The names each companion has had on the maps it has walked.</summary>
    public string[][] PartyTrail { get; init; } = [];

    internal static ClassicPlayerProgress Initial => new(0, 0, 0, 0, 0, new int[18], new int[7], [], [], false);

    internal void Validate()
    {
        if (Poison < 0 || Radiation < 0 || UnspentSkillPoints is < 0 or > 99 || LevelHitPoints < 0 || ScriptExperience < 0 ||
            SkillPoints is not { Length: 18 } || Special is not { Length: 7 } || Special.Any(value => value is < -9 or > 9) ||
            Areas is null || JammedLocks is null || Charges is null || Treatments is null || Treatments.Any(row => row is not { Length: 2 }) || Drugged is not { Length: 7 } || PartyTrail is null || PartyTrail.Any(row => row is not { Length: > 0 }) ||
            DrugWaves is null || DrugWaves.Any(row => row.Stats is not { Length: 3 } || row.Amounts is not { Length: 3 }))
            throw new InvalidDataException("Saved character progress is invalid.");
    }
}

internal sealed partial class ClassicPlayerSession
{
    internal ClassicPlayerProgress Progress { get; private set; } = ClassicPlayerProgress.Initial;
    internal int ExperienceLevel => ClassicIntPlayerProgress.Level(Experience);
    internal bool Sneaking { get; private set; }

    // Travel waits until every owner of the requesting event has committed.
    internal ClassicMapExit? PendingTravel { get; private set; }
    internal ClassicMapExit? TakeTravel()
    {
        var travel = PendingTravel;
        PendingTravel = null;
        return travel;
    }
    internal bool PendingWorldMap { get; private set; }
    internal bool TakeWorldMap()
    {
        var asked = PendingWorldMap;
        PendingWorldMap = false;
        _road |= asked;
        return asked;
    }
    // A script put the player on the road without a step onto the map's edge.
    private bool _road;
    // The first game ends on its hero's back, a man's or a woman's.
    private int WalkIntoTheDesert => Choice.Character.Female ? 9 : 8;
    internal Queue<int> PendingFilms { get; } = [];
    internal IReadOnlyList<string> TakeFilms()
    {
        string[] films = [.. PendingFilms.Select(film => ClassicFilms.Name(Choice.Campaign, film))];
        PendingFilms.Clear();
        return films;
    }
    // The script ended the game: won, or lost for good.
    internal bool Finished { get; private set; }
    // The closing pictures were earned. Dying in the last explosion ends the game without them.
    internal bool Concluded { get; private set; }
    internal bool EndingShown { get; set; }
    internal bool CreditsShown { get; set; }
    // The first game sends its hero away between the closing pictures and the names. The second lets the player go on.
    internal bool CreditsDue => EndingShown && !CreditsShown && (Finished || !First);
    internal event Action<int>? CameraMoved;
    internal const int CarTank = 80000;
    private const int MapSquare = 50;

    internal bool PendingBarter { get; private set; }
    internal bool TakeBarter()
    {
        var asked = PendingBarter;
        PendingBarter = false;
        return asked;
    }
    internal event Action<IReadOnlyList<bool>>? Faded;
    internal event Action<ClassicIntExplosion>? Exploded;
    internal event Action<int>? LightChanged;

    private readonly Queue<(string Map, int Serial, int Source, int Amount, bool Died, bool Blast)> _consequences = [];

    private int? _earlyLight;
    internal void SetMapLight(int percent)
    {
        // Scripts can light a map before its event owner exists.
        if (CampaignEvents is null)
        {
            _earlyLight = percent;
            return;
        }
        CampaignEvents.SetLight(percent);
        _earlyLight = null;
    }

    private int? _talk;
    /// <summary>A character that walked up to the player and wants to speak first.</summary>
    internal void RequestTalk(int serial) => _talk ??= serial;
    internal int? TakeTalk()
    {
        var serial = _talk;
        _talk = null;
        return serial;
    }

    private int Area(int id) => Progress.Areas.TryGetValue("0:" + id, out var state) ? state : _catalog.Areas.FirstOrDefault(row => row.Id == id)?.Open == true ? 1 : 0;
    internal bool AreaKnown(int id) => Area(id) != 0;

    /// <summary>Facts about the campaign a script can ask for by number. Null means nobody knows.</summary>
    internal int? Metarule(int rule, int argument)
    {
        // Only characters have these fields; anything else, and the player, answers zero.
        int Word(int offset) => _level.Objects.TopLevelObjects.FirstOrDefault(row => row.Serial == argument - 1) is { Prototype: { ObjectType: 1, LogicalPath: { } path } }
            ? System.Buffers.Binary.BinaryPrimitives.ReadInt32BigEndian(_catalog.Read(path, out _).AsSpan(offset)) : 0;
        switch (rule)
        {
            case 16: return Progress.Party.Length + 1;
            case 17:
                return Area(argument);
            case 19:
                if (Progress.Areas.TryGetValue("1:" + argument, out var known)) return known;
                try { return _catalog.ResolveMap(argument) is var path && (path == MapPath || _leftMaps.ContainsKey(path)) ? 1 : 0; }
                catch (Exception error) when (error is FileNotFoundException or NotSupportedException or InvalidDataException) { return 0; }
            case 30: return Progress.Car is [var town, ..] ? town : -1;
            case 53: return Progress.Car is [_, _, var cargo] ? cargo : 0;
            case 44: return (WorldPosition ?? TownPosition)?.X;
            case 45: return (WorldPosition ?? TownPosition)?.Y;
            case 40: return argument is >= 0 and < 18 && Choice.Character.TaggedSkills.Contains(argument) ? 1 : 0;
            case 46: return _catalog.AreaOf(MapPath) ?? -1;
            // Nothing is censored: language as written, violence at its fullest.
            case 47: return 0;
            case 48: return 3;
            case 49 when argument == ClassicDoorWorld.Explosion: return Explosive;
            case 49: return Inventory.ScriptEquipment().Find(argument)?.Pid is { } pid && Inventory.Definition(pid).Weapon is { } weapon ? weapon.DamageType : 0;
            case 50: return ClassicCritterDefinition.IsMerchant(unchecked((uint)Word(44))) ? 1 : 0;
            case 51: return Word(408);
            default: return null;
        }
    }

    /// <summary>One field of a source prototype, numbered as scripts number them. Null means the kind has no such field.</summary>
    internal (int Number, string? Text)? PrototypeData(int pid, int member)
    {
        var shape = Fallout1NativeObjectGraphReader.ResolvePrototype(_catalog, pid);
        if (shape.LogicalPath is not { } path) return null;
        var bytes = _catalog.Read(path, out _);
        int Word(int offset) => System.Buffers.Binary.BinaryPrimitives.ReadInt32BigEndian(bytes.AsSpan(offset));
        var type = (uint)pid >> 24;
        string Message(int offset)
        {
            string[] files = ["pro_item", "pro_crit", "pro_scen", "pro_wall", "pro_tile", "pro_misc"];
            return ClassicItemDefinitions.Messages(_catalog.Read($"text/english/game/{files[type]}.msg", out _)).GetValueOrDefault(Word(4) + offset, "Error");
        }
        return (type, member) switch
        {
            (_, 0) => (pid, null),
            (_, 1) => (0, Message(0)),
            (_, 2) => (0, Message(1)),
            (_, 3) => (Word(8), null),
            (0 or 1 or 2 or 3 or 5, >= 4 and <= 7) => (Word(12 + (member - 4) * 4), null),
            (0 or 1 or 2 or 3, 8) => (Word(28), null),
            (0 or 2, 9) => (Word(32), null),
            (3, 9) => (Word(32), null),
            (1, 10) => (Word(32), null),
            (1, 11) => (Word(400), null),
            (0, 11) => (Word(36), null),
            (2, 11) => (Word(36), null),
            (0, 12) => (Word(40), null),
            (0, 13) => (Word(44), null),
            (0, 14) => (Word(48), null),
            (0, 15) => (Word(52), null),
            (0, 555) => Inventory.Definition(pid).Weapon is { } weapon ? (weapon.PrimaryRange, null) : null,
            _ => null,
        };
    }

    // A ruined town has no place of its own on the world map: whoever stands in it is already where the town was.
    internal (int X, int Y)? TownPosition => _catalog.AreaOf(MapPath) is { } id && _catalog.Areas.FirstOrDefault(row => row.Id == id) is { } town ? (town.X, town.Y) : null;

    /// <summary>Facts about the world map and its travellers. Null means nobody knows.</summary>
    internal int? WorldRule(int rule, int first, int second)
    {
        switch (rule)
        {
            case 105:
                var square = $"{first / MapSquare},{second / MapSquare}";
                return Progress.Walked.Contains(square) || WorldPosition is { } at && $"{at.X / MapSquare},{at.Y / MapSquare}" == square ? 2 : Progress.Revealed.Contains(square) ? 1 : 0;
            case 109:
                return Array.IndexOf(ChemicalUse, Combat.Packet(first)?.Text("chem_use") ?? "");
            case 110: return Progress.Car is [_, <= 0, _] ? 1 : 0;
            case 111: return _catalog.AreaOf(MapPath) ?? -1;
            default: return null;
        }
    }
    private static readonly string[] ChemicalUse = ["clean", "stims_when_hurt_little", "stims_when_hurt_lots", "sometimes", "anytime", "always"];

    private readonly Queue<(string Map, int Item, int Pid, int Target, int Source)> _uses = [];

    private int? _travelVariable;
    internal int TravelVariable => _travelVariable ??= ClassicCampaignInitialization.VariableIndex(
        _catalog.Read("data/vault13.gam", out _), "GAME_GLOBAL_VARS", "LOAD_MAP_INDEX");

    private ClassicStartingStats CurrentStats()
    {
        var start = ClassicStartingStats.From(Choice.Character);
        var special = start.Special.Select((value, index) => Math.Clamp(value + Progress.Special[index] + Progress.Drugged[index] + ClassicPerks.Stat(Progress.Perks, index), 1, 10)).ToArray();
        return start with { Special = special, HitPoints = start.HitPoints + Progress.LevelHitPoints + Progress.Bonuses.GetValueOrDefault(7) + ClassicPerks.Stat(Progress.Perks, 7), ActionPoints = start.ActionPoints + ClassicPerks.Stat(Progress.Perks, 8) };
    }

    /// <summary>Attributes, derived values and conditions a script may read for the player.</summary>
    internal Dictionary<(int, int), int> ScriptStats()
    {
        const int dude = int.MaxValue;
        var special = Stats.Special;
        bool Trait(int id) => Choice.Character.Traits.Contains(id);
        var armor = Inventory.Worn?.Definition.Armor;
        var stats = Enumerable.Range(0, 7).ToDictionary(stat => (dude, stat), stat => special[stat]);
        stats[(dude, 7)] = Stats.HitPoints;
        stats[(dude, 8)] = Stats.ActionPoints;
        stats[(dude, 9)] = ArmorClass;
        stats[(dude, 11)] = Math.Max(1, special[0] - 5) + (Trait(6) ? 4 : 0);
        stats[(dude, 12)] = Trait(2) ? 25 + 15 * special[0] : 25 + 25 * special[0];
        stats[(dude, 13)] = 2 * special[1] + (Trait(5) ? 5 : 0);
        stats[(dude, 14)] = Math.Max(1, special[2] / 3) + (Trait(0) ? 2 : 0);
        stats[(dude, 15)] = special[6] + (Trait(4) ? 10 : 0);
        stats[(dude, 16)] = Trait(6) ? -30 : 0;
        for (var type = 0; type < 7; type++)
        {
            stats[(dude, 17 + type)] = armor?.Threshold[type] ?? 0;
            stats[(dude, 24 + type)] = armor?.Resistance[type] ?? 0;
        }
        stats[(dude, 31)] = Trait(0) ? 0 : 2 * special[2];
        stats[(dude, 32)] = Trait(0) ? 0 : 5 * special[2];
        stats[(dude, 33)] = Choice.Character.Age;
        stats[(dude, 34)] = Choice.Character.Female ? 1 : 0;
        stats[(dude, 35)] = HitPoints;
        stats[(dude, 36)] = Progress.Poison;
        stats[(dude, 37)] = Progress.Radiation;
        foreach (var (stat, bonus) in Progress.Bonuses.Where(row => row.Key != 7)) stats[(dude, stat)] += bonus;
        for (var stat = 9; stat < 33; stat++) if (stat != 10) stats[(dude, stat)] += ClassicPerks.Stat(Progress.Perks, stat);
        return stats;
    }

    /// <summary>The player's effective skills, or null when this campaign's rules were not supplied.</summary>
    internal int[]? EffectiveSkills()
    {
        var first = Choice.Campaign == "fallout-1";
        if ((first ? ClassicFo1StartingSkills.Contract : CombatContracts?.Skill) is not { } contract) return null;
        var profile = Choice.Character;
        bool Trait(int id) => profile.Traits.Contains(id);
        return Enumerable.Range(0, 18).Select(skill =>
        {
            var adjustment = (Trait(15) ? -10 : 0) + (first && Trait(14) ? 10 : 0);
            adjustment += ClassicPerks.Skill(Progress.Perks, skill);
            if (Trait(10)) adjustment += skill < 6 ? -10 : skill is 6 or 7 or 14 or 15 ? 15 : 0;
            var points = profile.SkillBonuses[skill] + Progress.SkillPoints[skill];
            return ClassicSkillOwner.Resolve(contract, ClassicCharacterProfile.SkillNames[skill],
                new(Stats.Special, Math.Max(0, points), profile.TaggedSkills.Contains(skill), adjustment, 0, ClassicSkillDifficulty.Normal));
        }).ToArray();
    }

    /// <summary>A resident's skills from its own attributes and prototype points.</summary>
    internal int[]? ResidentSkills(byte[] prototype)
    {
        if ((Choice.Campaign == "fallout-1" ? ClassicFo1StartingSkills.Contract : CombatContracts?.Skill) is not { } contract) return null;
        int Word(int offset) => System.Buffers.Binary.BinaryPrimitives.ReadInt32BigEndian(prototype.AsSpan(offset));
        var special = Enumerable.Range(0, 7).Select(stat => Math.Clamp(Word(48 + stat * 4) + Word(188 + stat * 4), 1, 10)).ToArray();
        return Enumerable.Range(0, 18).Select(skill => ClassicSkillOwner.Resolve(contract, ClassicCharacterProfile.SkillNames[skill],
            new(special, Math.Max(0, Word(328 + skill * 4)), false, 0, 0, ClassicSkillDifficulty.Normal))).ToArray();
    }

    internal void RestoreProgress(ClassicPlayerProgress? saved)
    {
        if (saved is null) return;
        saved.Validate();
        Progress = saved;
        Stats = CurrentStats();
    }

    /// <summary>Experience can cross several levels at once; each one adds health and skill points.</summary>
    private void GainExperience(int amount)
    {
        var before = ExperienceLevel;
        Experience = Math.Max(0, checked(Experience + amount));
        for (var level = before; level < ExperienceLevel; level++)
        {
            var health = Stats.Special[2] / 2 + 2 + 4 * Progress.Perks.GetValueOrDefault(28);
            var points = 5 + 2 * Stats.Special[4] + (Choice.Character.Traits.Contains(14) ? 5 : 0) - (Choice.Character.Traits.Contains(15) ? 5 : 0) + 2 * Progress.Perks.GetValueOrDefault(18);
            Progress = Progress with
            {
                LevelHitPoints = Progress.LevelHitPoints + health,
                UnspentSkillPoints = Math.Clamp(Progress.UnspentSkillPoints + points, 0, 99),
            };
            Stats = CurrentStats();
            if (HitPoints > 0) SetHealth(HitPoints + health);
        }
        if (ExperienceLevel > before) Doors.Notify($"You have reached level {ExperienceLevel}.");
    }

    private void SetHealth(int value)
    {
        if (value == HitPoints) return;
        Combat.RecordHealth(MapPath, -1, HitPoints, value, 0);
        HitPoints = value;
        if (value != 0) return;
        _path.Clear();
        _redirect = null;
        StepFraction = 0;
    }

    internal bool SpendSkillPoint(int skill)
    {
        if (skill is < 0 or >= 18 || EffectiveSkills() is not { } skills) return false;
        var cost = skills[skill] switch { <= 100 => 1, <= 125 => 2, <= 150 => 3, <= 175 => 4, <= 200 => 5, _ => 6 };
        if (cost > Progress.UnspentSkillPoints || skills[skill] >= (Choice.Campaign == "fallout-1" ? 200 : 300)) return false;
        var points = (int[])Progress.SkillPoints.Clone();
        points[skill]++;
        Progress = Progress with { SkillPoints = points, UnspentSkillPoints = Progress.UnspentSkillPoints - cost };
        Changed?.Invoke();
        return true;
    }

    /// <summary>Checks every campaign effect of one event, then returns the change to publish with it.</summary>
    internal Action? PrepareEffects(ClassicIntScriptEffects effects, IReadOnlySet<int>? born = null)
    {
        if (ReferenceEquals(effects, ClassicIntScriptEffects.Empty)) return null;
        const int dude = int.MaxValue;
        ClassicMapExit? travel = null;
        if (effects.Travel is { } request)
        {
            var path = request.Map is { } name ? _catalog.Maps.SingleOrDefault(map =>
                Path.GetFileNameWithoutExtension(map).Equals(Path.GetFileNameWithoutExtension(name), StringComparison.OrdinalIgnoreCase))
                ?? throw new FileNotFoundException("A script travels to an absent map: " + name) : _catalog.ResolveMap(request.Index);
            var map = _catalog.Load(path).Map;
            travel = Progress.MapStarts.TryGetValue(path, out var place) ? new(path, place[2], place[1] * ClassicHexGrid.Width + place[0], place[3])
                : new(path, map.EnteringElevation, map.EnteringTile, map.EnteringRotation);
        }
        foreach (var ((handle, stat), _) in effects.Stats)
            if (handle != dude && born?.Contains(handle) != true && (stat != ClassicIntScriptEffects.HitPoints || Actors is null ||
                !_level.Objects.TopLevelObjects.Any(row => row.Serial == handle - 1 && row.Prototype.ObjectType == 1)))
                throw new NotSupportedException($"A script changes stat {stat} of a character without its runtime owner.");
        if (effects.CombatEnded && Combat.Active == true) Combat.RequireScriptedEnd();
        if (effects.MapStart is { } start && (start.TileX is < 0 or >= ClassicHexGrid.Width || start.TileY is < 0 or >= ClassicHexGrid.Width ||
            start.Rotation is < 0 or >= 6 || !_level.Map.Elevations.ContainsKey(start.Elevation)))
            throw new InvalidDataException("A script moves the map entrance outside its map.");
        foreach (var (actor, item) in effects.Wields) Inventory.RequireWield(actor, item, born);
        foreach (var exit in effects.ExitGrids.Where(row => row.Map >= 0)) _ = _catalog.ResolveMap(exit.Map);
        if (effects.Barter && Doors.Conversation is null) throw new NotSupportedException("A script opens trade outside a conversation.");
        return () =>
        {
            var special = (int[])Progress.Special.Clone();
            var points = (int[])Progress.SkillPoints.Clone();
            for (var stat = 0; stat < 7; stat++)
                if (effects.Stats.TryGetValue((dude, stat), out var value)) special[stat] += value - Stats.Special[stat];
            var known = ScriptStats();
            var bonuses = Merge(Progress.Bonuses, effects.Stats.Where(row => row.Key is { Object: dude, Stat: >= 7 and < ClassicIntScriptEffects.HitPoints })
                .Select(row => (row.Key.Stat, Progress.Bonuses.GetValueOrDefault(row.Key.Stat) + row.Value - known[row.Key])));
            foreach (var (skill, amount) in effects.SkillPoints) points[skill] += amount;
            var areas = new Dictionary<string, int>(Progress.Areas);
            foreach (var mark in effects.Areas) areas[$"{mark.Kind}:{mark.Area}"] = mark.State;
            Progress = Progress with
            {
                Special = special,
                Bonuses = bonuses,
                SkillPoints = points,
                Areas = areas,
                Poison = effects.Stats.GetValueOrDefault((dude, ClassicIntScriptEffects.Poison), Progress.Poison),
                Radiation = effects.Stats.GetValueOrDefault((dude, ClassicIntScriptEffects.Radiation), Progress.Radiation),
                JammedLocks = Progress.JammedLocks.Where(row => row.EndsWith(Today, StringComparison.Ordinal)).Concat(effects.JammedLocks.Select(handle => MapPath + ":" + (handle - 1) + Today)).Distinct().ToArray(),
                InterfaceDisabled = effects.InterfaceDisabled ?? Progress.InterfaceDisabled,
                ScriptExperience = checked(Progress.ScriptExperience + effects.Experience),
                Perks = Merge(Progress.Perks, effects.Perks.Select(row => (row.Key, Math.Max(0, Progress.Perks.GetValueOrDefault(row.Key) + row.Value)))),
                ExitGrids = Merge(Progress.ExitGrids, effects.ExitGrids.Select(row => ($"{MapPath}:{row.Floor}", new[] { row.Map, row.Tile, row.Elevation, row.Rotation }))),
                AreaPositions = Merge(Progress.AreaPositions, effects.AreaPositions.Select(row => (row.Key, new[] { row.Value.X, row.Value.Y }))),
                MapStarts = Merge(Progress.MapStarts, effects.MapStart is { } entrance ? [(MapPath, new[] { entrance.TileX, entrance.TileY, entrance.Elevation, entrance.Rotation })] : []),
                Lights = Merge(Progress.Lights, effects.Lights.Select(row => ($"{MapPath}:{row.Key - 1}", new[] { row.Value.Intensity, row.Value.Distance }))),
                BarterModifier = effects.BarterModifier ?? Progress.BarterModifier,
                Car = effects.CarGiven ? [_catalog.AreaOf(MapPath) ?? -1, Progress.Car is [_, var left, _] ? left : CarTank, effects.CarCargo ?? (Progress.Car is [_, _, var stowed] ? stowed : 0)]
                    : effects.CarCargo is { } load && Progress.Car is [var town, var fuel, _] ? [town, fuel, load] : Progress.Car,
                Driving = effects.CarGiven || Progress.Driving,
                Revealed = effects.Revealed.Count == 0 ? Progress.Revealed : [.. Progress.Revealed.Union(effects.Revealed.SelectMany(row => Squares(row.X, row.Y, row.Radius)))],
                Party = [.. Progress.Party.Where(id => !effects.Party.ContainsKey(PartyHandle(id))), .. effects.Party.Where(row => row.Value).Select(row => $"{MapPath}:{row.Key - 1}")],
            };
            Stats = CurrentStats();
            foreach (var ((handle, stat), value) in effects.Stats.Where(row => row.Key.Stat == ClassicIntScriptEffects.HitPoints))
            {
                if (handle == dude) SetHealth(value);
                else Combat.RecordHealth(MapPath, handle - 1, null, value, effects.Deaths.GetValueOrDefault(handle));
            }
            foreach (var (handle, source, amount) in effects.Wounds.Where(row => row.Object != dude && !effects.Deaths.ContainsKey(row.Object)))
                _consequences.Enqueue((MapPath, handle - 1, source, amount, false, false));
            foreach (var handle in effects.Deaths.Keys.Where(handle => handle != dude))
                _consequences.Enqueue((MapPath, handle - 1, effects.Wounds.LastOrDefault(row => row.Object == handle).Source, 0, true, false));
            foreach (var (handle, rotation) in effects.Facings) Actors.Turn(handle - 1, rotation);
            if (effects.PlayerInjuries is not (0, 0)) Combat.InjurePlayer(effects.PlayerInjuries.Hurt, effects.PlayerInjuries.Healed);
            if (effects.Experience != 0) GainExperience(effects.Experience);
            if (travel is not null) PendingTravel = travel;
            // Getting into the car means setting off.
            PendingWorldMap |= effects.WorldMap || effects.CarGiven;
            PendingBarter |= effects.Barter;
            foreach (var film in effects.Films)
            {
                if (film == ClassicIntScriptEffects.ClosingPictures) Concluded = true;
                else PendingFilms.Enqueue(film == ClassicIntScriptEffects.ClosingFilm ? WalkIntoTheDesert : film);
            }
            foreach (var (actor, item) in effects.Wields) Inventory.ScriptWield(actor, item);
            foreach (var use in effects.ItemUses) _uses.Enqueue((MapPath, use.Item, use.Pid, use.Target, use.Source));
            foreach (var (attacker, target) in effects.Attacks) Combat.RequestAttack(attacker, target);
            foreach (var handle in effects.Lights.Keys) LightChanged?.Invoke(handle - 1);
            foreach (var blast in effects.Explosions) _blasts.Enqueue((MapPath, blast));
            foreach (var handle in effects.Drops) Inventory.DropAll(handle);
            Finished |= effects.Finished;
            if (effects.CameraTile is { } focus) CameraMoved?.Invoke(focus);
            if (effects.Fades.Count != 0) Faded?.Invoke(effects.Fades);
            if (effects.CombatEnded && Combat.Active == true) Combat.EndByScript();
            RefreshNavigation();
        };
    }

    /// <summary>Goes to a spot on the world map without meeting anybody, seeing everything beside the way.</summary>
    internal void WalkWorld(int x, int y) => SetOff(x, y, meetings: false);

    // The places the player has heard of or been to, where they are now.
    internal IEnumerable<ClassicTravelStop> KnownPlaces() => KnownStops();
    private IEnumerable<ClassicTravelStop> KnownStops() => First ? FirstStops() : SecondStops();
    private IEnumerable<ClassicTravelStop> SecondStops()
    {
        foreach (var stop in _catalog.Destinations)
        {
            if (stop.AreaId < 0)
            {
                yield return stop;
                continue;
            }
            if (Progress.Areas.TryGetValue("0:" + stop.AreaId, out var state) ? state == 0 : !stop.Known) continue;
            if (!stop.Open && !_leftMaps.ContainsKey(stop.MapPath)) continue;
            yield return Progress.AreaPositions.TryGetValue(stop.AreaId, out var moved) ? stop with { X = moved[0], Y = moved[1] } : stop;
        }
    }

    private bool Upgraded(string name)
    {
        try { return Fact(name) != 0; }
        catch (InvalidDataException) { return false; }
    }

    private const int SmallCells = 38, FusionCells = 39;
    internal const int CarBody = 0x020003f1, CarTrunk = 455;

    // Steps the car covers in half an hour and what that takes from its cells.
    private (int Pace, int Drain) Engine()
    {
        var souped = Upgraded("NEW_RENO_SUPER_CAR");
        var tuned = Upgraded("NEW_RENO_CAR_UPGRADE");
        return (3 + (Upgraded("CAR_BLOWER") ? 1 : 0) + (tuned ? 1 : 0) + (souped ? 3 : 0),
            Math.Max(1, (souped ? 10 : 100) * (tuned ? 9 : 10) / 10 / (Upgraded("CAR_UPGRADE_FUEL_CELL_REGULATOR") ? 2 : 1)));
    }

    /// <summary>How much of a way the car would cover: all of it, none without the car, or as far as its cells last.</summary>
    internal float Driven((int X, int Y) from, (int X, int Y) to)
    {
        var steps = Math.Max(Math.Abs(from.X - to.X), Math.Abs(from.Y - to.Y));
        if (!Progress.Driving || Progress.Car is not [_, var fuel, _]) return 0;
        var (pace, drain) = Engine();
        return (long)((steps + pace - 1) / pace) * drain <= fuel ? 1 : Math.Min(steps, fuel / drain * pace) / (float)Math.Max(1, steps);
    }

    /// <summary>The time a way across the world map takes, by the ground it leads over. The car covers three steps or more in each, as long as its cells last.</summary>
    private int Journey((int X, int Y) from, (int X, int Y) to)
    {
        var steps = Math.Max(Math.Abs(from.X - to.X), Math.Abs(from.Y - to.Y));
        var walk = 0;
        for (var step = 1; step <= steps; step++) walk = checked(walk + StepTicks(Along(from, to, step, steps)));
        if (!Progress.Driving || Progress.Car is not [var town, var fuel, var cargo]) return walk;
        var (pace, drain) = Engine();
        var beats = (steps + pace - 1) / pace;
        if ((long)beats * drain <= fuel)
        {
            Progress = Progress with { Car = [town, fuel - beats * drain, cargo] };
            return (int)((long)walk * beats / Math.Max(1, steps));
        }
        // The cells give out on the way. The car stays there and the rest is walked.
        var driven = fuel / drain;
        var reached = Math.Min(steps, driven * pace);
        var stranded = _catalog.Destinations.FirstOrDefault(stop => stop.Area.Contains("out of gas", StringComparison.OrdinalIgnoreCase))?.AreaId ?? town;
        Progress = Progress with
        {
            Car = [stranded, 0, cargo],
            Driving = false,
            Areas = Merge(Progress.Areas, [("0:" + stranded, 1)]),
            AreaPositions = Merge(Progress.AreaPositions, [(stranded, new[] { from.X + (to.X - from.X) * reached / Math.Max(1, steps), from.Y + (to.Y - from.Y) * reached / Math.Max(1, steps) })]),
        };
        Doors.Notify("The car is out of power. You go on on foot.");
        return (int)((long)walk * (driven + steps - reached) / Math.Max(1, steps));
    }

    // The car is left at the town the drive ends in. In open country the player stays in it.
    private void Park()
    {
        if (!Progress.Driving || _catalog.AreaOf(MapPath) is not { } town || Progress.Car is not [_, var fuel, var cargo]) return;
        // A place found by breaking down there is gone once the car has left it.
        var areas = Progress.Car[0] != town && _catalog.Destinations.Any(stop => stop.AreaId == Progress.Car[0] && !stop.Known && stop.Area.Contains("out of gas", StringComparison.OrdinalIgnoreCase))
            ? Merge(Progress.Areas, [("0:" + Progress.Car[0], 0)]) : Progress.Areas;
        Progress = Progress with { Car = [town, fuel, cargo], Driving = false, Areas = areas };
    }

    /// <summary>Time on the road. Wounds close on the way as they do while resting, every three hours.</summary>
    internal void Road(int ticks)
    {
        Doors.Journey(ticks);
        Tidings();
        LeaveForTheRoad();
        if (ticks > 0 && HitPoints > 0 && Combat.Active != true)
            SetHealth((int)Math.Min(Stats.HitPoints, HitPoints + (long)(ticks / (180 * 60 * 10)) * Math.Max(0, ScriptStats()[(Dude, 14)])));
    }

    /// <summary>The player thinks better of driving off.</summary>
    internal void StepOut()
    {
        if (!_afield) Progress = Progress with { Driving = false };
    }

    // Energy cells put into the car fill its tank, as far as it goes.
    private bool Refuel(int item, int pid, int target)
    {
        if (pid is not (SmallCells or FusionCells) || Progress.Car is not [var town, var fuel, var cargo] ||
            !_level.Objects.TopLevelObjects.Any(row => row.Serial == target - 1 && row.Pid is CarBody or CarTrunk)) return false;
        if (fuel >= CarTank)
        {
            Doors.Notify("The car is already full of power.");
            return true;
        }
        if (Inventory.CarriedAs(item) is not { Definition.Ammo: { } ammo } cells) return false;
        var charge = Math.Max(1, (pid == SmallCells ? 16000 : 40000) / Math.Max(1, ammo.PackSize));
        var used = Math.Min(cells.Amount, (CarTank - fuel + charge - 1) / charge);
        Inventory.Hand(cells, ClassicItemLocation.Removed, used);
        Progress = Progress with { Car = [town, Math.Min(CarTank, fuel + used * charge), cargo] };
        Doors.Notify("You charge the car with more power.");
        return true;
    }

    // The squares under the way are walked, those around them seen.
    private void Cross((int X, int Y) from, (int X, int Y) to)
    {
        var steps = Math.Max(1, Math.Max(Math.Abs(from.X - to.X), Math.Abs(from.Y - to.Y)));
        var way = Enumerable.Range(0, steps + 1).Select(step => (X: from.X + (to.X - from.X) * step / steps, Y: from.Y + (to.Y - from.Y) * step / steps))
            .DistinctBy(at => (at.X / MapSquare, at.Y / MapSquare)).ToArray();
        Progress = Progress with
        {
            Walked = [.. Progress.Walked.Union(way.Select(at => $"{at.X / MapSquare},{at.Y / MapSquare}"))],
            Revealed = [.. Progress.Revealed.Union(way.SelectMany(at => Squares(at.X, at.Y, 1)))],
        };
    }

    private static IEnumerable<string> Squares(int x, int y, int radius) =>
        from down in Enumerable.Range(-radius, 2 * radius + 1)
        from across in Enumerable.Range(-radius, 2 * radius + 1)
        select $"{x / MapSquare + across},{y / MapSquare + down}";

    private int PartyHandle(string id) => id.StartsWith(MapPath + ":", StringComparison.Ordinal) ? int.Parse(id[(MapPath.Length + 1)..], System.Globalization.CultureInfo.InvariantCulture) + 1 : 0;

    private static Dictionary<TKey, TValue> Merge<TKey, TValue>(Dictionary<TKey, TValue> known, IEnumerable<(TKey Key, TValue Value)> changes) where TKey : notnull
    {
        var merged = new Dictionary<TKey, TValue>(known, known.Comparer);
        foreach (var (key, value) in changes) merged[key] = value;
        return merged;
    }

    /// <summary>
    /// Applies an item to an object. The object's own procedure decides first; a character it leaves the
    /// decision to takes the item as medicine.
    /// </summary>
    internal bool UseItemOn(int item, int pid, int target, int source)
    {
        // The item's own program is asked first, then whatever it is used on.
        if (source == Dude && target != Dude)
        {
            Doors.Applied = (target, item, -1);
            try
            {
                if (Inventory.Applies(item)) return true;
            }
            finally { Doors.Applied = null; }
        }
        var handled = Consider(target, 7, (target, item, -1), source) || source == Dude && Refuel(item, pid, target);
        if (handled || target != int.MaxValue && !_level.Objects.TopLevelObjects.Any(row => row.Serial == target - 1 && row.Prototype.ObjectType == 1)) return handled;
        if (target == Dude && Inventory.Medicine(pid) is null) return Swallow(item, pid);
        if (Inventory.Medicine(pid) is not { } dose || Combat.HitPointsOf(target) is not (> 0 and var health)) return false;
        var dice = new ClassicDice(this);
        var healed = Math.Min(Combat.MaximumHitPoints(target), health + dice.Roll(dose.Minimum, dose.Maximum, "medicine"));
        dice.Commit();
        Inventory.Consume(item);
        if (target == int.MaxValue) SetHealth(healed); else Combat.RecordHealth(MapPath, target - 1, null, healed, 0);
        return true;
    }

    /// <summary>Applies one of the player's skills to an object. False leaves the ordinary result to the caller.</summary>
    internal bool UseSkillOn(int skill, int target)
    {
        if (skill == Lockpick && Progress.JammedLocks.Contains(MapPath + ":" + (target - 1) + Today))
        {
            Doors.Notify("The lock is jammed.");
            return true;
        }
        return Consider(target, 8, (target, 0, skill), int.MaxValue);
    }

    // A jammed lock comes free again at midnight.
    private string Today => ":" + (Doors.CurrentGameTime ?? 0) / TicksPerDay;

    private bool Consider(int target, int action, (int, int, int) use, int source)
    {
        if (target == int.MaxValue) return false;
        Doors.Applied = use;
        try
        {
            return Actors.Contains(target - 1) ? Actors.Dispatch(target - 1, action, sourceObject: source)
                : Doors.Program(target - 1) is not null ? Doors.Send(target - 1, action) : Animations.UseOn(target - 1, action);
        }
        finally { Doors.Applied = null; }
    }

    /// <summary>Damage and death callbacks run after the event that caused them has been published.</summary>
    private readonly Queue<(string Map, int Serial)> _used = new();
    internal void UseLater(int handle) => _used.Enqueue((MapPath, handle - 1));

    internal void SettleConsequences()
    {
        Doors.Enter();
        Actors.EnterCreated();
        Animations.EnterCreated();
        for (var remaining = _used.Count; remaining > 0; remaining--)
        {
            var (map, serial) = _used.Dequeue();
            if (map != MapPath || !Animations.Contains(serial)) continue;
            try { _ = Animations.UseOn(serial, 6); }
            catch (Exception error) when (error is InvalidDataException or InvalidOperationException or NotSupportedException or FileNotFoundException or OverflowException)
            { Doors.Notify(error.Message); }
        }
        for (var remaining = _uses.Count; remaining > 0; remaining--)
        {
            var use = _uses.Dequeue();
            if (use.Map != MapPath) continue;
            // What was taken away in the meantime is not used any more.
            if (use.Item != 0 && Inventory.ScriptEquipment().Find(use.Item) is null && !_level.Objects.TopLevelObjects.Any(row => row.Serial == use.Item - 1)) continue;
            try { UseItemOn(use.Item, use.Pid, use.Target, use.Source); }
            catch (Exception error) when (error is InvalidDataException or InvalidOperationException or NotSupportedException or FileNotFoundException or OverflowException)
            { Doors.Notify(error.Message); }
        }
        Wear();
        Detonate();
        for (var remaining = _blasts.Count; remaining > 0; remaining--)
        {
            var (map, blast) = _blasts.Dequeue();
            if (map != MapPath) continue;
            try { Explode(blast); }
            catch (Exception error) when (OwnFault(error)) { Doors.Notify(error.Message); }
        }
        for (var remaining = _consequences.Count; remaining > 0; remaining--)
        {
            var (map, serial, source, amount, died, blast) = _consequences.Dequeue();
            if (map != MapPath) continue;
            try
            {
                if (amount != 0) Doors.AnswerBlow(blast ? ClassicDoorWorld.Explosion : 0, () => Actors.Dispatch(serial, 14, amount, source));
                if (died) Actors.Dispatch(serial, 18, sourceObject: source);
            }
            catch (Exception error) when (error is InvalidDataException or InvalidOperationException or NotSupportedException or FileNotFoundException or OverflowException)
            { Doors.Notify(error.Message); }
            if (!died) continue;
            Doors.RemoveActorTimers(serial);
            Actors.Retire(serial);
        }
    }
}
