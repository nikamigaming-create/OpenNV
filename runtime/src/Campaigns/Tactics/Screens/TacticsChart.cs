using Godot;
using OpenNV.Runtime.Campaigns.Tactics.Play;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Screens;

/// <summary>The small map of a mission: the walls bright and everything else that stands about dark, seen from where the game is painted.</summary>
internal sealed class TacticsChart
{
    /// <summary>How many times smaller than the painted world it is.</summary>
    private const float Smaller = 7.7f;
    private const float Across = TacticsCamera.Across / Smaller, Along = TacticsCamera.Along / Smaller;
    private const int Channels = 4;
    private static readonly byte[] Wall = [40, 228, 40, 255], Thing = [0, 96, 0, 255];

    private readonly TacticsPoint _size;
    private readonly int _wide, _tall;
    private readonly byte[] _dots;

    internal Image Picture() => Image.CreateFromData(_wide, _tall, false, Image.Format.Rgba8, _dots);

    /// <summary>This takes a moment and can be done away from the main thread.</summary>
    internal TacticsChart(TacticsMap map)
    {
        _size = map.Size;
        (_wide, _tall) = ((int)((_size.X + _size.Z) * Across) + 1, (int)((_size.X + _size.Z) * Along) + 1);
        _dots = new byte[_wide * _tall * Channels];
        // Walls stand out from the things that lie at their feet.
        foreach (var kind in new[] { TacticsTileKind.Object, TacticsTileKind.Wall })
            foreach (var placed in map.Placements.Where(placed => map.Shapes[placed.Tile].Kind == kind && (placed.Traits & (TacticsTraits.Nothing | TacticsTraits.Invisible)) == 0))
                Stamp(placed, kind == TacticsTileKind.Wall ? Wall : Thing);
    }

    /// <summary>Where a spot of the mission lies on it.</summary>
    internal Vector2 At(TacticsSpot spot) => new((spot.X - spot.Z + _size.Z) * Across, (_size.X + _size.Z - spot.X - spot.Z) * Along);

    /// <summary>The spot at the height of nothing that lies there.</summary>
    internal TacticsSpot SpotAt(Vector2 dot)
    {
        var (difference, sum) = (dot.X / Across - _size.Z, _size.X + _size.Z - dot.Y / Along);
        return new((sum + difference) / 2, 0, (sum - difference) / 2);
    }

    private void Stamp(TacticsPlacement placed, byte[] colour)
    {
        for (var x = placed.From.X; x < placed.To.X; x++)
            for (var z = placed.From.Z; z < placed.To.Z; z++)
            {
                var at = At(new(x + .5f, 0, z + .5f));
                var dot = ((int)at.Y * _wide + (int)at.X) * Channels;
                if (dot >= 0 && dot < _dots.Length) colour.CopyTo(_dots, dot);
            }
    }
}
