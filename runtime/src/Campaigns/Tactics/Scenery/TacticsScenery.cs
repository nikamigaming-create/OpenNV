using Godot;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Scenery;

/// <summary>The scenery of a mission in three dimensions, as far as it can be made away from the main thread.</summary>
internal sealed class TacticsScenery
{
    private readonly HashSet<int> _made = [];
    private readonly List<string> _stuffs;

    internal TacticsLand Land { get; }
    internal TacticsMasonry Masonry { get; }
    internal TacticsStanding Standing { get; } = new();
    /// <summary>The land around the mission. Null for rooms with nothing round them.</summary>
    internal TacticsBeyond? Beyond { get; }
    /// <summary>What closes such rooms above. Null under the open sky.</summary>
    internal TacticsCeiling? Ceiling { get; }
    /// <summary>What walls and built floors are made of, by the numbers their triangles have.</summary>
    internal IReadOnlyList<string> Stuffs => _stuffs;
    internal TacticsSceneryTable Table { get; }
    /// <summary>What stays painted, in words.</summary>
    internal SortedSet<string> Missing { get; } = new(StringComparer.Ordinal);

    /// <param name="lights">Where the mission is lit from.</param>
    internal TacticsScenery(TacticsSceneryTable table, TacticsMap map, TacticsGround ground, IEnumerable<Vector3> lights, IReadOnlyDictionary<int, TacticsTile> tiles, IReadOnlyDictionary<int, TacticsSheetPlace> pictures)
    {
        Table = table;
        var rows = map.Placements.Select(placed => placed.Tile).Distinct().ToDictionary(tile => tile, tile => table.Of(map.Names[tile]));
        _stuffs = [.. rows.Values.OfType<TacticsSolidRow>().SelectMany(row => new[] { row.Face, row.Core ?? row.Face }).Distinct()];
        if (!ground.UnderSky) _stuffs = [.. _stuffs.Union([table.Rows.Rooms.Ceiling, table.Rows.Rooms.Beam])];
        Land = new(table, tiles);
        Masonry = new(map.Size, _stuffs.Select((stuff, number) => (stuff, number)).ToDictionary(pair => pair.stuff, pair => pair.number));
        foreach (var placed in map.Placements)
        {
            if (placed.Traits.HasFlag(TacticsTraits.Invisible) || !tiles.TryGetValue(placed.Tile, out var tile)) continue;
            Take(placed, rows[placed.Tile], tile, pictures[placed.Tile], map.Names[placed.Tile]);
        }
        Land.Build(map.From.Y);
        Masonry.Build();
        foreach (var mark in Masonry.Paint.Marks)
            if (!Masonry.Paint.Has(mark.Placed)) Missing.Add($"No wall supports {map.Names[mark.Placed.Tile]} at {mark.Placed.From}");
        Standing.Settle(Land);
        if (!ground.UnderSky)
        {
            Ceiling = new(ground.Highest, _stuffs.IndexOf(table.Rows.Rooms.Ceiling), _stuffs.IndexOf(table.Rows.Rooms.Beam), lights);
            return;
        }
        if (Edge() is not { } edge) return;
        Beyond = new(edge);
        Standing.GrowBeyond(Beyond, Around(edge));
    }

    /// <summary>Whether a tile is part of this scenery, so that its picture is not shown.</summary>
    internal bool Has(TacticsPlacement placed) => _made.Contains(placed.Tile) || Masonry.Paint.Has(placed);

    private void Take(TacticsPlacement placed, object? row, TacticsTile tile, TacticsSheetPlace picture, string name)
    {
        switch (row)
        {
            case TacticsGroundRow open:
                Land.Add(placed, open);
                if (open.Growth is { } growth) Standing.Grow(placed, growth);
                break;
            case TacticsSolidRow solid: Masonry.Add(placed, solid, tile, picture); break;
            case TacticsWallPaintRow: Masonry.Paint.Add(placed, picture); return;
            case TacticsThingRow thing: Standing.Add(placed, name, thing); break;
            case TacticsMissingRow missing:
                Missing.Add(missing.What);
                return;
            case null:
                Missing.Add($"nobody has said what {name} is");
                return;
        }
        _made.Add(placed.Tile);
    }

    /// <summary>The corners of the land along the edge of the mission, once round it.</summary>
    private (Vector3 Place, TacticsSoil Soil)[]? Edge() => Land.Bounds is { } bounds ? [.. Around(bounds).Select(corner => Land.Nearest(corner.X, corner.Y, bounds))] : null;

    private static IEnumerable<Vector2I> Around(Rect2I bounds)
    {
        var (least, most) = (bounds.Position, bounds.End);
        for (var x = least.X; x < most.X; x++) yield return new(x, least.Y);
        for (var z = least.Y; z < most.Y; z++) yield return new(most.X, z);
        for (var x = most.X; x > least.X; x--) yield return new(x, most.Y);
        for (var z = most.Y; z > least.Y; z--) yield return new(least.X, z);
    }

    private static Aabb Around((Vector3 Place, TacticsSoil Soil)[] edge)
    {
        var box = new Aabb(edge[0].Place, Vector3.Zero);
        foreach (var (place, _) in edge) box = box.Expand(place);
        return box;
    }
}
