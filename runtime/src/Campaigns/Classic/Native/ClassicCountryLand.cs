using Godot;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>Draws the land and the sea. All of the land is there from the first moment, in one form, as far as it goes.</summary>
internal sealed partial class ClassicCountryLand : Node3D
{
    // A tile has so many cells along each side.
    private const int Cells = 64;
    private ClassicCountryTerrain _map = null!;
    private ShaderMaterial _ground = null!;
    /// <summary>What the land itself is drawn with, everything but heaped earth and water.</summary>
    internal ShaderMaterial Ground => _ground;
    private readonly Dictionary<Vector2I, MeshInstance3D> _tiles = [];
    private static readonly int[] Corners = Order();

    internal void Configure(ClassicCountryTerrain map, ClassicOwnedWorldAssets assets)
    {
        Name = "ClassicCountryLand";
        _map = map;
        _ground = new ShaderMaterial { Shader = NativeHold.Keep(new Shader { Code = Program }) };
        void Set(string name, Variant value)
        {
            _ground.SetShaderParameter(name, value);
            _look.Add((name, value));
        }
        void Texture(string name, string path) => Set(name, assets.Texture("textures/landscape/" + path + ".dds"));
        Texture("dirt", "dirtwasteland01");
        Texture("dirt_n", "dirtwasteland01_n");
        Texture("scrub", "scrubdirtcanyon01");
        Texture("scrub_n", "scrubdirtcanyon01_n");
        Texture("stony", "dirtpebblescanyon01");
        Texture("stony_n", "dirtpebblescanyon01_n");
        Texture("rock", "nv_rocks/nv_rockformations_01_d");
        Texture("rock_n", "nv_rocks/nv_rockformations_01_n");
        Texture("scree", "rockcanyonrubbledes01");
        Texture("scree_n", "rockcanyonrubble01_n");
        Texture("asphalt", "asphaltwasteland01");
        Texture("asphalt_n", "asphaltwasteland01_n");
        Texture("sand", "watersandnv01");
        Texture("sand_n", "watersandnv01_n");
        using var paint = Image.CreateFromData(map.Width, map.Height, false, Image.Format.Rgba8, map.Colours);
        paint.GenerateMipmaps();
        var marks = new byte[map.Width * map.Height * 4];
        for (var index = 0; index < map.Road.Length; index++)
        {
            (marks[index * 4], marks[index * 4 + 1]) = ((byte)Math.Min(255, map.Road[index] * 16), (byte)(map.Rugged[index] * 255));
            (marks[index * 4 + 2], marks[index * 4 + 3]) = ((byte)(map.Washes[index] * 255), (byte)Math.Clamp(128 + map.Hollow[index] * 12, 0, 255));
        }
        using var ways = Image.CreateFromData(map.Width, map.Height, false, Image.Format.Rgba8, marks);
        Set("paint", NativeHold.Keep(ImageTexture.CreateFromImage(paint)));
        Set("marks", NativeHold.Keep(ImageTexture.CreateFromImage(ways)));
        using var covers = Image.CreateFromData(map.Width, map.Height, false, Image.Format.Rgba8, Covers(map));
        Set("covers", NativeHold.Keep(ImageTexture.CreateFromImage(covers)));
        Set("extent", new Vector2(map.Width, map.Height));
        Set("sea", ClassicCountryMap.Sea);
        var water = NativeHold.Keep(new ShaderMaterial { Shader = NativeHold.Keep(new Shader { Code = SeaProgram }) });
        water.SetShaderParameter("waves", assets.Texture("textures/landscape/watersandnv01_n.dds"));
        // Shore colour and breakers follow the raised terrain, including any local changes to the coast.
        var level = new byte[map.Heights.Length * sizeof(float)];
        Buffer.BlockCopy(map.Heights, 0, level, 0, level.Length);
        using var bed = Image.CreateFromData(map.Width, map.Height, false, Image.Format.Rf, level);
        water.SetShaderParameter("bed", NativeHold.Keep(ImageTexture.CreateFromImage(bed)));
        water.SetShaderParameter("east", ClassicCountryMap.East / ClassicCountryMap.Metres);
        water.SetShaderParameter("south", ClassicCountryMap.South / ClassicCountryMap.Metres);
        var middle = ClassicCountryMap.Ground(new Vector2(map.Width, map.Height) / 2);
        water.SetShaderParameter("centre", middle);
        water.SetShaderParameter("sea_level", ClassicCountryMap.Sea);
        AddChild(new MeshInstance3D { Name = "Sea", Mesh = NativeHold.Keep(new PlaneMesh { Size = Vector2.One * 14000, SubdivideDepth = 20, SubdivideWidth = 20 }), Position = new(middle.X, ClassicCountryMap.Sea, middle.Y), MaterialOverride = water, CastShadow = GeometryInstance3D.ShadowCastingSetting.Off, Layers = ClassicWorldPreview.PresentationLayer });
        Lay(Vector2I.Zero, new Vector2I(map.Width, map.Height) / Cells);
        LayBeyond();
    }

    // Dry lake crust, blown sand and distance to placed road surfaces.
    private static byte[] Covers(ClassicCountryTerrain map)
    {
        var covers = new byte[map.Width * map.Height * 4];
        Parallel.For(0, map.Height, y =>
        {
            for (var x = 0; x < map.Width; x++)
            {
                var (crust, sand) = map.Cover(x, y);
                var at = (y * map.Width + x) * 4;
                covers[at] = (byte)(crust * 255);
                covers[at + 1] = (byte)(sand * 255);
            }
        });
        ClassicSitePaving.Shoulders(covers, map.Width, map.Height, map.Sites.SelectMany(site => site.Paving));
        return covers;
    }

    private readonly List<(string Name, Variant Value)> _look = [];
    /// <summary>Gives the ground of a town everything it needs to look like the land it stands on.</summary>
    internal void Lend(ShaderMaterial ground) { foreach (var (name, value) in _look) ground.SetShaderParameter(name, value); }

    private ShaderMaterial? _drift;
    /// <summary>The land's own earth, for what the wind has heaped over things that stand on it.</summary>
    internal ShaderMaterial Drift()
    {
        if (_drift is not null) return _drift;
        _drift = NativeHold.Keep(new ShaderMaterial { Shader = NativeHold.Keep(new Shader { Code = DriftProgram }) });
        Lend(_drift);
        _drift.SetShaderParameter("map_east", ClassicCountryMap.East / ClassicCountryMap.Metres);
        _drift.SetShaderParameter("map_south", ClassicCountryMap.South / ClassicCountryMap.Metres);
        return _drift;
    }

    /// <summary>The whole land has been moved in the world. Heaped earth still has the colours of the spot on the map it lies at.</summary>
    internal void Moved(Vector3 origin)
    {
        Drift().SetShaderParameter("country", origin);
        _ground.SetShaderParameter("country_origin", new Vector2(origin.X, origin.Z));
    }

    // A fully drawn town can already be visible while the player is still in the
    // countryside. Its void moves with the town, independent of the active MAP.
    private readonly Dictionary<ClassicGorge, Vector2> _cuts = [];

    internal void Cut(ClassicGorge gorge, Vector3? relative)
    {
        if (relative is { } spot)
        {
            var at = ClassicGorge.Origin + new Vector2(spot.X, spot.Z);
            if (_cuts.TryGetValue(gorge, out var prior) && prior.DistanceSquaredTo(at) < 1e-6f) return;
            _cuts[gorge] = at;
        }
        else if (!_cuts.Remove(gorge)) return;

        _ground.SetShaderParameter("gorge_count", _cuts.Count);
        if (_cuts.Count == 0)
        {
            _ground.SetShaderParameter("gorge", default);
            _ground.SetShaderParameter("banks", default);
            return;
        }
        _ground.SetShaderParameter("gorge_width", ClassicGorge.MaskWidth);
        using var banks = Image.CreateEmpty(_cuts.Count, 1, false, Image.Format.Rgf);
        var index = 0;
        foreach (var at in _cuts.Values) banks.SetPixel(index++, 0, new Color(at.X, at.Y, 0));
        _ground.SetShaderParameter("banks", NativeHold.Keep(ImageTexture.CreateFromImage(banks)));
        if (_cuts.Count == 1)
        {
            _ground.SetShaderParameter("gorge", _cuts.Keys.First().Mask);
            return;
        }
        // Pack only the active cuts. There is no campaign or map-specific slot.
        const int side = ClassicGorge.MaskSide;
        using var atlas = Image.CreateEmpty(side * _cuts.Count, side, false, Image.Format.L8);
        index = 0;
        foreach (var cut in _cuts.Keys)
        {
            using var mask = cut.Mask.GetImage();
            atlas.BlitRect(mask, new(0, 0, side, side), new(index++ * side, 0));
        }
        _ground.SetShaderParameter("gorge", NativeHold.Keep(ImageTexture.CreateFromImage(atlas)));
    }

    /// <summary>Where a map lies on the land, the land lies a little lower.</summary>
    internal void Under(bool here)
    {
        _ground.SetShaderParameter("here_on", here);
        _ground.SetShaderParameter("here_middle", new Vector2(ClassicCountry.Middle.X, ClassicCountry.Middle.Z));
        _ground.SetShaderParameter("here_half", new Vector2(ClassicCountryMap.HalfAcross, ClassicCountryMap.HalfAlong));
    }

    /// <summary>The ground has changed round a spot of the map: it is drawn anew there.</summary>
    internal void Renew(Vector2 at)
    {
        var reach = Vector2.One * (new Vector2(ClassicCountryMap.HalfAcross, ClassicCountryMap.HalfAlong).Length() + 60) / ClassicCountryMap.Metres;
        var last = new Vector2I(_map.Width, _map.Height) / Cells;
        Lay(((Vector2I)((at - reach) / Cells).Floor()).Clamp(Vector2I.Zero, last), ((Vector2I)((at + reach) / Cells).Floor()).Clamp(Vector2I.Zero, last));
    }

    private void Lay(Vector2I first, Vector2I last)
    {
        var tiles = (from y in Enumerable.Range(first.Y, last.Y - first.Y + 1) from x in Enumerable.Range(first.X, last.X - first.X + 1) select new Vector2I(x, y)).ToArray();
        foreach (var (tile, shape) in tiles.AsParallel().Select(tile => (tile, Shape(tile * Cells, Vector2I.One))).ToArray())
        {
            if (_tiles.TryGetValue(tile, out var before)) before.QueueFree();
            _tiles[tile] = Drawn(tile * Cells, shape);
        }
    }

    // Rings of tiles lie round the map, each as deep again as the one before it and its cells as much larger. Along the map a tile is only as
    // long as lets a whole number of them fill the side.
    private void LayBeyond()
    {
        var from = Vector2I.Zero;
        var to = (new Vector2I(_map.Width, _map.Height) / Cells + Vector2I.One) * Cells;
        var tiles = new List<(Vector2I Corner, Vector2I Step)>();
        for (var step = 2; to.X - _map.Width < ClassicCountryMap.Outskirts; step *= 2)
        {
            var deep = step * Cells;
            var across = Along(from.X, to.X, step).ToArray();
            var down = Along(from.Y, to.Y, step).Prepend((from.Y - deep, step)).Append((to.Y, step)).ToArray();
            foreach (var (x, wide) in across) tiles.AddRange([(new(x, from.Y - deep), new(wide, step)), (new(x, to.Y), new(wide, step))]);
            foreach (var (y, tall) in down) tiles.AddRange([(new(from.X - deep, y), new(step, tall)), (new(to.X, y), new(step, tall))]);
            from -= Vector2I.One * deep;
            to += Vector2I.One * deep;
        }
        foreach (var (corner, shape) in tiles.AsParallel().Select(tile => (tile.Corner, Shape(tile.Corner, tile.Step))).ToArray()) Drawn(corner, shape);

        static IEnumerable<(int At, int Step)> Along(int from, int to, int step)
        {
            while ((to - from) / Cells % step != 0) step /= 2;
            for (var at = from; at < to; at += step * Cells) yield return (at, step);
        }
    }

    private MeshInstance3D Drawn(Vector2I corner, (Vector3[] Points, Vector3[] Normals, Vector2[] Places) shape)
    {
        using var arrays = new Godot.Collections.Array();
        arrays.Resize((int)Mesh.ArrayType.Max);
        (arrays[(int)Mesh.ArrayType.Vertex], arrays[(int)Mesh.ArrayType.Normal], arrays[(int)Mesh.ArrayType.TexUV], arrays[(int)Mesh.ArrayType.Index]) = (shape.Points, shape.Normals, shape.Places, Corners);
        var mesh = NativeHold.Keep(new ArrayMesh());
        mesh.AddTriangles(arrays);
        var ground = ClassicCountryMap.Ground(corner);
        var tile = new MeshInstance3D { Mesh = mesh, MaterialOverride = _ground, Position = new(ground.X, 0, ground.Y), Layers = ClassicWorldPreview.PresentationLayer };
        AddChild(tile);
        return tile;
    }

    // One row beyond each edge hangs down, so that no gap opens towards a tile with larger cells.
    private (Vector3[] Points, Vector3[] Normals, Vector2[] Places) Shape(Vector2I corner, Vector2I step)
    {
        const int side = Cells + 3;
        var (points, normals, places) = (new Vector3[side * side], new Vector3[side * side], new Vector2[side * side]);
        for (var row = 0; row < side; row++)
            for (var column = 0; column < side; column++)
            {
                var off = new Vector2I(Math.Clamp(column - 1, 0, Cells), Math.Clamp(row - 1, 0, Cells)) * step;
                var at = corner + off;
                var ground = ClassicCountryMap.Ground(off);
                var hangs = column is 0 or side - 1 || row is 0 or side - 1;
                var index = row * side + column;
                (points[index], normals[index], places[index]) = (new(ground.X, _map.Cell(at.X, at.Y) - (hangs ? 2.5f * Math.Max(step.X, step.Y) : 0), ground.Y), Lie(at.X, at.Y), at);
            }
        return (points, normals, places);
    }

    private Vector3 Lie(int x, int y)
    {
        float east = (_map.Cell(x + 1, y) - _map.Cell(x - 1, y)) / (2 * ClassicCountryMap.Metres), south = (_map.Cell(x, y + 1) - _map.Cell(x, y - 1)) / (2 * ClassicCountryMap.Metres);
        return new Vector3(-east * ClassicCountryMap.East.X - south * ClassicCountryMap.South.X, 1, -east * ClassicCountryMap.East.Y - south * ClassicCountryMap.South.Y).Normalized();
    }

    private static int[] Order()
    {
        const int side = Cells + 3;
        var order = new List<int>();
        for (var y = 0; y + 1 < side; y++) for (var x = 0; x + 1 < side; x++)
        {
            var at = y * side + x;
            order.AddRange([at, at + 1, at + side, at + 1, at + side + 1, at + side]);
        }
        return [.. order];
    }

    /// <summary>What the land looks like at a spot of the world map. The ground of a town that nobody paved uses it too, so that the two are one.</summary>
    internal const string LandLook = """
        uniform sampler2D paint : source_color, filter_linear_mipmap, repeat_disable;
        uniform sampler2D marks : filter_linear, repeat_disable;
        uniform sampler2D covers : filter_linear, repeat_disable;
        uniform sampler2D dirt : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
        uniform sampler2D dirt_n : filter_linear_mipmap_anisotropic, repeat_enable;
        uniform sampler2D scrub : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
        uniform sampler2D scrub_n : filter_linear_mipmap_anisotropic, repeat_enable;
        uniform sampler2D stony : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
        uniform sampler2D stony_n : filter_linear_mipmap_anisotropic, repeat_enable;
        uniform sampler2D scree : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
        uniform sampler2D scree_n : filter_linear_mipmap_anisotropic, repeat_enable;
        uniform sampler2D rock : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
        uniform sampler2D rock_n : filter_linear_mipmap_anisotropic, repeat_enable;
        uniform sampler2D asphalt : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
        uniform sampler2D asphalt_n : filter_linear_mipmap_anisotropic, repeat_enable;
        uniform sampler2D sand : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
        uniform sampler2D sand_n : filter_linear_mipmap_anisotropic, repeat_enable;
        uniform vec2 extent;
        uniform float sea;

        """ + ClassicGroundPatches.Look + """
        // The stuff at a spot, its picture so many metres wide. The steps are how far the next dot of the screen is from it, across and down.
        vec3 lay(sampler2D stuff, vec2 metres, mat2 steps, float wide, Patches from) {
            vec2 p = metres / wide; steps /= wide;
            mat2 a = from.turn_one * steps, b = from.turn_two * steps, c = from.turn_three * steps;
            return textureGrad(stuff, from.turn_one * p + from.one, a[0], a[1]).rgb * from.shares.x + textureGrad(stuff, from.turn_two * p + from.two, b[0], b[1]).rgb * from.shares.y
                + textureGrad(stuff, from.turn_three * p + from.three, c[0], c[1]).rgb * from.shares.z;
        }
        // The bumps of the stuff, which lean the way each patch is turned.
        vec3 lay_bumps(sampler2D stuff, vec2 metres, mat2 steps, float wide, Patches from) {
            vec2 p = metres / wide; steps /= wide; mat2 a = from.turn_one * steps, b = from.turn_two * steps, c = from.turn_three * steps;
            vec3 one = textureGrad(stuff, from.turn_one * p + from.one, a[0], a[1]).rgb, two = textureGrad(stuff, from.turn_two * p + from.two, b[0], b[1]).rgb, three = textureGrad(stuff, from.turn_three * p + from.three, c[0], c[1]).rgb;
            one.xy = (one.xy - .5) * from.turn_one + .5; two.xy = (two.xy - .5) * from.turn_two + .5; three.xy = (three.xy - .5) * from.turn_three + .5;
            return one * from.shares.x + two * from.shares.y + three * from.shares.z;
        }

        // How far a spot is from the nearest crack in dried mud whose plates are one across. (Quilez, "Voronoi edges", 2012)
        float cracked(vec2 p) {
            vec2 cell = floor(p), inside = fract(p), nearest = vec2(0.), to = vec2(0.); float best = 9.;
            for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) {
                vec2 next = vec2(float(x), float(y)), off = next + elsewhere(cell + next) - inside; float far = dot(off, off);
                if (far < best) { best = far; nearest = next; to = off; }
            }
            best = 9.;
            for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) {
                vec2 next = nearest + vec2(float(x), float(y)), off = next + elsewhere(cell + next) - inside;
                if (dot(off - to, off - to) > .0001) best = min(best, dot(.5 * (off + to), normalize(off - to)));
            }
            return best;
        }
        // The same cracks as a share of darkness, gone once they are finer than the dots of the screen.
        float cracks(vec2 metres, float wide, float gap, mat2 steps) {
            float dot_wide = length(steps[0]) + length(steps[1]);
            if (dot_wide >= wide * .5) return 0.;
            return (1. - smoothstep(gap * .4, gap + dot_wide * .7, cracked(metres / wide) * wide)) * (1. - smoothstep(wide * .16, wide * .5, dot_wide));
        }

        void land_look(vec2 at, float high, vec3 up, float away, out vec3 ground, out vec3 relief) {
            // Beyond the edge the land takes on the look of open hills, in the colours that edge has on the whole.
            vec2 metres = at * 3., inside = clamp(at, vec2(1.), extent - 2.), where = (inside + .5) / extent; float past = length(at - inside); float slope = 1. - up.y; mat2 steps = mat2(dFdx(metres), dFdy(metres));
            vec3 terrain = vec3(metres.x, high, metres.y);
            vec3 dpdx = dFdx(terrain), dpdy = dFdy(terrain);
            vec3 plane = abs(cross(dpdx, dpdy));
            plane /= max(.000000001, length(plane));
            vec4 mark = mix(texture(marks, where), vec4(1., .6, 0., .5), smoothstep(0., 24., past)); float road = mark.r * 16. * 3.; float wild = mark.g;
            float patches = field(metres * .021), fine = field(metres * .17), silt = grain(metres * 1.3) * .5 + grain(metres * 3.1) * .5; Patches from = patches_at(metres);
            // What lies where follows the water: scrub in the hollows and along the washes, bare stones on the brows, sand and gravel where it runs.
            float hollow = (mark.a - .5) * 21., wash = mark.b; float bed = smoothstep(.3, .74, wash + (fine - .5) * .3 + (silt - .5) * .35), damp = smoothstep(.02, .42, wash) * .8 + clamp(hollow * .16, -.35, .4) - wild * .35;
            ground = lay(dirt, metres, steps, 4.3, from); relief = lay_bumps(dirt_n, metres, steps, 4.3, from); vec3 bare = ground;
            float w = smoothstep(.15, .95, clamp(-hollow * .13, -.2, .5) + wild * .45 + slope * 3. + (field(metres * .035 + 40.) - .5) * .7 + (fine - .5) * .4 + .12);
            if (w > .003) { ground = mix(ground, lay(stony, metres, steps, 4.8, from), w); relief = mix(relief, lay_bumps(stony_n, metres, steps, 4.8, from), w); }
            w = smoothstep(.1, .95, damp + (patches - .5) * .8 + (fine - .5) * .5) * .8;
            if (w > .003) { ground = mix(ground, lay(scrub, metres, steps, 3.9, from) * vec3(1.16, 1.07, .92), w); relief = mix(relief, lay_bumps(scrub_n, metres, steps, 3.9, from), w); }
            if (bed > .003) { ground = mix(ground, mix(lay(sand, metres, steps, 4.3, from), bare, .5) * vec3(1.34, 1.27, 1.12), bed * .9); relief = mix(relief, lay_bumps(sand_n, metres, steps, 4.3, from), bed * .85); }
            // Where the wind has taken all that was loose a pavement of small dark stones is left.
            float worn = smoothstep(.5, .62, field(metres * .013 + 90.) + (fine - .5) * .16) * (1. - smoothstep(.02, .3, wash)) * (1. - wild * .6);
            if (worn > .003) { ground = mix(ground, lay(stony, metres, steps, 3.4, from) * vec3(.74, .69, .67), worn * .85); relief = mix(relief, lay_bumps(stony_n, metres, steps, 3.4, from), worn); }
            // Every shower leaves threads of pale silt that run together and lose themselves again.
            float thread = abs(field(metres * .024 + vec2(3., 60.)) - .5) + (fine - .5) * .02; float silted = smoothstep(.022, .006, thread) * smoothstep(.42, .56, field(metres * .007 + 20.)) * (1. - bed) * smoothstep(.12, .04, slope);
            if (silted > .003) ground = mix(ground, bare * vec3(1.32, 1.24, 1.08), silted * .8);
            // The straw of last spring's grass gives whole flats its colour.
            float straw = smoothstep(.46, .66, field(metres * .009 + 130.) + (fine - .5) * .3) * (1. - worn) * (1. - bed) * smoothstep(.2, .08, slope); ground *= mix(vec3(1.), vec3(1.3, 1.17, .82), straw * .7);
            // Whole districts have an earth of their own: ochre, grey or red.
            float district = field(metres * .0019 + 7.), other = field(metres * .0031 + 70.);
            ground *= mix(mix(vec3(1.), vec3(1.24, .95, .74), smoothstep(.45, .68, district)), vec3(1.03, .94, .93), smoothstep(.55, .32, district)) * mix(.82, 1.2, other);
            // Low ground by the sea is greener, high ground paler.
            ground *= mix(mix(vec3(1.06, .98, .94), vec3(.98, 1., .86), smoothstep(sea + 12., sea + 3., high)), vec3(1.07, 1.05, 1.02), smoothstep(30., 90., high));
            // Slopes are covered with what has come down from the rock above them.
            float fallen = smoothstep(.05, .16, slope + (fine - .5) * .1 + (patches - .5) * .08);
            if (fallen > .003) {
                vec3 rubble = lay(scree, metres, steps, 5.2, from); rubble = mix(vec3(dot(rubble, vec3(.3, .59, .11))) * vec3(1.12, 1., .84), rubble, .35);
                ground = mix(ground, rubble * 1.35, fallen); relief = mix(relief, lay_bumps(scree_n, metres, steps, 5.2, from), fallen);
            }
            // The colours of the old map show through from far and near.
            vec4 painted = textureLod(paint, where, 3.2 + log2(1. + past * .15)); vec3 old = painted.rgb; float light = max(.02, dot(old, vec3(.3, .59, .11)));
            vec3 tint = clamp(old / light, vec3(.45), vec3(1.75));
            // The rings drawn round the old towns and its violet shadows are ink, not ground.
            tint.g = min(tint.g, tint.r * 1.03); tint.b = min(tint.b, tint.r * .84);
            // The floor of every open map of both games is one warm earth; the land leans that way too.
            tint = mix(tint, vec3(1.32, .9, .62), .35); ground *= mix(vec3(1), tint, .5) * mix(1., clamp(light * 5.2, .62, 1.35), .5);
            // The bed of a dry lake is one pale crust, split into plates and those into smaller ones. Blown sand is ribbed by the wind.
            vec3 deposits = texture(covers, where).rgb * (1. - smoothstep(0., 24., past));
            vec2 cover = deposits.rg; cover *= mix(vec2(1.), smoothstep(vec2(.2), vec2(.75), cover + (fine - .5) * .6), step(cover, vec2(.98)));
            if (cover.r > .003) {
                vec3 crust = mix(bare, vec3(dot(bare, vec3(.3, .59, .11))), .55) * vec3(1.62, 1.52, 1.33) * mix(.84, 1.12, patches) * mix(vec3(1.), tint, .2);
                // Ridges in the silt deflect the faults. The thinnest plates crumble into the surrounding soil.
                vec2 fault = metres + (vec2(fine, field(metres * .25 + 19.)) - .5) * .81;
                fault += (vec2(silt, grain(metres * 2.3 + 13.)) - .5) * .054;
                float split = cracks(fault, 1.85, .032, steps) * .72;
                split = max(split, cracks(fault * 1.02 + 40., .39, .013, steps) * smoothstep(.18, .62, fine));
                crust *= 1. - .48 * split;
                ground = mix(ground, crust, cover.r); relief = mix(relief, vec3(.5, .5, 1.), cover.r * .7);
            }
            if (cover.g > .003) {
                float ribs = sin(dot(metres, vec2(.94, .34)) * 13. + field(metres * .4) * 9.), seen = smoothstep(.22, .05, length(steps[0]) + length(steps[1]));
                vec3 blown = lay(sand, metres, steps, 4.3, from); ground = mix(ground, vec3(dot(blown, vec3(.3, .59, .11))) * vec3(1.5, 1.14, .74) * (1. + .09 * ribs * seen), cover.g);
                relief = mix(relief, vec3(.5 + .12 * ribs * seen, .5, 1.), cover.g * .85);
            }
            // Bare rock in its beds where it is steep, laid on from the side it faces.
            float steep = smoothstep(.17, .25, slope + (fine - .5) * .16 + (patches - .5) * .08) * (1. - cover.g);
            if (steep > .003) {
                // A smoothed normal on a shelf can still point towards the adjoining cliff.
                // Weight each projection by the area of the actual triangle it can cover.
                // In particular a vertical projection gets no weight on a horizontal ledge.
                vec3 surface = vec3(dot(up.xz, vec2(.8660254, .5)), up.y, dot(up.xz, vec2(-.5, .8660254)));
                vec3 weights = plane * plane * (abs(surface) + plane * .5);
                weights /= max(.000001, weights.x + weights.y + weights.z);
                vec3 stone = vec3(0.), delta = vec3(0.); float shape = 0.;
                for (int side = 0; side < 3; side++) {
                    float share = weights[side]; if (share < .002) continue;
                    vec3 east = side == 0 ? vec3(0.,0.,1.) : vec3(1.,0.,0.);
                    vec3 down = side == 1 ? vec3(0.,0.,1.) : vec3(0.,-1.,0.);
                    vec2 face = vec2(dot(terrain, east), dot(terrain, down));
                    mat2 face_steps = mat2(vec2(dot(dpdx, east), dot(dpdx, down)), vec2(dot(dpdy, east), dot(dpdy, down)));
                    Patches face_from = patches_at(face * .3);
                    face_from.turn_one = face_from.turn_two = face_from.turn_three = mat2(1.);
                    stone += lay(rock, face, face_steps, 11., face_from) * share;
                    vec2 slope_xy = lay(rock_n, face, face_steps, 11., face_from).xy * 2. - 1.;
                    delta += (east * slope_xy.x - down * slope_xy.y) * share;
                    vec2 scale = vec2(67., 43.);
                    shape += dot(textureGrad(rock, face / scale + .37, face_steps[0] / scale, face_steps[1] / scale).rgb, vec3(.3, .59, .11)) * share;
                }
                vec3 across = normalize(vec3(1.,0.,0.) - surface * surface.x);
                vec3 along = cross(surface, across);
                vec3 bumps = vec3(.5 + .5 * dot(delta, across), .5 + .5 * dot(delta, along), 1.);
                // Some beds are darker than others, and all of them have bent.
                float layer = field(vec2(high * .11 + patches * 2.5, metres.x * .004 + metres.y * .003));
                stone *= clamp(shape * 16., .45, 1.7);
                ground = mix(ground, stone * mix(1.35, 2.3, layer) * mix(vec3(1), tint, .3), steep); relief = mix(relief, bumps, steep);
            }
            // Where a bomb came down the earth has run to dark glass, greenish, with ash blown over it.
            float burnt = smoothstep(.12, .85, 1. - painted.a + (patches - .5) * .5) * (1. - painted.a); if (burnt > .003) {
                float grey = dot(ground, vec3(.3, .59, .11)); vec3 ash = vec3(grey) * vec3(.62, .6, .54), glass = vec3(grey) * vec3(.2, .25, .2);
                ground = mix(ground, mix(ash, glass, smoothstep(.45, .62, fine * .5 + patches * .5)), burnt);
            }
            float beach = smoothstep(sea + 2.6, sea + 1.1, high + fine * .8); if (beach > .003) { ground = mix(ground, lay(sand, metres, steps, 4.3, from) * vec3(1.05, 1., .88), beach); relief = mix(relief, lay_bumps(sand_n, metres, steps, 4.3, from), beach); }
            // What is left of the road: broken asphalt with dirt washed over it.
            float broken = field(metres * .33 + 11.); float edge = 4.1 + (broken - .5) * 2.6; float tarred = smoothstep(edge + .35, edge - .35, road) * mix(.6, 1., smoothstep(.78, .62, patches * .3 + broken * .7));
            float track = smoothstep(9.5, 3.6, road + (fine - .5) * 7. + (broken - .5) * 3.); if (track > .003) ground = mix(ground, lay(dirt, metres, steps, 3.3, from) * .9 * mix(vec3(1), tint, .5), track * .6);
            float highway = tarred;
            // A collapsed shoulder has grit and flecks of aggregate close to
            // the pavement. Use the nearest surface, even at staggered joints.
            if (deposits.b > .06) {
                float spill = deposits.b + deposits.b * ((fine - .5) * .52 + (silt - .5) * .29 + (broken - .5) * .68);
                float dust = smoothstep(.18, .85, spill);
                float bits = smoothstep(.6, 1.04, spill + (silt - .5) * .52);
                vec3 ballast = lay(stony, metres, steps, 3.1, from) * vec3(.87, .79, .69);
                ground = mix(ground, ballast, dust * .68);
                relief = mix(relief, lay_bumps(stony_n, metres, steps, 3.1, from), dust * .62);
                tarred = max(tarred, bits * .76);
            }
            if (tarred > .003) {
                // The sun has bleached the tar.
                vec3 tar = lay(asphalt, metres, steps, 3.6, from); ground = mix(ground, mix(vec3(dot(tar, vec3(.3, .59, .11))), tar, .3) * vec3(1.32, 1.24, 1.12), tarred * .93);
                relief = mix(relief, lay_bumps(asphalt_n, metres, steps, 3.6, from), tarred);
            }
            float stripe = smoothstep(.17, .10, abs(road - .22)) * smoothstep(.38, .55, broken); ground = mix(ground, vec3(.36, .25, .07), stripe * highway * .55);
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
        uniform int gorge_count = 0;
        uniform vec2 country_origin;
        uniform sampler2D banks : filter_nearest, repeat_disable;
        uniform sampler2D gorge : hint_default_black, filter_linear, repeat_disable;
        uniform float gorge_width = 1.;

        void vertex() {
            at = UV; high = VERTEX.y; lie = NORMAL; world = (MODEL_MATRIX * vec4(VERTEX, 1)).xyz;
            if (here_on) { vec2 off = here_half - abs(world.xz - here_middle); VERTEX.y -= .7 * smoothstep(0., 3.5, min(off.x, off.y)); }
            TANGENT = normalize(vec3(.8660254, 0, .5) - NORMAL * dot(NORMAL, vec3(.8660254, 0, .5))); BINORMAL = normalize(cross(NORMAL, TANGENT));
        }

        void fragment() {
            for (int i = 0; i < gorge_count; i++) {
                vec2 offset = texelFetch(banks, ivec2(i, 0), 0).rg;
                vec2 uv = (world.xz - country_origin - offset) / gorge_width;
                if (min(uv.x, uv.y) < 0. || max(uv.x, uv.y) >= 1.) continue;
                vec2 cell = clamp(uv, vec2(.0005), vec2(.9995));
                if (textureLod(gorge, vec2((float(i) + cell.x) / float(gorge_count), cell.y), 0.).r > .5) discard;
            }
            float away = clamp(length(VERTEX) / 260., 0., 1.); vec3 ground, relief; land_look(at, high, normalize(lie), away, ground, relief);
            ALBEDO = ground; NORMAL_MAP = relief; NORMAL_MAP_DEPTH = mix(.65, .12, sqrt(away)); ROUGHNESS = .95; SPECULAR = .18;
        }
        """;

    private const string DriftProgram = """
        shader_type spatial;
        render_mode cull_back;
        """ + "\n" + LandLook + "\n" + """
        uniform vec2 map_east;
        uniform vec2 map_south;
        uniform vec3 country;
        varying vec3 world;
        varying vec3 lie;

        void vertex() {
            world = (MODEL_MATRIX * vec4(VERTEX, 1)).xyz - country; lie = normalize(MODEL_NORMAL_MATRIX * NORMAL);
            TANGENT = normalize(vec3(1, 0, 0) - NORMAL * NORMAL.x); BINORMAL = normalize(cross(NORMAL, TANGENT));
        }

        void fragment() {
            // It is the same loose earth as on the level round it, however steep it lies: no scree and no rock.
            vec3 up = normalize(vec3(lie.x * .05, 1., lie.z * .05));
            float away = clamp(length(VERTEX) / 260., 0., 1.); vec3 ground, relief;
            land_look(vec2(dot(world.xz, map_east), dot(world.xz, map_south)), world.y, up, away, ground, relief);
            ALBEDO = ground; NORMAL_MAP = relief; NORMAL_MAP_DEPTH = mix(.65, .12, sqrt(away)); ROUGHNESS = .95; SPECULAR = .18;
        }
        """;

    private const string SeaProgram = """
        shader_type spatial;
        render_mode cull_disabled;
        uniform sampler2D waves : filter_linear_mipmap_anisotropic, repeat_enable;
        uniform sampler2D bed : filter_nearest, repeat_disable;
        uniform vec2 east;
        uniform vec2 south;
        uniform vec2 centre;
        uniform float sea_level;
        varying vec2 sea_position;
        // The country origin moves when the player crosses into town. Keep the surf in map coordinates.
        void vertex() { sea_position = VERTEX.xz + centre; }
        void fragment() {
            vec2 cells = vec2(dot(sea_position, east), dot(sea_position, south));
            vec2 size = vec2(textureSize(bed, 0));
            // Follow the same diagonal and two planes as the land and player collision.
            vec2 on_map = clamp(cells, vec2(0.), size - 1.);
            ivec2 base = ivec2(min(floor(on_map), size - 2.));
            vec2 uv = on_map - vec2(base);
            float northwest = texelFetch(bed, base, 0).r;
            float northeast = texelFetch(bed, base + ivec2(1,0), 0).r;
            float southwest = texelFetch(bed, base + ivec2(0,1), 0).r;
            float southeast = texelFetch(bed, base + ivec2(1,1), 0).r;
            float bottom = uv.x + uv.y <= 1.
                ? northwest + (northeast - northwest) * uv.x + (southwest - northwest) * uv.y
                : southeast + (southwest - southeast) * (1. - uv.x) + (northeast - southeast) * (1. - uv.y);
            float outside = length(cells - clamp(cells, vec2(0.), size - 1.));
            float depth = mix(max(0., sea_level - bottom), 12., smoothstep(0., 25., outside));
            float distance_fade = smoothstep(65., 650., length(VERTEX));
            vec2 p = sea_position;
            vec2 a = texture(waves, p * .039 + TIME * vec2(.011, .006)).rg * 2. - 1.;
            vec2 b = texture(waves, p.yx * vec2(.022, .09) - TIME * vec2(.008, .013)).gr * 2. - 1.;
            vec2 swell = texture(waves, p * vec2(.0037, .0015) + TIME * vec2(.0013, .0006)).rg * 2. - 1.;
            vec2 ripple = texture(waves, p * vec2(.0068,.018) + swell * .08 - TIME * vec2(.003,.002)).rg * 2. - 1.;
            float crest = sin(dot(p, vec2(.14, .37)) + 3. * ripple.x - TIME * 1.1);
            vec2 tilt = (a + b) * mix(.44, .16, distance_fade) + ripple * .32 + swell * .18
                + crest * vec2(.009, .027) * (1. - distance_fade);
            NORMAL = normalize(mat3(VIEW_MATRIX) * vec3(tilt.x, 1., tilt.y));
            float surf = (1. - smoothstep(.18, 1.65, depth)) * smoothstep(.15, .98,
                sin(depth * 7. + TIME * 1.55 + ripple.y * 5.) * .35 + .5 + a.x + b.y);
            vec3 deep = vec3(.018,.047,.058) * clamp(1. + .9 * swell.y + .44 * ripple.x, .72, 1.28);
            vec3 shallows = mix(vec3(.157,.143,.094), vec3(.046,.106,.102), smoothstep(.0, 2.3, depth));
            ALBEDO = mix(mix(shallows, deep, smoothstep(1., 9., depth)), vec3(.46,.47,.39), surf * .61);
            ROUGHNESS = .26 + .13 * distance_fade + .16 * surf;
            SPECULAR = .38;
        }
        """;
}
