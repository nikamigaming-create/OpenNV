using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;

namespace OpenNV.Runtime.Tools;

/// <summary>Finds the place from which a moment of the open land can be watched best.</summary>
internal sealed class LandHide
{
    private const int Looks = 16, Parts = 18;
    private const float OverGround = .14f;
    private readonly ClassicCountry _country;
    private readonly WildlifeScreen[] _screens;
    private readonly WildlifeHide _hide;

    internal LandHide(ClassicCountry country, Vector3 sun, WildlifeScreen[] screens)
    {
        (_country, _screens) = (country, screens);
        _hide = new(at => country.Foot(at).Y, Open, eye => !country.Blocks(country.MapPoint(eye), .5f), sun);
    }

    /// <summary>Where a body is at a time: its middle.</summary>
    internal Vector3 Body(LandActor actor, float seconds)
    {
        var (at, over) = actor.Way(seconds);
        var ground = _country.Position + new Vector3(at.X, 0, at.Y);
        return _country.Foot(ground) + Vector3.Up * over;
    }

    /// <summary>The best place to watch a moment from, or nothing if it cannot be watched.</summary>
    internal WildlifeHide.Place? Find(LandMoment moment, float room, Vector3? last)
    {
        var first = Path(moment.Who[0]);
        return _hide.Find(first, moment.Who.Length > 1 ? Path(moment.Who[1]) : first, moment.Length, _screens, room, last);

        Vector3[] Path(LandActor actor) => [.. Enumerable.Range(0, Looks).Select(look => Body(actor, moment.From + moment.Length * look / (Looks - 1)))];
    }

    private bool Open(Vector3 eye, Vector3 body)
    {
        for (var part = 1; part < Parts; part++)
        {
            var point = eye.Lerp(body, part / (float)Parts);
            if (_country.Foot(point).Y + (part < Parts - 1 ? OverGround : 0) > point.Y) return false;
        }
        return true;
    }
}
