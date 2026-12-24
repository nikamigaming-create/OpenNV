using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime.Content;

internal sealed record FalloutTravelPackage(FalloutFormKey Form, uint Flags, int LocationType,
    FalloutFormKey? Reference, int Radius)
{
    /// <summary>What is done on arrival: 6 travel, 8 use something there, 9 lie in wait, 10 flee there, 16 use a weapon there.</summary>
    internal byte Procedure { get; init; } = 6;
    internal bool EndsOnArrival => Procedure is 6 or 10 or 4 or 3 or 2;
    /// <summary>These routines all begin by going somewhere. A creature has no bed of its own: it goes to where it is told to sleep and lies up there.</summary>
    internal static bool Carries(int procedure, bool creature) => procedure is 0 or 6 or 8 or 9 or 10 or 16 || creature && procedure is 2 or 3 or 4;
    /// <summary>The routine looks for something first; the way leads to whatever is found.</summary>
    internal const int Found = -1;
    internal FalloutFormKey? Place(FalloutReferenceWorld world, FalloutFormKey actor) =>
        LocationType == Found ? world.FindTarget(actor, Form) : world.PackagePlace(actor, LocationType, Reference);
    internal bool Running => (Flags & 0x2000) != 0;
    internal bool Sneaking => (Flags & 0x20000) != 0;
    internal bool AllowFalls => (Flags & FalloutScriptPackage.AllowFallsFlag) != 0;
    internal bool ContinueIfPlayerNear => (Flags & 0x200) != 0;
    internal bool MustReach => (Flags & 6) != 0;
    internal bool OncePerDay => (Flags & 0x400) != 0;
    internal bool WeaponDrawn => (Flags & 0x800000) != 0;
    /// <summary>Goes on in a fight too, and strikes on the way. Without it a journey waits until the fight is over.</summary>
    internal bool ContinueCombat => (Flags & 0x04000000) != 0;
    internal bool NoCombatAlert => (Flags & 0x08000000) != 0;

    // ContinueIfPCNear retains package selection while the player shares its
    // CELL. Procedure arrival and its end result remain a separate lifecycle.
    internal bool HoldsForPlayer(bool playerInSameCell) => ContinueIfPlayerNear && playerInSameCell;
    internal bool RetainsSelection(bool complete, bool playerInSameCell, bool forced) =>
        !forced && !complete && (MustReach || HoldsForPlayer(playerInSameCell));

    internal static FalloutTravelPackage Read(FalloutPluginRecord record, bool ownsIdleCollection = false)
    {
        var source = FalloutScriptPackage.Read(record);
        if (!Carries(source.Procedure, creature: true))
            throw new NotSupportedException("Travel owns only routines that begin by going somewhere.");
        var data = FalloutPackageData.Read(record);
        const uint owned = 2 | 4 | 0x200 | 0x400 | 0x1000 | 0x2000 | 0x20000 | 0x800000 | 0x0c000000 | FalloutScriptPackage.HeadTrackingOffFlag |
            FalloutScriptPackage.WeaponsUnequippedFlag;
        var flags = data.Flags;
        // Skip Fallout Behavior disables the optional behavior lane. Retained
        // declarations in that lane do not add a second travel procedure.
        // Allow Falls grants permission to use falling routes; it does not
        // require a fall or invalidate ordinary grounded movement. The native
        // navigation owner still refuses any unsupported descent explicitly.
        FalloutPackageParts.Manners(record, data, owned, 0, source.Procedure == 6 ? ["PLD2", "PTDT", "PTD2"] : []);
        if (!ownsIdleCollection && source.Idles.Count != 0) FalloutPackageParts.Report(record.FormKey, "idles while travelling");
        // No location: a journey leads home, every other routine starts where its actor is.
        return new(record.FormKey, flags, source.Procedure == 0 ? Found : source.LocationType ?? (source.Procedure == 6 ? 3 : 2),
            source.LocationDeclaration?.Form, source.LocationRadius)
        { Procedure = source.Procedure };
    }

    internal FalloutTravelProgress Start(FalloutPluginStack records, FalloutReferenceWorld world, FalloutFormKey actor,
        float[]? currentLocation = null)
    {
        if (records.GetEffective(world.Get(actor).Base).Signature is not ("NPC_" or "CREA"))
            throw new InvalidDataException("Travel caller is not an actor.");
        FalloutReferencePlacement location;
        if (LocationType == 2)
        {
            var start = currentLocation is null ? world.ActorPackageStartLocation(actor) : null; currentLocation ??= world.Placement(actor).Position;
            location = start is null ? world.Placement(actor) with { Position = (float[])currentLocation!.Clone() } : new(start.Cell, start.Position, [0, 0, 0]);
        }
        else if (LocationType == 3) location = world.EditorPlacement(actor);
        else
        {
            var target = Place(world, actor) ?? throw new InvalidDataException("Travel reference location is absent.");
            if (target == records.RuntimeFormKey(0x14))
            {
                var player = world.SpatialPlacement(target, null, 1);
                return new(player.Cell, (float[])player.Position.Clone(), false);
            }
            var state = world.Get(target);
            // Anything placed can be walked up to. The radius of its location decides how near; a door is only approached, never opened here.
            if (state.Deleted || state.DeletePending) throw new InvalidDataException("Travel destination no longer exists.");
            location = world.Placement(target);
        }
        location.Validate();
        return new(location.Cell, (float[])location.Position.Clone(), false);
    }

    internal void Validate(FalloutPluginStack records, FalloutReferenceWorld world, FalloutFormKey actor,
        FalloutTravelProgress progress)
    {
        progress.Validate();
        if (progress.ActorAnchor is not null)
            throw new InvalidDataException("Non-actor Travel cannot contain an actor anchor.");
        if (LocationType == 2)
        {
            // Current location is latched when this package starts, then owns
            // its saved anchor independently of later displacement. Loading
            // must not substitute the actor's newer pose for that destination.
            if (records.GetEffective(progress.Cell).Signature != "CELL" || progress.PortalDoor is not null || progress.PortalArrival is not null)
                throw new NotSupportedException("Saved current-location Travel has no supported native NPC anchor.");
        }
        else
        {
            // What was found then may be gone by now; the way there still stands. So does the way to where the player was.
            var source = LocationType == Found || LocationType is not (2 or 3) && Place(world, actor) == records.RuntimeFormKey(0x14) ? progress : Start(records, world, actor);
            if (source.Cell != progress.Cell || !source.Location.SequenceEqual(progress.Location))
                throw new InvalidDataException("Saved Travel location differs from its winning reference owner.");
        }
        if (records.GetEffective(world.Get(actor).Base).Signature == "NPC_")
            ValidateNativeNpcRoute(records, world, actor, progress);
        else
        {
            if (progress.RouteCell is not null ||
                progress.PortalDoor is not null || progress.NavigationSha256 is not null)
                throw new NotSupportedException("Saved creature Travel has an unowned native weapon, continuing selection or route continuation.");
            if (progress.PortalArrival is not null)
            {
                if (world.Get(actor).PackageAssignment is not { Done: false } assignment || assignment.Package != Form)
                    throw new InvalidDataException("Saved creature Travel portal has no matching unfinished package assignment.");
                world.ValidateTravelPortalArrival(actor, progress);
            }
        }
    }

    internal static void ValidateNativeNpcRoute(FalloutPluginStack records, FalloutReferenceWorld world,
        FalloutFormKey actor, FalloutTravelProgress progress)
    {
        if (progress.PortalArrival is not null) { world.ValidateTravelPortalArrival(actor, progress); return; }
        if (progress.NavigationSha256 is null || !progress.Complete &&
            progress.RouteWaypoints is not { Length: > 0 } && progress.RouteFailure is null && !progress.RoutePending)
            throw new NotSupportedException("Saved NPC destination lacks its native route cursor and source identity.");
        var navigation = progress.RouteCell is { } routeCell
            ? world.TravelNavigation(routeCell) : FalloutNavigationSources.Cell(records, progress.Cell);
        if (progress.RouteCell is { } currentCell && world.TravelRegion(currentCell) != world.TravelRegion(world.Placement(actor).Cell))
            throw new InvalidDataException("Saved destination route is outside the actor's authoritative placement.");
        if (progress.PortalDoor is { } door)
        {
            if (progress.Complete || world.TravelRegion(world.Placement(door).Cell) != world.TravelRegion(world.Placement(actor).Cell))
                throw new InvalidDataException("Saved portal is outside its unfinished native route leg.");
            world.ValidateTravelPortalLeg(actor, door, progress.Cell);
        }
        else if (world.TravelRegion(world.Placement(actor).Cell) != world.TravelRegion(progress.Cell))
            throw new InvalidDataException("Saved destination lacks its other-region portal leg.");
        if (!progress.NavigationSha256.Equals(navigation.SourceSha256, StringComparison.OrdinalIgnoreCase))
            throw new InvalidDataException("Saved NPC destination route differs from its winning NAVM source.");
    }
}
