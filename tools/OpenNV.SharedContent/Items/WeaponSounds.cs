using OpenNV.Runtime.Campaigns.Classic;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.SharedContent;

namespace OpenNV.SharedContent.Items;

/// <summary>
/// The original names a weapon's sounds by letters: W, what happens, the letter of the weapon, the way of attacking, and what was struck.
/// </summary>
internal sealed class WeaponSounds(ClassicMapCatalog catalog)
{
    private const string Folder = "sound/sfx/", Ending = ".acm", Kinds = "raofh";
    private const int LengthOfName = 8, KindAt = 1, WeaponAt = 2, AttackAt = 3, StruckAt = 4;

    private readonly string[] _names = [.. catalog.EffectiveLogicalPaths(Folder, Ending)
        .Select(path => Path.GetFileNameWithoutExtension(path).ToLowerInvariant()).Where(IsOfAWeapon).Distinct().Order(StringComparer.Ordinal)];

    internal string[] Of(ClassicWeaponDefinition weapon) => [.. _names.Where(name => name[WeaponAt] == char.ToLowerInvariant((char)weapon.Sound))];

    internal ItemSounds Write(SharedArrays samples) => new([.. _names.Select(name => Describe(name, samples))]);

    private static bool IsOfAWeapon(string name) =>
        name.Length == LengthOfName && name[0] == 'w' && Kinds.Contains(name[KindAt]) && name[AttackAt] is '1' or '2' && name[^1] == '1';

    private ItemSound Describe(string name, SharedArrays samples)
    {
        var sound = new ClassicAcmDecoder(catalog.Read(Folder + name + Ending, out _));
        var struck = name[StruckAt] == 'x' ? null : name[StruckAt].ToString();
        return new(name, (WeaponSoundKind)Kinds.IndexOf(name[KindAt]), name[AttackAt] - '0', sound.Header.SampleRate, sound.Header.Channels,
            samples.Add<short>(Decode(sound)), struck);
    }

    private static short[] Decode(ClassicAcmDecoder sound)
    {
        var samples = new short[sound.Header.Samples];
        var filled = 0;
        for (var count = sound.Read(samples); count != 0; count = sound.Read(samples.AsSpan(filled))) filled += count;
        return samples;
    }
}
