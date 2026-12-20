using System.Buffers.Binary;
using System.Text.RegularExpressions;

namespace OpenNV.Runtime.Content;

internal static partial class FalloutExecutableStringTable
{
    internal static string ReadNoActivationSoundDefault(string path)
    {
        var (code, image) = Load(path);
        return ReadNoActivationSoundAssociation(code, image.CodeBase,
            image.ScriptCommandStart("ClearNoActivationSound", code, 0), image.Literal, image.IsWritableObject);
    }

    // Admit the source relationship: clearing command -> global sound slot ->
    // lazy editor-ID lookup. Addresses and the default identity remain owned
    // inputs; another build must satisfy the same relationships or fail closed.
    internal static string ReadNoActivationSoundAssociation(ReadOnlySpan<byte> code, uint codeBase, int commandOffset,
        Func<uint, string?> literal, Func<uint, bool> writableObject)
    {
        if (commandOffset < 0 || commandOffset > code.Length - 12)
            throw new InvalidDataException("Owned activation-sound command exceeds its code extent.");
        var command = code[commandOffset..];
        uint slot;
        // Optimized handlers can clear the slot directly and return true.
        // Require the exact zero store and validate its owner in either layout.
        if (command.Length >= 13 && command[0] == 0xc7 && command[1] == 0x05 &&
            U32(command, 6) == 0 && command.Slice(10, 3).SequenceEqual(new byte[] { 0xb0, 1, 0xc3 }))
            slot = U32(command, 2);
        else
        {
            if (!command[..4].SequenceEqual(new byte[] { 0x55, 0x8b, 0xec, 0xe8 }) ||
                !command.Slice(8, 4).SequenceEqual(new byte[] { 0xb0, 1, 0x5d, 0xc3 }))
                throw new NotSupportedException("Owned activation-sound clearing command is unbound.");
            var clearAt = TargetOffset(code, codeBase, commandOffset + 4, 15);
            var clear = code[clearAt..];
            if (!clear[..5].SequenceEqual(new byte[] { 0x55, 0x8b, 0xec, 0xc7, 0x05 }) || U32(clear, 9) != 0 ||
                !clear.Slice(13, 2).SequenceEqual(new byte[] { 0x5d, 0xc3 }))
                throw new NotSupportedException("Owned activation-sound clearing owner is unbound.");
            slot = U32(clear, 5);
        }
        if (!writableObject(slot)) throw new InvalidDataException("Owned activation-sound slot is not writable source state.");
        string? result = null;
        for (var at = 0; at <= code.Length - 31; ++at)
        {
            var getter = code[at..];
            int nameAt, handlerAt, callAt;
            // Frameless lazy getter. Load the cached value, return it on a
            // hit, otherwise resolve the literal and store through the same slot.
            if (getter[0] == 0xa1 && U32(getter, 1) == slot &&
                getter.Slice(5, 6).SequenceEqual(new byte[] { 0x85, 0xc0, 0x75, 0x15, 0x8b, 0x0d }) &&
                getter[15] == 0x68 && getter[20] == 0xe8 && getter[25] == 0xa3 &&
                U32(getter, 26) == slot && getter[30] == 0xc3)
                (nameAt, handlerAt, callAt) = (16, 11, 21);
            else if (getter.Length >= 40 && getter[0] == 0x55 &&
                getter[..5].SequenceEqual(new byte[] { 0x55, 0x8b, 0xec, 0x83, 0x3d }) && U32(getter, 5) == slot &&
                getter.Slice(9, 4).SequenceEqual(new byte[] { 0, 0x75, 0x15, 0x68 }) &&
                getter.Slice(17, 2).SequenceEqual(new byte[] { 0x8b, 0x0d }) && getter[23] == 0xe8 &&
                getter[28] == 0xa3 && U32(getter, 29) == slot && getter[33] == 0xa1 && U32(getter, 34) == slot &&
                getter.Slice(38, 2).SequenceEqual(new byte[] { 0x5d, 0xc3 }))
                (nameAt, handlerAt, callAt) = (13, 19, 24);
            else continue;
            var lookupAt = TargetOffset(code, codeBase, at + callAt, 3);
            var name = literal(U32(getter, nameAt));
            if (!writableObject(U32(getter, handlerAt)) || !code.Slice(lookupAt, 3).SequenceEqual(new byte[] { 0x55, 0x8b, 0xec }) ||
                name is null || !Regex.IsMatch(name, @"^[A-Za-z0-9_]+$", RegexOptions.CultureInvariant))
                throw new NotSupportedException("Owned activation-sound default lookup is unbound.");
            if (result is not null) throw new InvalidDataException("Owned activation-sound default lookup is ambiguous.");
            result = name;
        }
        return result ?? throw new NotSupportedException("Owned activation-sound default has no admitted association.");
    }

    private static int TargetOffset(ReadOnlySpan<byte> code, uint codeBase, int displacementAt, int extent)
    {
        var target = (long)displacementAt + 4 + BinaryPrimitives.ReadInt32LittleEndian(code[displacementAt..]);
        if (target < 0 || target > code.Length - extent || (ulong)codeBase + (ulong)target > uint.MaxValue)
            throw new InvalidDataException("Owned activation-sound call exceeds its code extent.");
        return (int)target;
    }
}
