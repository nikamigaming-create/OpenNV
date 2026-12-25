using Godot;

namespace OpenNV.Runtime.Tools;

/// <summary>An animal as the camera sees it now. The key tells one from another.</summary>
internal sealed record Sighting(object Key, string Kind, Vector3 At, float Size, bool Moving, bool Fighting, bool Dead);

/// <summary>
/// Watches the animals of a country as a nature film does: over the land to wherever some are, down to them, and quickly to
/// any two that fight. It chooses only where to look. What the animals do is their own affair.
/// </summary>
internal sealed class WildlifeCamera(Vector3 eye, Vector3 look, Vector3[] places, Func<Vector3, Sighting[]> animals, Func<Vector3, float, float> floor)
{
    // Metres and seconds.
    internal const float Sight = 260;
    private const float CruisingHeight = 26, CruisingPace = 30;
    private const double CalmLook = 9, FightLook = 30, AfterKill = 6, Settle = 4;

    private readonly Dictionary<string, double> _seen = [];
    private Vector3 _eye = eye, _look = look, _eyeSpeed, _lookSpeed;
    private Sighting? _subject;
    private double _seconds, _watched, _since = double.PositiveInfinity, _fought = double.NegativeInfinity;
    private float _angle;
    private int _place;

    internal IReadOnlyCollection<string> Kinds => _seen.Keys;

    /// <summary>Where the camera is after so much more time, and what it looks at.</summary>
    internal (Vector3 Eye, Vector3 Look) Advance(float delta)
    {
        _seconds += delta;
        var around = animals(_eye);
        if (_subject is { } old) _subject = around.FirstOrDefault(animal => animal.Key.Equals(old.Key));
        if (_subject is { Dead: true }) _since = Math.Min(_since, _watched);
        var fight = around.Where(animal => animal is { Fighting: true, Dead: false }).ToArray();
        // Between two bites a fight is not over yet.
        if (_subject is { Fighting: true }) _fought = _seconds;
        var fights = _seconds - _fought < Settle;
        var enough = _subject is null || _watched > (fights ? FightLook : CalmLook) || _watched - _since > AfterKill ||
            !fights && _subject is { Dead: false } && fight.Length > 0;
        if (enough) Turn(Next(fight.Length > 0 ? fight : around), around.Length);
        if (_subject is { } animal) Watch(animal, delta); else Cruise(delta);
        _eye.Y = Math.Max(_eye.Y, floor(_eye, _eye.Y - 1) + .35f);
        return (_eye, _look);
    }

    private void Turn(Sighting? chosen, int around)
    {
        _subject = chosen;
        if (chosen is null) return;
        (_watched, _since, _fought) = (0, double.PositiveInfinity, double.NegativeInfinity);
        var from = _eye - chosen.At;
        _angle = Mathf.Atan2(from.X, from.Z);
        GD.Print($"OPENNV_WILDLIFE {_seconds:f1}s {chosen.Kind} fighting={chosen.Fighting} dead={chosen.Dead} around={around}");
    }

    // Something that moves and has not been looked at for longest.
    private Sighting? Next(Sighting[] choice) =>
        choice.Where(animal => !animal.Dead && !animal.Key.Equals(_subject?.Key))
            .OrderBy(animal => animal.At.DistanceTo(_eye) + (animal.Moving ? 0 : 60) + (_seen.TryGetValue(animal.Kind, out var last) ? 150 + (float)last : 0))
            .FirstOrDefault();

    // Low beside it and slowly round it.
    private void Watch(Sighting animal, float delta)
    {
        _seen[animal.Kind] = _seconds;
        var size = Math.Clamp(animal.Size, .5f, 5);
        _angle += delta * .09f;
        var stand = animal.At + new Vector3(Mathf.Sin(_angle), 0, Mathf.Cos(_angle)) * (2.2f + size * (animal.Fighting ? 3.4f : 2.5f));
        var far = new Vector2(stand.X - _eye.X, stand.Z - _eye.Z).Length();
        stand.Y = floor(stand, animal.At.Y) + .5f + size * .45f + CruisingHeight * Mathf.SmoothStep(14, 120, far);
        if (far < 12) _watched += delta;
        Glide(ref _eye, ref _eyeSpeed, stand, Mathf.Lerp(1.5f, .75f, Mathf.SmoothStep(10, 60, far)), delta);
        Glide(ref _look, ref _lookSpeed, animal.At + Vector3.Up * size * .4f, 2.2f, delta);
    }

    private void Cruise(float delta)
    {
        var way = (places[_place % places.Length] - _eye) with { Y = 0 };
        if (way.Length() < 40) way = (places[++_place % places.Length] - _eye) with { Y = 0 };
        way = way.Normalized();
        var ahead = _eye + way * CruisingPace * 1.6f;
        Glide(ref _eye, ref _eyeSpeed, ahead with { Y = floor(ahead, _eye.Y - CruisingHeight) + CruisingHeight }, .7f, delta);
        Glide(ref _look, ref _lookSpeed, _eye + way * 60 + Vector3.Down * 9, 2.2f, delta);
    }

    // A weight on a spring without swing: it starts softly, hurries when it is far off and comes to rest.
    private static void Glide(ref Vector3 at, ref Vector3 speed, Vector3 goal, float haste, float delta)
    {
        speed += ((goal - at) * haste * haste - 2 * haste * speed) * delta;
        speed = speed.LimitLength(CruisingPace);
        at += speed * delta;
    }
}
