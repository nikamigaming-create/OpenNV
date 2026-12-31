using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime.Content;

/// <summary>Which routines are over once somebody has come to where they lead, with nobody there to see it.</summary>
internal static class FalloutPackageEnding
{
    // Must reach its place, must be seen through: neither a new hour nor a changed condition calls anybody off.
    private const uint SeenThrough = 6;

    /// <param name="procedure">What the routine has its actor do.</param>
    /// <param name="furniture">Whether what is looked for is a seat, which is then kept.</param>
    /// <param name="repeats">Whether a beat is walked again from the start.</param>
    /// <param name="withPlayer">Whether the other one it takes is the player, who never is out of sight.</param>
    internal static bool OnArrival(int procedure, bool furniture, bool repeats, bool withPlayer) => procedure switch
    {
        6 or 8 or 10 => true, // travel, use something there, flee there
        0 => !furniture && !withPlayer,
        2 or 15 => !withPlayer, // lead somebody there, talk to somebody
        13 => !repeats,
        _ => false // the rest is done for as long as its hours last
    };

    internal static bool OnArrival(FalloutPluginStack records, FalloutPluginRecord package)
    {
        var procedure = FalloutPackageData.Read(package).Procedure;
        var fields = package.ReadSubrecords().ToArray();
        var target = fields.Any(field => field.Signature == "PTDT") ? FalloutPackageTarget.Read(package) : null;
        return OnArrival(procedure, procedure == 0 && FalloutFindPackage.SeeksFurniture(records, package),
            fields.Any(field => field.Signature == "PKPT" && field.Data.Length is 1 or 2 && field.Data.Span[0] == 1),
            target is { Type: 0, Form: { } form } && records.RuntimeFormId(form) == 0x14);
    }

    internal static bool IsSeenThrough(FalloutPluginRecord package) => (FalloutPackageData.Read(package).Flags & SeenThrough) != 0;
    internal static bool Runs(FalloutPluginRecord package) => (FalloutPackageData.Read(package).Flags & 0x2000) != 0;

    /// <summary>Whether anything of the routine runs a script when it begins, ends or is left.</summary>
    internal static bool HasScripts(FalloutPluginRecord package) =>
        package.ReadSubrecords().Any(field => field.Signature == "SCDA" && field.Data.Length != 0);

    /// <summary>
    /// How many hours ago the hours of this routine began, or, where it has none, how long the one before it has been over. Nothing when neither
    /// of the two goes by the clock.
    /// </summary>
    internal static double? HoursUnderway(FalloutPluginRecord package, FalloutPluginRecord? former, double hour)
    {
        static double Since(double hour, double then) => ((hour - then) % 24 + 24) % 24;
        if (FalloutPackageSchedule.Read(package) is { Hour: >= 0 } own) return Since(hour, own.Hour);
        return former is not null && FalloutPackageSchedule.Read(former) is { Hour: >= 0 } before ? Since(hour, before.Hour + Math.Max(1, before.Duration)) : null;
    }

    /// <summary>
    /// Whether somebody coming into sight is through with this routine already. They are not sent through it again but stay where it left them
    /// until something else is due; only a seat it led to is still taken.
    /// </summary>
    internal static bool EndedUnseen(FalloutPluginStack records, FalloutReferenceWorld world, FalloutReferenceInstance state, FalloutPluginRecord package, FalloutPackageEvents? events)
    {
        if (state is not { Placement: not null, FurnitureContinuation: null, DialogueContinuation: null } || state.PackageMotion?.Package == package.FormKey ||
            events is not { Done: true, Active: { } active } || active.Form != package.FormKey || !OnArrival(records, package)) return false;
        return !(active is { Procedure: 6, LocationRadius: 0 } && world.PackagePlace(state.Reference, active.LocationType, active.LocationDeclaration?.Form) is { } place &&
            records.RuntimeFormId(place) != 0x14 && records.GetEffective(world.Get(place).Base).Signature == "FURN");
    }
}
