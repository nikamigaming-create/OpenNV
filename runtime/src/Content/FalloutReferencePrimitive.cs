using System.Buffers.Binary;

namespace OpenNV.Runtime.Content;

internal sealed record FalloutReferencePrimitive(float X, float Y, float Z, uint Type, uint? CollisionLayer)
{
    // XPRM contains three half extents, editor color, an unknown float and a
    // uint32 shape kind. XTRI, when present, is the source collision layer.
    internal static FalloutReferencePrimitive? Read(FalloutPluginRecord reference) => Read(reference, sound: false);
    internal static FalloutReferencePrimitive? ReadSound(FalloutPluginRecord reference) => Read(reference, sound: true);
    private static FalloutReferencePrimitive? Read(FalloutPluginRecord reference, bool sound)
    {
        var fields = reference.ReadSubrecords().ToArray();
        var primitives = fields.Where(field => field.Signature == "XPRM").ToArray();
        if (primitives.Length == 0) return null;
        if (primitives.Length != 1 || primitives[0].Data.Length != 32)
            throw new InvalidDataException($"Reference {reference.FormKey} XPRM extent is invalid or duplicated.");
        var bytes = primitives[0].Data.Span;
        var type = BinaryPrimitives.ReadUInt32LittleEndian(bytes[28..]);
        var bounds = new float[3];
        for (var index = 0; index < bounds.Length; ++index)
        {
            bounds[index] = BinaryPrimitives.ReadSingleLittleEndian(bytes[(index * sizeof(float))..]);
            if (!float.IsFinite(bounds[index]) || bounds[index] < 0 || bounds[index] == 0 && !(sound && type == 1))
                throw new InvalidDataException($"Reference {reference.FormKey} primitive has invalid half extents.");
        }
        var layers = fields.Where(field => field.Signature == "XTRI").ToArray();
        if (layers.Length > 1 || layers.Length == 1 && layers[0].Data.Length != sizeof(uint))
            throw new InvalidDataException($"Reference {reference.FormKey} XTRI extent is invalid or duplicated.");
        if (sound && type != 1) throw new NotSupportedException($"Placed SOUN primitive kind {type} is unbound.");
        return new(bounds[0], bounds[1], bounds[2], type,
            layers.Length == 0 ? null : BinaryPrimitives.ReadUInt32LittleEndian(layers[0].Data.Span));
    }

    // Project the listener in the reference's local Gamebryo axes. A zero
    // extent collapses this emitter to a plane, a pipe or a point.
    internal (float X, float Y, float Z) ClosestSoundPoint(float x, float y, float z)
    {
        if (Type != 1 || !float.IsFinite(x) || !float.IsFinite(y) || !float.IsFinite(z))
            throw new InvalidDataException("Invalid sound box or listener coordinates.");
        return (Math.Clamp(x, -X, X), Math.Clamp(y, -Y, Y), Math.Clamp(z, -Z, Z));
    }
}
