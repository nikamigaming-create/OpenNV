using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Presentation.Rendering;

// All colors/directions are source shader inputs; no rendered observation feeds this record.
internal sealed record RuntimeNativeGrassFrame(float GameHour, Vector2 WindDirection, float WindMagnitude,
    Vector3 Ambient, Vector3 DiffuseDirection, Vector3 DiffuseColor, float DirectionalScale,
    Vector3 FogColor, Vector3 Fog, Vector2 Clip);

/// <summary>How one kind of grass looks, wherever it stands.</summary>
internal sealed class RuntimeNativeGrassLook
{
    private static readonly StringName
        SourceWind = "source_wind",
        SourceAmbient = "source_ambient",
        SourceDiffuseDirection = "source_diffuse_direction",
        SourceDiffuseColor = "source_diffuse_color",
        SourceDirectionalScale = "source_directional_scale",
        SourceFogColor = "source_fog_color",
        SourceFog = "source_fog",
        SourceClip = "source_clip";
    private readonly FalloutGrassDefinition _grass;
    private readonly float _maximumWindDisplacement;
    private RuntimeNativeGrassFrame? _light;

    internal ShaderMaterial Material { get; }

    /// <param name="whole">Up to how many metres away all of the grass stands.</param>
    /// <param name="farther">How many times farther than that the last of it stands.</param>
    internal RuntimeNativeGrassLook(FalloutGrassDefinition grass, RuntimeNativeGrassModel model, float units, float maximumWindDisplacement, float whole, float farther)
    {
        (_grass, _maximumWindDisplacement) = (grass, maximumWindDisplacement);
        Material = NativeHold.Keep(new ShaderMaterial { Shader = NativeShaderPrograms.For(RuntimeNativeGrassShader.Code) });
        Material.SetShaderParameter("source_diffuse", model.Texture);
        Material.SetShaderParameter("source_alpha_cutoff", model.AlphaCutoff);
        Material.SetShaderParameter("source_units", units);
        Material.SetShaderParameter("source_vertex_lighting", (grass.Flags & 1) != 0);
        Material.SetShaderParameter("source_uniform_scale", (grass.Flags & 2) != 0);
        Material.SetShaderParameter("source_fit_slope", (grass.Flags & 4) != 0);
        Material.SetShaderParameter("opennv_grass_reach", new Vector2(whole, whole * farther));
    }

    /// <summary>Which share of the grass still stands that far away. The shader has the same rule.</summary>
    internal static float Share(float away, float whole, float ends) => away >= ends ? 0 : away <= whole ? 1 : MathF.Pow(whole / away, 1.5f);

    /// <summary>How many times higher the last tufts stand to make up for some of those that are gone.</summary>
    internal static float Highest(float farther) => MathF.Sqrt(farther);

    internal void Sample(RuntimeNativeGrassFrame frame)
    {
        if (frame.Fog.Y <= 0 || frame.Fog.Z <= 0 || frame.Clip.X <= 0 || frame.Clip.Y <= frame.Clip.X ||
            MathF.Abs(frame.WindMagnitude) * frame.WindDirection.Length() > _maximumWindDisplacement)
            throw new InvalidDataException("Grass dynamic source input exceeds its qualified projection/environment bounds.");
        Material.SetShaderParameter(SourceWind, new Vector4(frame.WindDirection.X, frame.WindDirection.Y,
            frame.WindMagnitude, FalloutGrassInstanceMath.GameHourPhase(frame.GameHour, _grass.WavePeriod)));
        // The wind blows on in every frame. Light and haze stay as they are for many.
        var light = frame with { GameHour = 0, WindDirection = default, WindMagnitude = 0 };
        if (light == _light) return;
        _light = light;
        Material.SetShaderParameter(SourceAmbient, frame.Ambient);
        Material.SetShaderParameter(SourceDiffuseDirection, frame.DiffuseDirection);
        Material.SetShaderParameter(SourceDiffuseColor, frame.DiffuseColor);
        Material.SetShaderParameter(SourceDirectionalScale, frame.DirectionalScale);
        Material.SetShaderParameter(SourceFogColor, frame.FogColor);
        Material.SetShaderParameter(SourceFog, frame.Fog);
        Material.SetShaderParameter(SourceClip, frame.Clip);
    }
}
