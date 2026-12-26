using Godot;
using System.Runtime.CompilerServices;
using System.Runtime.InteropServices;

namespace OpenNV.Runtime.Formats.Gamebryo;

internal readonly record struct NativeNifPointLight(Vector3 ViewPosition, Vector3 Diffuse, float Radius);
internal readonly record struct NativeNifDirectionalLight(Vector3 ViewDirection, Vector3 Diffuse);

/// <summary>The lights of one view, in a small picture that all of its materials read. A frame writes it once, however many materials there are.</summary>
internal sealed class NativeNifLightList
{
    private const int FloatsPerLight = 8;
    private byte[] _written = [];
    private ImageTexture? _picture;
    internal int Points { get; private set; }
    internal int Directional { get; private set; }
    internal ImageTexture? Picture => _picture;

    /// <summary>Whether materials have to be bound anew, because there is another number of lights now.</summary>
    internal bool Write(ReadOnlySpan<NativeNifPointLight> points, ReadOnlySpan<NativeNifDirectionalLight> directional)
    {
        var lines = points.Length + directional.Length;
        var size = lines * FloatsPerLight * sizeof(float);
        var bytes = _written.Length == size ? _written : new byte[size];
        var line = MemoryMarshal.Cast<byte, float>(bytes.AsSpan());
        void Put(Span<float> to, Vector3 place, float reach, Vector3 color)
        {
            if (!color.IsFinite() || color.X < 0 || color.Y < 0 || color.Z < 0) throw new InvalidDataException("A source light has no usable color.");
            (to[0], to[1], to[2], to[3], to[4], to[5], to[6]) = (place.X, place.Y, place.Z, reach, color.X, color.Y, color.Z);
        }
        foreach (var light in points)
        {
            if (!light.ViewPosition.IsFinite() || !float.IsFinite(light.Radius) || light.Radius <= 0)
                throw new InvalidDataException("Source NiPointLight position or attenuation is invalid.");
            Put(line, light.ViewPosition, light.Radius, light.Diffuse);
            line = line[FloatsPerLight..];
        }
        foreach (var light in directional)
        {
            if (!light.ViewDirection.IsFinite() || light.ViewDirection.LengthSquared() < .99f)
                throw new InvalidDataException("Source directional light has an invalid direction.");
            Put(line, light.ViewDirection, 0, light.Diffuse);
            line = line[FloatsPerLight..];
        }
        var resized = bytes != _written;
        _written = bytes;
        if (lines != 0)
        {
            using var image = Image.CreateFromData(2, lines, false, Image.Format.Rgbaf, bytes);
            if (resized || _picture is null) _picture = ImageTexture.CreateFromImage(image); else _picture.Update(image);
        }
        else _picture = null;
        if (!resized && Points == points.Length) return false;
        (Points, Directional) = (points.Length, directional.Length);
        return true;
    }
}

// The rendered-menu owner supplies its authored NiPointLights in camera space.
// Bethesda publishes a radius in NiLight's repurposed specular field. The
// source shader attenuates by 1 - squared normalized distance.
internal static class NativeNifPointLighting
{
    private static readonly ConditionalWeakTable<ShaderMaterial, NativeNifLightList> OwnLists = new();
    private static readonly StringName PointCountName = "owned_point_count", DirectionalCountName = "owned_directional_count",
        LightsName = "owned_lights", LightUnitsName = "owned_light_units", StoreEncodedName = "owned_store_encoded",
        IsolatedWorldName = "owned_isolated_world";
    internal const string ShaderSource = """
        uniform int owned_point_count = 0;
        uniform int owned_directional_count = 0;
        uniform sampler2D owned_lights : filter_nearest, repeat_disable; // a line for each: where it is and its reach, or its direction; its color
        uniform float owned_light_units = 1.0;
        uniform bool owned_store_encoded = false;
        uniform bool owned_isolated_world = false;
        vec3 owned_output_color(vec3 value) {
            if (!owned_store_encoded) return value;
            return mix(value / 12.92, pow((max(value, vec3(0.0)) + 0.055) / 1.055, vec3(2.4)), step(vec3(0.04045), value));
        }
        vec3 owned_point_irradiance(vec3 position, vec3 normal, vec3 view, bool skin) {
            vec3 result = vec3(0.0);
            for (int index = 0; index < owned_point_count; index++) {
                vec4 point = texelFetch(owned_lights, ivec2(0, index), 0);
                vec3 color = texelFetch(owned_lights, ivec2(1, index), 0).rgb;
                vec3 delta = point.xyz - position;
                float radius = length(delta);
                vec3 direction = delta / max(radius, 0.000001);
                float distance = radius / owned_light_units;
                float normalized = distance / point.w;
                float attenuation = max(1.0 - normalized * normalized, 0.0);
                float diffuse = max(dot(normal, direction), 0.0);
                if (skin) {
                    float grazing = 1.0 - clamp(dot(normal, view), 0.0, 1.0);
                    diffuse += 0.5 * max(dot(view, -direction), 0.0) * grazing * grazing;
                }
                result += color * diffuse * attenuation;
            }
            for (int index = 0; index < owned_directional_count; index++) {
                vec3 direction = texelFetch(owned_lights, ivec2(0, owned_point_count + index), 0).xyz;
                vec3 color = texelFetch(owned_lights, ivec2(1, owned_point_count + index), 0).rgb;
                float diffuse = max(dot(normal, direction), 0.0);
                if (skin) {
                    float grazing = 1.0 - clamp(dot(normal, view), 0.0, 1.0);
                    diffuse += 0.5 * max(dot(view, -direction), 0.0) * grazing * grazing;
                }
                result += color * diffuse;
            }
            return result;
        }
        """;

    /// <summary>Gives a material lights of its own that stay as they are.</summary>
    internal static void Bind(ShaderMaterial material, ReadOnlySpan<NativeNifPointLight> lights, float units, bool storeEncoded = false)
    {
        var list = OwnLists.GetOrCreateValue(material);
        list.Write(lights, []);
        Bind(material, list, units, storeEncoded, isolatedWorld: false);
    }

    /// <summary>Lets a material read a list that goes on changing.</summary>
    internal static void Bind(ShaderMaterial material, NativeNifLightList list, float units, bool storeEncoded, bool isolatedWorld)
    {
        if (!float.IsFinite(units) || units <= 0) throw new ArgumentOutOfRangeException(nameof(units));
        material.SetShaderParameter(LightsName, list.Picture is { } picture ? picture : default(Variant));
        material.SetShaderParameter(PointCountName, list.Points);
        material.SetShaderParameter(DirectionalCountName, list.Directional);
        material.SetShaderParameter(LightUnitsName, units);
        material.SetShaderParameter(StoreEncodedName, storeEncoded);
        material.SetShaderParameter(IsolatedWorldName, isolatedWorld);
    }
}
