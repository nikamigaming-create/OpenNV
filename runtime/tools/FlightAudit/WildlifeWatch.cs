using Godot;

namespace OpenNV.Runtime.Tools;

/// <summary>Somebody or something alive as the camera sees it now. The key tells one from another.</summary>
/// <param name="At">Where its feet are.</param>
/// <param name="Foe">Whom it fights, if it does.</param>
internal sealed record WildlifeSighting(object Key, string Kind, Vector3 At, float Tall, float Long, bool Person, object? Foe, bool Dead)
{
    internal Vector3 Middle => At + Vector3.Up * Tall * (Dead ? .2f : .5f);
}

/// <summary>What the camera has to know about the land and who lives there.</summary>
internal interface IWildlifeCountry
{
    WildlifeSighting[] Around(Vector3 eye);
    /// <summary>What grows and lies about round a spot.</summary>
    WildlifeScreen[] Screens(Vector3 eye);
    float Floor(Vector3 at, float otherwise);
    /// <summary>Whether neither ground nor walls hide the second spot from the first.</summary>
    bool Open(Vector3 eye, Vector3 at);
    Vector3 Sun { get; }
}

/// <summary>
/// Watches a country as a nature film does: over the land to wherever something lives, down to it, and from then on with a long
/// lens from places where it does not disturb. It chooses only where to look and when to cut. What anybody does is their own affair.
/// </summary>
internal sealed class WildlifeWatch
{
    // Metres and seconds.
    internal const float Sight = 170;
    private const float CruiseHigh = 24, CruisePace = 24, LeastCruise = 6, SwoopFast = 15;
    private const float CalmLook = 11, FightLook = 15, AfterDeath = 8, Hidden = 1.3f, LeastLook = 4.5f;
    // The springs the camera hangs on: how eagerly it turns, and how eagerly it changes the lens.
    private const float TurnsWith = 3.4f, ZoomsWith = 1.1f, Slides = .1f;
    private const float WidestGroup = 12, Shape = 16f / 9;

    private readonly IWildlifeCountry _country;
    private readonly Vector3[] _places;
    private readonly WildlifeHide _hide;
    private readonly bool _portrait;
    internal bool HoldInterview { get; set; }
    internal bool Watching(object key) => _subject?.Key.Equals(key) == true;
    private readonly Dictionary<string, int> _shown = [];
    private readonly Dictionary<object, (Vector3 At, Vector3 Speed)> _pace = [];
    private WildlifeSighting? _subject;
    private Vector3 _eye, _speed, _look, _lookSpeed, _rail, _from, _fromSpeed, _stand;
    private float _high = 20, _highSpeed, _watched, _hidden, _dead, _cruised, _swoop, _swooped, _looked;
    private int _place;

    internal WildlifeWatch(IWildlifeCountry country, Vector3 eye, Vector3[] places, bool portrait = false)
    {
        _portrait = portrait;
        (_country, _places, _eye) = (country, places, eye);
        _look = eye + Ahead() * 60;
        _hide = new(at => country.Floor(at, at.Y), country.Open, eye => eye.Y > country.Floor(eye, eye.Y - 1) + .5f, country.Sun);
    }

    /// <summary>What was cut to in this moment, for the notes, or nothing while the shot goes on.</summary>
    internal string? Cut { get; private set; }
    internal IReadOnlyDictionary<string, int> Shown => _shown;

    internal WildlifeView Advance(float delta)
    {
        Cut = null;
        var around = _country.Around(_eye);
        Pace(around, delta);
        if (_subject is { } old) _subject = around.FirstOrDefault(one => one.Key.Equals(old.Key));
        // No time went by: only the picture is set up again on whoever moved meanwhile.
        if (delta == 0 && _subject is { } still && _swooped >= _swoop) (_look, _high) = Frame(still, around);
        else if (_subject is null) Cruise(around, delta); else if (_swooped < _swoop) Swoop(_subject, around, delta); else Watch(_subject, around, delta);
        return new(_eye, _look, _high, Math.Max(1.2f, _high * .45f));
    }

    private void Pace(WildlifeSighting[] around, float delta)
    {
        foreach (var one in around)
        {
            var known = _pace.TryGetValue(one.Key, out var before) ? before : (At: one.At, Speed: Vector3.Zero);
            var now = delta > 0 ? (one.At - known.At) / delta : Vector3.Zero;
            // Somebody who is put somewhere else has not run there.
            if (now.Length() > 25) now = Vector3.Zero;
            _pace[one.Key] = (one.At, known.Speed.Lerp(now, 1 - MathF.Exp(-4 * delta)));
        }
    }

    private Vector3 SpeedOf(WildlifeSighting one) => _pace.TryGetValue(one.Key, out var pace) ? pace.Speed : Vector3.Zero;
    private Vector3 Ahead() => ((_places[_place % _places.Length] - _eye) with { Y = 0 }).Normalized();

    // How much there is to see in somebody now.
    private float Worth(WildlifeSighting one, WildlifeSighting[] around)
    {
        if (one.Dead) return float.NegativeInfinity;
        var foe = one.Foe is { } key ? around.FirstOrDefault(other => other.Key.Equals(key)) : null;
        var company = around.Count(other => other != one && !other.Dead && other.At.DistanceTo(one.At) < 9);
        return (foe is null ? 0 : 14 - Math.Min(6, foe.At.DistanceTo(one.At) * .15f)) + Math.Min(3, SpeedOf(one).Length() * 1.2f) + Math.Min(2, company * .5f) +
            4f / (1 + _shown.GetValueOrDefault(one.Kind)) + Math.Min(2, one.Tall * .5f) - one.At.DistanceTo(_eye) * .025f;
    }

    private void Cruise(WildlifeSighting[] around, float delta)
    {
        _cruised += delta;
        if (_cruised > LeastCruise && (_looked += delta) > .5f)
        {
            _looked = 0;
            if (Best(around, null, .75f) is { } found)
            {
                Begin(found.Who, found.Place, "swoop");
                (_from, _fromSpeed, _swooped) = (_eye, _speed, 0);
                _swoop = Math.Clamp(_eye.DistanceTo(_stand) / SwoopFast, 4.5f, 11);
                return;
            }
        }
        if (((_places[_place % _places.Length] - _eye) with { Y = 0 }).Length() < 45) _place++;
        var goal = _eye + Ahead() * CruisePace * 1.8f;
        goal.Y = Math.Max(_country.Floor(goal, _eye.Y - CruiseHigh), _country.Floor(_eye + _speed, _eye.Y - CruiseHigh)) + CruiseHigh;
        Spring(ref _eye, ref _speed, goal, .75f, delta);
        Clear();
        Spring(ref _look, ref _lookSpeed, _eye + _speed with { Y = 0 } * 2.2f + Ahead() * 14 + Vector3.Down * 13, 1.6f, delta);
        Spring(ref _high, ref _highSpeed, _eye.DistanceTo(_look) * 1.05f, ZoomsWith, delta);
    }

    /// <summary>Whoever is most worth a look and can be seen well from somewhere.</summary>
    private (WildlifeSighting Who, WildlifeHide.Place Place)? Best(WildlifeSighting[] around, WildlifeSighting? but, float clear)
    {
        var screens = _country.Screens(_eye);
        foreach (var one in around.Where(one => but is null || !one.Key.Equals(but.Key)).OrderByDescending(one => Worth(one, around)).Take(5))
            if (!one.Dead && Stand(one, around, screens) is { } place && place.Clear >= clear) return (one, place);
        return null;
    }

    // Where it is and where it will be in a moment if it goes on like this.
    private WildlifeHide.Place? Stand(WildlifeSighting one, WildlifeSighting[] around, WildlifeScreen[] screens, Vector3? last = null)
    {
        Vector3[] path = Way(one);
        var foe = one.Foe is { } key ? around.FirstOrDefault(other => other.Key.Equals(key)) : null;
        float? level = one.Person ? one.At.Y : null;
        var found = _hide.Find(path, foe is null ? path : Way(foe), 4, screens, Math.Clamp(one.Tall, .7f, 2.2f), last, standingLevel: level);
        // The original long wildlife lens needs open ground. Inside a village
        // a fence or a house can fill that entire ring. Try a shorter working
        // distance with the same sight and clearance tests for interviews.
        if (_portrait && one.Person && found is not { Clear: >= .75f })
        {
            foreach (var room in new[] { .65f, .32f })
            {
                var closer = _hide.Find(path, path, 4, screens, room, last, standingLevel: level);
                if (closer != null && (found == null || closer.Clear > found.Clear)) found = closer;
                if (found is { Clear: >= .75f }) break;
            }
        }
        return found;

        Vector3[] Way(WildlifeSighting who) => [.. Enumerable.Range(0, 3).Select(step =>
        {
            var at = who.Middle + SpeedOf(who) * step * 2;
            if (who.Person) return at;
            return at with { Y = _country.Floor(at, who.At.Y) + who.Tall * .5f };
        })];
    }

    private void Begin(WildlifeSighting one, WildlifeHide.Place place, string how)
    {
        _subject = one;
        (_stand, _watched, _hidden, _dead, _cruised) = (place.Eye, 0, 0, 0, 0);
        _rail = _portrait ? Vector3.Zero : (one.At - place.Eye).Cross(Vector3.Up).Normalized();
        _shown[one.Kind] = _shown.GetValueOrDefault(one.Kind) + 1;
        Cut = $"{how} {one.Kind} fights={one.Foe is not null} clear={place.Clear:f2}";
    }

    private void Jump(WildlifeSighting one, WildlifeHide.Place place, WildlifeSighting[] around)
    {
        Begin(one, place, "cut");
        _swoop = _swooped = 0;
        (_eye, _speed) = (_stand, Vector3.Zero);
        (_look, _high) = Frame(one, around);
        (_lookSpeed, _highSpeed) = (Vector3.Zero, 0);
    }

    // Down in one bend that starts as fast as it flew and comes to rest at the hide.
    private void Swoop(WildlifeSighting one, WildlifeSighting[] around, float delta)
    {
        _swooped = Math.Min(_swoop, _swooped + delta);
        var there = _swooped / _swoop;
        var before = _eye;
        var (square, cube) = (there * there, there * there * there);
        _eye = _from * (2 * cube - 3 * square + 1) + _fromSpeed * _swoop * (cube - 2 * square + there) + _stand * (3 * square - 2 * cube);
        var over = Mathf.Lerp(8, 1, Mathf.SmoothStep(.5f, 1, there));
        _eye.Y = Math.Max(_eye.Y, _country.Floor(_eye, _eye.Y - over) + over);
        if (delta > 0) _speed = (_eye - before) / delta;
        var (look, high) = Frame(one, around);
        Spring(ref _look, ref _lookSpeed, look, Mathf.Lerp(1.2f, TurnsWith, there), delta);
        var wide = Mathf.Lerp(_eye.DistanceTo(_look) * 1.05f, high, Mathf.SmoothStep(.3f, 1, there));
        Spring(ref _high, ref _highSpeed, wide, 2.5f, delta);
    }

    private void Watch(WildlifeSighting one, WildlifeSighting[] around, float delta)
    {
        _watched += delta;
        if (one.Dead) _dead += delta;
        _hidden = _country.Open(_eye, one.Middle) ? 0 : _hidden + delta;
        _eye = _stand + _rail * (_watched - 5) * Slides;
        _eye.Y = Math.Max(_eye.Y, _country.Floor(_eye, _eye.Y - 1) + 1);
        var (look, high) = Frame(one, around);
        Spring(ref _look, ref _lookSpeed, look, TurnsWith, delta);
        Spring(ref _high, ref _highSpeed, high, ZoomsWith, delta);
        // Let an on-camera answer finish before resuming the search. The
        // caller still verifies the actual view, including occlusion.
        if (_portrait && HoldInterview && !one.Dead) return;
        var fights = one.Foe is not null;
        var gone = _hidden > Hidden || one.At.DistanceTo(_eye) > 70;
        var over = _dead > AfterDeath || !one.Dead && _watched > (fights ? FightLook : CalmLook);
        if (!gone && !over && (_watched < LeastLook || fights || one.Dead || (_looked += delta) < 1)) return;
        _looked = 0;
        // A fight elsewhere is better than peace here.
        var better = around.Where(other => other.Foe is not null && !other.Dead).MaxBy(other => Worth(other, around));
        if (!gone && !over && better is null) return;
        Next(one, around, fights);
    }

    private void Next(WildlifeSighting one, WildlifeSighting[] around, bool fights)
    {
        // The same fight goes on from another side.
        if (fights && !one.Dead && Stand(one, around, _country.Screens(_eye), _stand) is { Clear: > .6f } side)
        {
            Jump(one, side, around);
            return;
        }
        if (Best(around, one, .75f) is { } next)
        {
            Jump(next.Who, next.Place, around);
            return;
        }
        (_subject, _place, _speed) = (null, _place + 1, Vector3.Up * 2);
        Cut = "up";
    }

    // Both sides of a fight are in the picture as long as they are close enough together.
    private (Vector3 Look, float High) Frame(WildlifeSighting one, WildlifeSighting[] around)
    {
        var lead = one.Middle + SpeedOf(one) * .75f;
        var across = (one.Middle - _eye).Cross(Vector3.Up).Normalized();
        var (least, most) = (-one.Long / 2, one.Long / 2);
        foreach (var other in around.Where(other => other != one && (other.Key.Equals(one.Foe) || other.Foe?.Equals(one.Key) == true || one.Foe is null && other.At.DistanceTo(one.At) < 5)))
        {
            var side = (other.Middle - one.Middle).Dot(across);
            if (Math.Max(most, side + other.Long / 2) - Math.Min(least, side - other.Long / 2) > WidestGroup) continue;
            (least, most) = (Math.Min(least, side - other.Long / 2), Math.Max(most, side + other.Long / 2));
        }
        var high = Math.Max(one.Tall * (one.Person ? 1.7f : 2.3f), (most - least) * 1.35f / Shape) * Mathf.Lerp(1.12f, .95f, Math.Min(1, _watched / CalmLook));
        return (lead + across * (least + most) / 2 + Vector3.Up * high * .06f, high);
    }

    private void Clear() => _eye.Y = Math.Max(_eye.Y, _country.Floor(_eye, _eye.Y - 6) + 6);

    // A weight on a spring that never swings: it starts softly and comes to rest softly.
    private static void Spring(ref Vector3 at, ref Vector3 speed, Vector3 goal, float eager, float delta)
    {
        speed += ((goal - at) * eager * eager - 2 * eager * speed) * delta;
        at += speed * delta;
    }

    private static void Spring(ref float at, ref float speed, float goal, float eager, float delta)
    {
        speed += ((goal - at) * eager * eager - 2 * eager * speed) * delta;
        at += speed * delta;
    }
}
