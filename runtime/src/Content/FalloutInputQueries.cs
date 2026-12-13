using OpenNV.Runtime.Compatibility.NativePlugins;

namespace OpenNV.Runtime.Content;

internal static class FalloutInputQueries
{
    internal static FalloutScriptFunction? Resolve(string name, FalloutScriptEvents? events)
    {
        NvseInputState Input() => events?.Input ?? throw new NotSupportedException("Input query requires a script event owner.");
        return name.ToLowerInvariant() switch
        {
            "iskeypressed" => new([FalloutScriptArgumentKind.Number, FalloutScriptArgumentKind.OptionalNumber],
                args => Input().IsPressed(Argument(args[0].Number), args.Count > 1 ? Argument(args[1].Number) : 0) ? 1 : 0)
            { ReadOnly = true },
            "iskeydisabled" => new([FalloutScriptArgumentKind.Number],
                args => Input().IsDisabled(Argument(args[0].Number)) ? 1 : 0)
            { ReadOnly = true },
            "getnumkeyspressed" or "gnkp" => new([FalloutScriptArgumentKind.OptionalNumber],
                args => Input().Pressed(false, null, args.Count > 0 ? Argument(args[0].Number) : 0))
            { ReadOnly = true },
            "getkeypress" or "gkp" => new([FalloutScriptArgumentKind.Number, FalloutScriptArgumentKind.OptionalNumber],
                args => Input().Pressed(false, Argument(args[0].Number), args.Count > 1 ? Argument(args[1].Number) : 0))
            { ReadOnly = true },
            "getnummousebuttonspressed" or "gnmbp" => new([], _ => Input().Pressed(true, null)) { ReadOnly = true },
            "getmousebuttonpress" or "gmbp" => new([FalloutScriptArgumentKind.Number],
                args => Input().Pressed(true, Argument(args[0].Number)))
            { ReadOnly = true },
            _ => null,
        };
    }

    private static uint Argument(double value) =>
        value >= int.MinValue && value <= uint.MaxValue && value == Math.Truncate(value)
            ? unchecked((uint)(long)value)
            : throw new InvalidDataException("Input query requires a 32-bit integer.");
}
