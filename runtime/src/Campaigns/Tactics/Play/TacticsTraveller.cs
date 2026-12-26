using System.Text.Json;
using System.Text.Json.Serialization;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Play;

/// <summary>A thing on its way from one mission to the next. It gets a new number there.</summary>
/// <param name="Rounds">What it is loaded with.</param>
internal sealed record TacticsLuggage(TacticsGearKind Kind, int Count, int Left, int Mode, TacticsAmmunition? Rounds)
{
    internal static TacticsLuggage Of(TacticsGear gear) => new(gear.Kind, gear.Count, gear.Left, gear.Mode, gear.Loaded?.Ammunition);

    /// <param name="slot">Its number from now on.</param>
    internal TacticsGear Unpack(int slot) => new(slot, Kind)
    {
        Count = Count,
        Left = Left,
        Mode = Mode,
        Loaded = Rounds is { } rounds ? TacticsGearKind.Of(rounds) : null,
    };
}

/// <summary>One of the squad between two missions, with all they own.</summary>
internal sealed record TacticsTraveller(TacticsSheet Sheet, int HitPoints, int Kills, int ActiveHand, IReadOnlyList<TacticsLuggage?> Hands, TacticsLuggage? Armour, TacticsLuggage? Fist, IReadOnlyList<TacticsLuggage> Pack)
{
    /// <summary>What they still have of bad hits. What passes by itself is over by the time they arrive.</summary>
    [JsonInclude]
    internal TacticsInjury Injuries { get; init; }

    internal static TacticsTraveller Of(TacticsSoldier soldier) =>
        new(soldier.Sheet, soldier.HitPoints, soldier.Kills, soldier.ActiveHand, [.. soldier.Hands.Select(Packed)], Packed(soldier.Armour), Packed(soldier.Fist), [.. soldier.Pack.Select(TacticsLuggage.Of)]) { Injuries = soldier.Injuries & ~TacticsInjury.Passing };

    private static TacticsLuggage? Packed(TacticsGear? gear) => gear is null ? null : TacticsLuggage.Of(gear);

    /// <summary>Steps into a mission as one of its people.</summary>
    internal TacticsSoldier Arrive(int slot, TacticsGearReader numbers)
    {
        var soldier = new TacticsSoldier(slot, Sheet)
        {
            HitPoints = HitPoints,
            Kills = Kills,
            Injuries = Injuries,
            ActiveHand = ActiveHand,
            Sentry = TacticsSentry.Defensive,
            Armour = Armour?.Unpack(numbers.NextNumber()),
            Fist = Fist?.Unpack(numbers.NextNumber()),
        };
        for (var hand = 0; hand < soldier.Hands.Length; hand++) soldier.Hands[hand] = Hands[hand]?.Unpack(numbers.NextNumber());
        soldier.Pack.AddRange(Pack.Select(luggage => luggage.Unpack(numbers.NextNumber())));
        return soldier;
    }
}

/// <summary>Writes what somebody can do as the game's own names and their numbers.</summary>
internal sealed class TacticsNumbersWriter : JsonConverter<TacticsAttributes>
{
    public override TacticsAttributes Read(ref Utf8JsonReader reader, Type type, JsonSerializerOptions options) =>
        TacticsAttributes.Of(JsonSerializer.Deserialize<Dictionary<string, int>>(ref reader, options) ?? throw new JsonException("The numbers of somebody are missing."));

    public override void Write(Utf8JsonWriter writer, TacticsAttributes numbers, JsonSerializerOptions options) => JsonSerializer.Serialize(writer, numbers.Values, options);
}
