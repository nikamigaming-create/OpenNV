using System.Buffers.Binary;
using System.Text;

namespace OpenNV.Runtime.Formats.Gamebryo;

/// <summary>Source inventory only. Record-specific fragments and PEX instructions have separate owners.</summary>
internal static class PapyrusSource
{
    internal readonly record struct Attached(string Name, int Properties);
    internal readonly record struct Section(int Version, int ObjectFormat, IReadOnlyList<Attached> Scripts, int Remaining);
    internal readonly record struct Compiled(int Game, byte Major, byte Minor, int Strings, int Remaining);

    private ref struct Reader(ReadOnlySpan<byte> source, bool little)
    {
        private ReadOnlySpan<byte> _rest = source;
        internal readonly int Remaining => _rest.Length;

        internal ReadOnlySpan<byte> Take(int count)
        {
            if ((uint)count > (uint)_rest.Length) throw new InvalidDataException("Truncated Papyrus field");
            var result = _rest[..count];
            _rest = _rest[count..];
            return result;
        }

        internal byte Byte() => Take(1)[0];

        internal int Short() => little ? BinaryPrimitives.ReadUInt16LittleEndian(Take(2)) :
            BinaryPrimitives.ReadUInt16BigEndian(Take(2));

        internal string Name() => Encoding.UTF8.GetString(Take(Short()));

        private int Count()
        {
            int count = BinaryPrimitives.ReadInt32LittleEndian(Take(4));
            if ((uint)count > (uint)Remaining) throw new InvalidDataException("Invalid VMAD element count");
            return count;
        }

        internal void Property(int version, int depth)
        {
            Take(Short());
            var type = Byte();
            if (version >= 4) Byte();
            Value(type, version, depth);
        }

        private void Value(int type, int version, int depth)
        {
            if (depth > 16) throw new InvalidDataException("Excessive VMAD nesting");
            switch (type)
            {
                case 0: break;
                case 1: Take(8); break;
                case 2: Take(Short()); break;
                case 3 or 4: Take(4); break;
                case 5: Byte(); break;
                case 6 when version >= 6:
                    Value(Byte(), version, depth + 1);
                    break;
                case 7 when version >= 6:
                    for (int n = Count(); n != 0; --n) Property(version, depth + 1);
                    break;
                case >= 11 and <= 15:
                case 16 or 17 when version >= 6:
                    for (int n = Count(); n != 0; --n) Value(type - 10, version, depth + 1);
                    break;
                default: throw new InvalidDataException($"Unsupported VMAD value type {type}");
            }
        }
    }

    internal static Section Attachments(ReadOnlySpan<byte> field)
    {
        var reader = new Reader(field, true);
        int version = reader.Short(), format = reader.Short(), count = reader.Short();
        if (version is < 4 or > 6 || format is not (1 or 2))
            throw new InvalidDataException($"Unsupported VMAD {version}/{format}");
        if (count > reader.Remaining / 5) throw new InvalidDataException("Truncated VMAD script list");
        var scripts = new Attached[count];
        for (int i = 0; i < count; ++i)
        {
            string name = reader.Name();
            reader.Byte(); // status
            int properties = reader.Short();
            for (int p = 0; p < properties; ++p) reader.Property(version, 0);
            scripts[i] = new(name, properties);
        }
        return new(version, format, scripts, reader.Remaining);
    }

    internal static Compiled Header(ReadOnlySpan<byte> file)
    {
        if (file.Length < 4) throw new InvalidDataException("Truncated PEX header");
        bool little = BinaryPrimitives.ReadUInt32LittleEndian(file) switch
        {
            0xfa57c0de => true,
            0xdec057fa => false,
            _ => throw new InvalidDataException("Missing PEX signature")
        };
        var reader = new Reader(file[4..], little);
        byte major = reader.Byte(), minor = reader.Byte();
        int game = reader.Short();
        if (major != 3 || (little ? game != 2 || minor != 9 : game != 1 || minor != 2))
            throw new InvalidDataException($"Unsupported PEX target {game} {major}.{minor}");
        reader.Take(8); // build time
        // Source path, compiler user and machine are private. Never retain or print them.
        for (int i = 0; i < 3; ++i) reader.Take(reader.Short());
        int strings = reader.Short();
        for (int i = 0; i < strings; ++i) reader.Take(reader.Short());
        if (reader.Remaining < 5) throw new InvalidDataException("Missing PEX body");
        return new(game, major, minor, strings, reader.Remaining);
    }
}
