using System.Text.RegularExpressions;
using Godot;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>What a family of drawn walls or roofs is made of. The weight says how much of the original picture gives way to the material.</summary>
internal sealed record ClassicFinish(string Pattern, string Albedo, string Normal, float RepeatMeters, float Weight, float Relief = 1, float Roughness = .9f, bool Canvas = false, float Coping = 0, float Parapet = 0,
    float[]? Tone = null, float[]? Rim = null, ClassicVaultShape? Vault = null, float Even = 0, bool Whole = false, string? RimAlbedo = null,
    string? Carries = null);

/// <summary>A roof drawn as a barrel: the part of its tiles the building really stands on, and how high it rises from the last column to the first, in metres above its walls.</summary>
internal sealed record ClassicVaultShape(float[] Columns, float[] Rows, float[][] Profile, float[][]? Vents = null)
{
    internal float At(float share)
    {
        for (var next = 1; next < Profile.Length; next++)
            if (share <= Profile[next][0] || next == Profile.Length - 1)
            {
                // Through the points without a corner at any of them.
                float[] a = Profile[Math.Max(0, next - 2)], b = Profile[next - 1], c = Profile[next], d = Profile[Math.Min(Profile.Length - 1, next + 1)];
                var step = Math.Clamp((share - b[0]) / (c[0] - b[0]), 0, 1);
                return Mathf.CubicInterpolateInTime(b[1], c[1], a[1], d[1], step, c[0] - b[0], a == b ? -(c[0] - b[0]) : a[0] - b[0], d == c ? 2 * (c[0] - b[0]) : d[0] - b[0]);
            }
        return 0;
    }
}

internal sealed class ClassicFinishes(ClassicOwnedWorldAssets assets, ClassicFinish[]? families)
{
    private readonly Dictionary<string, ClassicFinish?> _known = new(StringComparer.OrdinalIgnoreCase);
    internal ClassicFinish? Of(string path)
    {
        var name = path[(path.LastIndexOfAny(['/', '\\']) + 1)..];
        if (_known.TryGetValue(name, out var known)) return known;
        var found = families?.FirstOrDefault(row => Regex.IsMatch(name, row.Pattern, RegexOptions.IgnoreCase | RegexOptions.CultureInvariant) && assets.Holds(row.Albedo));
        _known.Add(name, found);
        return found;
    }
    internal void Apply(Material material, ClassicFinish? finish)
    {
        if (finish is null || material is not ShaderMaterial shader) return;
        shader.SetShaderParameter("finish_map", assets.Texture(finish.Albedo));
        shader.SetShaderParameter("finish_normal", assets.Texture(finish.Normal));
        shader.SetShaderParameter("finish_scale", 1 / finish.RepeatMeters);
        shader.SetShaderParameter("finish_weight", finish.Weight);
        shader.SetShaderParameter("finish_relief", finish.Relief);
        shader.SetShaderParameter("roughness_value", finish.Roughness);
        shader.SetShaderParameter("finished", true);
        if (finish.Even > 0 && finish.Tone is { } tone) shader.SetShaderParameter("finish_tone", new Vector4(tone[0], tone[1], tone[2], finish.Even));
    }
}
