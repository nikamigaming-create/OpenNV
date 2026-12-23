using System.Buffers.Binary;
using OpenNV.Runtime.Formats.Gamebryo;

namespace OpenNV.Runtime.Content;

internal sealed record FalloutFurnitureSeat(FalloutFormKey Furniture, int Index, int MarkerId,
    FalloutNifFurniturePosition Marker, float[] PlacementOffset, float HeadingDelta, bool Sleeping = false);

internal static class FalloutFurnitureSource
{
    internal static FalloutFurnitureSeat Read(FalloutPluginStack stack, FalloutPluginRecord furniture,
        FalloutNifFile nif)
    {
        var seats = ReadSeats(stack, furniture, nif);
        return seats.Count == 1 ? seats[0] : throw new NotSupportedException("Furniture requires multi-marker approach/occupancy selection.");
    }

    internal static IReadOnlyList<FalloutFurnitureSeat> ReadSeats(FalloutPluginStack stack, FalloutPluginRecord furniture,
        FalloutNifFile nif)
    {
        if (furniture.Signature != "FURN") throw new InvalidDataException("Furniture source is not FURN.");
        var data = furniture.ReadSubrecords().Single(field => field.Signature == "MNAM").Data;
        if (data.Length != 4) throw new InvalidDataException("Furniture marker flags have an invalid extent.");
        var flags = BinaryPrimitives.ReadUInt32LittleEndian(data.Span);
        // A bed says so. A chair may say so too, and work benches, counters and
        // places to lean say neither: whoever uses them does so as on a chair.
        var sleeping = (flags & 0x80000000u) != 0;
        var tables = nif.Blocks.Where(block => block.TypeName == "BSFurnitureMarker")
            .Select(block => (FalloutNifFurnitureMarker)nif.ReadObject(block.Index)).ToArray();
        if (tables.Length == 0) return []; // nothing to sit on
        if (tables.Length != 1) throw new NotSupportedException("Furniture marker table is ambiguous.");
        // MNAM permits positions; only the model defines physical candidates.
        // Unused permission bits neither create markers nor index past the NIF.
        var enabled = Enumerable.Range(0, Math.Min(30, tables[0].Positions.Length))
            .Where(index => (flags & (1u << index)) != 0).ToArray();
        return enabled.Select(Seat).ToArray();

        FalloutFurnitureSeat Seat(int selected)
        {
            var marker = tables[0].Positions[selected];
            if (marker.PositionReference1 != marker.PositionReference2)
                throw new NotSupportedException("Furniture marker references require distinct entry/exit ownership.");
            var prefix = $"fFurnitureMarker{marker.PositionReference1:00}";
            return new(furniture.FormKey, selected, marker.PositionReference1, marker,
                [Setting("DeltaX"), Setting("DeltaY"), Setting("DeltaZ")], Setting("HeadingDelta"), sleeping);

            float Setting(string suffix)
            {
                // What the files do not set stands at nothing.
                var name = prefix + suffix;
                var record = stack.EffectiveRecords("GMST").FirstOrDefault(value => value.ReadSubrecords().Any(field => field.Signature == "EDID" && FalloutDialogueTopic.Text(field.Data.Span).Equals(name, StringComparison.OrdinalIgnoreCase)));
                if (record is null) return 0;
                var payload = record.ReadSubrecords().Single(field => field.Signature == "DATA").Data;
                if (payload.Length != 4) throw new InvalidDataException("Furniture placement GMST has an invalid extent.");
                var value = BinaryPrimitives.ReadSingleLittleEndian(payload.Span);
                if (!float.IsFinite(value)) throw new InvalidDataException("Furniture placement GMST is not finite.");
                return value;
            }
        }
    }
}
