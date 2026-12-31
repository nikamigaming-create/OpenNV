using Godot;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>
/// A furnished set behind the glass of the conversation screen. It has its own depth buffer,
/// outside the playable world. The speaker's living rig still belongs to the map. The owned
/// background supplies surface colours, read afresh on the same route as other dialogue art.
/// </summary>
internal sealed partial class ClassicDialogueStage : SubViewport
{
    private readonly Camera3D _lens = new()
    {
        Near = .1f,
        Far = 220,
        Fov = Mathf.RadToDeg(2 * Mathf.Atan(ClassicSetGeometry.Height / (2 * ClassicSetGeometry.Focal)))
    };
    private ShaderMaterial _material = null!;
    private DirectionalLight3D _key = null!;
    internal ClassicSetGeometry Geometry { get; private set; } = null!;
    private static readonly Shader Surface = new()
    {
        Code = """
            shader_type spatial;
            render_mode cull_disabled, diffuse_lambert;
            uniform sampler2D pigment : source_color, filter_nearest, repeat_disable;
            uniform bool clay = false;
            varying vec3 coord;
            void vertex(){
                // Fixed coordinates in the room. Moving the lens cannot slide the paint across a surface.
                coord = vec3(UV, 1.0) * (-VERTEX.z);
            }
            void fragment(){
                vec2 page = coord.xy / coord.z;
                vec2 inside = 1.0 - abs(mod(page, 2.0) - 1.0);
                vec3 col = texture(pigment, inside).rgb;
                vec3 coat = clay ? vec3(0.32,0.30,0.265) : col;
                ALBEDO = coat * COLOR.r;
                SPECULAR = clay ? 0.32 : 0.06;
                ROUGHNESS = 0.91;
                EMISSION = clay ? vec3(0.0) : col * COLOR.g * 0.16;
            }
            """
    };

    internal static ClassicDialogueStage? Create(string path, Texture2D pigment)
    {
        if (ClassicSetGeometry.Build(path) is not { } geometry) return null;
        if (pigment.GetWidth() != ClassicSetGeometry.Width || pigment.GetHeight() != ClassicSetGeometry.Height)
            throw new InvalidDataException($"Unexpected dialogue set dimensions for {path}.");
        var stage = new ClassicDialogueStage
        {
            Name = "DialogueSet",
            Geometry = geometry,
            OwnWorld3D = true,
            Size = new Vector2I(776, 400),
            Msaa3D = Msaa.Msaa4X,
            RenderTargetUpdateMode = UpdateMode.Once,
            ProcessMode = ProcessModeEnum.Always,
        };
        try
        {
            stage.Assemble(geometry, pigment);
            return stage;
        }
        catch
        {
            stage.Free();
            throw;
        }
    }

    private void Assemble(ClassicSetGeometry geometry, Texture2D pigment)
    {
        _material = NativeHold.Keep(new ShaderMaterial { Shader = Surface });
        _material.SetShaderParameter("pigment", pigment);
        using var tool = new SurfaceTool();
        tool.Begin(Mesh.PrimitiveType.Triangles);
        tool.SetMaterial(_material);
        var points = geometry.Corners;
        for (var i = 0; i < points.Count; i += 3)
        {
            var a = Position(i);
            var n = (Position(i + 2) - a).Cross(Position(i + 1) - a).Normalized();
            for (var j = i; j < i + 3; j++)
            {
                var vertex = points[j];
                tool.SetColor(new(vertex.Shade, vertex.Luminous, 0, 1));
                tool.SetUV(new(vertex.Paint.X, vertex.Paint.Y));
                tool.SetNormal(n);
                tool.AddVertex(Position(j));
            }
        }
        Vector3 Position(int i)
        {
            var p = points[i].Position;
            return new(p.X, p.Y, p.Z);
        }
        var mesh = NativeHold.Keep(tool.Commit());
        AddChild(new MeshInstance3D { Mesh = mesh, Name = geometry.Room, CastShadow = GeometryInstance3D.ShadowCastingSetting.DoubleSided });
        _lens.Environment = NativeHold.Keep(new Godot.Environment
        {
            BackgroundMode = Godot.Environment.BGMode.Color,
            BackgroundColor = new("100f0e"),
            AmbientLightSource = Godot.Environment.AmbientSource.Color,
            AmbientLightColor = Colors.White,
            AmbientLightEnergy = .795f,
            TonemapMode = Godot.Environment.ToneMapper.Linear,
        });
        AddChild(_lens);
        _key = new DirectionalLight3D
        {
            LightColor = new("fff3e1"),
            LightEnergy = .76f,
            LightSpecular = .12f,
            RotationDegrees = new(-46, -32, 0),
            ShadowEnabled = true,
            DirectionalShadowMaxDistance = 18,
            ShadowBias = .02f,
        };
        AddChild(_key);
    }

    /// <summary>Physical camera motion in metres relative to the matched angle.</summary>
    internal void MoveLens(Vector3 movement, bool clay = false)
    {
        _lens.Position = movement;
        _material.SetShaderParameter("clay", clay);
        _lens.Environment.AmbientLightEnergy = clay ? .24f : .795f;
        _key.LightEnergy = clay ? 2.65f : .76f;
        _lens.Environment.SsaoEnabled = clay;
        RenderTargetUpdateMode = UpdateMode.Once;
    }
}
