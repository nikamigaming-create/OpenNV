using System.Buffers.Binary;

namespace OpenNV.Runtime.Formats.Tactics;

/// <summary>A person, thing, light or marked place in a mission: what it is and everything the game knows about it, by name.</summary>
/// <param name="Slot">Its number in the mission, by which others refer to it.</param>
internal sealed record TacticsEntity(int Slot, string Kind, IReadOnlyDictionary<string, byte[]> Values)
{
    private const ushort Nothing = 0xffff;

    internal bool Has(string name) => Values.ContainsKey(name);
    internal int Int(string name) => BinaryPrimitives.ReadInt32LittleEndian(Values[name]);
    internal string Text(string name) => new TacticsReader(Values[name], name).Text();

    /// <summary>Where it stands, in metres.</summary>
    internal (float X, float Y, float Z) Place => FrameRow(3);

    /// <summary>Which way it looks.</summary>
    internal (float X, float Y, float Z) Ahead => FrameRow(2);

    /// <summary>The frame holds which way each of its three axes points, and after them the place.</summary>
    private (float X, float Y, float Z) FrameRow(int row)
    {
        var frame = new TacticsReader(Values["frame"], "frame") { Position = row * 3 * sizeof(float) };
        return (frame.Float(), frame.Float(), frame.Float());
    }

    /// <summary>Reads the list of all of them. It has a fixed number of slots, and most of them are empty.</summary>
    internal static List<TacticsEntity> ReadAll(TacticsReader reader)
    {
        if (reader.Part("<entity_file>") != 3) throw reader.Wrong("the entities have an unknown version");
        var kinds = new string[reader.Count(4)];
        for (var kind = 0; kind < kinds.Length; kind++) kinds[kind] = reader.Text();
        var slots = reader.Short();
        // The first and the last empty slot.
        reader.Take(4);
        var entities = new List<TacticsEntity>();
        // The first slot is never written.
        for (var slot = 1; slot < slots; slot++)
        {
            // The next empty slot, and how often this one has been used.
            reader.Take(4);
            var kind = reader.Short();
            if (kind == Nothing) continue;
            if (kind >= kinds.Length) throw reader.Wrong("an entity is of an unknown kind");
            entities.Add(new(slot, kinds[kind], ReadValues(reader)));
        }
        return entities;
    }

    /// <summary>The values that begin here, each by its name. Some values are themselves such a list.</summary>
    internal static Dictionary<string, byte[]> ReadValues(TacticsReader reader)
    {
        if (reader.Part("<esh>") != 1) throw reader.Wrong("the values have an unknown version");
        var count = reader.Count(12);
        var values = new Dictionary<string, byte[]>(count, StringComparer.Ordinal);
        for (var number = 0; number < count; number++)
        {
            var name = reader.Text();
            // What kind of value it is; whoever asks for it by name knows that.
            reader.Int();
            values[name] = reader.Take(reader.Count(1)).ToArray();
        }
        return values;
    }
}
