namespace OpenNV.Runtime.Content;

internal static class FalloutNumericIniSettingCommands
{
    internal static FalloutScriptFunction? Function(FalloutPluginStack records, string operation) => operation switch
    {
        "getnumericinisetting" => new([FalloutScriptArgumentKind.SourceString],
            arguments => records.IniSettings.Get(arguments[0].Text))
        { ReadOnly = true },
        "setnumericinisetting" => new([FalloutScriptArgumentKind.SourceString, FalloutScriptArgumentKind.Number],
            arguments => records.IniSettings.Set(arguments[0].Text, arguments[1].Number) ? 1 : 0),
        _ => null,
    };
}
