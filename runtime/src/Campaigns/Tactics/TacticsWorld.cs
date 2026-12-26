using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Formats.Tactics;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Tactics;

/// <summary>A mission of Fallout Tactics as a solid world, read from the installed game.</summary>
internal sealed partial class TacticsWorld : Node3D
{
    private static readonly Shader CardProgram = new()
    {
        Code = """
            shader_type spatial;
            render_mode cull_disabled, specular_disabled;
            uniform sampler2D sheet : source_color, filter_linear_mipmap_anisotropic;

            // Every corner is given at the foot of its card. The card turns about its foot towards whoever looks.
            void vertex() {
                vec3 foot = (MODEL_MATRIX * vec4(VERTEX, 1.)).xyz;
                vec3 across = normalize(cross(vec3(0., 1., 0.), CAMERA_POSITION_WORLD - foot));
                VERTEX += across * UV2.x + vec3(0., UV2.y, 0.);
            }

            void fragment() {
                vec4 dot = texture(sheet, UV);
                ALBEDO = dot.rgb;
                ALPHA = dot.a;
                ALPHA_SCISSOR_THRESHOLD = .5;
            }
            """,
    };

    /// <summary>The rooms of a bunker have only the light their mission gives them.</summary>
    private static Godot.Environment Rooms(TacticsShine shade) => NativeHold.Keep(new Godot.Environment
    {
        BackgroundMode = Godot.Environment.BGMode.Color,
        BackgroundColor = Colors.Black,
        AmbientLightSource = Godot.Environment.AmbientSource.Color,
        AmbientLightColor = new(shade.Red, shade.Green, shade.Blue),
        // Two lamps close together are brighter than a picture can be, and must not turn it white.
        TonemapMode = Godot.Environment.ToneMapper.Filmic,
        TonemapWhite = 3,
        SsaoEnabled = true,
    });

    /// <summary>What comes from above in such rooms. It comes through every ceiling, so it throws no shadow.</summary>
    private static DirectionalLight3D FromAbove(TacticsDaylight light)
    {
        var strongest = Math.Max(light.Sun.Red, Math.Max(light.Sun.Green, light.Sun.Blue));
        var colour = strongest > 0 ? new Color(light.Sun.Red, light.Sun.Green, light.Sun.Blue) / strongest : Colors.White;
        return new()
        {
            Basis = Basis.LookingAt(new(light.AcrossX, light.Down, -light.AcrossZ), Vector3.Right),
            LightColor = colour with { A = 1 },
            LightEnergy = strongest,
        };
    }

    private const float ArmsLengths = 2;

    internal IReadOnlyList<Aabb> Ladders { get; }
    internal Vector3 Start { get; }

    /// <summary>What can be made away from the main thread: everything but the engine's own objects.</summary>
    internal sealed record Prepared(TacticsMission Mission, bool UnderSky, IReadOnlyList<byte[]> Sheets, TacticsWorldShape Shape, IReadOnlyList<TacticsFigure> Figures, IReadOnlyList<TacticsBody> Bodies, IReadOnlyList<TacticsDoorway> Doorways);

    internal static Prepared Prepare(TacticsInstall install, string missionName, string? newVegasRoot)
    {
        var mission = TacticsMission.Read(install.Read(missionName), missionName);
        var seen = mission.Map.Placements.Where(placed => !placed.Traits.HasFlag(TacticsTraits.Invisible)).Select(placed => placed.Tile).Distinct();
        var tiles = seen.AsParallel().ToDictionary(number => number, number => TacticsTile.Read(install.Read(mission.Map.Names[number]), mission.Map.Names[number]));
        var doorways = TacticsDoorway.All(install, mission);
        foreach (var doorway in doorways) tiles[doorway.Tile] = doorway.Panel;
        var sheets = new TacticsSheets();
        var places = sheets.Lay(tiles);
        var bodies = TacticsBody.All(TacticsCast.Read(), mission, newVegasRoot is not null);
        var flat = mission.Entities.ExceptBy(bodies.Select(body => body.Entity.Slot), entity => entity.Slot);
        var ground = new TacticsGround(mission.Map);
        return new(mission, ground.UnderSky, sheets.Sheets, new(mission.Map, ground, tiles, places), TacticsFigure.All(install, flat), bodies, doorways.ConvertAll(doorway => doorway with { Picture = places[doorway.Tile] }));
    }

    internal TacticsWorld(Prepared prepared, string? newVegasRoot)
    {
        Name = "TacticsWorld";
        Ladders = prepared.Shape.Ladders;
        Start = PlayerStart(prepared.Mission);
        var daylight = prepared.Mission.Map.Daylight;
        AddChild(new WorldEnvironment { Environment = prepared.UnderSky ? ClassicCountrySky.Air() : Rooms(daylight.Shade) });
        AddChild(prepared.UnderSky ? ClassicCountrySky.Sun() : FromAbove(daylight));
        // It is day on open land, so what burns only at night stays out there.
        AddChild(new TacticsLamps(TacticsLamp.All(prepared.Mission).Where(lamp => !(lamp.NightOnly && prepared.UnderSky))));
        var sheets = prepared.Sheets.Select(TacticsSheets.Texture).ToArray();
        var boxes = sheets.Select(sheet => BoxMaterial(sheet, holed: true)).ToArray();
        var whole = sheets.Select(sheet => BoxMaterial(sheet, holed: false)).ToArray();
        var cards = sheets.Select(CardMaterial).ToArray();
        foreach (var (piece, surface) in prepared.Shape.Surfaces)
            AddChild(new MeshInstance3D
            {
                Mesh = Mesh(surface, (piece.Look switch { TacticsLook.Card => cards, TacticsLook.Whole => whole, _ => boxes })[piece.Sheet]),
                // The engine knows only the feet of the cards.
                ExtraCullMargin = piece.Look == TacticsLook.Card ? 12 : 0,
            });
        foreach (var solid in prepared.Shape.Solids.Values) AddChild(Body(solid));
        AddChild(new TacticsFigures(prepared.Figures));
        AddChild(new TacticsBodies(prepared.Bodies, newVegasRoot));
        foreach (var doorway in prepared.Doorways) AddChild(new TacticsDoor(doorway, boxes[doorway.Picture.Sheet]));
    }

    /// <summary>
    /// The place that the mission marks for the first player, who is alone with the squad. A lesson marks none: its squad is there already,
    /// and the player begins facing the first of them.
    /// </summary>
    private static Vector3 PlayerStart(TacticsMission mission)
    {
        TacticsEntity? First(string kind) => mission.Entities.FirstOrDefault(entity => entity.Kind == kind && entity.Has("Player Index") && entity.Int("Player Index") == 1);
        if (First("SpawnPoint") is { } start) return TacticsFigure.PlaceOf(start);
        var mate = First("Actor") ?? throw new InvalidDataException("This mission has no place for the player to begin.");
        return TacticsFigure.PlaceOf(mate) + TacticsFigure.AheadOf(mate) * ArmsLengths;
    }

    internal static ArrayMesh Mesh(TacticsSurface surface, Material material)
    {
        var arrays = new Godot.Collections.Array();
        arrays.Resize((int)Godot.Mesh.ArrayType.Max);
        arrays[(int)Godot.Mesh.ArrayType.Vertex] = surface.Corners.ToArray();
        arrays[(int)Godot.Mesh.ArrayType.Normal] = surface.Normals.ToArray();
        arrays[(int)Godot.Mesh.ArrayType.TexUV] = surface.Dots.ToArray();
        if (surface.Reach.Count > 0) arrays[(int)Godot.Mesh.ArrayType.TexUV2] = surface.Reach.ToArray();
        var mesh = NativeHold.Keep(new ArrayMesh());
        mesh.AddTriangles(arrays);
        mesh.SurfaceSetMaterial(0, material);
        return mesh;
    }

    /// <param name="holed">Whether light may come through its clear dots. Elsewhere they are only the jagged rim of a picture, and a seam would show.</param>
    private static Material BoxMaterial(ImageTexture sheet, bool holed) => NativeHold.Keep(new StandardMaterial3D
    {
        AlbedoTexture = sheet,
        Transparency = holed ? BaseMaterial3D.TransparencyEnum.AlphaScissor : BaseMaterial3D.TransparencyEnum.Disabled,
        AlphaScissorThreshold = .5f,
        TextureFilter = BaseMaterial3D.TextureFilterEnum.LinearWithMipmapsAnisotropic,
        SpecularMode = BaseMaterial3D.SpecularModeEnum.Disabled,
    });

    private static Material CardMaterial(ImageTexture sheet)
    {
        var material = NativeHold.Keep(new ShaderMaterial { Shader = CardProgram });
        material.SetShaderParameter("sheet", sheet);
        return material;
    }

    private static StaticBody3D Body(List<Vector3> triangles)
    {
        var shape = NativeHold.Keep(new ConcavePolygonShape3D());
        shape.SetFaces(triangles.ToArray());
        var body = new StaticBody3D();
        body.AddChild(new CollisionShape3D { Shape = shape });
        return body;
    }
}
