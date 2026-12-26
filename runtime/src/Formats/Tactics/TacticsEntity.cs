namespace OpenNV.Runtime.Formats.Tactics;

/// <summary>A person, thing, light or marked place: what it is and everything the game knows about it, by name.</summary>
/// <param name="Slot">Its number in the mission, by which others refer to it. Those from a file of their own have none and say 0.</param>
/// <param name="Use">How often the slot had been used when it was put there.</param>
internal sealed record TacticsEntity(int Slot, string Kind, TacticsFields Values, int Use = 0)
{
    private const ushort Nothing = 0xffff;

    internal bool Has(string name) => Values.Has(name);
    internal int Int(string name) => Values.Whole(name);
    internal string Text(string name) => Values.Text(name) ?? throw new InvalidDataException($"{Kind} {Slot} has no {name}.");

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

    /// <summary>A file that holds one entity: a kind of person or thing that missions place, or a finished character.</summary>
    internal static TacticsEntity ReadFile(byte[] bytes, string name)
    {
        var reader = new TacticsReader(bytes, name);
        if (reader.IsAt("<character>"))
        {
            if (reader.Part("<character>") != 1) throw reader.Wrong("the character has an unknown version");
            if (reader.Byte() != 0) throw reader.Wrong("the character begins with something unknown");
        }
        var entity = ReadOne(reader);
        return reader.Left == 0 ? entity : throw reader.Wrong("something follows the entity");
    }

    /// <summary>One entity with everything it carries whole inside it.</summary>
    internal static TacticsEntity ReadOne(TacticsReader reader)
    {
        if (reader.Part("<entity>") != 2) throw reader.Wrong("the entity has an unknown version");
        return new(0, reader.Text(), TacticsFields.Read(reader));
    }

    /// <summary>Reads the list of all of them. It has a fixed number of slots, and most of them are empty.</summary>
    internal static List<TacticsEntity> ReadAll(TacticsReader reader)
    {
        if (reader.Part("<entity_file>") != 3) throw reader.Wrong("the entities have an unknown version");
        var kinds = reader.List(4, reader.Text);
        var slots = reader.Short();
        // The first and the last empty slot.
        reader.Take(4);
        var entities = new List<TacticsEntity>();
        // The first slot is never written.
        for (var slot = 1; slot < slots; slot++)
        {
            // The next empty slot.
            reader.Short();
            var use = reader.Short();
            var kind = reader.Short();
            if (kind == Nothing) continue;
            if (kind >= kinds.Length) throw reader.Wrong("an entity is of an unknown kind");
            entities.Add(new(slot, kinds[kind], TacticsFields.Read(reader), use));
        }
        return entities;
    }
}
