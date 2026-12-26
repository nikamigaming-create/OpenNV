using Godot;

namespace OpenNV.Runtime.Tools.SharedContent;

/// <summary>What fills the space between things, as named rows of numbers. A name that is not there means that there is none of it.</summary>
internal static class SharedAir
{
    /// <summary>
    /// ambient: light from everywhere. background: what is seen where nothing is. sky: in its place four colours, straight above, down to
    /// the horizon, from the horizon and straight below, and sky_bend, how soon the upper and the lower ones go over into each other. haze: colour of the fog, haze_reach: metres where
    /// it begins and where it is full, the bend between them and how solid it gets; haze_density: solidity for each metre where it
    /// has no such reach. haze_height: height below which it lies and how much it thickens for each metre down. mist: colour of
    /// the lit mist and its solidity for each metre. exposure: what light is multiplied by, and the light that is shown as white,
    /// on a filmic curve. glow: how strongly light spills over and from which light on. picture: brightness, contrast and saturation
    /// of the finished picture.
    /// </summary>
    internal static SortedDictionary<string, float[]> Read(Godot.Environment air)
    {
        var values = new SortedDictionary<string, float[]>(StringComparer.Ordinal)
        {
            ["ambient"] = Times(air.AmbientLightColor, air.AmbientLightEnergy),
            ["exposure"] = [air.TonemapExposure, air.TonemapWhite],
        };
        if (air.BackgroundMode == Godot.Environment.BGMode.Color) values["background"] = Times(air.BackgroundColor, air.BackgroundEnergyMultiplier);
        if (air is { BackgroundMode: Godot.Environment.BGMode.Sky, Sky.SkyMaterial: ProceduralSkyMaterial sky })
        {
            values["sky"] = [.. new[] { sky.SkyTopColor, sky.SkyHorizonColor, sky.GroundHorizonColor, sky.GroundBottomColor }.SelectMany(colour => Times(colour, air.BackgroundEnergyMultiplier))];
            values["sky_bend"] = [sky.SkyCurve, sky.GroundCurve];
        }
        if (air.FogEnabled) AddHaze(values, air);
        if (air.VolumetricFogEnabled) values["mist"] = [.. air.VolumetricFogAlbedo.Light(), air.VolumetricFogDensity];
        if (air.GlowEnabled) values["glow"] = [air.GlowIntensity, air.GlowHdrThreshold];
        if (air.AdjustmentEnabled) values["picture"] = [air.AdjustmentBrightness, air.AdjustmentContrast, air.AdjustmentSaturation];
        return values;
    }

    /// <summary>What of it no row of numbers tells.</summary>
    internal static IEnumerable<string> LeftOut(Godot.Environment air)
    {
        if (air is { BackgroundMode: Godot.Environment.BGMode.Sky, Sky.SkyMaterial: ShaderMaterial }) yield return "The day sky with its clouds is left out: OpenNV draws it with a program of its own.";
        if (air.SsaoEnabled || air.SsilEnabled || air.SsrEnabled) yield return "Shade in corners and reflections that are worked out from the finished picture are left out: an engine has its own.";
    }

    private static void AddHaze(SortedDictionary<string, float[]> values, Godot.Environment air)
    {
        values["haze"] = Times(air.FogLightColor, air.FogLightEnergy);
        if (air.FogMode == Godot.Environment.FogModeEnum.Depth) values["haze_reach"] = [air.FogDepthBegin, air.FogDepthEnd, air.FogDepthCurve, air.FogDensity];
        else values["haze_density"] = [air.FogDensity];
        if (air.FogHeightDensity != 0) values["haze_height"] = [air.FogHeight, air.FogHeightDensity];
    }

    private static float[] Times(Color colour, float strength) => [.. colour.Light().Select(value => value * strength)];
}
