using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Tactics.Country;
using OpenNV.Runtime.Campaigns.Tactics.Play;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Screens;

/// <summary>The small map of a mission: the walls bright and everything else that stands about dark, seen from where the game is painted.</summary>
internal sealed class TacticsChart
{
    /// <summary>How many times smaller than the painted world it is.</summary>
    private const float Smaller = 7.7f;
    /// <summary>The same for open land, of which there is much more.</summary>
    private const float SmallerAfield = Smaller * 5;
    private const int Channels = 4;
    private static readonly byte[] Wall = [40, 228, 40, 255], Thing = [0, 96, 0, 255];

    private readonly TacticsPoint _from, _size;
    private readonly float _across, _along;
    private readonly int _wide, _tall;
    private readonly byte[] _dots;

    internal Image Picture() => Image.CreateFromData(_wide, _tall, false, Image.Format.Rgba8, _dots);

    /// <param name="from">From where to where there is something to show.</param>
    private TacticsChart(TacticsPoint from, TacticsPoint to, float smaller)
    {
        (_from, _size, _across, _along) = (from, to - from, TacticsCamera.Across / smaller, TacticsCamera.Along / smaller);
        (_wide, _tall) = ((int)((_size.X + _size.Z) * _across) + 1, (int)((_size.X + _size.Z) * _along) + 1);
        _dots = new byte[_wide * _tall * Channels];
    }

    /// <summary>This takes a moment and can be done away from the main thread.</summary>
    internal static TacticsChart Of(TacticsMap map)
    {
        var chart = new TacticsChart(default, map.Size, Smaller);
        chart.Draw(map, default);
        return chart;
    }

    /// <summary>A stretch of open land with its roads and all that stands in its towns. This takes longer.</summary>
    internal static TacticsChart Of(TacticsCountryside land)
    {
        var ground = land.Ground;
        var corners = new Vector2[] { new(0, 0), new(ground.Width, 0), new(0, ground.Height), new(ground.Width, ground.Height) }.Select(corner => Spot(corner)).ToArray();
        var chart = new TacticsChart(new((int)corners.Min(spot => spot.X), 0, (int)corners.Min(spot => spot.Z)), new((int)corners.Max(spot => spot.X), 0, (int)corners.Max(spot => spot.Z)), SmallerAfield);
        // A road is as wide as a car or two, and so is a cell.
        for (var cell = 0; cell < ground.Road.Length; cell++)
            if (ground.Road[cell] < .8f) chart.Dot(Spot(new(cell % ground.Width, cell / ground.Width)), Thing);
        foreach (var town in land.Towns) chart.Draw(town.Setup.Mission.File.Map, town.Shift);
        return chart;

        static TacticsSpot Spot(Vector2 at)
        {
            var place = ClassicCountryTerrain.Ground(at);
            return new Vector3(place.X, 0, place.Y).Units();
        }
    }

    /// <param name="shift">Where on the chart the map's own beginning lies.</param>
    private void Draw(TacticsMap map, TacticsPoint shift)
    {
        // Walls stand out from the things that lie at their feet.
        foreach (var kind in new[] { TacticsTileKind.Object, TacticsTileKind.Wall })
            foreach (var placed in map.Placements.Where(placed => map.Shapes[placed.Tile].Kind == kind && (placed.Traits & (TacticsTraits.Nothing | TacticsTraits.Invisible)) == 0))
                Stamp(placed, shift, kind == TacticsTileKind.Wall ? Wall : Thing);
    }

    /// <summary>Where a spot of the mission lies on it.</summary>
    internal Vector2 At(TacticsSpot spot) => new((spot.X - _from.X - (spot.Z - _from.Z) + _size.Z) * _across, (_size.X + _size.Z - (spot.X - _from.X) - (spot.Z - _from.Z)) * _along);

    /// <summary>The spot at the height of nothing that lies there.</summary>
    internal TacticsSpot SpotAt(Vector2 dot)
    {
        var (difference, sum) = (dot.X / _across - _size.Z, _size.X + _size.Z - dot.Y / _along);
        return new(_from.X + (sum + difference) / 2, 0, _from.Z + (sum - difference) / 2);
    }

    private void Stamp(TacticsPlacement placed, TacticsPoint shift, byte[] colour)
    {
        for (var x = placed.From.X; x < placed.To.X; x++)
            for (var z = placed.From.Z; z < placed.To.Z; z++) Dot(new(x + shift.X + .5f, 0, z + shift.Z + .5f), colour);
    }

    private void Dot(TacticsSpot spot, byte[] colour)
    {
        var at = At(spot);
        var dot = ((int)at.Y * _wide + (int)at.X) * Channels;
        if (dot >= 0 && dot < _dots.Length) colour.CopyTo(_dots, dot);
    }
}
