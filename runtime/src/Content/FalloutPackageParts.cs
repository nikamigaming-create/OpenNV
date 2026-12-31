using System.Collections.Concurrent;

namespace OpenNV.Runtime.Content;

/// <summary>
/// A routine is where someone goes and what they do there; its flags are manners on top of that. A flag nothing here acts on yet must not
/// stop the whole routine: the routine runs and the missing manner is named once, so it stays visible.
/// </summary>
internal static class FalloutPackageParts
{
    private static readonly ConcurrentDictionary<(FalloutFormKey, string), byte> Named = new();
    /// <summary>How near two people stand to talk, in game units, where a routine gives no distance.</summary>
    internal const int SpeakingDistance = 128;

    /// <summary>Set by checks that want to see the refusal itself.</summary>
    internal static bool Raise { get; set; }
    internal static Action<FalloutFormKey, string>? Observer { get; set; }

    internal static void Report(FalloutFormKey package, string part)
    {
        if (Raise) throw new NotSupportedException($"PACK {package}: {part}");
        if (!Named.TryAdd((package, part), 0)) return;
        if (Observer is { } observer) observer(package, part);
        else Console.WriteLine($"OPENNV_PACKAGE_PART_DIVERGENCE package={package} {part}");
    }

    /// <summary>Names every flag, behaviour bit and spare field that this routine's owner does not act on.</summary>
    internal static void Manners(FalloutPluginRecord package, FalloutPackageData data, uint owned, ushort ownedSpecific, params string[] spare)
    {
        for (var bit = 1u; bit != 0; bit <<= 1)
            if ((data.Flags & ~owned & ~Permissions & ~FalloutScriptPackage.CommonMannerFlags & bit) != 0) Report(package.FormKey, "flag " + Flag(bit));
        if ((data.Flags & 0x1000) == 0)
            for (var bit = 1; bit < 0x10000; bit <<= 1) if ((data.BehaviorFlags & bit) != 0) Report(package.FormKey, "behaviour " + Behaviour(bit));
        // Only these kinds have flags of their own; in the rest the word is left over from another kind.
        if (data.Procedure is 0 or 3 or 12 or 14 && (data.SpecificFlags.GetValueOrDefault() & ~ownedSpecific) is var other and not 0) Report(package.FormKey, $"own flags 0x{other:x4} of procedure {data.Procedure}");
        foreach (var field in package.ReadSubrecords().Where(field => spare.Contains(field.Signature)).Select(field => field.Signature).Distinct())
            Report(package.FormKey, $"field {field} of procedure {data.Procedure}");
    }

    // These allow something and ask for nothing: an actor who never falls, swims or meets an unused bit still keeps to the routine. What is
    // done to doors at its start, its place and its end belongs to every routine alike.
    private const uint Permissions = 0x00000800 | 0x0000c000 | 0x00010000 | 0x00040000 | FalloutScriptPackage.AllowFallsFlag |
        FalloutScriptPackage.DoorFlags;

    private static string Flag(uint bit) => bit switch
    {
        0x1 => "offers services",
        0x2 => "must reach location",
        0x4 => "must complete",
        0x8 => "lock doors at start",
        0x10 => "lock doors at end",
        0x20 => "lock doors at location",
        0x40 => "unlock doors at start",
        0x80 => "unlock doors at end",
        0x100 => "unlock doors at location",
        0x200 => "continue if player near",
        0x400 => "once per day",
        0x2000 => "always run",
        0x20000 => "always sneak",
        0x100000 => "head tracking off",
        0x200000 => "weapons unequipped",
        0x400000 => "defensive combat",
        0x800000 => "weapon drawn",
        0x1000000 => "no idle animations",
        0x2000000 => "pretend in combat",
        0x4000000 => "continue during combat",
        0x8000000 => "no combat alert",
        0x10000000 => "no warn or attack",
        _ => $"0x{bit:x8}"
    };

    private static string Behaviour(int bit) => bit switch
    {
        1 => "hellos to player",
        2 => "random conversations",
        4 => "observe combat",
        0x10 => "reaction to player actions",
        0x20 => "friendly fire comments",
        0x40 => "aggro radius",
        0x80 => "idle chatter",
        0x100 => "avoid radiation",
        _ => $"0x{bit:x4}"
    };
}
