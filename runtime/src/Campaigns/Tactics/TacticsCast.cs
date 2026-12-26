using System.Text.Json;
using OpenNV.Runtime.Campaigns.Classic.Native;

namespace OpenNV.Runtime.Campaigns.Tactics;

/// <summary>Everybody painted with one of these sprites wears one of these outfits.</summary>
/// <param name="Cast">Whose faces they have: raiders, ghouls or old people. Null for grown people of all kinds.</param>
internal sealed record TacticsDressed(string[] Sprites, bool Female, string[] Outfits, string? Helmet = null, string? Cast = null, float ShoulderWidth = 1, float WaistWidth = 1, float Scale = 1)
{
    internal ClassicHumanBinding Binding => new(Sprites, Female, Outfits[0], FaceDonor: 0, Remaining: "colours of hair and skin", ShoulderWidth: ShoulderWidth, WaistWidth: WaistWidth,
        Helmet: Helmet, VaryResidents: true, Cast: Cast, Outfits: Outfits, Scale: Scale);
}

/// <summary>Everything painted with one of these sprites is that creature of the owned game.</summary>
/// <param name="Folder">Where its skeleton, its models and its clips lie.</param>
/// <param name="Clips">What it moves by: Idle, Walk, Run, Attack and Hit. Those it lacks are left out.</param>
/// <param name="Metres">How tall it stands.</param>
internal sealed record TacticsBeast(string[] Sprites, string Folder, string[] Models, Dictionary<string, string> Clips, float Metres);

/// <summary>Everything painted with this sprite is that model of ours, which does not move.</summary>
internal sealed record TacticsModelled(string Sprite, string Model);

/// <summary>What some weapons look like in the hand.</summary>
/// <param name="Weapons">The names the game's texts know them by.</param>
/// <param name="Family">The kind of weapon that looks like this when it has no row of its own.</param>
/// <param name="Hold">How it is held. In the palm it lies as At and Size say.</param>
internal sealed record TacticsWeaponLook(string[] Weapons, string Model, string Hold, string? Family = null, float[]? At = null, float Size = 1, bool Covers = false);

/// <summary>The owned clips by which something is held.</summary>
internal sealed record TacticsHold(string Aim, string? Grip = null);

/// <summary>Which of the painted people and things have a solid body. All others are still shown by their pictures.</summary>
internal sealed record TacticsCast(string Schema, TacticsDressed[] People, TacticsBeast[] Beasts, TacticsModelled[] Things, TacticsWeaponLook[] Arms, Dictionary<string, TacticsHold> Holds,
    Dictionary<string, ClassicBodyPose> Poses)
{
    private const string Folder = "meshes/characters/_male/";

    internal static TacticsCast Read()
    {
        var cast = JsonSerializer.Deserialize<TacticsCast>(Godot.FileAccess.GetFileAsString("res://config/tactics-cast-v1.json"));
        return cast is { Schema: "opennv-tactics-cast/v1" } ? cast : throw new InvalidDataException("The cast of Fallout Tactics is absent or unsupported.");
    }

    /// <summary>How somebody holds a weapon. Null when they have no weapon, or one that nobody has modelled.</summary>
    internal ClassicHeldItem? Held(string weapon, string family)
    {
        var look = Arms.FirstOrDefault(row => row.Weapons.Contains(weapon, StringComparer.OrdinalIgnoreCase)) ?? Arms.FirstOrDefault(row => family.Equals(row.Family, StringComparison.OrdinalIgnoreCase));
        if (look is null) return null;
        if (!Holds.TryGetValue(look.Hold, out var hold)) return new(0, 0, look.Model, null, "Bip01 R Hand", At: look.At, Size: look.Size, Covers: look.Covers);
        return new(0, 0, look.Model, Folder + hold.Aim, "Weapon", hold.Grip is null ? null : Folder + hold.Grip);
    }
}
