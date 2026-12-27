using Godot;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Scenery;

/// <summary>Sections of a powered barrier. A mission can put them by a
/// fence or stack several across a doorway. Their light has no collision.</summary>
internal sealed class TacticsPowerLines
{
    internal readonly record struct Band(Vector3 Colour, float Strength);
    private readonly Dictionary<int, Band[]> _profiles = [];
    internal Dictionary<(int X, int Z), TacticsFabric> Parts { get; } = [];
    internal int Sections { get; private set; }

    // Three equally spaced strands per course. Their axes and radii stay
    // continuous across sections of different lengths and sprite crops.
    private const int Sides = 16;
    private const float Across = .8f, Radius = .39f;

    internal static Band[] Profile(TacticsTile tile, bool alongZ)
    {
        var s = tile.Shape;
        if ((alongZ ? s.Size.X : s.Size.Z) != 1 || s.Size.Y != 3 || Math.Min(s.Size.X, s.Size.Z) != 1)
            throw new InvalidDataException("An electrical discharge has an unknown section.");
        var picture = tile.Picture;
        var colour = new Vector3[3];
        var weight = new float[3];
        var peak = new float[3];
        var average = new float[3];
        for (var y = 0; y < picture.Height; y++)
            for (var x = 0; x < picture.Width; x++)
            {
                var i = (y * picture.Width + x) * 4;
                var dot = picture.Rgba;
                if (dot[i + 3] == 0) continue;
                var alpha = dot[i + 3] / 255f;
                // Invert the isometric camera on the vertical plane through
                // the wires. An alpha cutoff would lose two entire strands.
                var along = (x + .5f - s.Left) / TacticsCamera.Across * (alongZ ? -1 : 1) + Across;
                var up = (s.Top - y - .5f - (along + Across) * TacticsCamera.Along) / TacticsCamera.Up;
                var band = (int)MathF.Round(up) - 1;
                if (band < 0 || band >= 3) continue;
                colour[band] += new Vector3(dot[i], dot[i + 1], dot[i + 2]) * (alpha / 255);
                weight[band] += alpha;
                peak[band] = Math.Max(peak[band], alpha);
                average[band] += alpha * up;
            }
        Band[] values = new Band[3];
        for (var i = 0; i < values.Length; i++)
        {
            if (weight[i] <= 0 || Math.Abs(average[i] / weight[i] - (i + 1)) > .24f)
                throw new InvalidDataException("Cannot resolve the electrical strands from the painted section.");
            values[i] = new(colour[i] / weight[i], peak[i]);
        }
        return values;
    }

    internal void Add(TacticsPlacement placed, TacticsPowerRow row, TacticsTile tile)
    {
        if (placed.To - placed.From != tile.Shape.Size)
            throw new InvalidDataException("An electrical section differs from its recorded size.");
        if (!_profiles.TryGetValue(placed.Tile, out var bands))
            _profiles.Add(placed.Tile, bands = Profile(tile, row.AlongZ));
        var key = (placed.From.X / 128, placed.From.Z / 128);
        if (!Parts.TryGetValue(key, out var fabric)) Parts.Add(key, fabric = new());
        var length = row.AlongZ ? tile.Shape.Size.Z : tile.Shape.Size.X;
        for (var strand = 0; strand < bands.Length; strand++)
        {
            var band = bands[strand];
            int Ring(int side, float along)
            {
                float angle = side * Mathf.Tau / Sides;
                float up = Mathf.Cos(angle), over = Mathf.Sin(angle);
                float x = Across + over * Radius, y = strand + 1 + up * Radius;
                var place = TacticsWorldShape.Metres(placed.From.X + (row.AlongZ ? x : along), placed.From.Y + y,
                    placed.From.Z + (row.AlongZ ? along : x));
                var normal = row.AlongZ ? new Vector3(over, up, 0) : new Vector3(0, up, -over);
                return fabric.Light(place, normal, band.Colour, band.Strength);
            }
            var first = (A: Ring(0, 0), B: Ring(0, length));
            var last = first;
            for (var side = 1; side <= Sides; side++)
            {
                var next = side == Sides ? first : (A: Ring(side, 0), B: Ring(side, length));
                if (!row.AlongZ) fabric.Square(last.A, next.A, next.B, last.B);
                else fabric.Square(last.A, last.B, next.B, next.A);
                last = next;
            }
        }
        Sections++;
    }
}
