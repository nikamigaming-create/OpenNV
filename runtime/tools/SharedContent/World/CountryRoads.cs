using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Tactics.Content;
using OpenNV.Runtime.Campaigns.Tactics.Country;
using OpenNV.Runtime.SharedContent;

namespace OpenNV.Runtime.Tools.SharedContent;

/// <summary>The roads of the whole land as far as they lie in one piece of it, and every spot where one goes in or out.</summary>
internal sealed class CountryRoads
{
    private readonly string _game;
    private readonly TacticsCountryside _side;
    private readonly List<WorldRoad> _roads = [];
    private readonly List<WorldPassage> _passages = [];

    internal WorldRoad[] Roads => [.. _roads];
    internal WorldPassage[] Passages => [.. _passages];

    internal CountryRoads(string game, TacticsCountryside side, TacticsRoads roads)
    {
        (_game, _side) = (game, side);
        var places = roads.Country.Places;
        foreach (var town in side.Towns) Enter(town.District);
        foreach (var (district, place) in side.Doors) _passages.Add(Passage(WorldPassageKind.Door, place.At, -place.Opens, Mission(district)));
        foreach (var link in roads.Links) Lay(link.Course, Mission(places[link.A]), Mission(places[link.B]), null);
        foreach (var way in roads.WaysOut) Lay(way.Course, Mission(places[way.From]), null, way.Name);
    }

    private string Mission(TacticsDistrict place) => SharedIdentity.Mission(_game, place.Node.File);

    private void Enter(TacticsDistrict town)
    {
        foreach (var (door, number) in town.Doors.Select((door, number) => (door, number)))
        {
            var outward = TacticsProvince.ToScene(town.Outward(number));
            _passages.Add(Passage(WorldPassageKind.Town, _side.Ground.Dot(door), new(-outward.X, -outward.Y), Mission(town)));
        }
    }

    /// <param name="from">The place it comes from, by which one leaves where it comes in.</param>
    /// <param name="to">The place it goes to. None at the end of the whole land.</param>
    private void Lay(System.Numerics.Vector2[] course, string from, string? to, string? name)
    {
        var way = Array.ConvertAll(course, _side.Ground.Dot);
        List<Vector2> piece = [];
        for (var step = 1; step < way.Length; step++)
        {
            var (start, end) = (way[step - 1], way[step]);
            if (Inside(start, end) is not var (first, last)) continue;
            if (first > 0) _passages.Add(Out(start.Lerp(end, first), start - end, from, null));
            if (piece.Count == 0) piece.Add(start.Lerp(end, first));
            piece.Add(start.Lerp(end, last));
            if (last == 1) continue;
            _passages.Add(Out(piece[^1], end - start, to, name));
            Finish();
        }
        Finish();

        void Finish()
        {
            if (piece.Count > 1) _roads.Add(new([.. piece.Select(at => at.Row())]));
            piece.Clear();
        }
    }

    /// <summary>The shares of a straight line between which it lies in the land. (Liang and Barsky, 1984)</summary>
    private (float First, float Last)? Inside(Vector2 start, Vector2 end)
    {
        var along = end - start;
        float first = 0, last = 1;
        foreach (var (speed, room) in new[] { (-along.X, start.X), (along.X, _side.Ground.Width - 1 - start.X), (-along.Y, start.Y), (along.Y, _side.Ground.Height - 1 - start.Y) })
        {
            if (speed == 0 && room < 0) return null;
            if (speed < 0) first = Math.Max(first, room / speed);
            if (speed > 0) last = Math.Min(last, room / speed);
        }
        return first < last ? (first, last) : null;
    }

    private WorldPassage Out(Vector2 at, Vector2 ahead, string? mission, string? name) =>
        Passage(WorldPassageKind.Out, at, (ClassicCountryTerrain.Ground(ahead) - ClassicCountryTerrain.Ground(Vector2.Zero)).Normalized(), mission, name);

    private WorldPassage Passage(WorldPassageKind kind, Vector2 at, Vector2 ahead, string? mission, string? name = null)
    {
        var ground = ClassicCountryTerrain.Ground(at);
        return new(kind, at.Row(), [ground.X, _side.Ground.HeightOn(ground), ground.Y], ahead.Row(), mission, name);
    }
}
