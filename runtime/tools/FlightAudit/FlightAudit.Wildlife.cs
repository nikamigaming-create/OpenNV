using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Presentation;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Tools;

/// <summary>
/// Watches the animals of a country as a nature film does: over the land to wherever some are, down to them, and quickly to
/// any two that fight. It chooses only where to look. What the animals do is their own affair.
/// OPENNV_WILDLIFE holds how many seconds to film. The flight's places say where to look for animals.
/// </summary>
public sealed partial class FlightAudit
{
    // Metres and seconds.
    private const float CruisingHeight = 26, CruisingPace = 30, Sight = 260;
    private const double CalmLook = 9, FightLook = 30, AfterKill = 6;

    /// <summary>An animal as the camera sees it now.</summary>
    private sealed record Sighting(FalloutFormKey Key, string Name, Vector3 At, float Size, bool Moving, bool Fighting, bool Dead);
    private readonly Dictionary<FalloutFormKey, (Vector3 At, float Size)> _animals = [];

    private Sighting[] Look(Vector3 eye) =>
    [
        .. _game.Animals().Where(animal => animal.Body.GlobalPosition.DistanceTo(eye) < Sight).Select(animal =>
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
        var eye = GetViewport().GetCamera3D().GlobalPosition;
        var look = eye - GetViewport().GetCamera3D().GlobalBasis.Z * 20;
        var (eyeSpeed, lookSpeed) = (Vector3.Zero, Vector3.Zero);
        var seen = new Dictionary<string, double>();
        var place = 0;
        Sighting? subject = null;
        double watched = 0, since = double.PositiveInfinity;
        var angle = 0f;
        for (var seconds = 0.0; seconds < length;)
        {
            await Frames(1);
            if (GetTree().Paused) { Answer(); continue; }
            var delta = Math.Min(.1, GetProcessDeltaTime());
            seconds += delta;
            var around = Look(eye);
            if (subject is not null) subject = around.FirstOrDefault(animal => animal.Key == subject.Key);
            if (subject is { Dead: true }) since = Math.Min(since, watched);
            var fight = around.Where(animal => animal is { Fighting: true, Dead: false }).ToArray();
            var enough = subject is null || watched > (subject.Fighting ? FightLook : CalmLook) || watched - since > AfterKill ||
                subject is { Fighting: false, Dead: false } && fight.Length > 0;
            if (enough && Next(around, fight, subject) is { } chosen)
            {
                (subject, watched, since) = (chosen, 0, double.PositiveInfinity);
                var from = eye - chosen.At;
                angle = Mathf.Atan2(from.X, from.Z);
                GD.Print($"OPENNV_WILDLIFE {seconds:f1}s {chosen.Name} fighting={chosen.Fighting} dead={chosen.Dead} around={around.Length}");
            }
            else if (enough) subject = null;

            Vector3 wished, aim;
            float haste;
            if (subject is { } animal)
            {
                seen[animal.Name] = seconds;
                var size = Math.Clamp(animal.Size, .5f, 5);
                angle += (float)delta * .09f;
                var stand = animal.At + new Vector3(Mathf.Sin(angle), 0, Mathf.Cos(angle)) * (2.2f + size * (animal.Fighting ? 3.4f : 2.5f));
                var far = new Vector2(stand.X - eye.X, stand.Z - eye.Z).Length();
                wished = stand with { Y = Floor(stand, animal.At.Y) + .5f + size * .45f + CruisingHeight * Mathf.SmoothStep(14, 120, far) };
                aim = animal.At + Vector3.Up * size * .4f;
                haste = Mathf.Lerp(1.5f, .75f, Mathf.SmoothStep(10, 60, far));
                if (far < 12) watched += delta;
            }
            else
            {
                var goal = places[place % places.Length];
                var way = (goal - eye) with { Y = 0 };
                if (way.Length() < 40) { place++; continue; }
                var ahead = eye + way.Normalized() * CruisingPace * 1.6f;
                wished = ahead with { Y = Floor(ahead, eye.Y - CruisingHeight) + CruisingHeight };
                aim = eye + way.Normalized() * 60 + Vector3.Down * 14;
                haste = .7f;
            }
            Glide(ref eye, ref eyeSpeed, wished, haste, (float)delta);
            eye.Y = Math.Max(eye.Y, Floor(eye, eye.Y - 1) + .35f);
            Glide(ref look, ref lookSpeed, aim, 2.2f, (float)delta);
            _game.Flight.Place(eye, look);
        }
        GD.Print($"OPENNV_FLIGHT_PASS wildlife kinds={seen.Count} {string.Join(", ", seen.Keys)}");

        // A fight before anything else, then something that moves and has not been looked at for longest.
        Sighting? Next(Sighting[] around, Sighting[] fight, Sighting? old) =>
            (fight.Length > 0 ? fight : around).Where(animal => !animal.Dead && animal.Key != old?.Key)
                .OrderBy(animal => animal.At.DistanceTo(eye) + (animal.Moving ? 0 : 60) + (seen.TryGetValue(animal.Name, out var last) ? 150 + (float)last : 0))
                .FirstOrDefault();
    }

    // A weight on a spring without swing: it starts softly, hurries when it is far off and comes to rest.
    private static void Glide(ref Vector3 at, ref Vector3 speed, Vector3 goal, float haste, float delta)
    {
        speed += ((goal - at) * haste * haste - 2 * haste * speed) * delta;
        speed = speed.LimitLength(CruisingPace);
        at += speed * delta;
    }

    private float Floor(Vector3 at, float otherwise)
    {
        using var ray = NativeRays.Between(at with { Y = at.Y + 60 }, at with { Y = at.Y - 400 });
        return GetViewport().World3D.DirectSpaceState.IntersectRay(ray).TryGetValue("position", out var hit) ? hit.AsVector3().Y : otherwise;
    }
}
