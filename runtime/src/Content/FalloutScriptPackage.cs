using System.Buffers.Binary;
using System.Text.RegularExpressions;

namespace OpenNV.Runtime.Content;

internal sealed record FalloutScriptPackage(FalloutFormKey Form, string EditorId, byte IdleFlags,
    float IdleTimer, IReadOnlyList<FalloutFormKey> Idles, IReadOnlyDictionary<string, FalloutFormKey?> Events)
{
    /// <summary>Holds up a save from the choice of a routine that leads somewhere until the first step tells where its actor stands.</summary>
    internal const string NotSetOutBlocker = "Routine has no first native motion observation.";
    internal const uint DoorStartEndFlags = 0x000000d8;
    /// <summary>Locks or opens doors as the routine begins, has come to its place or is over.</summary>
    internal const uint DoorFlags = DoorStartEndFlags | 0x120;
    internal const uint HeadTrackingOffFlag = 0x100000;
    internal const uint AllowFallsFlag = 0x00080000;
    internal const uint WeaponsUnequippedFlag = 0x200000;
    private const uint ContinueIfPlayerNearFlag = 0x200, SneakFlag = 0x20000, DefensiveCombatFlag = 0x400000,
        NoCombatAlertFlag = 0x08000000, NoWarningFlag = 0x10000000;
    /// <summary>What whoever carries out a routine keeps to, whatever the routine is.</summary>
    internal const uint CommonMannerFlags = ContinueIfPlayerNearFlag | SneakFlag | HeadTrackingOffFlag | WeaponsUnequippedFlag |
        DefensiveCombatFlag | NoCombatAlertFlag | NoWarningFlag;
    internal uint Flags { get; init; }
    internal bool HeadTrackingEnabled => (Flags & HeadTrackingOffFlag) == 0;
    internal bool WeaponsVisible => (Flags & WeaponsUnequippedFlag) == 0;
    internal bool ContinueIfPlayerNear => (Flags & ContinueIfPlayerNearFlag) != 0;
    internal bool Sneaking => (Flags & SneakFlag) != 0;
    /// <summary>Starts no fight, and joins one only for whoever the routine is about.</summary>
    internal bool DefensiveCombat => (Flags & DefensiveCombatFlag) != 0;
    /// <summary>Does not go looking for what was heard or half seen.</summary>
    internal bool NoCombatAlert => (Flags & NoCombatAlertFlag) != 0;
    /// <summary>Lets those come close who are no enemies.</summary>
    internal bool NoWarning => (Flags & NoWarningFlag) != 0;
    internal bool RunInSequence => (IdleFlags & 1) != 0;
    internal bool DoOnce => (IdleFlags & 4) != 0;
    internal byte Procedure { get; init; }
    internal bool Sandboxes => Procedure is 5 or 12;
    internal int? LocationType { get; init; }
    internal FalloutPackageLocation? LocationDeclaration { get; init; }
    internal FalloutFormKey? LocationReference { get; init; }
    internal int LocationRadius { get; init; }
    internal bool ContainsReferenceLocation(FalloutFormKey cell, IReadOnlyList<float> position,
        FalloutFormKey targetCell, IReadOnlyList<float> targetPosition, float coordinateUnits = 1)
    {
        if (LocationType != 0) throw new NotSupportedException("Package location membership requires an explicit reference.");
        if (position.Count != 3 || targetPosition.Count != 3 || position.Concat(targetPosition).Any(value => !float.IsFinite(value)))
            throw new InvalidDataException("Package location membership has no finite source pose.");
        if (!float.IsFinite(coordinateUnits) || coordinateUnits <= 0)
            throw new InvalidDataException("Package location coordinate units must be finite and positive.");
        if (cell != targetCell) return false;
        var squared = Enumerable.Range(0, 3).Sum(index => Math.Pow((double)position[index] - targetPosition[index], 2));
        var radius = (double)LocationRadius * coordinateUnits;
        return squared <= radius * radius;
    }
    internal IReadOnlyDictionary<string, FalloutPackageEvent> EventPrograms { get; init; } =
        new Dictionary<string, FalloutPackageEvent>();

    internal static FalloutScriptPackage Read(FalloutPluginRecord record)
    {
        if (record.Signature != "PACK") throw new InvalidDataException("Script package target is not PACK.");
        var fields = record.ReadSubrecords().ToArray();
        ReadOnlyMemory<byte> Required(string name, int size)
        {
            var found = fields.Where(field => field.Signature == name).ToArray();
            if (found.Length != 1 || found[0].Data.Length != size)
                throw new InvalidDataException($"PACK {record.FormKey} requires one {size}-byte {name}.");
            return found[0].Data;
        }
        var data = FalloutPackageData.Read(record);
        var procedure = data.Procedure;
        // Follow and Dialogue may have no start location. Its absence means
        // use the target procedure immediately, not a missing source field.
        var location = FalloutPackageLocation.Read(record);
        var idleFlags = fields.Any(field => field.Signature == "IDLF") ? Required("IDLF", 1).Span[0] : (byte)0;
        if ((idleFlags & ~5) != 0)
        {
            FalloutPackageParts.Report(record.FormKey, $"idle flags 0x{idleFlags & ~5:x2}");
            idleFlags &= 5;
        }
        var counts = fields.Where(field => field.Signature == "IDLC").ToArray();
        if (counts.Length > 1) throw new InvalidDataException("Package repeats its idle count.");
        var count = counts.Length == 0 ? 0u : counts[0].Data.Length switch
        {
            1 => (uint)counts[0].Data.Span[0],
            4 => BinaryPrimitives.ReadUInt32LittleEndian(counts[0].Data.Span),
            _ => throw new InvalidDataException("Package idle count is neither byte nor UInt32."),
        };
        if (count > int.MaxValue / sizeof(uint)) throw new InvalidDataException("Package idle list exceeds its addressable record extent.");
        var idleCount = (int)count;
        var timer = fields.Any(field => field.Signature == "IDLT") ? BinaryPrimitives.ReadSingleLittleEndian(Required("IDLT", 4).Span) : 0;
        if (!float.IsFinite(timer) || timer < 0) throw new InvalidDataException("Package idle timer is invalid.");
        var idles = new List<FalloutFormKey>();
        if (idleCount != 0 || fields.Any(field => field.Signature == "IDLA"))
        {
            var list = Required("IDLA", checked(idleCount * sizeof(uint))).Span;
            for (var index = 0; index < idleCount; index++)
                idles.Add(record.Plugin.AdjustFormId(BinaryPrimitives.ReadUInt32LittleEndian(list[(index * 4)..])));
        }
        var events = new Dictionary<string, FalloutFormKey?>();
        var programs = new Dictionary<string, FalloutPackageEvent>();
        var eventFields = new List<FalloutPluginSubrecord>();
        string? currentEvent = null;
        void FinishEvent()
        {
            if (currentEvent is null) return;
            if (!programs.TryAdd(currentEvent, new(record, currentEvent, eventFields.ToArray())))
                throw new InvalidDataException("Package repeats an event declaration.");
            eventFields.Clear();
        }
        foreach (var field in fields)
        {
            if (field.Signature is "POBA" or "POEA" or "POCA")
            {
                FinishEvent();
                if (field.Data.Length != 0) throw new InvalidDataException("Package event marker is not empty.");
                currentEvent = field.Signature;
            }
            else if (currentEvent is not null && field.Signature == "INAM")
            {
                if (field.Data.Length != 4 || !events.TryAdd(currentEvent,
                    record.Plugin.AdjustOptionalFormId(BinaryPrimitives.ReadUInt32LittleEndian(field.Data.Span))))
                    throw new InvalidDataException("Package event has an invalid animation identity.");
            }
            if (currentEvent is not null && field.Signature is not ("POBA" or "POEA" or "POCA"))
                eventFields.Add(field);
        }
        FinishEvent();
        return new(record.FormKey, FalloutDialogueTopic.Text(fields.Single(field => field.Signature == "EDID").Data.Span),
            idleFlags, timer, idles, events)
        {
            Flags = data.Flags,
            Procedure = procedure,
            LocationDeclaration = location,
            LocationType = location?.Type,
            LocationReference = location?.Type == 0 ? location.Form : null,
            LocationRadius = location?.Radius ?? 0,
            EventPrograms = programs
        };
    }
}

// An authored event is a declaration until its procedure reaches that event.
// Retain its own compiled-reference scope; later events cannot lend bindings.
internal sealed record FalloutPackageEvent(FalloutPluginRecord Package, string Kind,
    IReadOnlyList<FalloutPluginSubrecord> Fields)
{
    /// <summary>What happens when somebody on their round reaches this point: a gesture, a script, a line to say, or nothing.</summary>
    internal static FalloutPackageEvent? PatrolArrival(FalloutPluginRecord point)
    {
        var rows = point.ReadSubrecords().ToArray();
        var marker = Array.FindIndex(rows, row => row.Signature == "XPPA");
        if (marker < 0) return null;
        if (rows.Count(row => row.Signature == "XPPA") != 1 || rows[marker].Data.Length != 0) throw new InvalidDataException("Patrol arrival marker is invalid.");
        return new(point, "XPPA", rows.Skip(marker + 1).TakeWhile(row =>
            row.Signature is "INAM" or "SCHR" or "SCDA" or "SCTX" or "SCRO" or "SCRV" or "SLSD" or "SCVR" or "TNAM").ToArray());
    }

    /// <summary>The event of this kind that a package or a point of a round holds.</summary>
    internal static FalloutPackageEvent? Of(FalloutPluginRecord source, string kind) => source.Signature == "PACK" ?
        FalloutScriptPackage.Read(source).EventPrograms.GetValueOrDefault(kind) : kind == "XPPA" ? PatrolArrival(source) : null;

    internal FalloutFormKey? Topic
    {
        get
        {
            var topics = Fields.Where(subrecord => subrecord.Signature == "TNAM").ToArray();
            if (topics.Length > 1 || topics.Length == 1 && topics[0].Data.Length != 4)
                throw new InvalidDataException("Package event has an invalid topic identity.");
            return topics.Length == 0 ? null : Package.Plugin.AdjustOptionalFormId(
                BinaryPrimitives.ReadUInt32LittleEndian(topics[0].Data.Span));
        }
    }

    internal string Source
    {
        get
        {
            var source = Fields.Where(subrecord => subrecord.Signature == "SCTX").ToArray();
            if (source.Length > 1) throw new InvalidDataException("Package event repeats its source program.");
            return source.Length == 0 ? "" : FalloutDialogueTopic.ScriptText(source[0].Data.Span);
        }
    }

    internal ReadOnlyMemory<byte> Compiled =>
        Fields.SingleOrDefault(subrecord => subrecord.Signature == "SCDA").Data;

    internal void RequireEmptyScript()
        => ExecuteScript(_ => throw new NotSupportedException($"PACK {Package.FormKey} {Kind} event script execution is unbound."));

    internal void ExecuteScript(Action<string> execute)
    {
        ValidateScript();
        var lines = FalloutDialogueTopic.CodeLines(Source).ToArray();
        if (lines.Length == 0 && !Compiled.IsEmpty)
            throw new NotSupportedException($"PACK {Package.FormKey} {Kind} compiled event script requires a VM execution owner.");
        foreach (var line in lines) execute(line);
        RequireEmptyTopic();
    }

    internal void ValidateScript()
    {
        if (!(Package.Signature == "PACK" && Kind is "POBA" or "POEA" or "POCA" ||
            Package.Signature is "REFR" or "ACHR" or "ACRE" && Kind == "XPPA"))
            throw new InvalidDataException("Package event has no typed source lifecycle owner.");
        var compiled = Fields.Where(field => field.Signature == "SCDA").ToArray();
        if (compiled.Length > 1) throw new InvalidDataException("Package event repeats its compiled program.");
        var headers = Fields.Where(field => field.Signature == "SCHR").ToArray();
        if (headers.Length > 1 || headers.Length == 1 && (headers[0].Data.Length != 20 ||
            FalloutScriptHeader.Read(headers[0].Data.Span).CompiledBytes !=
                (compiled.Length == 0 ? 0 : compiled[0].Data.Length) ||
            FalloutScriptHeader.Read(headers[0].Data.Span).ReferenceCount !=
                Fields.Count(field => field.Signature is "SCRO" or "SCRV")))
            throw new InvalidDataException("Package event compiled extents disagree with its header.");
        if (compiled.Length == 1 && compiled[0].Data.Length != 0 && !FalloutDialogueTopic.CodeLines(Source).Any())
            _ = FalloutCompiledScript.Decode(compiled[0].Data.Span);
        if (FalloutDialogueTopic.CodeLines(Source).Any() &&
            (headers.Length != 1 || compiled.Length != 1 || compiled[0].Data.Length == 0))
            throw new InvalidDataException("Package event source has no complete compiled program owner.");
    }

    internal void RequireEmptyTopic()
    {
        if (Topic is not null)
            throw new NotSupportedException($"PACK {Package.FormKey} {Kind} event topic execution is unbound.");
    }
}

internal sealed class FalloutPackageEvents(Action<FalloutScriptPackage, string> dispatch)
{
    internal FalloutScriptPackage? Active { get; private set; }
    internal bool Done { get; private set; }
    internal long Revision { get; private set; }
    internal string? LastEvent { get; private set; }
    internal FalloutFormKey? LastPackage { get; private set; }
    internal string? Error { get; private set; }

    internal void Change(FalloutScriptPackage? next)
    {
        RequireHealthy();
        if (Active?.Form == next?.Form) return;
        if (Active is { } previous) Publish(previous, "POCA");
        Active = next;
        Done = false;
        if (next is not null) Publish(next, "POBA");
    }

    internal void Complete()
    {
        RequireHealthy();
        if (Active is null || Done) return;
        var completing = Active;
        var revision = Revision;
        Publish(completing, "POEA");
        if (Active == completing && Revision == revision + 1) Done = true;
    }

    internal void Restore(FalloutScriptPackage package, bool done)
    {
        RequireHealthy();
        if (Active is not null) throw new InvalidOperationException("Package restoration requires an unbound lifecycle.");
        Active = package;
        Done = done;
    }

    internal void RestoreHistory(long revision, string? lastEvent, FalloutFormKey? lastPackage)
    {
        RequireHealthy();
        if (Revision != 0 || LastEvent is not null || LastPackage is not null || revision < 0 || revision == long.MaxValue ||
            (revision == 0 ? lastEvent is not null || lastPackage is not null :
                lastEvent is not ("POBA" or "POCA" or "POEA") || lastPackage is not { ObjectId: > 0 }))
            throw new InvalidDataException("Package history restoration requires a fresh, valid lifecycle.");
        Revision = revision;
        LastEvent = lastEvent;
        LastPackage = lastPackage;
    }

    internal void RestoreRetirement(FalloutPackageRetirement retirement)
    {
        RequireHealthy();
        retirement.Validate();
        if (Active is not null || Done || Revision != 0 || LastEvent is not null || LastPackage is not null)
            throw new InvalidOperationException("Package retirement restoration requires a fresh lifecycle.");
        Revision = retirement.Revision;
        LastEvent = retirement.LastEvent;
        LastPackage = retirement.LastPackage;
    }

    private void RequireHealthy()
    {
        if (Error is not null) throw new NotSupportedException(Error);
    }

    private void Publish(FalloutScriptPackage package, string kind)
    {
        LastEvent = kind;
        LastPackage = package.Form;
        Revision++;
        try { dispatch(package, kind); }
        catch (Exception error) when (error is InvalidDataException or NotSupportedException or InvalidOperationException or FileNotFoundException)
        {
            Error = error.Message;
            throw;
        }
    }
}

internal sealed record FalloutScriptPackageCommand(int Line, string ActorEditorId, string? PackageEditorId);

internal static partial class FalloutScriptPackageCommands
{
    internal static IReadOnlyList<FalloutScriptPackageCommand> Read(string script)
    {
        var result = new List<FalloutScriptPackageCommand>();
        var depth = 0;
        var index = 0;
        foreach (var line in FalloutDialogueTopic.CodeLines(script))
        {
            if (Regex.IsMatch(line, @"^if\b", RegexOptions.IgnoreCase)) depth++;
            if (Regex.IsMatch(line, @"^endif\b", RegexOptions.IgnoreCase)) depth--;
            if (Regex.IsMatch(line, @"\b(addscriptpackage|removescriptpackage)\b", RegexOptions.IgnoreCase))
            {
                var match = Command().Match(line);
                if (!match.Success || depth != 0)
                    throw new NotSupportedException($"Script package command needs a bound expression/condition owner: {line}");
                var package = match.Groups["package"].Success ? match.Groups["package"].Value : null;
                if (match.Groups["operation"].Value.Equals("addscriptpackage", StringComparison.OrdinalIgnoreCase) != (package is not null))
                    throw new InvalidDataException("Add/RemoveScriptPackage has an invalid argument count.");
                result.Add(new(index, match.Groups["actor"].Value, package));
            }
            index++;
        }
        return result;
    }

    [GeneratedRegex(@"^(?<actor>[A-Za-z0-9_]+)\s*\.\s*(?<operation>addscriptpackage|removescriptpackage)(?:\s+(?<package>[A-Za-z0-9_]+))?$", RegexOptions.IgnoreCase | RegexOptions.CultureInvariant)]
    private static partial Regex Command();
}
