using System.Runtime.CompilerServices;

namespace OpenNV.Runtime.Content;

internal sealed record FalloutTagMenuDeclarations(float ListY, string PluralSuffix);

internal static class FalloutTagMenuDefaults
{
    private static readonly ConditionalWeakTable<RuntimeLiveContentSource, FalloutTagMenuDeclarations> Declarations = new();
    internal static FalloutTagMenuDeclarations Read()
    {
        var source = RuntimeLiveContentSource.Current ?? throw new InvalidOperationException("Owned tag menu declarations are unavailable.");
        return Declarations.GetValue(source, content =>
        {
            return FalloutExecutableStringTable.ReadTagMenuDeclarations(
                content.FalloutExecutablePath);
        });
    }
}

internal static partial class FalloutExecutableStringTable
{
    internal static FalloutTagMenuDeclarations ReadTagMenuDeclarations(string path)
    {
        var (code, image) = Load(path);
        return ReadTagMenuDeclarations(code, image.Literal, ControlDescriptors(code, image),
            address => BitConverter.ToSingle(image.Read(address, sizeof(float))));
    }

    // The skill page assigns a source float to its list Y after selecting the
    // row template. Its remaining-count formatter appends an owned literal for
    // non-singular counts. Neither a build address nor fitted art is an input.
    internal static FalloutTagMenuDeclarations ReadTagMenuDeclarations(ReadOnlySpan<byte> code,
        Func<uint, string?> literal, IReadOnlyDictionary<uint, string> settings, Func<uint, float> scalar)
    {
        float? listY = null;
        string? suffix = null;
        void SetListY(float value)
        {
            if (!float.IsFinite(value) || value < 0) throw new InvalidDataException("Owned tag list placement is invalid.");
            if (listY is not null) throw new InvalidDataException("Owned tag list placement is ambiguous.");
            listY = value;
        }

        bool IsSetting(ReadOnlySpan<byte> row, bool direct, string name)
        {
            if (row.Length < 6 || (direct ? row[0] != 0xa1 : row[0] != 0xb9 || row[5] != 0xe8)) return false;
            var operand = U32(row, 1);
            return (!direct || operand >= 4) && settings.TryGetValue(direct ? operand - 4 : operand, out var key) && key == name;
        }

        for (var at = 0; at <= code.Length - 5; at++)
        {
            if (code[at] == 0x68 && literal(U32(code, at + 1)) == "CGM_SelectItemTemplate")
            {
                var end = Math.Min(code.Length - 23, at + 64);
                for (var next = at + 5; next <= end; next++)
                {
                    var row = code[next..];
                    if (!row[..5].SequenceEqual(new byte[] { 0x6a, 1, 0x51, 0xd9, 0x05 }) ||
                        !row.Slice(9, 4).SequenceEqual(new byte[] { 0xd9, 0x1c, 0x24, 0x68 }) || U32(row, 13) != 4002 ||
                        row[17] != 0x8b || (row[18] & 0xc7) != 0x45 || row[20] != 0x8b || (row[21] & 0xf8) != 0x48) continue;
                    SetListY(scalar(U32(row, 5)));
                }
            }
            // The direct-data variant stores the template on the menu and
            // passes the float inline to the same Y trait setter.
            var head = code[at..];
            if (head.Length >= 7 && head[0] == 0xc7 && (head[1] & 0xf8) == 0x40 && (head[1] & 7) != 4 &&
                literal(U32(head, 3)) == "CGM_SelectItemTemplate")
            {
                for (var next = 7; next <= Math.Min(head.Length - 23, 64); next++)
                {
                    var row = head[next..];
                    if (!row[..4].SequenceEqual(new byte[] { 0x6a, 1, 0x51, 0x8b }) ||
                        row[4] != (head[1] | 8) || !row.Slice(6, 3).SequenceEqual(new byte[] { 0xc7, 4, 0x24 }) ||
                        row[13] != 0x68 || U32(row, 14) != 4002 || row[18] != 0xe8) continue;
                    SetListY(BitConverter.ToSingle(row[9..]));
                }
            }

            var direct = head[0] == 0xa1;
            if (!IsSetting(head, direct, "sSkillsTitle")) continue;
            var tail = head[..Math.Min(head.Length, 400)];
            var counter = -1;
            for (var next = 10; next <= Math.Min(tail.Length - 6, 64); next++)
            {
                if (!IsSetting(tail[next..], direct, "sSkillsCount")) continue;
                counter = next;
                break;
            }
            if (counter < 0) continue;
            for (var next = counter + (direct ? 5 : 10); next <= tail.Length - (direct ? 10 : 14); next++)
            {
                var row = tail[next..];
                var one = direct ? 2 : 6;
                if (row[0] != 0x83 || (direct ? (row[1] & 0xf8) != 0xf8 : row[1] != 0xbd) ||
                    row[one] != 1 || row[one + 1] != 0x74 || row[one + 3] != 0x68) continue;
                var value = literal(U32(row, one + 4));
                if (string.IsNullOrEmpty(value) || value.Contains('%'))
                    throw new NotSupportedException("Owned tag count suffix needs another format owner.");
                if (suffix is not null) throw new InvalidDataException("Owned tag count suffix is ambiguous.");
                suffix = value;
            }
        }
        return new(listY ?? throw new NotSupportedException("Owned tag list placement is unbound."),
            suffix ?? throw new NotSupportedException("Owned tag count plural declaration is unbound."));
    }
}
