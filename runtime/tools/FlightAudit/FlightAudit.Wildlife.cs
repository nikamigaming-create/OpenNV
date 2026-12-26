using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Presentation;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Tools;

/// <summary>
/// The nature camera over the later games. OPENNV_WILDLIFE holds how many seconds to film. The flight's places say where to
/// look for animals.
/// </summary>
public sealed partial class FlightAudit
{
    private readonly Dictionary<FalloutFormKey, (Vector3 At, float Size)> _animals = [];

    private Sighting[] Look(Vector3 eye) =>
    [
        .. _game.Animals().Where(animal => animal.Body.GlobalPosition.DistanceTo(eye) < WildlifeCamera.Sight).Select(animal =>
        {
            var at = animal.Body.GlobalPosition;
            var known = _animals.TryGetValue(animal.Key, out var before) ? before : (At: at, Size: Tall(animal.Body));
            _animals[animal.Key] = (at, known.Size);
            return new Sighting(animal.Key, animal.Body.Name, at, known.Size, !at.IsEqualApprox(known.At), animal.Fighting, animal.Dead);
        }),
    ];

    private static float Tall(Node3D body) =>
        body.FindChildren("*", "GeometryInstance3D", true, false).OfType<GeometryInstance3D>().Where(piece => piece.IsVisibleInTree())
            .Select(piece => (piece.GlobalTransform * piece.GetAabb()).End.Y - body.GlobalPosition.Y).DefaultIfEmpty(1).Max();

    private async Task FilmWildlife(double length, Vector3[] places)
    {
        var view = GetViewport().GetCamera3D();
        var camera = new WildlifeCamera(view.GlobalPosition, view.GlobalPosition - view.GlobalBasis.Z * 20, places, Look, Floor, Open);
        for (var seconds = 0.0; seconds < length;)
        {
            await Frames(1);
            if (GetTree().Paused)
            {
                Answer();
                continue;
            }
            var delta = Math.Min(.1, GetProcessDeltaTime());
            seconds += delta;
            var (eye, look) = camera.Advance((float)delta);
            _game.Flight.Place(eye, look);
        }
        GD.Print($"OPENNV_FLIGHT_PASS wildlife kinds={camera.Kinds.Count} {string.Join(", ", camera.Kinds)}");
    }

    private bool Open(Vector3 eye, Vector3 at)
    {
        using var ray = NativeRays.Between(eye, at.MoveToward(eye, 1.2f));
        return GetViewport().World3D.DirectSpaceState.IntersectRay(ray).Count == 0;
    }

    private float Floor(Vector3 at, float otherwise)
    {
        using var ray = NativeRays.Between(at with { Y = at.Y + 60 }, at with { Y = at.Y - 400 });
        return GetViewport().World3D.DirectSpaceState.IntersectRay(ray).TryGetValue("position", out var hit) ? hit.AsVector3().Y : otherwise;
    }
}
