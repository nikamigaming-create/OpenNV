using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.Presentation.Rendering;

namespace OpenNV.Runtime.Campaigns.NewVegas.Opening;

internal partial class RuntimeNativeOpeningStageDriver
{
    /// <summary>What is left of radiation once the player's own resistance has kept some of it off.</summary>
    internal float RadiationFelt(float amount) =>
        amount * (1 - Math.Clamp(_playerSkills.Value(20), 0, FalloutGameSettingFloats.Read(_pluginStack, "fPlayerMaxResistance")) / 100f);

    /// <summary>A mouthful from a tap, a pump or a fountain.</summary>
    internal void Drink(FalloutFormKey spring)
    {
        if (FalloutWaterDrink.From(_pluginStack, spring) is not { } from || Vitals.HitPoints <= 0) return;
        if (FalloutWaterDrink.Of(_pluginStack, from.Water).Effect is { } effect)
        {
            var result = _ingestibles.PrepareActorEffect(effect).Commit();
            GD.Print($"OPENNV_DRINK spring={spring} water={from.Water} effect={effect} healthBefore={result.HealthBefore:R} healthAfter={result.HealthAfter:R} rads={Vitals.RadiationRads:R}");
        }
        if (from.Sound is not { } heard) return;
        // A drink without its sound is still a drink.
        try
        {
            var sound = NativeOwnedSoundPlayback.CreateMenu(FalloutSoundRecordReader.Read(_pluginStack, heard), _pluginStack, RuntimeLiveContentSource.Current!, _ingestibleSoundRandom);
            AddChild(sound);
            sound.Finished += sound.QueueFree;
            sound.Play();
        }
        catch (Exception error) when (error is InvalidDataException or NotSupportedException or IOException)
        {
            GD.PushError($"OPENNV_DRINK_SOUND_UNBOUND sound={heard} {error.Message}");
        }
    }
}
