using System.Buffers.Binary;
using System.Text.Json;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

internal sealed record ClassicResident(Fallout1NativeMapObject Object, int ScriptIndex);
internal sealed record ClassicResidentBirth(int Handle, ClassicIntObjectCreationRequest Request, int Tile, int Elevation, int Rotation,
    int? Equipped, ClassicIntItemInstance? Instance);
internal sealed record ClassicResidentBatch(string Map, string MapSha256, string Program, string ProgramSha256,
    ClassicResidentBirth[] Births, ClassicIntInventoryEntry[] Inventory, string SourceIdentity);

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

    internal void Restore(ClassicResidentBatch[] saved)
    {
        foreach (var batch in saved)
        {
            if (batch is null || string.IsNullOrWhiteSpace(batch.Map) || string.IsNullOrWhiteSpace(batch.Program) ||
                batch.Births is null || batch.Births.Any(row => row?.Request?.Source is null || string.IsNullOrEmpty(row.Request.Procedure)) ||
                batch.Inventory is null || batch.Inventory.Any(item => item is null))
                throw new InvalidDataException("Incomplete saved creation event.");
            var level = Load(batch.Map);
            if (batch.Map != level.Path || level.Sha256 != batch.MapSha256 || batch.Births is not { Length: > 0 } ||
                ClassicMapCatalog.Canonical(batch.Program) != batch.Program)
                throw new InvalidDataException("Invalid source map identity for created residents.");
            var program = catalog.Read(batch.Program, out _);
            if (ClassicPremadeReader.Hash(program) != batch.ProgramSha256)
                throw new InvalidDataException("The map's creation script changed.");
            var transaction = new Creation(catalog, level, ClassicNativeIntReader.Read(program, batch.Program));
            foreach (var birth in batch.Births)
                if (transaction.Create(birth.Request) != birth.Handle)
                    throw new InvalidDataException("Created resident handles changed.");
            var expanded = transaction.Expand(batch.Births, batch.Inventory, out var identity);
            if (batch.SourceIdentity != identity) throw new InvalidDataException("Source-created actor, inventory or pose changed.");
            Publish(batch, expanded);
        }
    }

    internal sealed class Creation(ClassicMapCatalog catalog, ClassicMapLevel level, ClassicIntProgram program)
        : IClassicIntActorCreation
    {
        private readonly Dictionary<int, ClassicIntObjectCreationRequest> _requests = [];
        private readonly Dictionary<int, int> _itemHandles = [];
        private readonly Dictionary<int, int> _wielded = [];
        private readonly Dictionary<int, int> _facing = [];
        private readonly ClassicCampaignInitialization.ItemFactory _items = new(catalog, level, true);
        private readonly int _firstHandle = checked(level.Objects.TotalTopLevelObjects + level.Objects.NestedObjects + 2);
        private readonly ClassicItemDefinitions _definitions = new(catalog);
        public int Create(ClassicIntObjectCreationRequest request)
        {
            // The request names the dispatched event. The instruction itself may
            // belong to any procedure that event called.
            if (request.ProgramIdentity != program.Identity || !program.Procedures.ContainsKey(request.Procedure) ||
                !program.Instructions.TryGetValue(request.InstructionOffset, out var source) || source.Opcode != 0x80b7)
                throw new InvalidDataException("An actor creation is missing its source instruction.");
            var handle = checked(_firstHandle + _requests.Count);
            if (handle >= int.MaxValue - 1) throw new InvalidDataException("No free resident handles.");
            var type = (uint)request.Source.Pid >> 24;
            if (type == 0) _itemHandles.Add(handle, _items.Create(request));
            else if (type == 2) RequirePlainScenery(request.Source.Pid);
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
            if (prototype is not { ObjectType: 2, Subtype: 5, Fid: not null } || pro.Length < 36)
                throw new NotSupportedException("Created scenery needs its linked door, stair or lift contract.");
            return pro;
        }

        private void RequireBody(int handle)
        {
            if (!_requests.TryGetValue(handle, out var request) || (uint)request.Source.Pid >> 24 is not (1 or 2))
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

        public int Place(int actor, int tile, int elevation, IReadOnlyDictionary<int, ClassicIntWorldObject> objects)
        {
            RequireBody(actor);
            if (!level.Map.Elevations.ContainsKey(elevation) || tile is < 0 or >= ClassicHexGrid.Count)
                throw new InvalidDataException("Source placement is outside the active map.");
            var navigation = new ClassicMapNavigation(level.Map, level.Objects, elevation,
                currentTile: source => objects[source.Serial + 1].Tile);
            if (!navigation.Walkable.Contains(tile) || objects.Values.Any(item => item.Handle != actor && item.Tile == tile &&
                item.Elevation == elevation && item.Pid >> 24 == 1 && item.Visible))
                throw new NotSupportedException("Occupied creation target requires the source's alternate-hex search.");
            return tile;
        }

        // Bodies and the items they are born with are published together. When
        // an event creates items alone, their owners already exist and the item
        // ledger takes them.
        internal ClassicIntWorldObjectState? ReleaseItems(ClassicIntWorldObjectState world, ClassicInventory.ScriptItems ledger)
        {
            if (_requests.Count == 0 || _requests.Count != _itemHandles.Count) return null;
            var handles = _requests.ToDictionary(row => row.Key, row => ledger.Create(row.Value));
            int Handle(int handle) => handles.GetValueOrDefault(handle, handle);
            _requests.Clear(); _itemHandles.Clear();
            return world with
            {
                Objects = world.Objects.ToDictionary(row => Handle(row.Key), row => row.Value with { Handle = Handle(row.Key) }),
                ItemInstances = world.ItemInstances.ToDictionary(row => Handle(row.Key), row => row.Value),
                Inventory = world.Inventory.Select(row => row with { OwnerHandle = Handle(row.OwnerHandle), ObjectHandle = Handle(row.ObjectHandle) }).ToArray(),
                CreatedObjects = world.CreatedObjects.ToDictionary(row => Handle(row.Key), row => row.Value with { ObjectHandle = Handle(row.Key) }),
            };
        }

        internal Action Prepare(ClassicPlayerSession player, ClassicIntWorldObjectState world)
        {
            if (world.CreatedObjects.Count != _requests.Count || _requests.Keys.Any(handle =>
                    !world.CreatedObjects.TryGetValue(handle, out var entry) || entry.Source != _requests[handle].Source) ||
                world.ItemInstances.Count != _itemHandles.Count)
                throw new InvalidDataException("The map creation transaction lost an object or item instance.");
            if (_requests.Count == 0)
            {
                if (world.Inventory.Count != 0) throw new NotSupportedException("A source event needs live inventory transfer.");
                return () => { };
            }
            var births = _requests.Select(pair =>
            {
                var handle = pair.Key;
                if (!world.Objects.TryGetValue(handle, out var obj) || obj.Pid != pair.Value.Source.Pid ||
                    obj.Visible == _itemHandles.ContainsKey(handle))
                    throw new NotSupportedException("Map entry produced an unbound ground item, merged item or hidden resident.");
                return new ClassicResidentBirth(handle, pair.Value, obj.Tile, obj.Elevation, _facing.GetValueOrDefault(handle),
                    _wielded.GetValueOrDefault(handle) is > 0 and var weapon ? weapon : null, world.ItemInstances.GetValueOrDefault(handle));
            }).ToArray();
            var inventory = world.Inventory.ToArray();
            var expanded = Expand(births, inventory, out var identity);
            var batch = new ClassicResidentBatch(level.Path, level.Sha256, program.Identity,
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
            uint nextScript = 4u << 24;
            foreach (var birth in births.Where(row => !_itemHandles.ContainsKey(row.Handle)))
            {
                var request = birth.Request;
                var creation = request.Source;
                if ((uint)creation.Pid >> 24 == 2)
                {
                    var plain = RequirePlainScenery(creation.Pid);
                    int Field(int offset) => BinaryPrimitives.ReadInt32BigEndian(plain.AsSpan(offset));
                    var owner = creation.ScriptId == -1 ? Field(28) : checked(creation.ScriptId - 1);
                    if (owner >= 0) throw new NotSupportedException("Created scenery requires its own script lifecycle.");
                    if (birth.Rotation is < 0 or >= 6 || birth.Tile is < 0 or >= ClassicHexGrid.Count || !level.Map.Elevations.ContainsKey(birth.Elevation) ||
                        birth.Instance is not null || inventory.Any(row => row.OwnerHandle == birth.Handle))
                        throw new InvalidDataException("Invalid created scenery pose or contents.");
                    fingerprints.Add(ClassicPremadeReader.Hash(plain));
                    var shape = Fallout1NativeObjectGraphReader.ResolvePrototype(catalog, creation.Pid);
                    additions.Add(new(new Fallout1NativeMapObject(birth.Handle - 1, request.InstructionOffset, "source-INT-created", checked(++objectId),
                        birth.Tile, 0, 0, 0, birth.Rotation, shape.Fid!.Value, unchecked((uint)Field(20)), birth.Elevation, creation.Pid, uint.MaxValue, 0, 0,
                        [], 0, shape, [], 1, Field(12), Field(16)), -1));
                    continue;
                }
                var prototype = Fallout1NativeObjectGraphReader.ResolvePrototype(catalog, creation.Pid);
                if (prototype is not { ObjectType: 1, LogicalPath: { } path, Fid: { } fid } || birth.Rotation is < 0 or >= 6 ||
                    birth.Tile is < 0 or >= ClassicHexGrid.Count || !level.Map.Elevations.ContainsKey(birth.Elevation) || birth.Instance is not null)
                    throw new InvalidDataException("Invalid resident prototype or source pose.");
                var pro = catalog.Read(path, out _);
                if (pro.Length != (catalog.Campaign == "fallout-1" ? 412 : 416))
                    throw new InvalidDataException("Unknown critter prototype extent.");
                fingerprints.Add(ClassicPremadeReader.Hash(pro));
                int Word(int offset) => BinaryPrimitives.ReadInt32BigEndian(pro.AsSpan(offset));
                int Stat(int stat) => checked(Word(48 + stat * 4) + Word(188 + stat * 4));
                if (Stat(7) < 1 || Stat(8) < 0)
                    throw new InvalidDataException("Created actor has invalid starting health or AP.");
                var script = creation.ScriptId == -1 ? Word(28) : checked(creation.ScriptId - 1);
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
                    birth.Tile, 0, 0, 0, birth.Rotation, fid, unchecked((uint)Word(20)), birth.Elevation, creation.Pid, sid, items.Count, 0,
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
}
