using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;

namespace OpenNV.Runtime.World.Cells;

/// <summary>What can be aimed at besides people and animals: mines, thrown charges, whatever its record marks for it, and what a script allows.</summary>
internal partial class RuntimeNativePlayer
{
    /// <summary>One such thing. Those that a hit sets off by itself bring the way to do so.</summary>
    private sealed record VatsThing(Node3D Node, FalloutFormKey Reference, FalloutFormKey Base, string Name, Func<bool> Whole, Action? SetOff);
    private const string LooseThing = "opennv-vats-thing";
    private readonly Dictionary<FalloutFormKey, VatsThing> _vatsThings = [];
    private static readonly IReadOnlyDictionary<FalloutFormKey, bool> NoVatsTargets = new Dictionary<FalloutFormKey, bool>();
    // What a script opened to aiming, or closed. This goes for people as well as for things.
    private IReadOnlyDictionary<FalloutFormKey, bool> _vatsAllowed => _hitReferences?.VatsTargets ?? NoVatsTargets;

    /// <summary>Everything besides people that V.A.T.S. may offer.</summary>
    internal static readonly StringName AimableGroup = "opennv_vats_things";

    /// <summary>The body in the scene of something that is placed in this place.</summary>
    internal Func<FalloutFormKey, Node3D?>? PlacedBody { get; set; }

    private void DiscoverVatsThings()
    {
        _vatsThings.Clear();
        if (_firstPerson?.Weapon is not { } weapon || IsMeleeWeapon(weapon) || weapon.IsThrownWeapon) return;
        var records = _presentationRecords!;
        var loose = 0u;
        FalloutFormKey Loose() => new(LooseThing, ++loose);
        void Add(Node3D node, FalloutFormKey reference, FalloutFormKey source, Func<bool> whole, Action? setOff)
        {
            if (!node.IsInsideTree() || !node.IsVisibleInTree() || !_vatsAllowed.GetValueOrDefault(reference, true) || !whole()) return;
            var name = records.GetEffective(source).ReadSubrecords().FirstOrDefault(field => field.Signature == "FULL").Data is { IsEmpty: false } text ? FalloutDialogueTopic.Text(text.Span) : "";
            if (name.Length == 0) name = setOff is null ? "Target" : "Explosive";
            _vatsThings.TryAdd(reference, new(node, reference, source, name, whole, setOff));
        }
        foreach (var node in GetTree().GetNodesInGroup(AimableGroup))
            switch (node)
            {
                case RuntimeNativePlacedMine mine:
                    Add(mine.Body, mine.Identity.Source ?? Loose(), mine.Source.Projectile.Form, () => mine.CanBeSetOff, mine.SetOff);
                    break;
                case RuntimeNativeProjectileFlight flight when flight.CanBeSetOff:
                    Add(flight, Loose(), flight.Source, () => flight.CanBeSetOff, flight.SetOff);
                    break;
                case RuntimeNativeDestructible thing when RuntimeNativePlacedMine.Find(thing) is null && (thing.Aimable || _vatsAllowed.GetValueOrDefault(thing.Reference)):
                    Add(thing.Body, thing.Reference, thing.Source, () => !thing.State.Destroyed, null);
                    break;
            }
        foreach (var reference in _vatsAllowed.Where(entry => entry.Value).Select(entry => entry.Key))
            if (!_vatsActors.ContainsKey(reference) && _hitReferences!.IsResident(reference) && PlacedBody?.Invoke(reference) is { } body)
                Add(body, reference, _hitReferences.Get(reference).Base, () => _hitReferences.IsEnabled(reference), null);
    }

    private bool ThingAvailable(VatsThing thing) => IsInstanceValid(thing.Node) && thing.Node.IsInsideTree() && !thing.Node.IsQueuedForDeletion() && thing.Whole();

    /// <summary>The box of what is seen of something, in the world.</summary>
    private static Aabb ThingBounds(Node3D node)
    {
        Aabb? all = null;
        foreach (var mesh in node.FindChildren("*", "MeshInstance3D", true, false).OfType<MeshInstance3D>().Where(mesh => mesh.Mesh is not null && mesh.IsVisibleInTree()))
        {
            var box = mesh.GlobalTransform * mesh.GetAabb();
            all = all is { } known ? known.Merge(box) : box;
        }
        return all ?? new Aabb(node.GlobalPosition - Vector3.One * .05f, Vector3.One * .1f);
    }

    /// <summary>The share of something that is in plain sight, from looks at its middle and at points inside its edges.</summary>
    private float ThingSeen(VatsThing thing, Camera3D camera)
    {
        var box = ThingBounds(thing.Node);
        var centre = box.GetCenter();
        var half = box.Size * .35f;
        var seen = 0;
        var view = camera.GetViewport().GetVisibleRect();
        Vector3[] points = [centre, centre + Vector3.Right * half.X, centre - Vector3.Right * half.X, centre + Vector3.Up * half.Y, centre - Vector3.Up * half.Y, centre + Vector3.Back * half.Z, centre - Vector3.Back * half.Z];
        foreach (var point in points)
        {
            if (camera.IsPositionBehind(point) || !view.HasPoint(camera.UnprojectPosition(point))) continue;
            using var hit = CastShotRay(camera.GlobalPosition, point);
            var collider = hit.TryGetValue("collider", out var value) ? value.AsGodotObject() as Node : null;
            if (collider is null || collider == thing.Node || thing.Node.IsAncestorOf(collider)) seen++;
        }
        return seen / (float)points.Length;
    }

    private FalloutVatsSession.Target MeasureThing(VatsThing thing, float cost, Func<float, float, float, float> chance)
    {
        var box = ThingBounds(thing.Node);
        var distance = DetectionOrigin.DistanceTo(box.GetCenter()) / UnitsToMeters;
        var seen = ThingSeen(thing, _xr?.Camera ?? _camera);
        return new(thing.Reference, 0, thing.Name, thing.Name, Math.Clamp(chance(distance, Math.Max(1, box.Size.Length() / UnitsToMeters), seen), 0, 100), cost, seen > 0, thing.Base, -1);
    }

    // A bullet that was well aimed at a charge sets it off. What breaks in the ordinary way has already been hurt by the bullet.
    private void SettleVatsThing(FalloutVatsSession.Attack attack)
    {
        if (!attack.Success || !_vatsThings.TryGetValue(attack.Target.Reference, out var thing) || thing.SetOff is not { } setOff || !ThingAvailable(thing)) return;
        setOff();
    }
}
