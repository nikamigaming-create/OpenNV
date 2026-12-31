using System.Buffers.Binary;

namespace OpenNV.Runtime.Content;

internal record FalloutHudMessageLayout(int SafeZoneScale, int XInset, int YInset,
    IReadOnlyDictionary<int, int> TextTraits);
internal sealed record FalloutHudMessageDeclarations(int SafeZoneScale, int XInset, int YInset,
    IReadOnlyDictionary<int, int> TextTraits, string ItemIcon, float ItemSeconds,
    string SingleItemFormat, string MultipleItemFormat) : FalloutHudMessageLayout(SafeZoneScale, XInset, YInset, TextTraits);

internal static partial class FalloutExecutableStringTable
{
    // These are compiler declaration patterns, not addresses or fitted HUD
    // coordinates. Immediate values and resource literals remain owned data.
    internal static FalloutHudMessageDeclarations ReadHudMessageDeclarations(string path)
    {
        var (code, image) = Load(path);
        var settings = ControlDescriptors(code, image);
        return ReadHudMessageDeclarations(code, image.Literal, settings,
            address => BitConverter.ToSingle(image.Read(address, sizeof(float))));
    }

    internal static FalloutHudMessageDeclarations ReadHudMessageDeclarations(ReadOnlySpan<byte> code,
        Func<uint, string?> literal, IReadOnlyDictionary<uint, string> settings, Func<uint, float> scalar)
    {
        var layout = ReadHudMessageLayout(code, literal);
        var item = ReadHudItemNotice(code, literal, settings, scalar);
        return new(layout.SafeZoneScale, layout.XInset, layout.YInset, layout.TextTraits,
            item.Icon, item.Seconds, item.Single, item.Multiple);
    }

    internal static FalloutHudMessageLayout ReadHudMessageLayout(string path)
    {
        var (code, image) = Load(path);
        return ReadHudMessageLayout(code, image.Literal);
    }

    internal static FalloutHudMessageLayout ReadHudMessageLayout(ReadOnlySpan<byte> code, Func<uint, string?> literal)
    {
        var names = new Dictionary<uint, string?>();
        string? Name(uint address)
        {
            if (!names.TryGetValue(address, out var value)) names[address] = value = literal(address);
            return value;
        }
        var pushes = new List<(int At, string Name)>();
        for (var at = 0; at <= code.Length - 5; at++)
            if (code[at] == 0x68 && Name(U32(code, at + 1)) is { } text) pushes.Add((at, text));
        var message = pushes.Single(value => value.Name == "Messages").At;
        var icon = pushes.First(value => value.At > message && value.Name == "template_message_icon").At;
        var textStart = pushes.First(value => value.At > icon && value.Name == "template_justify_left_text").At;
        var bracket = pushes.First(value => value.At > textStart && value.Name == "template_message_bracket").At;
        var placement = code[message..icon];
        // Source integer setters compute X = inset + 2*safeX and
        // Y = inset + 2*safeY. Reject another compiler expression shape.
        var x = placement.IndexOf(new byte[] { 0x8d, 0x0c, 0x50, 0x51, 0x68, 0xa1, 0x0f, 0, 0 });
        var y = placement.IndexOf(new byte[] { 0x8d, 0x4c, 0x00 });
        var scale = 2;
        int xInset, yInset;
        if (x >= 16 && y >= 0 && y + 10 <= placement.Length && placement[x - 16] == 0xc7 && placement[x - 15] == 0x45 &&
            placement.Slice(y + 4, 6).SequenceEqual(new byte[] { 0x51, 0x68, 0xa2, 0x0f, 0, 0 }))
        {
            xInset = BinaryPrimitives.ReadInt32LittleEndian(placement[(x - 13)..]);
            yInset = unchecked((sbyte)placement[y + 3]);
        }
        else
        {
            // A four-time-sample engine build converts one safe-zone integer
            // plus its authored inset through the same scalar tile setter.
            var setters = new Dictionary<uint, (int Inset, byte Local, int Target)>();
            for (var at = 0; at <= placement.Length - 29; ++at)
            {
                var row = placement[at..];
                if (row[0] != 0x8b || row[1] != 0x45 || row[2] < 0x80 ||
                    !row.Slice(3, 3).SequenceEqual(new byte[] { 0x83, 0xc0, row[5] }) ||
                    !row.Slice(6, 14).SequenceEqual(new byte[] { 0x51, 0x66, 0x0f, 0x6e, 0xc0, 0x0f, 0x5b, 0xc0, 0xf3, 0x0f, 0x11, 0x04, 0x24, 0x68 }) ||
                    row[24] != 0xe8) continue;
                var trait = U32(row, 20);
                if (trait is not (4001 or 4002)) continue;
                var target = checked(message + at + 29 + BinaryPrimitives.ReadInt32LittleEndian(row[25..]));
                if (target < 0 || target >= code.Length || !setters.TryAdd(trait, (unchecked((sbyte)row[5]), row[2], target)))
                    throw new InvalidDataException("Owned HUD scalar placement setter is invalid or ambiguous.");
            }
            if (setters.Count != 2 || setters[4001].Target != setters[4002].Target || setters[4002].Local - setters[4001].Local != 4)
                throw new NotSupportedException("Owned HUD safe-zone declaration is unbound.");
            scale = 1;
            xInset = setters[4001].Inset;
            yInset = setters[4002].Inset;
        }
        var traits = new Dictionary<int, int>();
        var textCode = code[textStart..bracket];
        for (var at = 0; at < textCode.Length; at++)
        {
            if (!TryPushInteger(textCode, at, out var value, out var next) || next + 5 > textCode.Length || textCode[next] != 0x68) continue;
            var trait = checked((int)U32(textCode, next + 1));
            // Engine tile trait IDs are a protocol, unlike their authored values.
            if (trait is not (4001 or 4002 or 4003 or 4009 or 4013 or 4026)) continue;
            if (!traits.TryAdd(trait, value)) throw new InvalidDataException("HUD text trait declaration is ambiguous.");
        }
        if (traits.Count == 0)
        {
            for (var at = 0; at <= textCode.Length - 24; ++at)
            {
                var row = textCode[at..];
                if (!row[..6].SequenceEqual(new byte[] { 0x6a, 1, 0x51, 0xc7, 0x04, 0x24 }) || row[10] != 0x8b) continue;
                var push = row[11] == 0x48 ? 13 : row[11] == 0x88 ? 16 : -1;
                if (push < 0 || row[push] != 0x68 || row[push + 5] != 0xe8) continue;
                var trait = checked((int)U32(row, push + 1));
                if (trait is not (4001 or 4002 or 4003 or 4009 or 4013 or 4026)) continue;
                var value = BitConverter.Int32BitsToSingle(unchecked((int)U32(row, 6)));
                if (!float.IsFinite(value) || value != MathF.Truncate(value) || value < int.MinValue || value >= int.MaxValue ||
                    !traits.TryAdd(trait, (int)value))
                    throw new InvalidDataException("HUD scalar text trait is invalid or ambiguous.");
            }
        }
        if (traits.Count != 6) throw new NotSupportedException("Owned HUD text setters are incomplete.");

        return new(scale, xInset, yInset, traits);
    }

    private static (string Icon, float Seconds, string Single, string Multiple) ReadHudItemNotice(ReadOnlySpan<byte> code,
        Func<uint, string?> literal, IReadOnlyDictionary<uint, string> settings, Func<uint, float> scalar)
    {
        var pushes = new List<(int At, string Name)>();
        for (var at = 0; at <= code.Length - 5; ++at)
            if (code[at] == 0x68 && literal(U32(code, at + 1)) is { } name) pushes.Add((at, name));
        var itemContracts = new List<(string Icon, float Seconds, string Single, string Multiple)>();
        for (var at = 0; at <= code.Length - 10; at++)
        {
            if (code[at] != 0xb9 || code[at + 5] != 0xe8 ||
                !settings.TryGetValue(U32(code, at + 1), out var setting) || setting != "sAddItemtoInventory") continue;
            var begin = at;
            while (begin > 0 && !code.Slice(begin, 3).SequenceEqual(new byte[] { 0x55, 0x8b, 0xec })) begin--;
            var end = at + 10;
            while (end < code.Length - 4 && !(code.Slice(end, 3).SequenceEqual(new byte[] { 0x8b, 0xe5, 0x5d }) && code[end + 3] is 0xc2 or 0xc3)) end++;
            if (begin == 0 || end >= code.Length - 4) throw new NotSupportedException("Owned inventory notice function boundary is unbound.");
            var calls = pushes.Where(value => value.At >= begin && value.At < end).ToArray();
            var formats = calls.Where(value => value.Name.Contains('%')).Select(value => value.Name).ToArray();
            // Other consumers of this game setting (inventory menus, barter)
            // are not the two-branch notification declaration.
            if (formats.Length != 2) continue;
            var singles = formats.Where(value => value.Count(character => character == '%') == 2).ToArray();
            var multiples = formats.Where(value => value.Count(character => character == '%') == 4).ToArray();
            if (singles.Length != 1 || multiples.Length != 1) continue;
            var single = singles[0];
            var multiple = multiples[0];
            foreach (var resource in calls.Where(value => value.Name.EndsWith(".dds", StringComparison.OrdinalIgnoreCase)))
            {
                float? duration = null;
                for (var position = Math.Max(begin, resource.At - 32); position < resource.At - 5; position++)
                    if (code[position] == 0xd9 && code[position + 1] == 0x05) duration = scalar(U32(code, position + 2));
                if (duration is not { } seconds || !float.IsFinite(seconds) || seconds <= 0)
                    throw new NotSupportedException("Owned inventory notice duration is unbound.");
                itemContracts.Add((resource.Name, seconds, single, multiple));
            }
        }
        itemContracts.AddRange(ReadDirectHudItemNotices(code, literal, settings));
        var items = itemContracts.Distinct().ToArray();
        if (items.Length != 1) throw new NotSupportedException("Owned inventory notice declaration is missing or ambiguous.");
        return items[0];
    }

    private static IReadOnlyList<(string Icon, float Seconds, string Single, string Multiple)> ReadDirectHudItemNotices(
        ReadOnlySpan<byte> code, Func<uint, string?> literal, IReadOnlyDictionary<uint, string> settings)
    {
        var result = new List<(string Icon, float Seconds, string Single, string Multiple)>();
        for (var at = 3; at <= code.Length - 21; at++)
        {
            // The optimized owner shares its added-item label before branching
            // on the count. Settings remain descriptor identities, not strings
            // found elsewhere in this function or another inventory consumer.
            if (code[at] != 0xff || code[at + 1] != 0x35 || U32(code, at + 2) < 4 ||
                settings.GetValueOrDefault(U32(code, at + 2) - 4) != "sAddItemtoInventory") continue;
            var begin = code[..at].LastIndexOf(new byte[] { 0x55, 0x8b, 0xec });
            var end = at + 6;
            while (end < code.Length - 4 && !(HudBytes(code, end, [0x8b, 0xe5, 0x5d, -1]) && code[end + 3] is 0xc2 or 0xc3)) end++;
            if (begin < 0 || end >= code.Length - 4) Refuse();
            var formats = new List<(int At, string Value)>();
            var icons = new List<(int At, string Value)>();
            for (var position = begin; position <= end - 5; position++)
            {
                if (code[position] != 0x68 || literal(U32(code, position + 1)) is not { } name) continue;
                if (name.Contains('%')) formats.Add((position, name));
                if (name.EndsWith(".dds", StringComparison.OrdinalIgnoreCase)) icons.Add((position, name));
            }
            // Menu/barter consumers have more format alternatives. They are
            // independent owners and cannot supply a reached item notice.
            if (formats.Count != 2) continue;
            if (!HudBytes(code, at - 3, [0x83, 0x38, 1]) ||
                !HudBytes(code, at + 6, [0xc7, 0x45, -1, -1, -1, -1, -1, 0x7e, -1])) Refuse();
            var multiple = at + 15;
            var single = multiple + 42;
            var joined = single + 32;
            if (joined > end || !HudBytes(code, multiple,
                [0xff, 0x35, -1, -1, -1, -1, 0xff, 0x70, 4, 0xe8, -1, -1, -1, -1,
                    0x8b, 0x75, -1, 0x83, 0xc4, 4, 0x50, 0xff, 0x36, 0x8d, 0x45, -1,
                    0x68, -1, -1, -1, -1, 0x50, 0xe8, -1, -1, -1, -1, 0x83, 0xc4, 24, 0xeb, -1]) ||
                !HudBytes(code, single, [0xff, 0x70, 4, 0xe8, -1, -1, -1, -1, 0x83, 0xc4, 4, 0x50,
                    0x8d, 0x45, -1, 0x68, -1, -1, -1, -1, 0x50, 0xe8, -1, -1, -1, -1, 0x8b, 0x75, -1, 0x83, 0xc4, 16]) ||
                HudShortBranch(code, at + 13) != single || HudShortBranch(code, multiple + 40) != joined ||
                U32(code, multiple + 2) < 4 || settings.GetValueOrDefault(U32(code, multiple + 2) - 4) != "sPlural" ||
                HudCallTarget(code, multiple + 9) != HudCallTarget(code, single + 3) ||
                HudCallTarget(code, multiple + 32) != HudCallTarget(code, single + 21) ||
                code[multiple + 16] != code[single + 28] || code[multiple + 25] != code[single + 14]) Refuse();
            var buffer = code[multiple + 25];
            var source = code[multiple + 16];
            var sourceLoads = 0;
            for (var position = Math.Max(begin, at - 128); position < at - 3; position++)
                if (HudBytes(code, position, [0x8b, 0x45, source])) sourceLoads++;
            if (sourceLoads != 1 || (sbyte)buffer >= 0 || (sbyte)source >= 0 || buffer == source ||
                !HudBytes(code, joined, [0x8b, 0x4e, 4, 0x8b, 0x75, buffer])) Refuse();
            var singleFormat = formats.SingleOrDefault(row => row.At == single + 15).Value;
            var multipleFormat = formats.SingleOrDefault(row => row.At == multiple + 26).Value;
            if (singleFormat is null || multipleFormat is null || !HudItemFormat(singleFormat, false) || !HudItemFormat(multipleFormat, true) || icons.Count == 0) Refuse();
            int? queue = null;
            foreach (var icon in icons)
            {
                if (icon.At < joined + 6 || !HudBytes(code, icon.At - 9, [0x51, 0xc7, 4, 0x24, -1, -1, -1, -1, 0x50]) ||
                    !HudBytes(code, icon.At + 5, [0x6a, 0, 0x56, 0xe8, -1, -1, -1, -1, 0x83, 0xc4, 20])) Refuse();
                var seconds = BitConverter.Int32BitsToSingle(unchecked((int)U32(code, icon.At - 5)));
                var target = HudCallTarget(code, icon.At + 8);
                if (!float.IsFinite(seconds) || seconds <= 0 || queue is not null && queue != target) Refuse();
                queue = target;
                result.Add((icon.Value, seconds, singleFormat!, multipleFormat!));
            }
        }
        return result;
        static void Refuse() => throw new NotSupportedException("Owned direct inventory-notice transport is unbound.");
    }

    private static bool HudBytes(ReadOnlySpan<byte> code, int at, int[] pattern)
    {
        if (at < 0 || at > code.Length - pattern.Length) return false;
        for (var index = 0; index < pattern.Length; index++)
            if (pattern[index] >= 0 && code[at + index] != pattern[index]) return false;
        return true;
    }

    private static int HudCallTarget(ReadOnlySpan<byte> code, int at)
    {
        if (at < 0 || at > code.Length - 5 || code[at] != 0xe8) throw new NotSupportedException("Owned HUD helper call is unbound.");
        var target = (long)at + 5 + BinaryPrimitives.ReadInt32LittleEndian(code[(at + 1)..]);
        if (target < 0 || target >= code.Length) throw new NotSupportedException("Owned HUD helper target is unbound.");
        return (int)target;
    }

    private static int HudShortBranch(ReadOnlySpan<byte> code, int at) => at + 2 + unchecked((sbyte)code[at + 1]);
    private static bool HudItemFormat(string value, bool multiple)
    {
        var specifiers = new List<char>();
        for (var at = 0; at < value.Length; at++)
            if (value[at] == '%')
            {
                if (++at >= value.Length || value[at] is not ('s' or 'i' or 'd')) return false;
                specifiers.Add(value[at]);
            }
        return multiple ? specifiers.Count == 4 && (specifiers[0] is 'i' or 'd') && specifiers.Skip(1).All(value => value == 's')
            : specifiers.SequenceEqual(new[] { 's', 's' });
    }

    private static bool TryPushInteger(ReadOnlySpan<byte> code, int at, out int value, out int next)
    {
        value = 0;
        next = at;
        if (at + 2 <= code.Length && code[at] == 0x6a)
        {
            value = unchecked((sbyte)code[at + 1]);
            next = at + 2;
            return true;
        }
        if (at + 5 <= code.Length && code[at] == 0x68)
        {
            value = BinaryPrimitives.ReadInt32LittleEndian(code[(at + 1)..]);
            next = at + 5;
            return true;
        }
        return false;
    }
}
