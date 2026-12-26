using Godot;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics;

/// <summary>The triangles of one piece of the world that share a sheet.</summary>
internal sealed class TacticsSurface
{
    internal List<Vector3> Corners { get; } = [];
    internal List<Vector3> Normals { get; } = [];
    internal List<Vector2> Dots { get; } = [];
    /// <summary>For upright cards: how far each corner lies beside and above the place the card stands on.</summary>
    internal List<Vector2> Reach { get; } = [];
}

/// <summary>
/// Turns the scenery of a mission into solid shapes. The game paints every tile from one fixed direction, so its picture is laid back
/// on the sides of its box that the painter saw. The far sides, which nobody ever painted, repeat the near ones.
/// </summary>
internal sealed class TacticsWorldShape
{
    // Pieces of 32 metres: small enough to leave out what is not in view, large enough to be few.
    private const int PieceSide = 128;
    // Below this share of its box a thing is a tree or a bush rather than a crate, and its picture on a box would look like neither.
    private const float FillOfBox = .92f;

    internal readonly record struct Piece(int X, int Z, int Sheet, bool Upright);

    internal Dictionary<Piece, TacticsSurface> Surfaces { get; } = [];
    internal Dictionary<(int X, int Z), List<Vector3>> Solids { get; } = [];
    internal List<Aabb> Ladders { get; } = [];

    internal TacticsWorldShape(TacticsMap map, TacticsGround ground, IReadOnlyDictionary<int, TacticsTile> tiles, IReadOnlyDictionary<int, TacticsSheetPlace> places)
    {
        var upright = tiles.Where(row => row.Value.Shape.Kind == TacticsTileKind.Object && Fill(row.Value) < FillOfBox).Select(row => row.Key).ToHashSet();
        foreach (var placed in map.Placements)
        {
            if (!placed.Traits.HasFlag(TacticsTraits.Ethereal)) AddSolid(placed);
            if (placed.Traits.HasFlag(TacticsTraits.Climbable)) Ladders.Add(Box(placed));
            if (placed.Traits.HasFlag(TacticsTraits.Invisible) || !places.TryGetValue(placed.Tile, out var place)) continue;
            var stands = upright.Contains(placed.Tile);
            var surface = SurfaceAt(placed, place.Sheet, stands);
            if (stands) AddCard(surface, placed, place);
            else AddBox(surface, placed, place);
        }
        foreach (var bank in ground.Banks()) AddBank(bank, places[bank.Floor.Tile]);
    }

    /// <summary>The game's Z axis points the other way than Godot's.</summary>
    internal static Vector3 Metres(float x, float y, float z) => new Vector3(x, y, -z) * TacticsPoint.Metres;

    private static Aabb Box(TacticsPlacement placed) =>
        new Aabb(Metres(placed.From.X, placed.From.Y, placed.From.Z), Vector3.Zero).Expand(Metres(placed.To.X, placed.To.Y, placed.To.Z));

    /// <summary>How much of the outline of its box the picture of a tile covers.</summary>
    private static float Fill(TacticsTile tile)
    {
        var (x, y, z) = tile.Shape.Size;
        var outline = 2 * TacticsCamera.Across * TacticsCamera.Along * x * z + TacticsCamera.Across * TacticsCamera.Up * (x + z) * y;
        var painted = 0;
        for (var dot = 3; dot < tile.Picture.Rgba.Length; dot += 4) if (tile.Picture.Rgba[dot] >= 128) painted++;
        return painted / outline;
    }

    private void AddSolid(TacticsPlacement placed)
    {
        var solid = SolidAt(placed);
        foreach (var side in Sides(placed.From, placed.To))
            solid.AddRange([Corner(side.A), Corner(side.B), Corner(side.C), Corner(side.A), Corner(side.C), Corner(side.D)]);
    }

    /// <summary>Fills the side of a bank with the picture of the ground on top of it, repeated from the top to the bottom.</summary>
    private void AddBank(TacticsBank bank, TacticsSheetPlace place)
    {
        const int Cell = TacticsGround.Cell;
        var (surface, solid) = (SurfaceAt(bank.Floor, place.Sheet, false), SolidAt(bank.Floor));
        var normal = new Vector3(bank.OutX, 0, -bank.OutZ);
        for (var top = bank.Top; top > bank.Bottom; top -= Cell)
        {
            var height = Math.Min(Cell, top - bank.Bottom);
            Span<(int Along, int Down)> corners = [(0, height), (0, 0), (Cell, 0), (0, height), (Cell, 0), (Cell, height)];
            foreach (var (along, down) in corners)
            {
                var corner = Metres(bank.X + bank.AlongX * along, top - down, bank.Z + bank.AlongZ * along);
                var (right, below) = TacticsCamera.Dot(along, bank.Floor.To.Y - bank.Floor.From.Y, down);
                surface.Corners.Add(corner);
                surface.Normals.Add(normal);
                surface.Dots.Add((place.Corner + new Vector2(right, below)) / TacticsSheets.Side);
                solid.Add(corner);
            }
        }
    }

    private TacticsSurface SurfaceAt(TacticsPlacement placed, int sheet, bool upright)
    {
        var piece = new Piece(placed.From.X / PieceSide, placed.From.Z / PieceSide, sheet, upright);
        if (!Surfaces.TryGetValue(piece, out var surface)) Surfaces[piece] = surface = new();
        return surface;
    }

    private List<Vector3> SolidAt(TacticsPlacement placed)
    {
        var key = (placed.From.X / PieceSide, placed.From.Z / PieceSide);
        if (!Solids.TryGetValue(key, out var solid)) Solids[key] = solid = [];
        return solid;
    }

    internal static void AddBox(TacticsSurface surface, TacticsPlacement placed, TacticsSheetPlace place)
    {
        foreach (var side in Sides(placed.From, placed.To))
        {
            Span<TacticsPoint> corners = [side.A, side.B, side.C, side.A, side.C, side.D];
            foreach (var corner in corners)
            {
                surface.Corners.Add(Corner(corner));
                surface.Normals.Add(side.Normal);
                // The painter saw the sides that lie at From, and the top.
                var seen = corner - placed.From - side.Unseen;
                var (right, down) = TacticsCamera.Dot(seen.X, seen.Y, seen.Z);
                surface.Dots.Add((place.Corner + new Vector2(right, down)) / TacticsSheets.Side);
            }
        }
    }

    private static void AddCard(TacticsSurface surface, TacticsPlacement placed, TacticsSheetPlace place)
    {
        // Along the ground a unit is the root of 72 dots wide when it lies across the view.
        const float DotsAcross = 8.485281f;
        var middle = Metres((placed.From.X + placed.To.X) / 2f, placed.From.Y, (placed.From.Z + placed.To.Z) / 2f);
        // The card stands on the middle of its box. What is painted nearer than that goes into the ground, or the thing would seem to float.
        var size = placed.To - placed.From;
        var (right, down) = TacticsCamera.Dot(size.X / 2f, 0, size.Z / 2f);
        var (foot, picture, bottom) = (place.Corner + new Vector2(right, down), place.Picture, place.Picture.End.Y);
        Span<Vector2> dots = [new(picture.Position.X, bottom), picture.Position, new(picture.End.X, picture.Position.Y), new(picture.Position.X, bottom), new(picture.End.X, picture.Position.Y), picture.End];
        foreach (var dot in dots)
        {
            surface.Corners.Add(middle);
            surface.Normals.Add(Vector3.Up);
            surface.Dots.Add(dot / TacticsSheets.Side);
            surface.Reach.Add(new Vector2((dot.X - foot.X) / DotsAcross, (foot.Y - dot.Y) / TacticsCamera.Up) * TacticsPoint.Metres);
        }
    }

    private static Vector3 Corner(TacticsPoint point) => Metres(point.X, point.Y, point.Z);

    /// <summary>One side of a box. Seen from outside, its corners go round with the clock.</summary>
    /// <param name="Unseen">The way from the side the painter saw to this one across from it.</param>
    private readonly record struct Side(TacticsPoint A, TacticsPoint B, TacticsPoint C, TacticsPoint D, Vector3 Normal, TacticsPoint Unseen);

    private static Side[] Sides(TacticsPoint from, TacticsPoint to)
    {
        var size = to - from;
        TacticsPoint At(int x, int y, int z) => new(x == 0 ? from.X : to.X, y == 0 ? from.Y : to.Y, z == 0 ? from.Z : to.Z);
        return
        [
            new(At(0, 1, 0), At(0, 1, 1), At(1, 1, 1), At(1, 1, 0), Vector3.Up, default),
            new(At(0, 0, 0), At(1, 0, 0), At(1, 0, 1), At(0, 0, 1), Vector3.Down, new(0, -size.Y, 0)),
            new(At(0, 0, 1), At(0, 1, 1), At(0, 1, 0), At(0, 0, 0), Vector3.Left, default),
            new(At(1, 0, 0), At(1, 1, 0), At(1, 1, 1), At(1, 0, 1), Vector3.Right, new(size.X, 0, 0)),
            new(At(0, 0, 0), At(0, 1, 0), At(1, 1, 0), At(1, 0, 0), Vector3.Back, default),
            new(At(1, 0, 1), At(1, 1, 1), At(0, 1, 1), At(0, 0, 1), Vector3.Forward, new(0, 0, size.Z)),
        ];
    }
}
