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
    private sealed class EquipmentView(ClassicInventory inventory, ClassicPlayerSession session) : IClassicIntEquipment
    {
        private readonly Dictionary<int, ClassicInventoryEntry> _known = [];

        private int Handle(ClassicInventoryEntry item)
        {
            // Use a separate domain for stack references. A stack may have
            // crossed maps or split since the source serial was assigned.
            var hash = SHA256.HashData(Encoding.UTF8.GetBytes(item.Id));
            int handle = 0x40000000 | (BinaryPrimitives.ReadInt32LittleEndian(hash) & 0x3fffffff);
            if (handle >= int.MaxValue - 1 || _known.TryGetValue(handle, out var other) && other.Id != item.Id)
                throw new InvalidDataException("INT inventory stack identities collide.");
            _known[handle] = item;
            return handle;
        }

        public int ReadSlot(int owner, int slot)
        {
            if (slot is < 0 or > 2) throw new NotSupportedException($"Unsupported critter inventory slot {slot}.");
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
                item = inventory.At(location).SingleOrDefault(row => (row.Object.Flags & mask) != 0 &&
                    row.Object.Pid == row.Origin.Pid && inventory.Original(row.Origin).Location == location);
            }
            return item is null ? 0 : Handle(item);
        }

        public int ItemSubtype(int pid) => inventory.Definition(pid).Subtype;

        public ClassicIntWorldObject? Find(int handle)
        {
            if (handle < 0x40000000 || handle >= int.MaxValue - 1) return null;
            if (!_known.ContainsKey(handle))
            {
                // Rebind a retained script reference after a turn/save.
                foreach (var item in inventory.Carried) Handle(item);
                foreach (var actor in session.Level.Objects.TopLevelObjects.Where(row => row.Prototype.ObjectType == 1))
                    foreach (var item in inventory.At(ClassicItemLocation.Container(session.MapPath, actor.Serial))) Handle(item);
            }
            return !_known.TryGetValue(handle, out var stack) ? null :
                new ClassicIntWorldObject(handle, stack.Object.Pid, -1, session.Elevation, false);
        }
    }
}
