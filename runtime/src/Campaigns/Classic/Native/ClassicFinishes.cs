using System.Text.RegularExpressions;
using Godot;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>What a family of drawn walls or roofs is made of. The weight says how much of the original picture gives way to the material.</summary>
internal sealed record ClassicFinish(string Pattern, string Albedo, string Normal, float RepeatMeters, float Weight, float Relief = 1, float Roughness = .9f, bool Canvas = false, float Coping = 0, float Parapet = 0);

internal sealed class ClassicFinishes(ClassicOwnedWorldAssets assets, ClassicFinish[]? families)
{
    private readonly Dictionary<string, ClassicFinish?> _known = new(StringComparer.OrdinalIgnoreCase);
    internal ClassicFinish? Of(string path)
    {
        var name = path[(path.LastIndexOfAny(['/', '\\']) + 1)..]; if (_known.TryGetValue(name, out var known)) return known;
        var found = families?.FirstOrDefault(row => Regex.IsMatch(name, row.Pattern, RegexOptions.IgnoreCase | RegexOptions.CultureInvariant) && assets.Holds(row.Albedo)); _known.Add(name, found); return found;
    }
    internal void Apply(Material material, ClassicFinish? finish)
    {
        if (finish is null || material is not ShaderMaterial shader) return;
        shader.SetShaderParameter("finish_map", assets.Texture(finish.Albedo)); shader.SetShaderParameter("finish_normal", assets.Texture(finish.Normal)); shader.SetShaderParameter("finish_scale", 1 / finish.RepeatMeters);
        shader.SetShaderParameter("finish_weight", finish.Weight); shader.SetShaderParameter("finish_relief", finish.Relief); shader.SetShaderParameter("roughness_value", finish.Roughness); shader.SetShaderParameter("finished", true);
    }
}
