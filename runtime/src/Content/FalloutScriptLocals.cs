using System.Buffers.Binary;
using System.Text.RegularExpressions;

namespace OpenNV.Runtime.Content;

internal static class FalloutScriptLocals
{
    private static readonly System.Runtime.CompilerServices.ConditionalWeakTable<FalloutPluginStack,
        System.Collections.Concurrent.ConcurrentDictionary<FalloutFormKey, Lazy<FalloutPluginRecord?>>> WeaponScripts = new();

    // Only immutable winning SCRI metadata is retained. The firing instance's
    // event list and its continued membership in inventory are resolved live.
    internal static FalloutPluginRecord? AttachedWeaponScript(FalloutPluginStack records, FalloutFormKey weapon)
    {
        var source = records.GetEffective(weapon);
        if (source.Signature != "WEAP") throw new InvalidDataException("Weapon script metadata requires a winning WEAP.");
        // Cached metadata must not outlive the source reader or hide a changed
        // source extent; retain the same read guard as ordinary field reads.
        source.Plugin.ValidateReadSource();
        return WeaponScripts.GetOrCreateValue(records).GetOrAdd(weapon,
            _ => new(() => AttachedScript(records, source), LazyThreadSafetyMode.ExecutionAndPublication)).Value;
    }

    internal static FalloutPluginRecord? AttachedScript(FalloutPluginStack records, FalloutPluginRecord owner)
    {
        var record = owner.Signature is "REFR" or "ACHR" or "ACRE" ?
            records.GetEffective(FalloutDialogueTopic.RequiredForm(owner, "NAME")) : owner;
        var fields = record.ReadSubrecords().Where(field => field.Signature == "SCRI").ToArray();
        if (fields.Length == 0) return null;
        if (fields.Length != 1 || fields[0].Data.Length != 4)
            throw new InvalidDataException($"Script attachment on {record.FormKey} is ambiguous or malformed.");
        var raw = BinaryPrimitives.ReadUInt32LittleEndian(fields[0].Data.Span);
        if (raw == 0) return null;
        var script = records.GetEffective(record.Plugin.AdjustFormId(raw));
        return script.Signature == "SCPT" ? script : throw new InvalidDataException("Attached script is not SCPT.");
    }

    internal static IReadOnlyDictionary<string, uint> Read(FalloutPluginRecord script) =>
        ReadDeclarations(script).ToDictionary(pair => pair.Key, pair => pair.Value.Index,
            StringComparer.OrdinalIgnoreCase);

    internal static IReadOnlyDictionary<string, FalloutScriptLocalDeclaration> ReadDeclarations(
        FalloutPluginRecord script)
    {
        if (script.Signature != "SCPT") throw new InvalidDataException("Variable declaration owner is not SCPT.");
        // Carried items ask in every frame, and a loaded script never changes. A changed plugin file must still be noticed.
        script.Plugin.ValidateReadSource();
        return ScriptDeclarations.GetValue(script, record => ReadDeclarations(record.FormKey, [.. record.ReadSubrecords()]));
    }

    private static readonly System.Runtime.CompilerServices.ConditionalWeakTable<FalloutPluginRecord,
        IReadOnlyDictionary<string, FalloutScriptLocalDeclaration>> ScriptDeclarations = new();

    /// <summary>The variables a piece of script declares for itself: a whole SCPT, or the result of one line of talk, a stage or a terminal's choice.</summary>
    internal static IReadOnlyDictionary<string, FalloutScriptLocalDeclaration> ReadDeclarations(
        FalloutFormKey script, IReadOnlyList<FalloutPluginSubrecord> fields)
    {
        var variables = new Dictionary<string, (uint Index, byte Flags)>(StringComparer.OrdinalIgnoreCase);
        var declarations = new Dictionary<uint, (byte Flags, string Name)>();
        uint? index = null;
        byte flags = 0;
        foreach (var field in fields)
        {
            if (field.Signature == "SLSD")
            {
                if (field.Data.Length != 24 || index is not null)
                    throw new InvalidDataException("Script variable declaration extent or name is invalid.");
                index = BinaryPrimitives.ReadUInt32LittleEndian(field.Data.Span);
                flags = field.Data.Span[16];
            }
            if (field.Signature != "SCVR") continue;
            if (index is null) throw new InvalidDataException("Script variable identity is ambiguous.");
            var name = FalloutDialogueTopic.Text(field.Data.Span);
            if (declarations.TryGetValue(index.Value, out var previous))
            {
                // This declaration lookup joins slot, name and storage kind.
                // SLSD also carries an initial payload at bytes 8..15; runtime
                // cell owners must preserve that payload and source entry order.
                // Declaration equality does not certify runtime-cell equality.
                // A few scripts give one slot two names; both then mean the same variable.
                if (previous.Name == name ? previous.Flags != flags : !variables.TryAdd(name, (index.Value, previous.Flags)))
                    throw new InvalidDataException($"Conflicting duplicate script variable slot {index} in {script}.");
            }
            else
            {
                if (!variables.TryAdd(name, (index.Value, flags)))
                    throw new InvalidDataException("Script variable identity is ambiguous.");
                declarations.Add(index.Value, (flags, name));
            }
            index = null;
        }
        if (index is not null) throw new InvalidDataException("Script variable has no source name.");

        var sourceKinds = ReadSourceKinds(script, fields, declarations);
        if (sourceKinds.Keys.Any(name => !variables.ContainsKey(name)))
            throw new InvalidDataException("Script source declares a variable without a compiled slot.");
        return variables.ToDictionary(pair => pair.Key,
            pair => new FalloutScriptLocalDeclaration(pair.Value.Index,
                sourceKinds.GetValueOrDefault(pair.Key, FalloutScriptLocalKind.Number),
                (pair.Value.Flags & 1) != 0),
            StringComparer.OrdinalIgnoreCase);
    }

    internal static IReadOnlyDictionary<uint, FalloutScriptLocalDeclaration> ReadSlots(
        FalloutPluginRecord script) =>
        ReadDeclarations(script).Values.DistinctBy(declaration => declaration.Index).ToDictionary(declaration => declaration.Index);

    private static IReadOnlyDictionary<string, FalloutScriptLocalKind> ReadSourceKinds(
        FalloutFormKey script, IReadOnlyList<FalloutPluginSubrecord> fields, IReadOnlyDictionary<uint, (byte Flags, string Name)> declarations)
    {
        var source = fields.Where(field => field.Signature == "SCTX").ToArray();
        if (source.Length == 0)
        {
            var compiledResult = new Dictionary<string, FalloutScriptLocalKind>(StringComparer.OrdinalIgnoreCase);
            foreach (var field in fields)
            {
                if (field.Signature == "SCRV" && field.Data.Length == 4)
                {
                    var slotIndex = BinaryPrimitives.ReadUInt32LittleEndian(field.Data.Span);
                    if (declarations.TryGetValue(slotIndex, out var slot))
                        compiledResult[slot.Name] = FalloutScriptLocalKind.Form;
                }
                else if (field.Signature == "SCDA" && field.Data.Length > 0)
                {
                    foreach (var instruction in FalloutCompiledScript.Read(field.Data.Span))
                    {
                        if (instruction.Opcode == 0x001F && instruction.PayloadLength == 2)
                        {
                            var slotIndex = BinaryPrimitives.ReadUInt16LittleEndian(
                                field.Data.Span.Slice(instruction.PayloadOffset, 2));
                            if (declarations.TryGetValue(slotIndex, out var slot))
                                compiledResult[slot.Name] = FalloutScriptLocalKind.Form;
                        }
                    }
                }
            }
            return compiledResult;
        }
        if (source.Length != 1) throw new InvalidDataException("Script source is ambiguous.");
        var result = new Dictionary<string, FalloutScriptLocalKind>(StringComparer.OrdinalIgnoreCase);
        foreach (var raw in FalloutDialogueTopic.ScriptText(source[0].Data.Span).Split('\n'))
        {
            var line = FalloutGameModeProgram.StripComment(raw).Trim();
            if (line.Length == 0) continue;
            // Reading compiled local slots admits world state, not execution.
            // An unsupported expression elsewhere in the program must fault
            // that script when parsed, rather than prevent the entire cell
            // from loading before any reference can own its state.
            var keyword = Regex.Match(line, @"^[A-Za-z_][A-Za-z0-9_]*", RegexOptions.CultureInvariant).Value;
            var kind = keyword.ToLowerInvariant() switch
            {
                "short" or "int" or "long" or "float" => FalloutScriptLocalKind.Number,
                "ref" or "reference" => FalloutScriptLocalKind.Form,
                "string_var" => FalloutScriptLocalKind.String,
                "array_var" => FalloutScriptLocalKind.Array,
                _ => (FalloutScriptLocalKind?)null,
            };
            if (kind is not { } localKind) continue;
            // Retail source contains digit-leading local names and trailing
            // punctuation/author notes without comment delimiters. Read the
            // maximal identifier token; SLSD/SCVR must still supply that exact
            // slot. This metadata join does not admit trailing text to execution.
            var declaration = Regex.Match(line, @"^[A-Za-z_][A-Za-z0-9_]*\s+([A-Za-z0-9_]+)", RegexOptions.CultureInvariant);
            var name = declaration.Groups[1].Value;
            if (!declaration.Success || result.TryGetValue(name, out var previous) && previous != localKind)
                throw new InvalidDataException($"Script {script} source variable declaration is ambiguous: {line}");
            result[name] = localKind;
        }
        return result;
    }
}
