using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Presentation.Rendering;

/// <summary>
/// Gives the distant land the very textures, colours and slopes of the full land instead of the small pictures it was shipped with, so that
/// nothing shows where one ends and the other begins.
/// </summary>
internal sealed class NativeFarGround : IDisposable
{
    private const int TexelsPerQuadrant = 5;
    private readonly FalloutGroundPainter _painter;
    private readonly FalloutLandscapeTexture _usual;
    private readonly NativeFarPictures _pictures;
    private readonly List<ShaderMaterial> _materials = [];
    private readonly float _cell, _tiling;

    internal NativeFarGround(FalloutPluginStack records, RuntimeLiveContentSource source, FalloutFormKey world, float units)
    {
        var settings = FalloutInstallationSettings.Read(source);
        _usual = FalloutLandscapeTransportResolver.ReadDefaultTexture(settings);
        _painter = new(records, world, _usual);
        _pictures = new(path => source.TryRead(path, null, out var bytes, out _) ? bytes : null, first: 128);
        _cell = FalloutLandscapeTransportResolver.ExteriorCellSideGameUnits * units;
        _tiling = FalloutLandscapeMaterialInputs.QuadrantTiling(settings.Number("Landscape", "fLandTextureTilingMult"));
    }

    /// <summary>Whether pictures wait to be put on the card. What is painted with them should not be shown before.</summary>
    internal bool Uploading => _pictures.Waiting;

    /// <summary>The look of one tile, or nothing where no ground is known. On a worker.</summary>
    /// <param name="shipped">Puts the pictures the tile was shipped with into its look. They stay in use where a cell has no ground of its own.</param>
    internal ShaderMaterial? Paint(FalloutLodBlock block, Action<ShaderMaterial> shipped, CancellationToken cancellation)
    {
        // However much land a tile shows, it has about as many points as the finest ones.
        const int finest = 4, coarsest = 16;
        if (_painter.Read(block.X, block.Y, block.Level, Math.Clamp(block.Level / finest, 1, coarsest), cancellation) is not { } paint) return null;
        var material = NativeHold.Keep(new ShaderMaterial { Shader = NativeNifLodMaterial.GroundShader, ResourceName = NativeNifLodMaterial.ResourceIdentity });
        if (paint.Gaps) shipped(material);
        material.SetShaderParameter("ground_names", Names(paint));
        material.SetShaderParameter("ground_weights", Picture(paint.WeightSide, paint.Weights[0]));
        material.SetShaderParameter("ground_deep", paint.Deep);
        if (paint.Deep) material.SetShaderParameter("ground_more_weights", Picture(paint.WeightSide, paint.Weights[1]));
        material.SetShaderParameter("ground_colors", Picture(paint.PointSide, paint.Colors));
        material.SetShaderParameter("ground_facing", Picture(paint.PointSide, paint.Facing));
        material.SetShaderParameter("ground_place", new Vector4(block.X * _cell, -block.Y * _cell, _cell / 2, _tiling));
        return material;
    }

    /// <summary>Shows pictures to what has just been painted.</summary>
    internal void Hang(ShaderMaterial material)
    {
        _materials.Add(material);
        material.SetShaderParameter("ground_pictures", _pictures.Stack!);
    }

    internal void Forget(ShaderMaterial material) => _materials.Remove(material);

    /// <summary>Puts one more picture on the card.</summary>
    internal void Advance()
    {
        if (!_pictures.Advance(out _)) return;
        foreach (var material in _materials) material.SetShaderParameter("ground_pictures", _pictures.Stack!);
    }

    // For each quadrant: the places in the stack of colour and relief, one pair after another.
    private ImageTexture Names(FalloutGroundPaint paint)
    {
        var width = paint.Quadrants * TexelsPerQuadrant; var names = new Half[width * paint.Quadrants * 4];
        Array.Fill(names, (Half)(-1));
        for (var quadrant = 0; quadrant < paint.Quadrants * paint.Quadrants; quadrant++)
            for (var layer = 0; layer < FalloutGroundPaint.Layers; layer++)
            {
                if (paint.Textures[quadrant * FalloutGroundPaint.Layers + layer] is not { } texture) continue;
                var at = quadrant * TexelsPerQuadrant * 4 + layer * 2;
                names[at] = (Half)Take(texture.DiffusePath, _usual.DiffusePath);
                if (texture.NormalPath is { } relief) names[at + 1] = (Half)Take(relief, _usual.NormalPath!);
            }
        using var image = Image.CreateFromData(width, paint.Quadrants, false, Image.Format.Rgbah, System.Runtime.InteropServices.MemoryMarshal.AsBytes<Half>(names).ToArray());
        return NativeHold.Keep(ImageTexture.CreateFromImage(image));
    }

    private int Take(string path, string instead) => _pictures.Take(path) is >= 0 and var place ? place : _pictures.Take(instead);

    private static ImageTexture Picture(int side, byte[] dots)
    {
        using var image = Image.CreateFromData(side, side, false, Image.Format.Rgba8, dots);
        return NativeHold.Keep(ImageTexture.CreateFromImage(image));
    }

    public void Dispose() => _pictures.Dispose();

    internal const string Declarations = """
        uniform sampler2DArray ground_pictures : filter_linear_mipmap_anisotropic, repeat_enable;
        uniform sampler2D ground_names : filter_nearest, repeat_disable;
        uniform sampler2D ground_weights : filter_linear, repeat_disable;
        uniform sampler2D ground_more_weights : filter_linear, repeat_disable;
        uniform sampler2D ground_colors : filter_linear, repeat_disable;
        uniform sampler2D ground_facing : filter_linear, repeat_disable;
        uniform bool ground_deep;
        uniform vec4 ground_place; // its south-western corner; how wide a quadrant is; how often a texture repeats on one
        // In quadrants from the south-western corner, eastward and northward.
        varying vec2 ground_at;
        vec2 ground_from(vec2 world_xz) { return vec2(world_xz.x - ground_place.x, ground_place.y - world_xz.y) / ground_place.z; }
        void ground_layer(vec4 names, bool second, float weight, vec2 at, vec2 across, vec2 down, inout vec3 color, inout vec3 relief) {
            vec2 name = second ? names.zw : names.xy;
            if (weight <= 0.002 || name.x < 0.0) return;
            color += textureGrad(ground_pictures, vec3(at, name.x), across, down).rgb * weight;
            relief += (name.y < 0.0 ? vec3(0.0, 0.0, 1.0) : textureGrad(ground_pictures, vec3(at, name.y), across, down).rgb * 2.0 - 1.0) * weight;
        }
        // Whether the land itself says what it looks like here; if so, that, and which way it faces in the world.
        bool ground_look(out vec3 color, out vec3 facing) {
            ivec2 last = textureSize(ground_names, 0) / ivec2(5, 1) - 1;
            ivec2 quadrant = clamp(ivec2(floor(ground_at)), ivec2(0), last); ivec2 names = ivec2(quadrant.x * 5, quadrant.y);
            vec4 first = texelFetch(ground_names, names, 0);
            if (first.x < 0.0) return false;
            vec2 within = clamp(ground_at - vec2(quadrant), vec2(0.0), vec2(1.0));
            vec2 at = within * ground_place.w, across = dFdx(ground_at) * ground_place.w, down = dFdy(ground_at) * ground_place.w;
            float points = float(textureSize(ground_weights, 0).x) / float(last.x + 1);
            vec2 spot = (vec2(quadrant) * points + 0.5 + within * (points - 1.0)) / vec2(textureSize(ground_weights, 0));
            vec4 some = textureLod(ground_weights, spot, 0.0);
            vec4 more = ground_deep ? textureLod(ground_more_weights, spot, 0.0) : vec4(0.0);
            color = vec3(0.0); vec3 relief = vec3(0.0);
            ground_layer(first, false, max(0.0, 1.0 - dot(some, vec4(1.0)) - dot(more, vec4(1.0))), at, across, down, color, relief);
            for (int layer = 1; layer < (ground_deep ? 9 : 5); layer++)
                ground_layer(texelFetch(ground_names, names + ivec2(layer / 2, 0), 0), (layer & 1) == 1, layer < 5 ? some[layer - 1] : more[layer - 5],
                    at, across, down, color, relief);
            float side = float(textureSize(ground_colors, 0).x); vec2 point = (ground_at / float(last.x + 1) * (side - 1.0) + 0.5) / side;
            color *= textureLod(ground_colors, point, 0.0).rgb;
            vec3 up = textureLod(ground_facing, point, 0.0).rgb * 2.0 - 1.0; up = normalize(vec3(up.x, up.z, -up.y));
            // The textures run eastward and northward over the full land.
            vec3 east = normalize(vec3(1.0, 0.0, 0.0) - up * up.x); vec3 south = cross(east, up);
            relief = normalize(relief);
            facing = normalize(east * relief.x + south * relief.y + up * relief.z);
            return true;
        }
        """;
}
