using System.Collections.Concurrent;
using Godot;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>Draws the land around a point of the world map: ground in patches that grow coarser with distance, and the sea.</summary>
internal sealed partial class ClassicCountryLand : Node3D
{
    private readonly record struct Patch(int X, int Y, int Step);
    private const int Cells = 32, Whole = 2048, Rim = 320;
    // A patch is halved when it is nearer than so many times its own size: every cell is drawn for four hundred metres round.
    private const float Fine = 2.2f;
    private ClassicCountryMap _map = null!;
    private ShaderMaterial _ground = null!;
    private readonly Dictionary<Patch, MeshInstance3D> _shown = [];
    private readonly ConcurrentQueue<(Patch Patch, Vector3[] Points, Vector3[] Normals, Vector2[] Places, float[] Coarser)> _ready = new();
    private readonly Dictionary<Patch, MeshInstance3D> _waiting = [];
    private readonly HashSet<Patch> _asked = [];
    private HashSet<Patch> _wanted = [];
    private int[] _order = [];
    private Vector2 _around = new(float.MinValue, 0);
    internal bool Settled => _wanted.Count != 0 && _wanted.SetEquals(_shown.Keys);
    internal int Patches => _shown.Count;

    internal void Configure(ClassicCountryMap map, ClassicOwnedWorldAssets assets)
    {
        Name = "ClassicCountryLand"; _map = map; _order = Order();
        _ground = new ShaderMaterial { Shader = NativeHold.Keep(new Shader { Code = Program }) };
        void Set(string name, Variant value) { _ground.SetShaderParameter(name, value); _look.Add((name, value)); }
        void Texture(string name, string path) => Set(name, assets.Texture("textures/landscape/" + path + ".dds"));
        Texture("dirt", "dirtwasteland01"); Texture("dirt_n", "dirtwasteland01_n"); Texture("scrub", "scrubdirtcanyon01"); Texture("scrub_n", "scrubdirtcanyon01_n");
        Texture("stony", "dirtpebblescanyon01"); Texture("stony_n", "dirtpebblescanyon01_n"); Texture("rock", "rockcanyon01nv"); Texture("rock_n", "rockcanyon01_n");
        Texture("asphalt", "asphaltwasteland01"); Texture("asphalt_n", "asphaltwasteland01_n"); Texture("sand", "watersandnv01"); Texture("sand_n", "watersandnv01_n");
        using var paint = Image.CreateFromData(map.Width, map.Height, false, Image.Format.Rgba8, map.Colours); paint.GenerateMipmaps();
        var marks = new byte[map.Width * map.Height * 2];
        for (var index = 0; index < map.Road.Length; index++) { marks[index * 2] = (byte)Math.Min(255, map.Road[index] * 16); marks[index * 2 + 1] = (byte)(map.Rugged[index] * 255); }
        using var ways = Image.CreateFromData(map.Width, map.Height, false, Image.Format.Rg8, marks);
        Set("paint", NativeHold.Keep(ImageTexture.CreateFromImage(paint))); Set("marks", NativeHold.Keep(ImageTexture.CreateFromImage(ways)));
        Set("extent", new Vector2(map.Width, map.Height)); Set("sea", ClassicCountryMap.Sea);
        var water = NativeHold.Keep(new ShaderMaterial { Shader = NativeHold.Keep(new Shader { Code = SeaProgram }) }); water.SetShaderParameter("waves", assets.Texture("textures/landscape/watersandnv01_n.dds"));
        var middle = ClassicCountryMap.Ground(new Vector2(map.Width, map.Height) / 2);
        AddChild(new MeshInstance3D { Name = "Sea", Mesh = NativeHold.Keep(new PlaneMesh { Size = Vector2.One * 14000, SubdivideDepth = 20, SubdivideWidth = 20 }), Position = new(middle.X, ClassicCountryMap.Sea, middle.Y), MaterialOverride = water, CastShadow = GeometryInstance3D.ShadowCastingSetting.Off, Layers = ClassicWorldPreview.PresentationLayer });
    }

    private readonly List<(string Name, Variant Value)> _look = [];
    /// <summary>Gives the ground of a town everything it needs to look like the land it stands on.</summary>
    internal void Lend(ShaderMaterial ground) { foreach (var (name, value) in _look) ground.SetShaderParameter(name, value); }

    /// <summary>Where a map lies on the land, the land lies a little lower.</summary>
    internal void Under(bool here, ClassicGorge? gorge = null)
    {
        _ground.SetShaderParameter("gorge_on", here && gorge is not null); if (gorge is not null) { _ground.SetShaderParameter("gorge", gorge.Mask); _ground.SetShaderParameter("gorge_origin", ClassicGorge.Origin); _ground.SetShaderParameter("gorge_width", ClassicGorge.MaskWidth); }
        _ground.SetShaderParameter("here_on", here); _ground.SetShaderParameter("here_middle", new Vector2(ClassicCountry.Middle.X, ClassicCountry.Middle.Z));
        _ground.SetShaderParameter("here_half", new Vector2(ClassicCountryMap.HalfAcross, ClassicCountryMap.HalfAlong));
    }

    /// <summary>The ground itself has changed: everything is drawn anew.</summary>
    internal void Renew()
    {
        while (_asked.Count != 0) { while (_ready.TryDequeue(out var built)) _asked.Remove(built.Patch); if (_asked.Count != 0) Thread.Sleep(1); }
        foreach (var node in _shown.Values.Concat(_waiting.Values)) node.QueueFree(); _shown.Clear(); _waiting.Clear(); var at = _around; _around = new(float.MinValue, 0); if (at.X > float.MinValue) { Look(at); Finish(); }
    }

    /// <summary>Asks for the land as it should look from a spot of the map.</summary>
    internal void Look(Vector2 at)
    {
        if (at.DistanceTo(_around) < 12) return;
        _around = at; var wanted = new HashSet<Patch>();
        void Split(int x, int y, int size)
        {
            var near = (at - new Vector2(x, y)).Clamp(Vector2.Zero, Vector2.One * size) + new Vector2(x, y);
            if (size > Cells && near.DistanceTo(at) < size * Fine) { var half = size / 2; Split(x, y, half); Split(x + half, y, half); Split(x, y + half, half); Split(x + half, y + half, half); }
            else wanted.Add(new(x, y, size / Cells));
        }
        Split(-Rim, -Rim, Whole); _wanted = wanted;
        foreach (var patch in wanted.Where(patch => !_shown.ContainsKey(patch) && !_waiting.ContainsKey(patch)).OrderBy(patch => patch.Step))
            if (_asked.Add(patch)) Task.Run(() => _ready.Enqueue(Build(patch)));
        // The land is never first seen with holes in it.
        if (_shown.Count == 0) Finish();
    }

    /// <summary>Finishes everything asked for at once, before the land is first seen.</summary>
    internal void Finish() { while (_asked.Count != 0) { Take(int.MaxValue); if (_asked.Count != 0) Thread.Sleep(1); } Change(); }

    public override void _Process(double delta) { if (Settled) return; Take(8); Change(); }

    private void Take(int most)
    {
        for (; most > 0 && _ready.TryDequeue(out var built); most--)
        {
            _asked.Remove(built.Patch);
            if (!_wanted.Contains(built.Patch)) continue;
            using var arrays = new Godot.Collections.Array(); arrays.Resize((int)Mesh.ArrayType.Max);
            arrays[(int)Mesh.ArrayType.Vertex] = built.Points; arrays[(int)Mesh.ArrayType.Normal] = built.Normals; arrays[(int)Mesh.ArrayType.TexUV] = built.Places; arrays[(int)Mesh.ArrayType.Index] = _order;
            arrays[(int)Mesh.ArrayType.Custom0] = built.Coarser;
            var mesh = NativeHold.Keep(new ArrayMesh()); mesh.AddSurfaceFromArrays(Mesh.PrimitiveType.Triangles, arrays, flags: (Mesh.ArrayFormat)((long)Mesh.ArrayCustomFormat.RgbaFloat << (int)Mesh.ArrayFormat.FormatCustom0Shift)); var corner = ClassicCountryMap.Ground(new(built.Patch.X, built.Patch.Y));
            _waiting[built.Patch] = new MeshInstance3D { Mesh = mesh, MaterialOverride = _ground, Position = new(corner.X, 0, corner.Y), Layers = ClassicWorldPreview.PresentationLayer, CastShadow = built.Patch.Step <= 2 ? GeometryInstance3D.ShadowCastingSetting.On : GeometryInstance3D.ShadowCastingSetting.Off };
        }
    }

    // Old and new patches never overlap: a piece of the picture changes over when all of its new patches are there.
    private void Change()
    {
        foreach (var patch in _waiting.Keys.Where(patch => !_wanted.Contains(patch)).ToArray()) { _waiting[patch].QueueFree(); _waiting.Remove(patch); }
        foreach (var old in _shown.Keys.Where(patch => !_wanted.Contains(patch)).ToArray())
        {
            if (!_shown.TryGetValue(old, out var node)) continue; var over = _wanted.Where(patch => Meet(old, patch)).ToArray(); if (over.Any(patch => !_waiting.ContainsKey(patch) && !_shown.ContainsKey(patch))) continue;
            // One new patch may stand for several old ones.
            var gone = over.Length == 0 ? [old] : _shown.Keys.Where(patch => !_wanted.Contains(patch) && over.Any(next => Meet(next, patch))).ToArray(); if (gone.Any(patch => _wanted.Any(next => Meet(next, patch) && !_waiting.ContainsKey(next) && !_shown.ContainsKey(next)))) continue;
            foreach (var patch in gone) { _shown[patch].QueueFree(); _shown.Remove(patch); }
        }
        foreach (var (patch, node) in _waiting.ToArray()) if (!_shown.Keys.Any(old => Meet(old, patch))) { AddChild(node); _shown[patch] = node; _waiting.Remove(patch); }
        static bool Meet(Patch a, Patch b) => a.X < b.X + b.Step * Cells && b.X < a.X + a.Step * Cells && a.Y < b.Y + b.Step * Cells && b.Y < a.Y + a.Step * Cells;
    }

    public override void _ExitTree() { foreach (var node in _waiting.Values) node.QueueFree(); _waiting.Clear(); }

    private static int[] Order()
    {
        const int side = Cells + 3; var order = new List<int>();
        for (var y = 0; y + 1 < side; y++) for (var x = 0; x + 1 < side; x++) { var at = y * side + x; order.AddRange([at, at + 1, at + side, at + 1, at + side + 1, at + side]); }
        return [.. order];
    }

    // One row beyond each edge hangs down, so that no gap opens towards a coarser neighbour.
    private (Patch, Vector3[], Vector3[], Vector2[], float[]) Build(Patch patch)
    {
        const int side = Cells + 3; var points = new Vector3[side * side]; var normals = new Vector3[points.Length]; var places = new Vector2[points.Length]; var coarser = new float[points.Length * 4];
        for (var row = 0; row < side; row++)
            for (var column = 0; column < side; column++)
            {
                int across = Math.Clamp(column - 1, 0, Cells), down = Math.Clamp(row - 1, 0, Cells); var skirt = column is 0 or side - 1 || row is 0 or side - 1;
                int x = patch.X + across * patch.Step, y = patch.Y + down * patch.Step; var index = row * side + column; var step = Math.Max(1, patch.Step / 2);
                var ground = ClassicCountryMap.Ground(new(across * patch.Step, down * patch.Step)); points[index] = new(ground.X, _map.Cell(x, y) - (skirt ? 2.5f * patch.Step : 0), ground.Y);
                normals[index] = Lie(x, y, step); places[index] = new(x, y);
                // Where the next coarser patch has its ground here: on its own corner, or halfway between two of them.
                int odd = across % 2, uneven = down % 2, s = patch.Step, wide = Math.Max(1, s); var (one, two) = odd == 1 && uneven == 1 ? ((x + s, y - s), (x - s, y + s)) : odd == 1 ? ((x - s, y), (x + s, y)) : uneven == 1 ? ((x, y - s), (x, y + s)) : ((x, y), (x, y));
                var lie = (Lie(one.Item1, one.Item2, wide) + Lie(two.Item1, two.Item2, wide)).Normalized();
                coarser[index * 4] = (_map.Cell(one.Item1, one.Item2) + _map.Cell(two.Item1, two.Item2)) / 2 - _map.Cell(x, y); coarser[index * 4 + 1] = lie.X; coarser[index * 4 + 2] = lie.Z;
                // The coarser patch takes over once all of it is farther than this.
                coarser[index * 4 + 3] = 2 * patch.Step * Cells * Fine * ClassicCountryMap.Metres;
            }
        return (patch, points, normals, places, coarser);
        Vector3 Lie(int x, int y, int step)
        {
            float east = (_map.Cell(x + step, y) - _map.Cell(x - step, y)) / (2 * step * ClassicCountryMap.Metres), south = (_map.Cell(x, y + step) - _map.Cell(x, y - step)) / (2 * step * ClassicCountryMap.Metres);
            return new Vector3(-east * ClassicCountryMap.East.X - south * ClassicCountryMap.South.X, 1, -east * ClassicCountryMap.East.Y - south * ClassicCountryMap.South.Y).Normalized();
        }
    }

    /// <summary>What the land looks like at a spot of the world map. The ground of a town that nobody paved uses it too, so that the two are one.</summary>
    internal const string LandLook = """
        uniform sampler2D paint : source_color, filter_linear_mipmap, repeat_disable;
        uniform sampler2D marks : filter_linear, repeat_disable;
        uniform sampler2D dirt : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
        uniform sampler2D dirt_n : filter_linear_mipmap_anisotropic, repeat_enable;
        uniform sampler2D scrub : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
        uniform sampler2D scrub_n : filter_linear_mipmap_anisotropic, repeat_enable;
        uniform sampler2D stony : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
        uniform sampler2D stony_n : filter_linear_mipmap_anisotropic, repeat_enable;
        uniform sampler2D rock : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
        uniform sampler2D rock_n : filter_linear_mipmap_anisotropic, repeat_enable;
        uniform sampler2D asphalt : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
        uniform sampler2D asphalt_n : filter_linear_mipmap_anisotropic, repeat_enable;
        uniform sampler2D sand : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
        uniform sampler2D sand_n : filter_linear_mipmap_anisotropic, repeat_enable;
        uniform vec2 extent;
        uniform float sea;

        float spot(vec2 p) { p = fract(p * vec2(.1031, .1030)); p += dot(p, p.yx + 33.33); return fract((p.x + p.y) * p.x); }
        float grain(vec2 p) {
            vec2 c = floor(p), f = fract(p); f = f * f * (3. - 2. * f);
            return mix(mix(spot(c), spot(c + vec2(1, 0)), f.x), mix(spot(c + vec2(0, 1)), spot(c + vec2(1, 1)), f.x), f.y);
        }
        float field(vec2 p) { return grain(p) * .55 + grain(p * 2.7 + 5.) * .3 + grain(p * 7.1 + 9.) * .15; }

        // Two sizes of the same stuff, so that it never lies there in rows.
        vec3 lay(sampler2D stuff, vec2 p, float blend) { return mix(texture(stuff, p).rgb, texture(stuff, mat2(vec2(.8, .6), vec2(-.6, .8)) * p * .37 + .31).rgb, blend); }

        void land_look(vec2 at, float high, vec3 up, float away, out vec3 ground, out vec3 relief) {
            vec2 metres = at * 3., where = at / extent; float slope = 1. - up.y;
            vec4 mark = texture(marks, where); float road = mark.r * 16. * 3.; float wild = mark.g;
            float patches = field(metres * .021), fine = field(metres * .17); float two = mix(.32, .62, away);
            vec2 p = metres / 4.3;
            ground = lay(dirt, p, two); relief = texture(dirt_n, p).rgb;
            float w = smoothstep(.46, .6, patches + (fine - .5) * .35); ground = mix(ground, lay(scrub, p * 1.1, two), w); relief = mix(relief, texture(scrub_n, p * 1.1).rgb, w);
            w = smoothstep(.5, .66, field(metres * .035 + 40.) + (fine - .5) * .3 + wild * .12); ground = mix(ground, lay(stony, p * .9, two), w); relief = mix(relief, texture(stony_n, p * .9).rgb, w);
            // On a bank the same earth is laid from the side; laid from above it would be drawn out into streaks.
            float banked = smoothstep(.05, .16, slope);
            if (banked > .003) {
                vec2 lean = abs(up.xz) / max(.001, abs(up.x) + abs(up.z)); vec2 along = vec2(metres.y, high) / 4.3, over = vec2(metres.x, high) / 4.3;
                vec3 bank = mix(lay(dirt, over, two), lay(dirt, along, two), smoothstep(.35, .65, lean.x)); bank = mix(bank, mix(lay(stony, over, two), lay(stony, along, two), smoothstep(.35, .65, lean.x)), smoothstep(.4, .62, fine));
                ground = mix(ground, bank, banked);
            }
            // The colours of the old map show through from far and near.
            vec3 old = textureLod(paint, where, 3.2).rgb; float light = max(.02, dot(old, vec3(.3, .59, .11)));
            vec3 tint = clamp(old / light, vec3(.45), vec3(1.75));
            // The rings drawn round the old towns and its violet shadows are ink, not ground.
            tint.g = min(tint.g, tint.r * 1.03); tint.b = min(tint.b, tint.r * .84);
            // The floor of every open map of both games is one warm earth; the land leans that way too.
            tint = mix(tint, vec3(1.32, .9, .62), .35); ground *= mix(vec3(1), tint, .5) * mix(1., clamp(light * 5.2, .62, 1.35), .5);
            // Bare rock where it is steep, seen from the side it faces.
            float steep = smoothstep(.095, .21, slope + (fine - .5) * .3 + (patches - .5) * .12);
            if (steep > .003) {
                vec3 side = pow(abs(up), vec3(4.)); side /= side.x + side.y + side.z; vec3 place = vec3(metres.x, high, metres.y) / 6.5;
                vec3 stone = texture(rock, place.zy).rgb * side.x + texture(rock, place.xz).rgb * side.y + texture(rock, place.xy).rgb * side.z;
                // Beds of darker and paler stone, streaked where water runs down.
                float bed = field(vec2(high * .42 + patches * 3., metres.x * .006)), streak = field(vec2(dot(metres, vec2(.7, .7)) * .55, high * .05));
                stone = mix(stone, vec3(dot(stone, vec3(.3, .59, .11))), .3) * mix(.55, 1.08, bed) * mix(.72, 1.08, streak);
                ground = mix(ground, stone * vec3(1.03, 1., .9) * mix(vec3(1), tint, .25) * .82, steep); relief = mix(relief, texture(rock_n, place.xz + place.y * .7).rgb, steep);
            }
            float beach = smoothstep(sea + 2.6, sea + 1.1, high + fine * .8); ground = mix(ground, lay(sand, p, two) * vec3(1.05, 1., .88), beach); relief = mix(relief, texture(sand_n, p).rgb, beach);
            // What is left of the road: broken asphalt with dirt washed over it.
            float broken = field(metres * .33 + 11.); float edge = 4.1 + (broken - .5) * 2.6; float tarred = smoothstep(edge + .35, edge - .35, road) * smoothstep(.66, .52, patches * .55 + broken * .45);
            float track = smoothstep(9.5, 3.6, road + (fine - .5) * 7. + (broken - .5) * 3.); ground = mix(ground, lay(dirt, p * 1.3, two) * .9 * mix(vec3(1), tint, .5), track * .6);
            vec2 q = metres / 3.6; vec3 tar = lay(asphalt, q, two * .7); ground = mix(ground, tar, tarred * .93); relief = mix(relief, texture(asphalt_n, q).rgb, tarred);
            float stripe = smoothstep(.17, .10, abs(road - .22)) * smoothstep(.38, .55, broken); ground = mix(ground, vec3(.36, .25, .07), stripe * tarred * .55);
            ground *= mix(1., .45, smoothstep(sea + .5, sea - .2, high));
            ground *= .92;
        }
        """;
    private const string Program = """
        shader_type spatial;
        render_mode cull_back;
        """ + "\n" + LandLook + "\n" + """
        varying vec2 at;
        varying float high;
        varying vec3 lie;
        varying vec3 world;
        uniform bool here_on = false;
        uniform vec2 here_middle;
        uniform vec2 here_half;
        uniform bool gorge_on = false;
        uniform sampler2D gorge : hint_default_black, filter_linear, repeat_disable;
        uniform vec2 gorge_origin;
        uniform float gorge_width = 1.;

        void vertex() {
            // The land turns into its coarser self on the way out, so that nothing changes on the day the patches are changed.
            { vec3 stood = (MODEL_MATRIX * vec4(VERTEX, 1)).xyz; float turned = smoothstep(CUSTOM0.w * .62, CUSTOM0.w * .84, distance(stood.xz, MAIN_CAM_INV_VIEW_MATRIX[3].xz)); VERTEX.y += CUSTOM0.x * turned; NORMAL = normalize(mix(NORMAL, vec3(CUSTOM0.y, sqrt(max(0., 1. - CUSTOM0.y * CUSTOM0.y - CUSTOM0.z * CUSTOM0.z)), CUSTOM0.z), turned)); }
            at = UV; high = VERTEX.y; lie = NORMAL; world = (MODEL_MATRIX * vec4(VERTEX, 1)).xyz;
            if (here_on) { vec2 off = here_half - abs(world.xz - here_middle); VERTEX.y -= .7 * smoothstep(0., 3.5, min(off.x, off.y)); }
            TANGENT = normalize(vec3(.8660254, 0, .5) - NORMAL * dot(NORMAL, vec3(.8660254, 0, .5))); BINORMAL = normalize(cross(NORMAL, TANGENT));
        }

        void fragment() {
            if (gorge_on && texture(gorge, (world.xz - gorge_origin) / gorge_width).r > .5) discard;
            float away = clamp(length(VERTEX) / 260., 0., 1.); vec3 ground, relief; land_look(at, high, normalize(lie), away, ground, relief);
            ALBEDO = ground; NORMAL_MAP = relief; NORMAL_MAP_DEPTH = mix(.65, .3, away); ROUGHNESS = .95; SPECULAR = .18;
        }
        """;

    private const string SeaProgram = """
        shader_type spatial;
        render_mode cull_disabled;
        uniform sampler2D waves : filter_linear_mipmap_anisotropic, repeat_enable;
        varying vec3 place;
        void vertex() { place = (MODEL_MATRIX * vec4(VERTEX, 1)).xyz; }
        void fragment() {
            vec2 p = place.xz * .045; float far = clamp(length(VERTEX) / 500., 0., 1.);
            vec3 a = texture(waves, p + TIME * vec2(.011, .006)).rgb, b = texture(waves, p.yx * 1.7 - TIME * vec2(.008, .013)).rgb;
            NORMAL_MAP = normalize((a + b) * .5); NORMAL_MAP_DEPTH = mix(.9, .25, far);
            ALBEDO = vec3(.028, .062, .068); ROUGHNESS = .12; METALLIC = 0.; SPECULAR = .6;
        }
        """;
}
