using System.Text.Json;
using OpenNV.Runtime.Campaigns.Classic.Native;

namespace OpenNV.Runtime.Campaigns.Tactics;

/// <summary>Everybody painted with this sprite wears that outfit.</summary>
internal sealed record TacticsPerson(string Sprite, bool Female, string Outfit)
{
    internal ClassicHumanBinding Binding => new([Sprite], Female, Outfit, FaceDonor: 0, Remaining: "colours of hair and skin, held weapon");
}

/// <summary>Everything painted with this sprite is that model of ours.</summary>
internal sealed record TacticsThing(string Sprite, string Model);

/// <summary>Which of the painted people and things have a solid body. All others are still shown by their pictures.</summary>
internal sealed record TacticsCast(string Schema, TacticsPerson[] People, TacticsThing[] Things)
{
    internal static TacticsCast Read()
    {
        var cast = JsonSerializer.Deserialize<TacticsCast>(Godot.FileAccess.GetFileAsString("res://config/tactics-cast-v1.json"));
        return cast is { Schema: "opennv-tactics-cast/v1" } ? cast : throw new InvalidDataException("The cast of Fallout Tactics is absent or unsupported.");
    }
}
