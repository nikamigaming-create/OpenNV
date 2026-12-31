using Godot;
using OpenNV.Runtime.Campaigns.Fallout1;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>
/// Shared outdoor air, distant geological relief and a continuous dome. The
/// landscape starts outside the complete MAP grid. It has no game identity,
/// does not receive picks and cannot affect sight, navigation or exits.
/// </summary>
internal static class ClassicHorizon
{
    private static readonly Shader SkyProgram = new() { Code = """
        shader_type sky;
        uniform sampler2D atmosphere : repeat_enable, filter_linear_mipmap;
        float fbm(vec2 uv) {
            return textureLod(atmosphere, uv, .55).r*.69
                 + textureLod(atmosphere, uv.yx*2.72+vec2(.03,.73), .9).r*.24
                 + textureLod(atmosphere, uv*7.04, 1.3).r*.07;
        }

        void sky() {
            vec3 ray = normalize(EYEDIR);
            vec3 sun = LIGHT0_ENABLED ? LIGHT0_DIRECTION : vec3(.67,.59,.38);
            float elevation = max(0.,ray.y);
            float alignment = max(0.,dot(sun,ray));
            vec3 gold = vec3(1.,.713,.436);
            vec3 air = mix(vec3(.753,.53,.345),vec3(.125,.268,.461),1.-exp(-10.5*elevation));
            air = mix(air,vec3(.056,.141,.241),smoothstep(.14,1.,elevation)*.87);
            air += pow(alignment,5.)*vec3(.34,.232,.122);

            // Horizontal, broken banks of dust under cooler high cirrus.
            vec2 direction = ray.xz / (.039 + elevation);
            vec2 uv = direction * vec2(.037,.058) + vec2(.37,.62);
            vec2 gust = textureLod(atmosphere,uv*.53,2.).rg-.5;
            float high = fbm(uv*.69+gust*.08);
            float thick = fbm(uv+vec2(.23,.38)+gust*vec2(.11,.016));
            float slope = fbm(uv+vec2(.23,.38)+gust*vec2(.11,.016)+sun.xz*.014);
            float cloud = smoothstep(.472,.7,thick);
            float light = clamp(.75+(thick-slope)*2.1-.44*cloud,.05,1.);
            vec3 vapor = mix(vec3(.23,.244,.262),vec3(.954,.813,.629),light);
            vapor += gold * pow(alignment,16.) * (1.4-.95*cloud);
            air = mix(air,vec3(.794,.721,.60),.39*smoothstep(.59,.87,high)*smoothstep(.03,.34,elevation));
            air = mix(air,vapor,.82*cloud*smoothstep(.019,.132,elevation));
            air += gold*(pow(alignment,112.)*1.36 + pow(alignment,1000.)*1.79 +
                smoothstep(.99991,.999957,alignment)*14.) * (1.-.88*cloud);
            COLOR = mix(vec3(.285,.19,.125),air,smoothstep(-.17,.008,ray.y));
        }
        """ };

    private static readonly Shader RidgeProgram = new() { Code = """
        shader_type spatial;
        render_mode cull_disabled, unshaded;
        uniform sampler2D field : filter_linear_mipmap, repeat_enable;
        uniform sampler2D strata : source_color, filter_linear_mipmap, repeat_enable;
        uniform vec3 sun_dir;
        uniform vec3 soil;
        uniform vec2 middle;
        uniform sampler2D gorge : hint_default_black, filter_linear, repeat_disable;
        uniform vec2 gorge_origin = vec2(0.);
        uniform float gorge_width = 1.;
        uniform int shafts = 0; uniform vec4 shaft[8];
        varying vec3 pos;
        varying vec3 slope;
        void vertex() {
            pos = (MODEL_MATRIX * vec4(VERTEX,1.)).xyz;
            slope = NORMAL;
        }
        void fragment() {
            if (texture(gorge, (pos.xz - gorge_origin) / gorge_width).r > .5) discard;
            for (int i = 0; i < shafts; i++) if (all(greaterThan(pos.xz, shaft[i].xy)) && all(lessThan(pos.xz, shaft[i].zw))) discard;
            vec3 n = normalize(slope);
            float distance_m = length(CAMERA_POSITION_WORLD-pos);
            vec2 uv = pos.xz + vec2(.38,-.22)*pos.y;
            vec4 sand = texture(field, uv*.006);
            vec4 grit = texture(field, uv*.058);
            float rock = smoothstep(.12,.47,1.-n.y+.34*(sand.r-.55));
            vec2 cut = vec2(dot(pos.xz,vec2(.024,.013)),pos.y*.062+pos.z*.0008);
            float band = texture(field, cut+grit.r*.023).r;
            float shade = (.45+sand.r*.97) * (.86+grit.r*.28);
            vec3 cliff = mix(vec3(.106,.058,.042),vec3(.267,.143,.074),band);
            vec3 base = mix(vec3(.289,.169,.092),cliff,rock) * shade;
            vec3 texture_color = texture(strata,uv*.205).rgb;
            base *= mix(vec3(.65),vec3(1.42),smoothstep(.014,.334,texture_color));
            float away = smoothstep(120.,420.,length(pos.xz-middle));
            base = mix(soil*1.35*(.8+.2*sand.r+.2*grit.r), base, max(away, rock*.8));
            float key = max(0.,dot(n,sun_dir));
            float bounce = .37+.26*n.y;
            vec3 lit = base*(vec3(.61,.83,1.04)*bounce + key*vec3(1.05,.83,.57));
            vec3 haze = mix(vec3(.425,.361,.342),vec3(.304,.392,.508),smoothstep(7.,80.,pos.y));
            float extinction = 1.-exp(-max(0.,distance_m-28.)*.0035);
            ALBEDO = mix(lit,haze,extinction*.95);
        }
        """ };

    private static readonly Lazy<ArrayMesh> Profile = new(Build);

    internal static Sky Sky()
    {
        var air = NativeHold.Keep(new ShaderMaterial { Shader = SkyProgram });
        air.SetShaderParameter("atmosphere", ClassicSurfaceField.Field);
        return NativeHold.Keep(new Sky { SkyMaterial = air, ProcessMode = Godot.Sky.ProcessModeEnum.Quality });
    }

    // The land right behind the map is of the same soil as the map.
    internal static Vector3 Soil(ImageTexture ground)
    {
        using var tint = ground.GetImage();
        if (tint is null || tint.IsEmpty()) return new(.12f, .09f, .06f);
        tint.ClearMipmaps();
        tint.Resize(8, 8, Image.Interpolation.Lanczos);
        var soil = Vector3.Zero;
        for (var x = 0; x < 8; x++) for (var y = 0; y < 8; y++)
        {
            var color = tint.GetPixel(x, y).SrgbToLinear();
            soil += new Vector3(color.R, color.G, color.B) / 64;
        }
        return soil;
    }

    internal static void AddTo(ClassicWorldPreview world, Godot.Environment environment, DirectionalLight3D sun,
        StandardMaterial3D rock, ImageTexture ground, float depth = 0, IReadOnlyList<Vector4>? shafts = null)
    {
        var soil = Soil(ground);
        var middle = (Fo1HexMath.FloorPatchCenter(0) + Fo1HexMath.FloorPatchCenter(9999)) / 2;
        environment.BackgroundMode = Godot.Environment.BGMode.Sky;
        environment.Sky = Sky();
        var material = NativeHold.Keep(new ShaderMaterial { Shader = RidgeProgram });
        material.SetShaderParameter("strata", rock.AlbedoTexture);
        if (shafts is { Count: > 0 })
        {
            material.SetShaderParameter("shaft", Enumerable.Range(0, 8).Select(index => index < shafts.Count ? shafts[index] : default).ToArray());
            material.SetShaderParameter("shafts", Math.Min(8, shafts.Count));
        }
        if (world.Gorge is { } gorge)
        {
            material.SetShaderParameter("gorge", gorge.Mask);
            material.SetShaderParameter("gorge_origin", ClassicGorge.Origin);
            material.SetShaderParameter("gorge_width", ClassicGorge.MaskWidth);
        }
        material.SetShaderParameter("sun_dir", sun.Basis.Z.Normalized());
        material.SetShaderParameter("field", ClassicSurfaceField.Field);
        material.SetShaderParameter("soil", soil);
        material.SetShaderParameter("middle", new Vector2(middle.X, middle.Z));
        world.AddChild(new MeshInstance3D
        {
            Name = "DistantRelief",
            Position = Vector3.Up * depth,
            Mesh = Profile.Value,
            MaterialOverride = material,
            Layers = ClassicWorldPreview.PresentationLayer,
            CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
        });
    }

    private const int Margin = 18;

    /// <summary>Lays the soil at the rim of the map grid on beyond it, mirrored, up to where the distant land begins to rise.</summary>
    internal static void Surround(ClassicWorldPreview world, Mesh patch, int[] indices, float depth = 0)
    {
        const int side = Fo1HexMath.FloorWidth;
        var here = Fo1HexMath.FloorPatchCenter(0);
        var column = Fo1HexMath.FloorPatchCenter(1) - here;
        var row = Fo1HexMath.FloorPatchCenter(side) - here;
        var spots = new List<(Vector3 At, int From)>();
        foreach (var index in indices)
        {
            int x = index % side, y = index / side;
            foreach (var across in new[] { x, -1 - x, 2 * side - 1 - x })
                foreach (var down in new[] { y, -1 - y, 2 * side - 1 - y })
                    if ((across, down) != (x, y) && across >= -Margin && across < side + Margin && down >= -Margin && down < side + Margin)
                        spots.Add((here + column * across + row * down, index));
        }
        if (spots.Count == 0) return;
        var ring = NativeHold.Keep(new MultiMesh { TransformFormat = MultiMesh.TransformFormatEnum.Transform3D, UseCustomData = true, Mesh = patch, InstanceCount = spots.Count });
        for (var i = 0; i < spots.Count; i++)
        {
            ring.SetInstanceTransform(i, new Transform3D(Basis.Identity, spots[i].At + Vector3.Up * (depth - .01f)));
            ring.SetInstanceCustomData(i, new Color(spots[i].From % side / (float)side, spots[i].From / side / (float)side, 1f / side, 1f / side));
        }
        world.AddChild(new MultiMeshInstance3D { Name = "GroundBeyond", Multimesh = ring, Layers = ClassicWorldPreview.PresentationLayer, CastShadow = GeometryInstance3D.ShadowCastingSetting.Off });
    }

    private static ArrayMesh Build()
    {
        const int segments = 512, rows = 72;
        var points = new Vector3[segments * rows];
        var normals = new Vector3[points.Length];
        var indices = new int[6 * segments * (rows - 1) + 3 * (segments - 2)];
        var center = (Fo1HexMath.FloorPatchCenter(0) + Fo1HexMath.FloorPatchCenter(9999)) / 2;
        var halfX = (Fo1HexMath.FloorPatchCenter(1) - Fo1HexMath.FloorPatchCenter(0)).Length() * 50;
        var halfZ = (Fo1HexMath.FloorPatchCenter(100) - Fo1HexMath.FloorPatchCenter(0)).Length() * 50;
        using var noise = new FastNoiseLite
        {
            Seed = 6017,
            Frequency = .0067f,
            FractalOctaves = 4,
            FractalGain = .53f,
            NoiseType = FastNoiseLite.NoiseTypeEnum.SimplexSmooth,
        };
        float Height(Vector3 point, float distance)
        {
            // Low alluvial fans, a broken escarpment and a second ridge.
            var p = new Vector2(point.X, point.Z);
            float Field(float f) => noise.GetNoise2Dv(p * f);
            var broad = Field(.44f);
            var ravine = 1 - Math.Abs(Field(1.22f));
            var near = 1 - Mathf.SmoothStep(.12f, .68f, Math.Abs(Field(.82f)));
            var offset = distance + 62 * broad;
            float Range(float peak, float radius) => Mathf.Exp(-Mathf.Pow((offset - peak) / radius, 2));
            var plateau = Mathf.SmoothStep(.18f, .74f, .39f + broad * .98f + .52f * Field(.61f));
            var relief = (3 + 6 * near + 1.9f * Field(3.7f)) * Range(52, 58)
                + (12 + 11 * broad + 9 * near + 6 * Field(3.2f)) * Range(177, 86)
                + (32 + 48 * plateau + 31 * Field(.8f) + 12 * Field(1.8f)) * Range(416, 148);
            var fall = Mathf.SmoothStep(0, 42, distance);
            return -.065f + fall * (Math.Max(0, relief) * (.71f + .29f * ravine) + .84f * Field(5.3f));
        }
        int slot = 0;
        for (int col = 0; col < segments; col++)
        {
            var a = Mathf.Tau * col / segments;
            var axis = new Vector3(Mathf.Cos(a), 0, Mathf.Sin(a));
            var boundary = Math.Min(halfX / Math.Max(.001f, Math.Abs(axis.X)), halfZ / Math.Max(.001f, Math.Abs(axis.Z)));
            for (int row = 0; row < rows; row++)
            {
                var d = 820 * Mathf.Pow(row / (rows - 1f), 1.68f);
                var p = center + axis * (boundary + d - 1.15f);
                p.Y = Height(p, d);
                int i = row * segments + col;
                points[i] = p;
                if (row == 0) continue;
                var right = row * segments + (col + 1) % segments;
                indices[slot++] = i;
                indices[slot++] = right;
                indices[slot++] = i - segments;
                indices[slot++] = right;
                indices[slot++] = right - segments;
                indices[slot++] = i - segments;
            }
        }
        for (int row = 0; row < rows; row++)
            for (int col = 0; col < segments; col++)
            {
                var tangent = points[row * segments + (col + 1) % segments] -
                    points[row * segments + (col + segments - 1) % segments];
                var rise = points[Math.Min(rows - 1, row + 1) * segments + col] -
                    points[Math.Max(0, row - 1) * segments + col];
                normals[row * segments + col] = tangent.Cross(rise).Normalized();
            }
        // Continue the lower sky plane beneath the null squares along a
        // ragged outer edge. Never write above the source ground plane.
        for (int i = 1; i < segments - 1; i++)
        {
            indices[slot++] = 0;
            indices[slot++] = i;
            indices[slot++] = i + 1;
        }
        var mesh = NativeHold.Keep(new ArrayMesh());
        using var arrays = new Godot.Collections.Array();
        arrays.Resize((int)Mesh.ArrayType.Max);
        arrays[(int)Mesh.ArrayType.Vertex] = points;
        arrays[(int)Mesh.ArrayType.Normal] = normals;
        arrays[(int)Mesh.ArrayType.Index] = indices;
        mesh.AddTriangles(arrays);
        return mesh;
    }
}
