using Godot;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Films;

/// <summary>The green screen of an old ship's computer. It draws a turning ship out of lines, one line after another.</summary>
internal sealed class ClassicShipScreen
{
    private const string Tube = """
        shader_type spatial;
        render_mode unshaded;
        uniform vec4 lines[64];
        uniform int drawn;
        uniform float alight;
        uniform vec2 half_size;
        varying vec2 at;
        void vertex() { at = vec2(-VERTEX.z, VERTEX.y) / half_size.x; }
        void fragment() {
            float shine = 0.;
            for (int number = 0; number < drawn; number++) {
                vec2 from = lines[number].xy, way = lines[number].zw - from;
                float along = clamp(dot(at - from, way) / max(dot(way, way), .0001), 0., 1.);
                float away = length(at - from - way * along);
                shine += exp(-away * 190.) * 1.5 + exp(-away * 26.) * .07;
            }
            float rows = .72 + .28 * sin(at.y * 420.);
            float wave = exp(-abs(fract(at.y * .5 - TIME * .21) - .5) * 26.) * .05;
            ALBEDO = vec3(.10, 1., .32) * (shine * rows + (.012 + wave) * rows) * alight;
        }
        """;

    // Half her frames, from stern to bow: how far along she is, how broad at the deck and at the keel, and how high the deck lies there.
    private static readonly (float Along, float Deck, float Keel, float High)[] Frames =
        [(-1, .10f, .02f, .10f), (-.8f, .15f, .08f, .08f), (-.3f, .16f, .11f, .06f), (.3f, .16f, .11f, .06f), (.75f, .11f, .05f, .09f), (1, .01f, .01f, .14f)];
    private const float Draught = -.09f;
    private static readonly (Vector3 From, Vector3 To)[] Ship = [.. Hull(), .. House()];

    private readonly ShaderMaterial _tube = NativeHold.Keep(new ShaderMaterial { Shader = NativeHold.Keep(new Shader { Code = Tube }) });

    /// <param name="glass">The screen in the model. It looks along its own X.</param>
    internal ClassicShipScreen(MeshInstance3D glass)
    {
        var size = glass.Mesh.GetAabb().Size / 2;
        _tube.SetShaderParameter("half_size", new Vector2(size.Z, size.Y));
        glass.MaterialOverride = _tube;
    }

    /// <param name="drawn">How much of the ship has been drawn by now, from 0 to 1.</param>
    internal void Show(float seconds, float alight, float drawn)
    {
        var turned = new Basis(Vector3.Right, .32f) * new Basis(Vector3.Up, seconds * .5f);
        _tube.SetShaderParameter("alight", alight);
        _tube.SetShaderParameter("drawn", (int)(Math.Clamp(drawn, 0, 1) * Ship.Length));
        _tube.SetShaderParameter("lines", Ship.Select(line => Seen(turned * line.From, turned * line.To)).ToArray());
    }

    private static Vector4 Seen(Vector3 from, Vector3 to)
    {
        const float Eye = 3;
        var (near, far) = (Eye / (Eye - from.Z) * .78f, Eye / (Eye - to.Z) * .78f);
        return new(from.X * near, from.Y * near, to.X * far, to.Y * far);
    }

    private static IEnumerable<(Vector3, Vector3)> Hull()
    {
        for (var number = 0; number < Frames.Length; number++)
            foreach (var side in new[] { -1, 1 })
            {
                var (along, deck, keel, high) = Frames[number];
                Vector3 up = new(along, high, side * deck), down = new(along, Draught, side * keel);
                yield return (up, down);
                if (side > 0) yield return (up, up with { Z = -up.Z });
                if (number == 0) continue;
                var (before, wide, low, tall) = Frames[number - 1];
                yield return (new(before, tall, side * wide), up);
                yield return (new(before, Draught, side * low), down);
            }
    }

    private static IEnumerable<(Vector3, Vector3)> House()
    {
        foreach (var (from, to, low, high, wide) in new[] { (-.88f, -.58f, .08f, .30f, .11f), (-.80f, -.70f, .30f, .44f, .035f) })
        {
            Vector2[] corners = [new(from, -wide), new(to, -wide), new(to, wide), new(from, wide)];
            for (var corner = 0; corner < 4; corner++)
            {
                var (here, next) = (corners[corner], corners[(corner + 1) % 4]);
                yield return (new(here.X, low, here.Y), new(here.X, high, here.Y));
                yield return (new(here.X, high, here.Y), new(next.X, high, next.Y));
            }
        }
        yield return (new(.82f, .10f, 0), new(.82f, .36f, 0));
    }
}
