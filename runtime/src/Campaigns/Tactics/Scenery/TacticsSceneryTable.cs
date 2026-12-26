using System.Text.Json;
using System.Text.Json.Serialization;
using System.Text.RegularExpressions;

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
        foreach (var (tiles, row) in _rows) if (tiles.IsMatch(name)) return row;
        return null;
    }

    private void Know(string[] tiles, object row)
    {
        if (tiles.Length > 0) _rows.Add((new(string.Join('|', tiles), RegexOptions.IgnoreCase | RegexOptions.CultureInvariant), row));
    }
}
