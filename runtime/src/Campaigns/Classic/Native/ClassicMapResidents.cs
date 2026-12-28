using System.Buffers.Binary;
using System.Text.Json;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

internal sealed record ClassicResident(Fallout1NativeMapObject Object, int ScriptIndex)
{
    /// <summary>Who a companion already was before coming here. Worked out again from the journey whenever a game is loaded.</summary>
    [System.Text.Json.Serialization.JsonIgnore]
    public ClassicIdentity? Origin { get; init; }
}
internal sealed record ClassicResidentBirth(int Handle, ClassicIntObjectCreationRequest Request, int Tile, int Elevation, int Rotation,
    int? Equipped, ClassicIntItemInstance? Instance)
{
    /// <summary>Left out of older records, whose residents were all visible.</summary>
    [System.Text.Json.Serialization.JsonIgnore(Condition = System.Text.Json.Serialization.JsonIgnoreCondition.WhenWritingDefault)]
    public bool Hidden { get; init; }
}
internal sealed record ClassicResidentBatch(string Map, string MapSha256, string Program, string ProgramSha256,
    ClassicResidentBirth[] Births, ClassicIntInventoryEntry[] Inventory, string SourceIdentity)
{
    /// <summary>Set when the newcomer is a companion from another map instead of a script's creation.</summary>
    [System.Text.Json.Serialization.JsonIgnore(Condition = System.Text.Json.Serialization.JsonIgnoreCondition.WhenWritingNull)]
    public ClassicResidentMove? Move { get; init; }
    /// <summary>Set for people met on the road, whom no script created.</summary>
    [System.Text.Json.Serialization.JsonIgnore(Condition = System.Text.Json.Serialization.JsonIgnoreCondition.WhenWritingDefault)]
    public bool Road { get; init; }
}

/// <summary>One session's map overlays. The shared owned MAP and PRO cache stays immutable.</summary>
internal sealed class ClassicMapResidents(ClassicMapCatalog catalog)
{
    private readonly List<ClassicResidentBatch> _batches = [];
    private readonly Dictionary<string, ClassicMapLevel> _levels = new(StringComparer.Ordinal);
    internal ClassicMapLevel Load(string path)
    {
        var canonical = ClassicMapCatalog.Canonical(path);
        return _levels.TryGetValue(canonical, out var level) ? level : catalog.Load(canonical);
    }
    internal ClassicResidentBatch[] Save() => [.. _batches];

    private void Publish(ClassicResidentBatch batch, ClassicMapLevel expanded)
    {
        _levels[expanded.Path] = expanded;
        _batches.Add(batch);
    }

    /// <summary>A companion stands on another map from now on. Returns its number there.</summary>
    internal int Follow(string from, int serial, string to, int tile, int elevation)
    {
        var source = Load(from);
        var level = Load(to);
        var move = new ClassicResidentMove(source.Path, source.Sha256, serial, source.Objects.TopLevelObjects.Single(row => row.Serial == serial).Pid,
            checked(level.Objects.TotalTopLevelObjects + level.Objects.NestedObjects + 1), tile, elevation);
        Publish(new(level.Path, level.Sha256, "", "", [], [], "") { Move = move }, Arrive(level, move));
        return move.Serial;
    }

    /// <summary>People met on the road join the map they are met on. Returns their numbers there.</summary>
    internal int[] Meet(string map, ClassicRoadBody[] bodies)
    {
        var level = Load(map);
        var creation = new Creation(catalog, level, null);
        var births = new List<ClassicResidentBirth>();
        var inventory = new List<ClassicIntInventoryEntry>();
        ClassicIntObjectCreationRequest Request(int pid, int tile, int elevation, int script) => new("", "road", 0, new(pid, tile, elevation, script));
        foreach (var body in bodies)
        {
            var request = Request(body.Pid, body.Tile, body.Elevation, body.Script);
            var handle = creation.Create(request);
            int? held = null;
            var items = new List<ClassicResidentBirth>();
            foreach (var (pid, quantity, worn) in body.Items)
            {
                var asked = Request(pid, -1, 0, -1);
                var item = creation.Create(asked);
                if (worn && held is null && quantity == 1 && creation.Armed(pid)) held = item;
                items.Add(new(item, asked, -1, 0, 0, null, creation.DescribeItem(item)));
                inventory.Add(new(handle, item, quantity));
            }
            births.Add(new(handle, request, body.Tile, body.Elevation, body.Rotation, held, null));
            births.AddRange(items);
        }
        var expanded = creation.Expand([.. births], [.. inventory], out var identity);
        Publish(new(level.Path, level.Sha256, "", "", [.. births], [.. inventory], identity) { Road = true }, expanded);
        return [.. births.Where(row => row.Instance is null).Select(row => row.Handle - 1)];
    }

    private ClassicMapLevel Arrive(ClassicMapLevel level, ClassicResidentMove move)
    {
        var from = Load(move.FromMap);
        if (from.Path != move.FromMap || from.Sha256 != move.FromSha256 || from.Objects.TopLevelObjects.SingleOrDefault(row => row.Serial == move.FromSerial) is not { Prototype.ObjectType: 1 } source ||
            source.Pid != move.Pid || move.Serial != level.Objects.TotalTopLevelObjects + level.Objects.NestedObjects + 1 ||
            move.Tile is < 0 or >= ClassicHexGrid.Count || !level.Map.Elevations.ContainsKey(move.Elevation))
            throw new InvalidDataException("A companion's journey no longer matches its maps.");
        var script = from.BoundScripts.Where(row => row.ScriptId == source.ScriptId && row.ObjectId == source.ObjectId).Select(row => (int?)row.ScriptProgramIndex).SingleOrDefault() ?? -1;
        var used = level.BoundScripts.Select(row => row.ScriptId).ToHashSet();
        var id = 4u << 24;
        while (used.Contains(id)) id++;
        // Its belongings follow through the item ledger, so nothing is carried twice.
        var arrival = source with
        {
            Serial = move.Serial,
            ObjectId = checked(level.Objects.TopLevelObjects.Max(row => row.ObjectId) + 1),
            ScriptId = script < 0 ? uint.MaxValue : id,
            Tile = move.Tile,
            Elevation = move.Elevation,
            Flags = source.Flags & ~1u,
            InventoryLength = 0,
            Inventory = [],
        };
        return level with
        {
            Residents = [.. level.Residents, new(arrival, script) { Origin = catalog.People.Who(from, source) }],
            Objects = level.Objects with { TotalTopLevelObjects = checked(level.Objects.TotalTopLevelObjects + 1), TopLevelObjects = [.. level.Objects.TopLevelObjects, arrival] }
        };
    }

    internal void Restore(ClassicResidentBatch[] saved)
    {
        foreach (var batch in saved)
        {
            if (batch is { Move: { } move, Map: { } target })
            {
                var there = Load(target);
                if (there.Path != target || there.Sha256 != batch.MapSha256) throw new InvalidDataException("A companion's map changed.");
                Publish(batch, Arrive(there, move));
                continue;
            }
            if (batch is null || string.IsNullOrWhiteSpace(batch.Map) || string.IsNullOrWhiteSpace(batch.Program) != batch.Road ||
                batch.Births is null || batch.Births.Any(row => row?.Request?.Source is null || string.IsNullOrEmpty(row.Request.Procedure)) ||
                batch.Inventory is null || batch.Inventory.Any(item => item is null))
                throw new InvalidDataException("Incomplete saved creation event.");
            var level = Load(batch.Map);
            if (batch.Map != level.Path || level.Sha256 != batch.MapSha256 || batch.Births is not { Length: > 0 } ||
                !batch.Road && ClassicMapCatalog.Canonical(batch.Program) != batch.Program)
                throw new InvalidDataException("Invalid source map identity for created residents.");
            var program = batch.Road ? null : catalog.Read(batch.Program, out _);
            if (program is not null && ClassicPremadeReader.Hash(program) != batch.ProgramSha256)
                throw new InvalidDataException("The map's creation script changed.");
            var transaction = new Creation(catalog, level, program is null ? null : ClassicNativeIntReader.Read(program, batch.Program));
            foreach (var birth in batch.Births)
                if (transaction.Create(birth.Request) != birth.Handle)
                    throw new InvalidDataException("Created resident handles changed.");
            var expanded = transaction.Expand(batch.Births, batch.Inventory, out var identity);
            if (batch.SourceIdentity != identity) throw new InvalidDataException("Source-created actor, inventory or pose changed.");
            Publish(batch, expanded);
        }
    }

    internal sealed class Creation(ClassicMapCatalog catalog, ClassicMapLevel level, ClassicIntProgram? program, ClassicItemDefinitions? definitions = null)
        : IClassicIntActorCreation
    {
        private readonly Dictionary<int, ClassicIntObjectCreationRequest> _requests = [];
        private readonly Dictionary<int, int> _itemHandles = [];
        private readonly Dictionary<int, int> _wielded = [];
        private readonly Dictionary<int, int> _facing = [];
        private readonly ClassicCampaignInitialization.ItemFactory _items = new(catalog, level, true, definitions);
        private readonly int _firstHandle = checked(level.Objects.TotalTopLevelObjects + level.Objects.NestedObjects + 2);
        private readonly ClassicItemDefinitions _definitions = definitions ?? new(catalog);
        public int Create(ClassicIntObjectCreationRequest request)
        {
            // The request names the dispatched event. The instruction itself may
            // belong to any procedure that event called.
            if (program is not null && (request.ProgramIdentity != program.Identity || !program.Procedures.ContainsKey(request.Procedure) ||
                !program.Instructions.TryGetValue(request.InstructionOffset, out var source) || source.Opcode != 0x80b7))
                throw new InvalidDataException("An actor creation is missing its source instruction.");
            var handle = checked(_firstHandle + _requests.Count);
            if (handle >= ClassicDoorWorld.FirstTripwire) throw new InvalidDataException("No free resident handles.");
            var type = (uint)request.Source.Pid >> 24;
            if (type == 0) _itemHandles.Add(handle, _items.Create(request));
            else if (type is 2 or 5) RequirePlainScenery(request.Source.Pid);
            else if (type != 1) throw new NotSupportedException($"Source creation for type {type} requires a world owner.");
            _requests.Add(handle, request);
            return handle;
        }

        public ClassicIntItemInstance? DescribeItem(int handle) =>
            _itemHandles.TryGetValue(handle, out var item) ? _items.DescribeItem(item) : null;

        // Doors, stairs, elevators and ladders carry linked destinations or
        // locks that a creation request does not supply.
        private byte[] RequirePlainScenery(int pid)
        {
            var prototype = Fallout1NativeObjectGraphReader.ResolvePrototype(catalog, pid);
            var pro = catalog.Read(prototype.LogicalPath ?? throw new InvalidDataException("Created scenery has no prototype."), out _);
            // Markers have no script of their own and nothing to link.
            if (prototype is { ObjectType: 5, Fid: not null } && !Fallout1NativeObjectGraphReader.IsExitGrid(prototype) && pro.Length >= 24) return pro;
            if (prototype is not { ObjectType: 2, Subtype: 5, Fid: not null } || pro.Length < 36)
                throw new NotSupportedException("Created scenery needs its linked door, stair or lift contract.");
            return pro;
        }

        private void RequireBody(int handle)
        {
            if (!_requests.TryGetValue(handle, out var request) || (uint)request.Source.Pid >> 24 is not (1 or 2 or 5))
                throw new NotSupportedException("Effect targets an existing object rather than one this event created.");
        }

        private void RequireActor(int actor)
        {
            if (!_requests.TryGetValue(actor, out var request) || (uint)request.Source.Pid >> 24 != 1)
                throw new NotSupportedException("Effect targets an existing actor rather than this event's new resident.");
        }

        public void Wield(int actor, int item, IReadOnlyList<ClassicIntInventoryEntry> inventory)
        {
            RequireActor(actor);
            if (!_itemHandles.ContainsKey(item) || !inventory.Any(row =>
                row.OwnerHandle == actor && row.ObjectHandle == item && row.Quantity == 1) ||
                _definitions.Read(_requests[item].Source.Pid).Weapon is null || !_wielded.TryAdd(actor, item))
                throw new NotSupportedException("Creation-time wield needs one owned weapon.");
        }

        public void Face(int actor, int rotation)
        {
            RequireBody(actor);
            if (rotation is < 0 or > 5) throw new InvalidDataException("Invalid source facing.");
            _facing[actor] = rotation;
        }

        internal bool Armed(int pid) => _definitions.Read(pid).Weapon is { Animation: >= 1 and <= 15 };

        private const int SearchReach = 6;

        public int Place(int actor, int tile, int elevation, IReadOnlyDictionary<int, ClassicIntWorldObject> objects)
        {
            RequireBody(actor);
            if (!level.Map.Elevations.ContainsKey(elevation) || tile is < 0 or >= ClassicHexGrid.Count)
                throw new InvalidDataException("Source placement is outside the active map.");
            var navigation = new ClassicMapNavigation(level.Map, level.Objects, elevation,
                currentTile: source => objects[source.Serial + 1].Tile);
            var taken = objects.Values.Where(item => item.Handle != actor && item.Elevation == elevation && item.Pid >> 24 == 1 && item.Visible).Select(item => item.Tile).ToHashSet();
            bool Free(int candidate) => navigation.Walkable.Contains(candidate) && !taken.Contains(candidate);
            // An occupied hex sends the newcomer to the nearest free one.
            var ring = new HashSet<int> { tile };
            for (var reach = 0; reach <= SearchReach && !Free(tile); reach++)
            {
                ring = [.. ring.SelectMany(ClassicHexGrid.Neighbors)];
                if (ring.Order().FirstOrDefault(Free, -1) is >= 0 and var next) return next;
            }
            return tile;
        }

        internal Action Prepare(ClassicPlayerSession player, ClassicIntWorldObjectState world)
        {
            if (world.CreatedObjects.Count != _requests.Count || _requests.Keys.Any(handle =>
                    !world.CreatedObjects.TryGetValue(handle, out var entry) || entry.Source != _requests[handle].Source) ||
                world.ItemInstances.Count != _itemHandles.Count)
                throw new InvalidDataException("The map creation transaction lost an object or item instance.");
            if (_requests.Count == 0) return () => { };
            var births = _requests.Select(pair =>
            {
                var handle = pair.Key;
                if (!world.Objects.TryGetValue(handle, out var obj) || obj.Pid != pair.Value.Source.Pid)
                    throw new InvalidDataException("A script event lost a body it created.");
                return new ClassicResidentBirth(handle, pair.Value, obj.Tile, obj.Elevation, _facing.GetValueOrDefault(handle),
                    _wielded.GetValueOrDefault(handle) is > 0 and var weapon ? weapon : null, world.ItemInstances.GetValueOrDefault(handle))
                { Hidden = !obj.Visible && !_itemHandles.ContainsKey(handle) };
            }).ToArray();
            var inventory = world.Inventory.ToArray();
            var expanded = Expand(births, inventory, out var identity);
            var batch = new ClassicResidentBatch(level.Path, level.Sha256, program!.Identity,
                ClassicPremadeReader.Hash(catalog.Read(program.Identity, out _)), births, inventory, identity);
            return () =>
            {
                player.Residents.Publish(batch, expanded);
                player.RefreshResidents();
            };
        }

        internal ClassicMapLevel Expand(ClassicResidentBirth[] births, ClassicIntInventoryEntry[] inventory, out string identity)
        {
            if (inventory.Length != _itemHandles.Count || inventory.Select(row => row.ObjectHandle).Distinct().Count() != inventory.Length ||
                inventory.Any(row => !_itemHandles.ContainsKey(row.ObjectHandle) || !_requests.ContainsKey(row.OwnerHandle) ||
                    _itemHandles.ContainsKey(row.OwnerHandle) || row.Quantity <= 0))
                throw new NotSupportedException("Only inventory of residents created by this map event is bound.");
            var names = Fallout1NativeLists.Read(catalog.Read("scripts/scripts.lst", out _));
            var additions = new List<ClassicResident>();
            var usedIds = level.BoundScripts.Select(slot => slot.ScriptId).ToHashSet();
            var objectId = level.Objects.TopLevelObjects.Max(row => row.ObjectId);
            var fingerprints = new List<string>();
            uint nextScript = 4u << 24, nextSceneryScript = 3u << 24;
            foreach (var birth in births.Where(row => !_itemHandles.ContainsKey(row.Handle)))
            {
                var request = birth.Request;
                var creation = request.Source;
                if ((uint)creation.Pid >> 24 is 2 or 5)
                {
                    // Scenery made for a hex outside the map keeps its identity but never appears.
                    var absent = birth.Tile is < 0 or >= ClassicHexGrid.Count;
                    var plain = RequirePlainScenery(creation.Pid);
                    int Field(int offset) => BinaryPrimitives.ReadInt32BigEndian(plain.AsSpan(offset));
                    var owner = creation.ScriptId == -1 ? (uint)creation.Pid >> 24 == 2 ? Field(28) : -1 : checked(creation.ScriptId - 1);
                    if (owner < -1 || owner >= names.Count || creation.ScriptId == 0) throw new InvalidDataException("Created scenery's script is outside scripts.lst.");
                    if (owner >= 0) while (usedIds.Contains(nextSceneryScript)) nextSceneryScript++;
                    if (birth.Rotation is < 0 or >= 6 || !level.Map.Elevations.ContainsKey(birth.Elevation) ||
                        birth.Instance is not null || inventory.Any(row => row.OwnerHandle == birth.Handle))
                        throw new InvalidDataException($"Invalid created scenery pose or contents: rotation {birth.Rotation}, hex {birth.Tile}, floor {birth.Elevation}, instance {birth.Instance}.");
                    fingerprints.Add(ClassicPremadeReader.Hash(plain));
                    var shape = Fallout1NativeObjectGraphReader.ResolvePrototype(catalog, creation.Pid);
                    additions.Add(new(new Fallout1NativeMapObject(birth.Handle - 1, request.InstructionOffset, "source-INT-created", checked(++objectId),
                        birth.Tile, 0, 0, 0, birth.Rotation, shape.Fid!.Value, unchecked((uint)Field(20)) | (birth.Hidden || absent ? 1u : 0), birth.Elevation, creation.Pid, owner < 0 ? uint.MaxValue : nextSceneryScript++, 0, 0,
                        [], 0, shape, [], 1, Field(12), Field(16)), owner));
                    continue;
                }
                var prototype = Fallout1NativeObjectGraphReader.ResolvePrototype(catalog, creation.Pid);
                if (prototype is not { ObjectType: 1, LogicalPath: { } path, Fid: { } fid } || birth.Rotation is < 0 or >= 6 ||
                    birth.Tile is < 0 or >= ClassicHexGrid.Count || !level.Map.Elevations.ContainsKey(birth.Elevation) || birth.Instance is not null)
                    throw new InvalidDataException("Invalid resident prototype or source pose.");
                var pro = catalog.Read(path, out _);
                if (pro.Length != 412 && (pro.Length != 416 || catalog.Campaign == "fallout-1"))
                    throw new InvalidDataException("Unknown critter prototype extent.");
                fingerprints.Add(ClassicPremadeReader.Hash(pro));
                int Word(int offset) => BinaryPrimitives.ReadInt32BigEndian(pro.AsSpan(offset));
                int Stat(int stat) => checked(Word(48 + stat * 4) + Word(188 + stat * 4));
                if (Stat(7) < 1 || Stat(8) < 0)
                    throw new InvalidDataException("Created actor has invalid starting health or AP.");
                // A prototype names its script together with the kind of script it is.
                var script = creation.ScriptId != -1 ? checked(creation.ScriptId - 1) : Word(28) == -1 ? -1 : Word(28) & 0xffffff;
                if (script < -1 || script >= names.Count || creation.ScriptId == 0)
                    throw new InvalidDataException("Resident script is outside scripts.lst.");
                if (script >= 0)
                {
                    var programPath = ClassicMapCatalog.Canonical("scripts/" + Path.ChangeExtension(names[script], ".int"));
                    var bytes = catalog.Read(programPath, out _);
                    _ = ClassicNativeIntReader.Read(bytes, programPath);
                    fingerprints.Add(ClassicPremadeReader.Hash(bytes));
                }
                while (usedIds.Contains(nextScript)) nextScript++;
                if (nextScript >> 24 != 4) throw new InvalidDataException("Actor script ID space exhausted.");
                var sid = script < 0 ? uint.MaxValue : nextScript++;
                var items = new List<Fallout1NativeMapObject>();
                foreach (var item in inventory.Where(row => row.OwnerHandle == birth.Handle))
                {
                    var record = births.Single(row => row.Handle == item.ObjectHandle);
                    if (record.Instance is not { } instance || instance.Pid != record.Request.Source.Pid || record.Tile != -1)
                        throw new InvalidDataException("Missing inventory item instance.");
                    instance.Validate();
                    var sourceItem = _items.Item(_itemHandles[item.ObjectHandle], item.Quantity, instance).Object;
                    fingerprints.Add(ClassicPremadeReader.Hash(catalog.Read(sourceItem.Prototype.LogicalPath!, out _)));
                    var flags = sourceItem.Flags;
                    if (birth.Equipped == item.ObjectHandle)
                    {
                        if (_definitions.Read(instance.Pid).Weapon is not { Animation: >= 1 and <= 15 } weapon || item.Quantity != 1)
                            throw new InvalidDataException("Resident held item lacks its weapon animation.");
                        fid = (fid & ~0xf000u) | ((uint)weapon.Animation << 12);
                        flags |= 0x02000000;
                    }
                    items.Add(sourceItem with { Serial = item.ObjectHandle - 1, ObjectId = checked(++objectId), Flags = flags, Depth = 1 });
                }
                if (birth.Equipped is { } held && items.All(item => item.Serial + 1 != held))
                    throw new InvalidDataException("Created resident's held item is absent.");
                var actor = new Fallout1NativeMapObject(birth.Handle - 1, request.InstructionOffset, "source-INT-created", checked(++objectId),
                    birth.Tile, 0, 0, 0, birth.Rotation, fid, unchecked((uint)Word(20)) | (birth.Hidden ? 1u : 0), birth.Elevation, creation.Pid, sid, items.Count, 0,
                    [0, 0, 0, Stat(8), 0, Word(36), Word(40), -1, Stat(7), 0, 0], 0, prototype, items, 1, Word(12), Word(16));
                additions.Add(new(actor, script));
            }
            if (additions.Count == 0) throw new NotSupportedException("Map creation has no bound object.");
            identity = ClassicPremadeReader.Hash(JsonSerializer.SerializeToUtf8Bytes(new { births, inventory, fingerprints, additions }));
            return level with
            {
                Residents = [.. level.Residents, .. additions],
                Objects = level.Objects with
                {
                    TotalTopLevelObjects = checked(level.Objects.TotalTopLevelObjects + additions.Count),
                    NestedObjects = checked(level.Objects.NestedObjects + inventory.Length),
                    TopLevelObjects = [.. level.Objects.TopLevelObjects, .. additions.Select(entry => entry.Object)]
                }
            };
        }
    }

    /// <summary>
    /// Everything one event brings into the world. Items join the item ledger, whose handles outlive the event;
    /// characters and scenery join the map.
    /// </summary>
    internal sealed class EventCreation(ClassicPlayerSession player, ClassicIntProgram program, ClassicInventory.ScriptItems items) : IClassicIntActorCreation
    {
        private Creation? _bodies;
        private Creation Bodies => _bodies ??= new(player.Catalog, player.Residents.Load(player.MapPath), program, player.Inventory.Definitions);
        private readonly HashSet<int> _born = [];
        internal ClassicInventory.ScriptItems Items => items;
        internal IReadOnlySet<int> Born => _born;
        public bool OwnsEquipment => false;

        public int Create(ClassicIntObjectCreationRequest request)
        {
            if ((uint)request.Source.Pid >> 24 == 0) return items.Create(request);
            var handle = Bodies.Create(request);
            _born.Add(handle);
            return handle;
        }

        public ClassicIntItemInstance? DescribeItem(int handle) => _born.Contains(handle) ? null : items.DescribeItem(handle);
        public void Wield(int actor, int item, IReadOnlyList<ClassicIntInventoryEntry> inventory) => throw new InvalidOperationException("The item ledger arms new residents.");
        public void Face(int actor, int rotation)
        {
            if (_born.Contains(actor)) Bodies.Face(actor, rotation);
        }
        public int Place(int actor, int tile, int elevation, IReadOnlyDictionary<int, ClassicIntWorldObject> objects) =>
            _born.Contains(actor) ? Bodies.Place(actor, tile, elevation, objects) : tile;

        internal Action? Prepare(ClassicIntWorldObjectState world) => _bodies?.Prepare(player, world with
        {
            CreatedObjects = world.CreatedObjects.Where(row => _born.Contains(row.Key)).ToDictionary(row => row.Key, row => row.Value),
            ItemInstances = new Dictionary<int, ClassicIntItemInstance>(),
            Inventory = [],
        });
    }
}
