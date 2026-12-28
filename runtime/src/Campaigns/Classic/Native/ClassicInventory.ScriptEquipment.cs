using System.Buffers.Binary;
using System.Security.Cryptography;
using System.Text;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

internal sealed partial class ClassicInventory
{
    internal IClassicIntEquipment ScriptEquipment() => new EquipmentView(this, player);

    /// <summary>
    /// The player has live left/right/armor slots. Untransferred NPC items
    /// retain their MAP flags. Neither camera selection nor active hand
    /// changes which physical slots are visible to an INT procedure.
    /// </summary>
    // Use a separate domain for stack references. A stack may have
    // crossed maps or split since the source serial was assigned.
    internal static int StackHandle(string id) => 0x40000000 |
        (BinaryPrimitives.ReadInt32LittleEndian(SHA256.HashData(Encoding.UTF8.GetBytes(id))) & 0x3fffffff);

    // Weapons, armor and drugs change how a character fights. Anything else in
    // its pockets does not.
    internal bool CarriesCombatGear(int serial) => At(ClassicItemLocation.Container(player.MapPath, serial))
        .Any(row => row.Definition.Subtype is 0 or 2 or 3);

    private sealed class EquipmentView(ClassicInventory inventory, ClassicPlayerSession session) : IClassicIntEquipment
    {
        private readonly Dictionary<int, ClassicInventoryEntry> _known = [];

        private int Handle(ClassicInventoryEntry item)
        {
            var handle = StackHandle(item.Id);
            if (handle >= ClassicDoorWorld.FirstTripwire || _known.TryGetValue(handle, out var other) && other.Id != item.Id)
                throw new InvalidDataException("INT inventory stack identities collide.");
            _known[handle] = item;
            return handle;
        }

        public int ReadSlot(int owner, int slot)
        {
            // Minus two asks how many stacks there are; any other number names no slot.
            if (slot == -2) return Everything(owner).Count;
            if (slot is < 0 or > 2) return 0;
            ClassicInventoryEntry? item;
            if (owner == int.MaxValue)
            {
                var id = slot switch { 0 => inventory.Armor, 1 => inventory.RightHand, _ => inventory.LeftHand };
                item = inventory.Equipped(id);
                if (id is not null && item is null) throw new InvalidDataException("Equipped inventory stack is missing.");
            }
            else
            {
                uint mask = slot switch { 0 => 0x04000000, 1 => 0x02000000, _ => 0x01000000 };
                var location = ClassicItemLocation.Container(session.MapPath, owner - 1);
                if (slot != 0 && inventory.Rearmed(owner - 1)) item = slot == 1 ? inventory.ResidentHeld(owner - 1) : null;
                else item = inventory.At(location).SingleOrDefault(row => (row.Object.Flags & mask) != 0 &&
                    row.Object.Pid == row.Origin.Pid && inventory.Original(row.Origin).Location == location);
            }
            return item is null ? 0 : Handle(item);
        }

        public IReadOnlyList<ClassicIntInventoryEntry> Carried(int owner, int pid)
        {
            var location = owner == int.MaxValue ? ClassicItemLocation.Player : ClassicItemLocation.Container(session.MapPath, owner - 1);
            return inventory.At(location).Where(row => row.Object.Pid == pid)
                .Select(row => new ClassicIntInventoryEntry(owner, Handle(row), row.Object.Quantity)).ToArray();
        }

        public IReadOnlyList<ClassicIntInventoryEntry> Everything(int owner)
        {
            var location = owner == int.MaxValue ? ClassicItemLocation.Player : ClassicItemLocation.Container(session.MapPath, owner - 1);
            return inventory.At(location).Select(row => new ClassicIntInventoryEntry(owner, Handle(row), row.Object.Quantity)).ToArray();
        }

        public int ItemSubtype(int pid) => inventory.Definition(pid).Subtype;

        internal ClassicInventoryEntry Entry(int handle) => Find(handle) is null
            ? throw new InvalidDataException("An item left the ledger during its own event.") : _known[handle];

        public ClassicIntHeldItem? Held(int handle)
        {
            if (Find(handle) is null) return null;
            var item = _known[handle];
            return item.Location.Kind == "player" ? new(int.MaxValue, item.Object.Quantity) :
                item.Location.Kind == "container" && item.Location.Map == session.MapPath ? new(checked(item.Location.Host!.Value + 1), item.Object.Quantity) :
                // Taken from its owner by an earlier turn and not given back yet.
                item.Location == ClassicItemLocation.Removed ? new(0, item.Object.Quantity) : null;
        }

        public ClassicIntWorldObject? Find(int handle)
        {
            if (handle < 0x40000000 || handle >= ClassicDoorWorld.FirstTripwire) return null;
            if (!_known.ContainsKey(handle))
            {
                // Rebind a retained script reference after a turn/save.
                foreach (var item in inventory.Carried) Handle(item);
                // What the player carries is asked about far more often than all the rest.
                if (!_known.ContainsKey(handle)) foreach (var actor in session.Level.Objects.TopLevelObjects.Where(row => row.Prototype.ObjectType is 0 or 1))
                    foreach (var item in inventory.At(ClassicItemLocation.Container(session.MapPath, actor.Serial))) Handle(item);
                if (!_known.ContainsKey(handle)) foreach (var item in inventory.At(ClassicItemLocation.Removed)) Handle(item);
            }
            return !_known.TryGetValue(handle, out var stack) ? null :
                new ClassicIntWorldObject(handle, stack.Object.Pid, -1, session.Elevation, false);
        }
    }
}
