namespace OpenNV.Runtime.Content;

internal sealed record FalloutScriptEffectLocalCell(uint Index, ulong Payload, int Ordinal = 0);

internal sealed class FalloutScriptEffectLocals
{
    private readonly FalloutScriptEffectLocalStorage _storage;
    internal FalloutFormKey Script => _storage.Script;
    internal FalloutScriptEffectLocals(FalloutPluginRecord script, IReadOnlyList<FalloutScriptEffectLocalCell>? restore = null)
        => _storage = new(script, restore);
    private FalloutScriptEffectLocals(FalloutScriptEffectLocalStorage storage) => _storage = storage;

    /// <summary>The variables that a result declares for itself and forgets when it ends; none for most.</summary>
    internal static FalloutScriptEffectLocals? OfResult(FalloutFormKey owner, IEnumerable<FalloutPluginSubrecord> fields)
    {
        FalloutPluginSubrecord[] own = [.. fields];
        return own.Any(field => field.Signature == "SLSD") ? new(new FalloutScriptEffectLocalStorage(owner, FalloutScriptLocals.ReadDeclarations(owner, own), own)) : null;
    }

    /// <summary>For how many seconds the effect has worked. It belongs to the effect, which keeps it.</summary>
    internal double Elapsed { get; set; }

    internal bool Contains(string name) => _storage.Contains(name);
    internal FalloutScriptLocalKind Kind(string name) => _storage.Kind(name);
    internal FalloutScriptValue Read(string name) => _storage.Read(name);
    internal void Write(string name, FalloutScriptValue value) => _storage.Write(name, value);
    internal IReadOnlyList<FalloutScriptEffectLocalCell> Capture() => _storage.Capture();
}
