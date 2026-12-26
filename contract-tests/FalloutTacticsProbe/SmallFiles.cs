using System.Text;

/// <summary>Writes the parts that small files of our own are made of, and says what has to hold.</summary>
internal static class SmallFiles
{
    internal static byte[] Bytes(Action<BinaryWriter> write)
    {
        var stream = new MemoryStream();
        using (var writer = new BinaryWriter(stream, Encoding.Latin1)) write(writer);
        return stream.ToArray();
    }

    internal static void WriteText(BinaryWriter file, string text)
    {
        file.Write(text.Length);
        file.Write(Encoding.Latin1.GetBytes(text));
    }

    internal static void WriteField(BinaryWriter file, string name, int kind, byte[] value)
    {
        WriteText(file, name);
        file.Write(kind);
        file.Write(value.Length);
        file.Write(value);
    }

    internal static byte[] TextValue(string text) => Bytes(file => WriteText(file, text));

    internal static void Refused(Action read)
    {
        try { read(); } catch (InvalidDataException) { return; }
        throw new InvalidOperationException("A broken file was read.");
    }

    internal static void Expect(bool holds, string what)
    {
        if (!holds) throw new InvalidOperationException("Wrong: " + what);
    }

    /// <summary>A form as the game writes it.</summary>
    internal static void WriteForm(BinaryWriter file, params (string Name, int Kind, byte[] Value)[] fields)
    {
        file.Write("<esh>\01\0"u8);
        file.Write(fields.Length);
        foreach (var (name, kind, value) in fields) WriteField(file, name, kind, value);
    }

    /// <summary>A form within a form.</summary>
    internal static byte[] FormValue(params (string Name, int Kind, byte[] Value)[] fields) => WithLength(Bytes(file => WriteForm(file, fields)));

    internal static byte[] WithLength(byte[] value) => [.. BitConverter.GetBytes(value.Length), .. value];
}
