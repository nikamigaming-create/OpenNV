using System.Buffers.Binary;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Play;

/// <summary>Reads what an entity knows by name. The game leaves out every value that is the usual one, so each question brings its answer for that.</summary>
internal static class TacticsValues
{
    internal static int Whole(this IReadOnlyDictionary<string, byte[]> values, string name, int usual = 0) =>
        values.TryGetValue(name, out var value) && value.Length == sizeof(int) ? BinaryPrimitives.ReadInt32LittleEndian(value) : usual;

    internal static float Number(this IReadOnlyDictionary<string, byte[]> values, string name, float usual = 0) =>
        values.TryGetValue(name, out var value) && value.Length == sizeof(float) ? BinaryPrimitives.ReadSingleLittleEndian(value) : usual;

    internal static bool Switch(this IReadOnlyDictionary<string, byte[]> values, string name) =>
        values.TryGetValue(name, out var value) && value.Length > 0 && value[0] != 0;

    internal static string Word(this IReadOnlyDictionary<string, byte[]> values, string name, string usual = "")
    {
        if (!values.TryGetValue(name, out var value)) return usual;
        var word = new TacticsReader(value, name).Text();
        return word.Length > 0 ? word : usual;
    }

    /// <summary>The slot of another entity, or null when it names none. The upper half only counts how often the slot has been used.</summary>
    internal static int? LinkedSlot(this IReadOnlyDictionary<string, byte[]> values, string name) =>
        values.Whole(name) is var link && (link & 0xffff) != 0 ? link & 0xffff : null;

    /// <summary>A value that is itself a list of values. Empty when it is not there or is kept packed.</summary>
    internal static IReadOnlyDictionary<string, byte[]> Inner(this IReadOnlyDictionary<string, byte[]> values, string name)
    {
        if (!values.TryGetValue(name, out var value) || value.Length <= sizeof(int)) return new Dictionary<string, byte[]>();
        var reader = new TacticsReader(value, name);
        // Its length, which is also known from the value itself.
        reader.Int();
        return TacticsEntity.ReadValues(reader);
    }
}
