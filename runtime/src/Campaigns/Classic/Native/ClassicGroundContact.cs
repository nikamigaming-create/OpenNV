using Godot;
using OpenNV.Runtime.Campaigns.Fallout1;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>
/// Approximate lost skylight at the foot of persistent solids. Only the
/// current elevation is sampled. The texture belongs to this scene and
/// never supplies collision, visibility, scripted light or attack chances.
/// </summary>
internal static class ClassicGroundContact
{
    private const int Side = 1024;
    private const float Spacing = .2f;
    private const float Min = -2f;
    private const float MinX = 2 - Side * Spacing;

    internal static void Bake(Node3D parent, List<ShaderMaterial> floors, IEnumerable<int> rock)
    {
        if (floors.Count == 0 || DisplayServer.GetName() == "headless") return;
        var contacts = new byte[Side * Side];
        void Stamp(Aabb box)
        {
            if (box.Position.Y > .25f || box.End.Y < .075f) return;
            var a = box.Position;
            var b = box.End;
            var strength = Math.Min(.68f, (.38f + box.Size.Y * .133f) * (1 - Math.Max(0, a.Y)));
            float spread = Math.Clamp(.24f + box.Size.Y * .244f, .28f, .86f);
            static int Cell(float p, float from) => Math.Clamp(Mathf.FloorToInt((p - from) / Spacing), 0, Side - 1);
            var left = Cell(a.X - spread, MinX);
            var right = Cell(b.X + spread, MinX);
            var top = Cell(a.Z - spread, Min);
            var bottom = Cell(b.Z + spread, Min);
            for (var z = top; z <= bottom; z++)
            {
                var pz = Min + (z + .5f) * Spacing;
                var dz = Math.Max(0, Math.Max(a.Z - pz, pz - b.Z));
                for (var x = left; x <= right; x++)
                {
                    var px = MinX + (x + .5f) * Spacing;
                    var dx = Math.Max(0, Math.Max(a.X - px, px - b.X));
                    var f = Math.Max(0, 1 - MathF.Sqrt(dx * dx + dz * dz) / spread);
                    var index = z * Side + x;
                    contacts[index] = Math.Max(contacts[index], (byte)(255 * strength * f * f));
                }
            }
        }
        foreach (var tile in rock)
            Stamp(new Aabb(Fo1HexMath.Center(tile) - new Vector3(.39f, 0, .39f), new Vector3(.78f, 2.1f, .78f)));
        foreach (var fixture in parent.GetChildren().OfType<ClassicInteriorAssembly>())
        {
            if (!fixture.HasMeta("static_ground_contact") || fixture.HasMotion || !fixture.Visible) continue;
            var bounds = ClassicSceneryPlacement.Bounds(fixture);
            if (bounds.Size.X < 3 && bounds.Size.Z < 3) Stamp(bounds);
        }
        foreach (var plant in parent.GetChildren().OfType<Node3D>().Where(node => node.Visible && node.HasMeta("vegetation_fit")))
        {
            // The leaf canopy is broader than the root cluster.
            var size = plant.GetMeta("vegetation_fit").AsVector3();
            var radius = Math.Clamp(.19f * (size.X + size.Z), .14f, .37f);
            var extent = new Vector3(radius, 0, radius);
            Stamp(new Aabb(plant.Position - extent, extent * 2 + Vector3.Up * .32f));
        }
        using var bitmap = Image.CreateFromData(Side, Side, false, Image.Format.R8, contacts);
        bitmap.GenerateMipmaps();
        var map = NativeHold.Keep(ImageTexture.CreateFromImage(bitmap));
        foreach (var material in floors)
        {
            material.SetShaderParameter("contact_map", map);
            material.SetShaderParameter("contact_origin", new Vector2(MinX, Min));
            material.SetShaderParameter("contact_width", Side * Spacing);
        }
    }

    private static readonly Shader Footprint = new() { Code = """
        shader_type spatial;
        render_mode unshaded, depth_draw_never, fog_disabled;
        void fragment() {
            vec2 local = 2.*(UV-.5);
            float falloff = clamp(1.-dot(local,local),0.,1.);
            ALBEDO = vec3(.0013,.0017,.002);
            ALPHA = .61 * falloff * falloff;
        }
        """ };

    // Distance shadows and screen-space occlusion disappear at the edges
    // of the camera. Keep a short soft contact under each visible body.
    internal static void Follow(Node3D body)
    {
        var size = body is ClassicCreatureBody creature
            ? Math.Clamp(creature.PresentationHeight * 1.38f, .38f, 1.25f) : .93f;
        var batch = NativeHold.Keep(new MultiMesh
        {
            TransformFormat = MultiMesh.TransformFormatEnum.Transform3D,
            Mesh = NativeHold.Keep(new PlaneMesh { Size = new Vector2(size, size * .81f) }),
            InstanceCount = 1
        });
        batch.SetInstanceTransform(0, Transform3D.Identity);
        body.AddChild(new MultiMeshInstance3D
        {
            Name = "FootOcclusion",
            Multimesh = batch,
            CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
            MaterialOverride = NativeHold.Keep(new ShaderMaterial { Shader = Footprint }),
            Position = Vector3.Up * .009f,
            Layers = ClassicWorldPreview.ModelLayer,
            VisibilityRangeEnd = 32
        });
    }
}
