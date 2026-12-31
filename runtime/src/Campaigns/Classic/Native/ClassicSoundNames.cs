namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>File names the classic games derive from a body, a weapon and what happened to them.</summary>
internal static class ClassicSoundNames
{
    private const int Punch = 16, Kick = 17, FallBack = 20, FallFront = 21;
    private const int PassOut = 2, Die = 3, Contact = 4;
    private const int Hit = 4;

    internal static string Character(ClassicPlayerSession player, int handle, int animation, int effect)
    {
        string name;
        if (handle == int.MaxValue)
        {
            var art = ClassicPlayerAnimation.SourceArt(path => player.Catalog.Read(path, out _), player.Choice.Character.Female, player.Choice.Campaign, player.Inventory);
            name = ClassicArtCache.ResolveCritter(path => player.Catalog.Read(path, out _), 0x01000000u | (uint)art.Index | ((uint)animation << 16), 0).Path;
        }
        else
        {
            var source = player.Level.Objects.TopLevelObjects.Single(row => row.Serial == handle - 1);
            name = ClassicArtCache.ResolveCritter(path => player.Catalog.Read(path, out _), (source.Fid & ~0x00ff0000u) | ((uint)animation << 16), 0).Path;
        }
        var file = Path.GetFileNameWithoutExtension(name).ToUpperInvariant();
        char? kind = animation is FallBack or FallFront ? effect switch { PassOut => 'Y', Die => 'Z', _ => null }
            : animation is Punch or Kick && effect == Contact ? 'Z' : null;
        return kind is { } letter ? file[..^2] + letter + file[^1] : file;
    }

    internal static string Weapon(ClassicPlayerSession player, int effect, int weaponPid, int mode, int? targetPid)
    {
        const string effects = "RAOFH";
        var weapon = player.Inventory.Definition(weaponPid).Weapon ?? throw new InvalidDataException("A weapon sound names an item that is not a weapon.");
        if (effect < 0 || effect >= effects.Length) throw new InvalidDataException("A script asks for an unknown weapon sound.");
        var use = effects[effect] is 'R' or 'O' || mode is 0 or 2 or 4 or 5 ? 1 : 2;
        var struck = effect != Hit || targetPid is null || weapon.DamageType is 3 or 5 or 6 ? 'X'
            : targetPid >> 24 == 1 ? 'F' : throw new NotSupportedException("A weapon sound needs the material of the object it hit.");
        return $"W{effects[effect]}{(char)weapon.Sound}{use}{struck}XX1";
    }
}
