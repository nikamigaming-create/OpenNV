using OpenNV.Runtime.SceneGraph;
using Godot;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>The air and light over the open land, the same as over the towns that lie in it.</summary>
internal static class ClassicCountrySky
{
    internal static Godot.Environment Air()
    {
        var air = Clear();
        Haze(air);
        return air;
    }
    private static Godot.Environment Clear() => NativeHold.Keep(new Godot.Environment()
    {
        BackgroundMode = Godot.Environment.BGMode.Sky,
        Sky = ClassicHorizon.Sky(),
        AmbientLightSource = Godot.Environment.AmbientSource.Color,
        // The sunlit ground throws warm light back into every shade.
        AmbientLightColor = new Color("cfccc6"),
        AmbientLightEnergy = .98f,
        TonemapMode = Godot.Environment.ToneMapper.Filmic,
        TonemapExposure = 1.14f,
        TonemapWhite = 3.25f,
        GlowEnabled = true,
        GlowIntensity = .17f,
        GlowBloom = .02f,
        GlowHdrThreshold = 1.2f,
        SsaoEnabled = true,
        SsaoIntensity = 2,
        // The desert is dry and pale; red and orange things must not glow in it.
        AdjustmentEnabled = true,
        AdjustmentSaturation = .84f,
        AdjustmentContrast = 1.03f,
    });

    /// <summary>Dust in the air between here and the far hills.</summary>
    internal static void Haze(Godot.Environment air)
    {
        air.SetMeta("classic_country_haze", true);
        air.FogEnabled = true;
        air.FogMode = Godot.Environment.FogModeEnum.Depth;
        air.FogDepthBegin = 60;
        air.FogDepthEnd = 5200;
        air.FogDepthCurve = .62f;
        air.FogDensity = .82f;
        air.FogLightColor = new Color(.60f, .50f, .41f);
        air.FogAerialPerspective = .35f;
        air.FogSkyAffect = 0;
        air.FogSunScatter = .12f;
        air.VolumetricFogEnabled = false;
    }

    /// <summary>Mean density along a sightline to the ground through a layer of settled dust.</summary>
    internal static void AboveGround(Godot.Environment? air, float clearance)
    {
        if (air is not { FogEnabled: true, FogMode: Godot.Environment.FogModeEnum.Depth }
            || !air.HasMeta("classic_country_haze")) return;
        // Retain the same near-ground visibility on a mountain as on the valley floor.
        float layers = Math.Max(0, clearance - 4) / 460;
        float dust = layers < .001f ? 1 - layers / 2 : (1 - MathF.Exp(-layers)) / layers;
        air.FogDensity = .08f + .74f * dust;
    }

    internal static DirectionalLight3D Sun() => ShadeAll(new()
    {
        RotationDegrees = new(-36, -62, 0),
        LightColor = new Color("ffe9cb"),
        LightEnergy = 1.52f,
        ShadowEnabled = true,
        DirectionalShadowMode = DirectionalLight3D.ShadowMode.Parallel4Splits,
        ShadowBias = .03f,
        ShadowNormalBias = .6f,
        ShadowBlur = 1.3f,
    });

    /// <summary>Shadows reach as far as the land does. Each of the four pictures of them covers five times what the one before does.</summary>
    internal static DirectionalLight3D ShadeAll(DirectionalLight3D sun)
    {
        sun.DirectionalShadowMaxDistance = 6000;
        sun.DirectionalShadowFadeStart = 1;
        sun.DirectionalShadowBlendSplits = true;
        (sun.DirectionalShadowSplit1, sun.DirectionalShadowSplit2, sun.DirectionalShadowSplit3) = (.007f, .035f, .18f);
        return sun;
    }
}
