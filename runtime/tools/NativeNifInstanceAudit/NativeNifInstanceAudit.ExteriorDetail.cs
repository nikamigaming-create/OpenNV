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
        var terrain = Create();
        var objects = Create();
        var ordinary = Create();
        try
        {
            NativeExteriorDetailBlend.MarkLand(MeshOf(terrain));
            NativeExteriorDetailBlend.Mark(MeshOf(objects), NativeExteriorDetailBlend.NearOnly);
            // Everything here lies outside the full world. Land stays until there is distant land under all of it.
            var reach = new NativeExteriorDetailBlend.Reach();
            var everywhere = new Vector4(-9999, -9999, 9999, 9999);
            foreach (var landCovered in new[] { false, true })
            {
                reach.Publish(new(100, 0, 100), 1, 3, everywhere, landCovered, 0, .1f, true);
                await Drawn();
                Require(Visible(terrain) == !landCovered, "Land gave way where nothing takes its place, or stayed where something does.");
                Require(!Visible(objects), "Something beyond the full world was drawn.");
                Require(Visible(ordinary), "Something that never gives way disappeared at the edge of the full world.");
            }
            // The full world shows as far as it is loaded, and no farther.
            reach.Publish(Vector3.Zero, 10, 3, everywhere, true, 0, .1f, true);
            await Drawn();
            Require(Visible(terrain) && Visible(objects), "The full world is missing around the eye.");
            reach.Publish(Vector3.Zero, 10, 3, new(5, -9999, 9999, 9999), true, 0, .1f, true);
            await Drawn();
            Require(!Visible(terrain) && !Visible(objects), "Something was drawn beyond the loaded land.");
            // What comes along from outdoors is gone while it is far from where the land is drawn, and back once there is no land.
            NativeExteriorDetailBlend.Mark(MeshOf(ordinary), NativeExteriorDetailBlend.NearOnly);
            reach.Publish(new(1000, 0, 1000), 10, 2, everywhere, true, 0, .1f, true);
            await Drawn();
            Require(!Visible(ordinary), "Something far beyond the full world was drawn.");
            reach.Leave();
            await Drawn();
            Require(Visible(ordinary) && Visible(terrain) && Visible(objects), "Indoors something was dissolved for a place outdoors.");
            GD.Print("OPENNV_EXTERIOR_DETAIL_PIXELS_PASS indoorsWhole=true landWaitsForCover=true endsWithLoadedLand=true ordinaryRetained=true synthetic=true retailParity=unverified");
        }
        finally
        {
            terrain.Free();
            objects.Free();
            ordinary.Free();
        }

        async Task Drawn()
        {
            for (var frame = 0; frame < 4; frame++) await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
        }

        static MeshInstance3D MeshOf(SubViewport view) => view.GetChild<MeshInstance3D>(2);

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
        static void Require(bool condition, string message)
        {
            if (!condition) throw new InvalidDataException(message);
        }
    }
}
