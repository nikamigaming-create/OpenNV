using Godot;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.World.Actors;

internal sealed partial class RuntimeNativeActorCombat
{
    private (FalloutFormKey Package, bool Asked)? _deed;

    /// <summary>
    /// What a routine does once its actor stands where it was sent: use a thing, lie in wait, or keep a weapon on its mark. True once it is over.
    /// </summary>
    internal bool AdvanceDeed(FalloutPluginRecord package, FalloutTravelPackage source, double delta)
    {
        if (_deed?.Package != package.FormKey) _deed = (package.FormKey, false);
        switch (source.Procedure)
        {
            case 0:
                FalloutPackageParts.Report(package.FormKey, "taking what was found");
                return true;
            case 8:
                if (_deed is { Asked: true }) return true;
                _deed = (package.FormKey, true);
                if (DeedTarget(package, "PTDT") is not { } thing) { FalloutPackageParts.Report(package.FormKey, "using an item of a kind"); return true; }
                if (_records.RuntimeFormId(thing) == 0x14) { FalloutPackageParts.Report(package.FormKey, "using the player"); return true; }
                (_context?.RequestUse ?? throw new NotSupportedException("Using a thing has no activation owner."))(_state.Reference, thing);
                return true;
            case 9:
                if (_state.Engagement is not null) return _deed is { Asked: true };
                var prey = DeedTarget(package, "PTDT") ?? _records.RuntimeFormKey(0x14);
                if (DeedPoint(prey) is not { } there || !DeedReached(package, there)) return false;
                _deed = (package.FormKey, true); _world.StartCombat(_state.Reference, prey);
                return true;
            case 16:
                FalloutPackageParts.Report(package.FormKey, "firing at a mark");
                if ((DeedTarget(package, "PTD2") ?? DeedTarget(package, "PTDT")) is { } mark && mark != _state.Reference && DeedPoint(mark) is { } aim)
                {
                    var way = aim - _actor.GlobalPosition; way.Y = 0; if (way.LengthSquared() > .01f) FacePackageDirection(way.Normalized(), delta);
                }
                return false;
            default: return true;
        }
    }

    private FalloutFormKey? DeedTarget(FalloutPluginRecord package, string field)
    {
        if (!package.ReadSubrecords().Any(row => row.Signature == field)) return null;
        var target = FalloutPackageTarget.Read(package, field);
        return target.Type switch
        {
            0 => target.Form,
            3 => _world.GetLinkedRef(_state.Reference),
            1 when target.Form is { } kind && field == "PTDT" && FalloutPackageData.Read(package).Procedure == 8 => _world.PackagePlace(_state.Reference, 4, kind),
            _ => null
        };
    }

    private Vector3? DeedPoint(FalloutFormKey target)
    {
        if (_records.RuntimeFormId(target) == 0x14) return PackagePlayer is { CollisionResident: true } player ? player.GlobalPosition : null;
        if (!_world.IsEnabled(target)) return null;
        var placement = _world.SpatialPlacement(target, null, _skeleton.UnitsToMetres);
        return _world.SameTravelRegion(placement.Cell, _world.Placement(_state.Reference).Cell) ? DeedWorld(placement.Position) : null;
    }

    private Vector3 DeedWorld(float[] point) => _actor.GetParent<Node3D>().ToGlobal(new Vector3(point[0], point[2], -point[1]) * _skeleton.UnitsToMetres);

    // The trap is sprung where the package says so; with nothing said, when the prey comes as near as its target distance, or within a few paces.
    private bool DeedReached(FalloutPluginRecord package, Vector3 prey)
    {
        var units = _skeleton.UnitsToMetres;
        var areas = package.ReadSubrecords().Where(row => row.Signature == "PLD2").ToArray();
        if (areas.Length != 0 && areas.All(row => row.Data.Span.SequenceEqual(areas[0].Data.Span)) && FalloutPackageLocation.ReadAny(package, "PLD2") is { Radius: > 0 } area)
        {
            var center = _world.PackagePlace(_state.Reference, area.Type, area.Form) is { } reference ? DeedWorld(_world.Placement(reference).Position) :
                area.Type == 3 ? DeedWorld(_world.EditorPlacement(_state.Reference).Position) : _actor.GlobalPosition;
            return center.DistanceTo(prey) <= area.Radius * units;
        }
        var near = package.ReadSubrecords().Any(row => row.Signature == "PTDT") ? FalloutPackageTarget.Read(package).CountOrDistance : 0;
        return _actor.GlobalPosition.DistanceTo(prey) <= (near > 0 ? near : 512) * units;
    }
}
