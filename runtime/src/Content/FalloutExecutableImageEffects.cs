using System.Security.Cryptography;
using System.Text;

namespace OpenNV.Runtime.Content;

internal sealed record FalloutDoubleVisionPhase(double SecondsPerHour, double RadiansPerTurn, string SourceSha256, bool SinglePrecision = false)
{
    internal float Angle(float gameHour)
    {
        // The game-time callback publishes Float32 seconds. The effect then
        // stores its converted angle as Float32 before evaluating sin/cos.
        var seconds = (float)(gameHour * SecondsPerHour);
        return SinglePrecision ? seconds / (float)SecondsPerHour * (float)RadiansPerTurn :
            (float)(seconds / SecondsPerHour * RadiansPerTurn);
    }
}

internal enum FalloutMenuBackgroundKind { Popup, Interface, Pause, PipBoy }

internal sealed record FalloutMenuBackgroundDeclarations(uint Popup, uint Interface, uint Pause, uint PipBoy,
    uint InterfaceMenu, string ExcludedMenuTileName, string SourceSha256)
{
    internal uint Form(FalloutMenuBackgroundKind kind) => kind switch
    {
        FalloutMenuBackgroundKind.Popup => Popup,
        FalloutMenuBackgroundKind.Interface => Interface,
        FalloutMenuBackgroundKind.Pause => Pause,
        FalloutMenuBackgroundKind.PipBoy => PipBoy,
        _ => throw new ArgumentOutOfRangeException(nameof(kind)),
    };
}

internal static partial class FalloutExecutableStringTable
{
    internal static FalloutMenuBackgroundDeclarations ReadMenuBackgroundDeclarations(string path)
    {
        var (code, image) = Load(path);
        return ReadMenuBackgroundDeclarations(code, image.Literal);
    }

    internal static FalloutMenuBackgroundDeclarations ReadMenuBackgroundDeclarations(ReadOnlySpan<byte> code,
        Func<uint, string?> literal)
    {
        FalloutMenuBackgroundDeclarations? result = null;
        for (var at = 100; at <= code.Length - 39; at++)
        {
            if (code[at] != 0x68) continue;
            var excluded = literal(U32(code, at + 1));
            if (excluded != "Player Name Entry Menu") continue;
            if (ReadRegisterMenuBackground(code, at, excluded) is { } registerSelector)
            {
                if (result is not null) throw new InvalidDataException("Owned menu-background selector is ambiguous.");
                result = registerSelector;
                continue;
            }
            if (at < 117 || at > code.Length - 51) continue;
            var declaration = code.Slice(at - 117, 168);
            // The admitted selector has three conditional form lookups, then
            // a tile-absence branch. Every returned identity and the interface
            // menu ID are immediate data read from this declaration.
            if (!declaration[..3].SequenceEqual(new byte[] { 0x55, 0x8b, 0xec }) ||
                !declaration.Slice(90, 3).SequenceEqual(new byte[] { 0x81, 0x7d, 0xfc }) ||
                declaration[97] != 0x75 || declaration[122] != 0xe8 ||
                !declaration.Slice(141, 4).SequenceEqual(new byte[] { 0x85, 0xc0, 0x75, 0x10 }) ||
                !declaration.Slice(161, 7).SequenceEqual(new byte[] { 0x8b, 0x45, 0xf8, 0x8b, 0xe5, 0x5d, 0xc3 }))
                continue;
            static uint ReadForm(ReadOnlySpan<byte> declaration, int offset)
            {
                var branch = declaration.Slice(offset, 16);
                if (branch[0] != 0x68 || branch[5] != 0xe8 ||
                    !branch.Slice(10, 6).SequenceEqual(new byte[] { 0x83, 0xc4, 0x04, 0x89, 0x45, 0xf8 }))
                    throw new NotSupportedException("Owned menu-background form branch is unbound.");
                var form = U32(branch, 1);
                if (form == 0) throw new InvalidDataException("Owned menu-background declaration has an empty form.");
                return form;
            }
            var pause = ReadForm(declaration, 36);
            var pipBoy = ReadForm(declaration, 72);
            var menu = ReadForm(declaration, 99);
            var popup = ReadForm(declaration, 145);
            var interfaceMenu = U32(declaration, 93);
            var resolver = 36 + 10 + unchecked((int)U32(declaration, 42));
            foreach (var offset in new[] { 72, 99, 145 })
                if (offset + 10 + unchecked((int)U32(declaration, offset + 6)) != resolver)
                    throw new NotSupportedException("Owned menu-background branches do not share their form resolver.");
            if (result is not null) throw new InvalidDataException("Owned menu-background selector is ambiguous.");
            result = MenuBackground(popup, menu, pause, pipBoy, interfaceMenu, excluded);
        }
        return result ?? throw new NotSupportedException("Owned menu-background selector is absent.");
    }

    // Optimized selectors retain the selected menu in a register and return
    // each resolved form directly. Follow the same ordered predicates and
    // tile-absence branch; the four identities still come from owned operands.
    private static FalloutMenuBackgroundDeclarations? ReadRegisterMenuBackground(ReadOnlySpan<byte> code, int tile, string excluded)
    {
        var body = code.Slice(tile - 100, 139);
        if (body[0] != 0x56 || body[1] != 0xe8 || !body.Slice(6, 3).SequenceEqual(new byte[] { 0x8b, 0xf0, 0xa1 }) ||
            !body.Slice(13, 3).SequenceEqual(new byte[] { 0x85, 0xc0, 0x74 }) ||
            !body.Slice(17, 2).SequenceEqual(new byte[] { 0xf6, 0x80 }) || body[23] != 1 || body[24] != 0x74 ||
            !body.Slice(41, 2).SequenceEqual(new byte[] { 0x8b, 0x0d }) || body[47] != 0xe8 ||
            !body.Slice(52, 3).SequenceEqual(new byte[] { 0x84, 0xc0, 0x74 }) ||
            !body.Slice(71, 2).SequenceEqual(new byte[] { 0x81, 0xfe }) || body[77] != 0x75 ||
            !body.Slice(94, 2).SequenceEqual(new byte[] { 0x8b, 0x0d }) ||
            !body.Slice(105, 2).SequenceEqual(new byte[] { 0x8b, 0x89 }) || body[111] != 0xe8 ||
            !body.Slice(116, 3).SequenceEqual(new byte[] { 0x85, 0xc0, 0x75 }) ||
            !body.Slice(135, 4).SequenceEqual(new byte[] { 0x33, 0xc0, 0x5e, 0xc3 })) return null;
        foreach (var (branch, target) in new[] { (15, 41), (24, 41), (54, 71), (77, 94), (118, 135) })
            if (branch + 2 + unchecked((sbyte)body[branch + 1]) != target)
                throw new NotSupportedException("Owned menu-background predicate targets a foreign branch.");
        var forms = new uint[4];
        int? resolver = null;
        var offsets = new[] { 26, 56, 79, 120 };
        for (var index = 0; index < offsets.Length; index++)
        {
            var offset = offsets[index];
            var branch = body[offset..];
            if (branch[0] != 0x68 || branch[5] != 0xe8 ||
                !branch.Slice(10, 5).SequenceEqual(new byte[] { 0x83, 0xc4, 4, 0x5e, 0xc3 }))
                throw new NotSupportedException("Owned menu-background direct return is unbound.");
            var target = offset + 10 + unchecked((int)U32(branch, 6));
            if (resolver is not null && resolver != target)
                throw new NotSupportedException("Owned menu-background branches do not share their form resolver.");
            resolver = target;
            forms[index] = U32(branch, 1);
            if (forms[index] == 0) throw new InvalidDataException("Owned menu-background declaration has an empty form.");
        }
        return MenuBackground(forms[3], forms[2], forms[0], forms[1], U32(body, 73), excluded);
    }

    private static FalloutMenuBackgroundDeclarations MenuBackground(uint popup, uint menu, uint pause, uint pipBoy, uint interfaceMenu, string excluded)
    {
        var source = new[] { popup, menu, pause, pipBoy, interfaceMenu }.SelectMany(BitConverter.GetBytes)
            .Concat(Encoding.UTF8.GetBytes(excluded)).ToArray();
        return new(popup, menu, pause, pipBoy, interfaceMenu, excluded,
            Convert.ToHexString(SHA256.HashData(source)).ToLowerInvariant());
    }

    internal static FalloutDoubleVisionPhase ReadDoubleVisionPhase(string path)
    {
        var (code, image) = Load(path);
        return ReadDoubleVisionPhase(code, address => BitConverter.ToDouble(image.Read(address, sizeof(double))),
            address => BitConverter.ToSingle(image.Read(address, sizeof(float))));
    }

    private static bool SinglePhase(ReadOnlySpan<byte> frame)
    {
        // Scalar SSE clock expression. Require a global clock load, divide
        // and multiply in the same accumulator, then two distinct stack
        // locals for the effect amplitude and converted angle. A standalone
        // clock division also occurs in unrelated weather and sky updates.
        static bool Absolute(ReadOnlySpan<byte> instruction, byte operation, int register) =>
            instruction[0] == 0xf3 && instruction[1] == 0x0f && instruction[2] == operation &&
            instruction[3] == (register << 3 | 5);
        static bool Local(ReadOnlySpan<byte> instruction, int register) =>
            instruction[0] == 0xf3 && instruction[1] == 0x0f && instruction[2] == 0x11 &&
            instruction[3] == (0x44 | register << 3) && instruction[4] == 0x24;

        if (frame.Length < 56 || frame[0] != 0xf3) return false;
        var clock = frame[3] >> 3 & 7;
        var amplitude = frame[31] >> 3 & 7;
        return amplitude != clock && Absolute(frame, 0x10, clock) && Absolute(frame[8..], 0x5e, clock) &&
            Absolute(frame[28..], 0x10, amplitude) && Absolute(frame[36..], 0x59, clock) &&
            Local(frame[44..], amplitude) && Local(frame[50..], clock) && frame[49] != frame[55];
    }

    internal static FalloutDoubleVisionPhase ReadDoubleVisionPhase(ReadOnlySpan<byte> code, Func<uint, double> scalar,
        Func<uint, float>? single = null)
    {
        FalloutDoubleVisionPhase? result = null;
        for (var offset = 0; offset <= code.Length - 38; offset++)
        {
            var candidate = code[offset..];
            if (single is not null && SinglePhase(candidate))
            {
                var seconds = single(U32(candidate, 12));
                var radians = single(U32(candidate, 40));
                if (!float.IsFinite(seconds) || seconds <= 0 || !float.IsFinite(radians) || radians <= 0)
                    throw new InvalidDataException("Owned scalar double-vision phase declaration is invalid.");
                if (result is not null) throw new InvalidDataException("Owned double-vision phase declaration is ambiguous.");
                var inputs = BitConverter.GetBytes(seconds).Concat(BitConverter.GetBytes(radians)).ToArray();
                result = new(seconds, radians, Convert.ToHexString(SHA256.HashData(inputs)).ToLowerInvariant(), true);
                continue;
            }
            // Admitted parameter initializer: global Float32 clock, Float64
            // hour divisor, parameter receiver and Float64 angle multiplier.
            // Addresses and both scalar values come from the selected file.
            if (!candidate[..5].SequenceEqual(new byte[] { 0x83, 0xec, 0x08, 0xd9, 0x05 }) ||
                !candidate.Slice(9, 5).SequenceEqual(new byte[] { 0x8b, 0x41, 0x1c, 0xdc, 0x35 }) ||
                !candidate.Slice(18, 11).SequenceEqual(new byte[] { 0x56, 0x8b, 0x70, 0x0c, 0x83, 0xec, 0x10, 0x8b, 0xce, 0xdc, 0x0d }) ||
                !candidate.Slice(33, 4).SequenceEqual(new byte[] { 0xd9, 0x5c, 0x24, 0x14 })) continue;
            var divisor = scalar(U32(candidate, 14));
            var turn = scalar(U32(candidate, 29));
            if (!double.IsFinite(divisor) || divisor <= 0 || !double.IsFinite(turn) || turn <= 0)
                throw new InvalidDataException("Owned double-vision phase declaration is invalid.");
            if (result is not null) throw new InvalidDataException("Owned double-vision phase declaration is ambiguous.");
            var declaration = BitConverter.GetBytes(divisor).Concat(BitConverter.GetBytes(turn)).ToArray();
            result = new(divisor, turn, Convert.ToHexString(SHA256.HashData(declaration)).ToLowerInvariant());
        }
        return result ?? throw new NotSupportedException("Owned double-vision phase declaration is unbound.");
    }
}
