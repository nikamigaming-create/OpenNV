using System.Text.Json;
using System.Text.Json.Serialization;
using OpenNV.Runtime.Campaigns.Tactics.Content;

namespace OpenNV.Runtime.Campaigns.Tactics.Bodies;

internal enum TacticsFabric { None, Base, Team }

/// <summary>A removable piece follows the sprite worn now. A change of armour changes that piece too.</summary>
internal sealed record TacticsOutfit(string[] Sprites, TacticsFabric Layer, string? Model = null, bool CoversHair = false, bool CoversBody = false, string? Armour = null)
{
    internal string? Asset => Model is null ? null : $"res://assets/tactics/characters/{Model}.glb";

    internal TacticsDyed? Colour(TacticsDyes dyes) => Layer switch
    {
        TacticsFabric.Team => dyes.Team ?? dyes.Base,
        TacticsFabric.Base => dyes.Base,
        _ => null,
    };
}

internal sealed class TacticsClothing
{
    internal const string Path = "config/tactics-clothing-v1.json";
    private const string Schema = "opennv-tactics-clothing/v1";

    private sealed record ListOfOutfits(string Schema, TacticsOutfit[] Outfits);

    private static readonly JsonSerializerOptions Options = new()
    {
        Converters = { new JsonStringEnumConverter() },
        UnmappedMemberHandling = JsonUnmappedMemberHandling.Disallow,
    };

    private readonly Dictionary<string, TacticsOutfit> _sprites = new(StringComparer.OrdinalIgnoreCase);
    private readonly Dictionary<(string Sprite, string Armour), TacticsOutfit> _worn = [];
    internal IEnumerable<TacticsOutfit> Outfits => _sprites.Values.Concat(_worn.Values).Distinct();

    internal TacticsOutfit? Of(string sprite, string? armour = null)
    {
        var name = TacticsLooks.Plain(sprite);
        return armour is not null && _worn.TryGetValue((name, TacticsLooks.Plain(armour)), out var specific)
            ? specific : _sprites.GetValueOrDefault(name);
    }

    internal static (float Red, float Green, float Blue) Factor(TacticsDyed dye)
    {
        float Tint(float channel)
        {
            var value = 1 + (channel - 1) * dye.First;
            if (!float.IsFinite(value)) throw new InvalidDataException("Nonfinite Tactics garment colour.");
            return Math.Max(0, value);
        }
        return (Tint(dye.Colour.X), Tint(dye.Colour.Y), Tint(dye.Colour.Z));
    }

    internal static TacticsClothing Read(ReadOnlySpan<byte> bytes, TacticsLooks looks)
    {
        if (JsonSerializer.Deserialize<ListOfOutfits>(bytes, Options) is not { Schema: Schema, Outfits: { } rows })
            throw new InvalidDataException("Unsupported Tactics clothing table.");
        var apparel = new TacticsClothing();
        foreach (var row in rows)
        {
            if (!Enum.IsDefined(row.Layer) || row.Sprites is not { Length: > 0 } ||
                row.Model is null && (row.CoversHair || row.CoversBody) ||
                row.Model is { } file && (file.Length == 0 || file.Any(c => c != '_' && !char.IsAsciiLetterOrDigit(c))))
                throw new InvalidDataException("A Tactics outfit has an invalid layer, model or sprite list.");
            foreach (var sprite in row.Sprites)
            {
                var plain = TacticsLooks.Plain(sprite);
                if (looks.Of(sprite) is not TacticsPeopleLook) throw new InvalidDataException($"Unrecognized clothing sprite {sprite}.");
                if (row.Armour is not null)
                {
                    var item = TacticsLooks.Plain(row.Armour);
                    if (!looks.Rows.Armours.Any(armour => armour.Items.Contains(item) && (armour.Male == plain || armour.Female == plain)) ||
                        !apparel._worn.TryAdd((plain, item), row)) throw new InvalidDataException($"Unknown or repeated outfit {sprite} worn with {item}.");
                }
                else if (!apparel._sprites.TryAdd(plain, row)) throw new InvalidDataException($"Repeated clothing sprite {sprite}.");
            }
        }
        return apparel;
    }
}
