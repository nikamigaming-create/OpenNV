using Godot;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Tactics.Screens;

/// <summary>Somebody's face on one of the green screens of the interface, row by row bright and dark.</summary>
internal sealed partial class TacticsPortrait : TextureRect
{
    private static readonly Shader Screen = new()
    {
        Code = """
            shader_type canvas_item;
            uniform float rows;
            const vec3 BRIGHT = vec3(.57, .88, .37), DARK = vec3(.19, .5, .02);
            void fragment() {
                vec4 seen = texture(TEXTURE, UV);
                COLOR = vec4(seen.g * mix(DARK, BRIGHT, mod(floor(UV.y * rows), 2.)), seen.a);
            }
            """,
    };

    private readonly TacticsArt _art;
    private string? _name;

    internal TacticsPortrait(TacticsArt art, Vector2 at, Vector2 size)
    {
        (_art, Position, Size) = (art, at, size);
        (ExpandMode, MouseFilter) = (ExpandModeEnum.IgnoreSize, MouseFilterEnum.Ignore);
        Material = Glow(size.Y);
    }

    /// <summary>What makes a picture look as if it were on such a screen.</summary>
    /// <param name="rows">How many rows of dots it is tall.</param>
    internal static ShaderMaterial Glow(float rows)
    {
        var screen = NativeHold.Keep(new ShaderMaterial { Shader = Screen });
        screen.SetShaderParameter("rows", rows);
        return screen;
    }

    /// <param name="name">The key of their name. Null when there is nobody.</param>
    internal void Show(string? name)
    {
        if (_name == name) return;
        _name = name;
        Texture = name is null ? null : _art.Picture(_art.Has($"char/{name}") ? $"char/{name}" : "char/no_char");
    }
}
