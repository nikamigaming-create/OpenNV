using Godot;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>The air and light over the open land, the same as over the towns that lie in it.</summary>
internal static class ClassicCountrySky
{
    internal static Godot.Environment Air() { var air = Clear(); Haze(air); return air; }
    private static Godot.Environment Clear() => new()
    {
        BackgroundMode = Godot.Environment.BGMode.Sky,
        Sky = ClassicHorizon.Sky(),
        AmbientLightSource = Godot.Environment.AmbientSource.Color,
        // The sunlit ground throws warm light back into every shade.
        AmbientLightColor = new Color("d2c8bb"),
        AmbientLightEnergy = .86f,
        TonemapMode = Godot.Environment.ToneMapper.Filmic,
        TonemapExposure = 1.14f,
        TonemapWhite = 3.25f,
        GlowEnabled = true,
        GlowIntensity = .17f,
        GlowBloom = .02f,
        GlowHdrThreshold = 1.2f,
        SsaoEnabled = true,
        SsaoIntensity = 2,
    };

    /// <summary>Dust in the air between here and the far hills.</summary>
    internal static void Haze(Godot.Environment air)
    {
        air.FogEnabled = true; air.FogMode = Godot.Environment.FogModeEnum.Depth; air.FogDepthBegin = 60; air.FogDepthEnd = 5200; air.FogDepthCurve = .62f; air.FogDensity = .82f;
        air.FogLightColor = new Color(.60f, .50f, .41f); air.FogAerialPerspective = .35f; air.FogSkyAffect = 0; air.FogSunScatter = .12f; air.VolumetricFogEnabled = false;
    }

    internal static DirectionalLight3D Sun() => new()
    {
        RotationDegrees = new(-36, -62, 0),
        LightColor = new Color("ffe0b2"),
        LightEnergy = 1.52f,
        ShadowEnabled = true,
        DirectionalShadowMode = DirectionalLight3D.ShadowMode.Parallel4Splits,
        DirectionalShadowMaxDistance = 320,
        ShadowBias = .03f,
        ShadowNormalBias = .6f,
        ShadowBlur = 1.3f,
    };
}
