using Godot;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.Presentation.Rendering;

public partial class NativeNifInstanceAudit
{
    private async Task ExerciseExteriorDetailPixels()
    {
        using var shader = new Shader
        {
            Code = "shader_type spatial; render_mode unshaded;\n" + NativeExteriorDetailBlend.NearDeclarations +
                "\nvoid vertex() { " + NativeExteriorDetailBlend.NearVertex + " }\nvoid fragment() { " +
                NativeExteriorDetailBlend.NearFragment + " ALBEDO = vec3(1.0); }"
        };
        using var material = new ShaderMaterial { Shader = shader, ResourceName = NativeNifLightingMaterial.ResourceIdentity };
        var terrain = Create(); var objects = Create(); var ordinary = Create();
        try
        {
            NativeExteriorDetailBlend.Bind(terrain, terrain: true);
            NativeExteriorDetailBlend.Bind(objects, terrain: false);
            foreach (var (terrainCovered, objectsCovered) in new[] { (false, false), (true, false), (false, true), (true, true) })
            {
                // The source geometry is outside the selected transition ring.
                // Only a lane with complete coverage may remove its near draw.
                NativeExteriorDetailBlend.SetRegion(new(100, 0, 100), 1, 3, terrainCovered, objectsCovered);
                for (var frame = 0; frame < 4; frame++)
                    await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
                Require(Visible(terrain) == !terrainCovered, "Terrain fading borrowed object coverage.");
                Require(Visible(objects) == !objectsCovered, "Object fading borrowed terrain coverage.");
                Require(Visible(ordinary), "An ordinary unbound-to-LOD object disappeared at the detail boundary.");
            }
            // What comes along from outdoors is gone while it is far from where the land is drawn, and back once there is no land.
            var carried = (MeshInstance3D)ordinary.GetChild(2); carried.SetInstanceShaderParameter(NativeExteriorDetailBlend.Kind, NativeExteriorDetailBlend.NearOnly);
            var reach = new NativeExteriorDetailBlend.Reach(); reach.Publish(new(1000, 0, 1000), 10, 2, 20, true, true, true, .1f, true); await Drawn();
            Require(!Visible(ordinary), "Something far beyond the full world was drawn.");
            reach.Leave(); await Drawn();
            Require(Visible(ordinary) && Visible(terrain) && Visible(objects), "Indoors something was dissolved for a place outdoors.");
            GD.Print("OPENNV_EXTERIOR_DETAIL_PIXELS_PASS indoorsWhole=true separateTerrainObjects=true incompleteRetained=true ordinaryRetained=true synthetic=true retailParity=unverified");
        }
        finally
        {
            NativeExteriorDetailBlend.SetRegion(Vector3.Zero, 1, 3, false, false);
            terrain.Free(); objects.Free(); ordinary.Free();
        }

        async Task Drawn() { for (var frame = 0; frame < 4; frame++) await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw); }

        SubViewport Create()
        {
            var view = new SubViewport { Size = new(64, 64), OwnWorld3D = true, RenderTargetUpdateMode = SubViewport.UpdateMode.Always };
            AddChild(view);
            view.AddChild(new WorldEnvironment
            {
                Environment = new Godot.Environment { BackgroundMode = Godot.Environment.BGMode.Color, BackgroundColor = Colors.Black }
            });
            view.AddChild(new Camera3D { Position = new(0, 0, 2), Projection = Camera3D.ProjectionType.Orthogonal, Size = 2, Current = true });
            view.AddChild(new MeshInstance3D { Mesh = new QuadMesh { Size = new(2, 2) }, MaterialOverride = material });
            return view;
        }
        static bool Visible(SubViewport view)
        {
            using var image = view.GetTexture().GetImage();
            return image.GetPixel(32, 32).R > .5f;
        }
        static void Require(bool condition, string message) { if (!condition) throw new InvalidDataException(message); }
    }
}
