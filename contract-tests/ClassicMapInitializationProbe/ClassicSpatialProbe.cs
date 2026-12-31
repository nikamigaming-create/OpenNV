using System.Buffers.Binary;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Content;

internal static class ClassicSpatialProbe
{
    internal static void Run()
    {
        var slot = new Fallout1NativeMapScriptRecord(1, 0, 0, 27, 0x01000003u, 72, 12, null);
        var bytes = new byte[slot.SourceOffset + slot.RecordBytes];
        void Write(uint tile, int radius)
        {
            BinaryPrimitives.WriteUInt32BigEndian(bytes.AsSpan(slot.SourceOffset + 8), tile);
            BinaryPrimitives.WriteInt32BigEndian(bytes.AsSpan(slot.SourceOffset + 12), radius);
        }

        for (var elevation = 0; elevation < 3; elevation++)
        {
            var tile = elevation == 2 ? 39999 : elevation * 12477;
            Write(((uint)elevation << 29) | (uint)tile, elevation);
            var site = ClassicSpatialTriggers.Decode(slot, bytes);
            if (site.Tile != tile || site.Elevation != elevation || site.Radius != elevation || site.Slot != slot)
                throw new InvalidDataException("Spatial extent lost its elevation, radius or tile.");
        }
        void Reject(Fallout1NativeMapScriptRecord candidate)
        {
            try { _ = ClassicSpatialTriggers.Decode(candidate, bytes); }
            catch (InvalidDataException) { return; }
            throw new InvalidOperationException("Invalid spatial record was accepted.");
        }
        Write(3u << 29, 0);
        Reject(slot);
        Write(40000, 0);
        Reject(slot);
        Write(25001, -1);
        Reject(slot);
        Write(25001, 2);
        Reject(slot with { ScriptId = 0x04000001u });
        Reject(slot with { ListType = 3 });
        Reject(slot with { SourceOffset = -1 });
        Reject(slot with { SourceOffset = 28 });
        Reject(slot with { RecordBytes = 68 });
        Console.WriteLine("OPENNV_CLASSIC_SPATIAL_PASS elevations=3 malformed=8");
    }
}
