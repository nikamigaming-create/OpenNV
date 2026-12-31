using System.Text.Json;
using System.Text.Json.Serialization;
using System.Text.RegularExpressions;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Scenery;

/// <summary>What every tile of Fallout Tactics is in three dimensions, by its name.</summary>
internal sealed class TacticsSceneryTable
{
    internal const string Path = "config/tactics-scenery-v1.json";

    private const string Schema = "opennv-tactics-scenery/v1";

    /// <summary>The answer for tiles that nobody ever sees by themselves.</summary>
    internal static readonly object Hidden = new();

    private static readonly JsonSerializerOptions Words = new() { Converters = { new JsonStringEnumConverter() }, UnmappedMemberHandling = JsonUnmappedMemberHandling.Disallow };

    private readonly List<(Regex Tiles, object Row)> _rows = [];

    internal TacticsSceneryRows Rows { get; }

    private TacticsSceneryTable(TacticsSceneryRows rows)
    {
        Rows = rows;
        Know(rows.Hidden, Hidden);
        if (rows.WallPaint is { } paint) Know(paint.Tiles, paint);
        foreach (var row in rows.Craters ?? []) Know(row.Tiles, row);
        foreach (var row in rows.Power ?? []) Know(row.Tiles, row);
        foreach (var row in rows.Missing) Know(row.Tiles, row);
        foreach (var row in rows.Things) Know(row.Tiles, row);
        foreach (var row in rows.Grounds) Know(row.Tiles, row);
        foreach (var row in rows.Solids) Know(row.Tiles, row);
    }

    internal static TacticsSceneryTable Read(ReadOnlySpan<byte> bytes) => JsonSerializer.Deserialize<TacticsSceneryRows>(bytes, Words) is { Schema: Schema } rows
        ? new(rows) : throw new InvalidDataException("The scenery of Fallout Tactics is absent or unsupported.");

    /// <summary>The row of a tile, <see cref="Hidden"/>, or null when nobody has said what it is.</summary>
    internal object? Of(string tile)
    {
        var name = tile.Replace('\\', '/');
        foreach (var (tiles, row) in _rows)
        {
            if (!tiles.IsMatch(name)) continue;
            if (row is not TacticsSolidRow { Fitted: true } part) return row;
            var stem = System.IO.Path.GetFileNameWithoutExtension(name);
            var quarter = stem[(stem.LastIndexOf('_') + 1)..].ToUpperInvariant() switch
            {
                "SE" => 0,
                "SW" => 1,
                "NW" => 2,
                "NE" => 3,
                _ => throw new InvalidDataException($"Cannot orient {name}."),
            };
            return part with { Quarter = quarter };
        }
        return null;
    }

    internal static object? Surface(TacticsGround site, TacticsPlacement placed, object? row) =>
        row is TacticsSolidRow { Ground: { } mixes } solid && site.AtGrade(placed)
            ? new TacticsGroundRow(solid.Tiles, mixes) : row;

    private void Know(string[] tiles, object row)
    {
        if (tiles.Length > 0) _rows.Add((new(string.Join('|', tiles), RegexOptions.IgnoreCase | RegexOptions.CultureInvariant), row));
    }
}
