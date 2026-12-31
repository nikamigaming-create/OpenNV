using System.Text.Json;
using OpenNV.Runtime.Campaigns.Tactics.Content;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Bodies;

/// <summary>Somebody the game knows by name, described by hand from their portrait and from what is said of them.</summary>
/// <param name="Names">The keys of their name in the game's texts. Some have one for each mission they are met in.</param>
/// <param name="Who">Who they are, in our own words.</param>
/// <param name="Descent">As the owned game calls it.</param>
/// <param name="Years">How old their face looks.</param>
/// <param name="Hair">The owned game's name of it. Nothing means a bald head.</param>
/// <param name="HairColor">In six hexadecimal digits.</param>
/// <param name="Also">What they wear besides their clothes.</param>
internal sealed record TacticsKnown(string[] Names, string Who, string Descent, int Years, string? Hair = null, string? HairColor = null, string? Eyes = null, string[]? Beard = null, Dictionary<string, float>? Features = null,
    float Height = 1, float Shoulders = 1, float Waist = 1, string[]? Also = null);

internal sealed record TacticsKnownRows(string Schema, TacticsKnown[] People);

/// <summary>What sets one person apart from all others painted alike.</summary>
/// <param name="Number">Theirs for good, by which they are given a face and a build.</param>
/// <param name="Descents">Those their skin was dyed as.</param>
internal sealed record TacticsWho(int Number, bool Female, string[] Descents, string? HairColor, TacticsKnown? Known);

/// <summary>Finds out who somebody is from what a mission says of them.</summary>
internal sealed class TacticsLikeness
{
    internal const string Path = "config/tactics-people-v1.json";

    private const string Schema = "opennv-tactics-people/v1";
    // The painted skin is that of a white man. Below these shares of its brightness it is somebody else's.
    private const float Dark = .55f, Tanned = .8f;
    // How the hair of all sprites is painted, in the middle, before it is dyed.
    private static readonly TacticsTriple PaintedHair = new(150, 140, 128);

    private readonly Dictionary<string, TacticsKnown> _known = new(StringComparer.OrdinalIgnoreCase);

    internal IReadOnlyCollection<string> Names => _known.Keys;

    private TacticsLikeness(TacticsKnownRows rows)
    {
        foreach (var person in rows.People)
            foreach (var name in person.Names)
                if (!_known.TryAdd(name, person)) throw new InvalidDataException($"{name} is described twice.");
    }

    internal static TacticsLikeness Read(ReadOnlySpan<byte> bytes) => JsonSerializer.Deserialize<TacticsKnownRows>(bytes) is { Schema: Schema } rows
        ? new(rows) : throw new InvalidDataException("The people of Fallout Tactics are absent or unsupported.");

    internal TacticsWho Of(TacticsActor actor)
    {
        var known = actor.Placed.Name is { } name ? _known.GetValueOrDefault(name) : null;
        return new(NumberOf(actor.Placed, known), IsWoman(actor), DescentsOf(actor.Dyes.Skin), HairOf(actor.Dyes.Hair), known);
    }

    // Recruits come without a number of their own, and are the same everywhere. Others are somebody else in every mission.
    private static int NumberOf(TacticsPlaced placed, TacticsKnown? known) =>
        known is not null ? Lasting(known.Names[0]) : placed.Slot != 0 ? placed.Slot : Lasting(placed.File ?? placed.Name ?? "");

    private static bool IsWoman(TacticsActor actor) => actor.Gender switch
    {
        TacticsGender.Female => true,
        TacticsGender.Male => false,
        _ => actor.Placed.Sprite?.Contains("female", StringComparison.OrdinalIgnoreCase) == true,
    };

    private static string[] DescentsOf(TacticsDyed? skin)
    {
        var brightness = skin is null ? 1 : (Dyed(1, skin.Colour.X, skin) + Dyed(1, skin.Colour.Y, skin) + Dyed(1, skin.Colour.Z, skin)) / 3;
        return brightness switch
        {
            < Dark => ["AfricanAmerican"],
            < Tanned => ["Hispanic", "Asian"],
            _ => ["Caucasian", "Hispanic", "Asian"],
        };
    }

    private static string? HairOf(TacticsDyed? hair)
    {
        if (hair is null) return null;
        static byte Whole(float colour) => (byte)Math.Clamp(colour, 0, 255);
        return Convert.ToHexString([Whole(Dyed(PaintedHair.X, hair.Colour.X, hair)), Whole(Dyed(PaintedHair.Y, hair.Colour.Y, hair)), Whole(Dyed(PaintedHair.Z, hair.Colour.Z, hair))]);
    }

    private static float Dyed(float painted, float colour, TacticsDyed dye) => painted * (1 + (colour - 1) * dye.First);

    /// <summary>A number that stays the same for a name, on every computer and in every version.</summary>
    private static int Lasting(string name)
    {
        var number = 2166136261u;
        foreach (var letter in name.ToLowerInvariant()) number = unchecked((number ^ letter) * 16777619u);
        return (int)(number & 0x7fffffff);
    }
}
