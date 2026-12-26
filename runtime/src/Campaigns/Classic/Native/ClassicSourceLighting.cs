using OpenNV.Runtime.Presentation.Rendering;
using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Campaigns.Fallout1;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>Source object light radius/intensity, adapted to the shared 3D hex scale.</summary>
internal static class ClassicSourceLighting
{
    // In the first-party kit the diffuse source is the area of the lamp
    // or CRT itself. Compute its center from the actual emitting surface.
    // The small bounce is presentation only and does not enter MAP queries.
    internal static void BindEmission(Node3D parent)
    {
        foreach (var root in parent.GetChildren().OfType<ClassicInteriorAssembly>().Where(node =>
            node.HasMeta("static_ground_contact") && !node.HasMotion))
        {
            var kind = root.GetMeta("authored_model").AsString();
            if (!kind.StartsWith("architecture/cell_", StringComparison.Ordinal)) continue;
            foreach (var mesh in root.FindChildren("*", "MeshInstance3D", true, false).OfType<MeshInstance3D>())
            {
                // The world may still be lying outside the tree here, so its own placement cannot be asked for.
                var place = mesh.Transform;
                for (var above = mesh.GetParent() as Node3D; above is not null && above != root; above = above.GetParent() as Node3D) place = above.Transform * place;
                for (var i = 0; i < mesh.Mesh.GetSurfaceCount(); i++)
                {
                    var surface = mesh.GetActiveMaterial(i).ResourceName;
                    if (surface is not ("Milk glass" or "Cathode phosphor" or "Alarm lens")) continue;
                    var lamp = surface == "Milk glass";
                    var points = mesh.Mesh.SurfaceGetArrays(i)[(int)Mesh.ArrayType.Vertex].AsVector3Array();
                    if (points.Length == 0) continue;
                    var alarm = surface == "Alarm lens";
                    var readingLight = lamp && points.Max(v => v.Y) - points.Min(v => v.Y) < .08f;
                    // A bank of warning tubes can light the surrounding room.
                    // A single control LED is too small to need a point light.
                    if (alarm && points.Max(v => v.Y) - points.Min(v => v.Y) < .63f) continue;
                    foreach (var cluster in points.GroupBy(point => lamp && point.X > 0))
                    {
                        var center = cluster.Aggregate(Vector3.Zero, (accum, point) => accum + point) / cluster.Count();
                        var origin = root.Transform * place * center;
                        var facing = (root.Basis * place.Basis).Z.Normalized();
                        var screen = !alarm && !lamp;
                        var offset = readingLight ? .141f : lamp ? .086f : alarm ? .23f : .29f;
                        var light = new OmniLight3D
                        {
                            Name = lamp ? "LampSpill" : alarm ? "WarningSpill" : "ScreenSpill",
                            LightColor = new Color(lamp ? "ffbf79" : alarm ? "ff562c" : "82f4ce"),
                            LightEnergy = readingLight ? .52f : lamp ? .98f : alarm ? .66f : .81f,
                            LightVolumetricFogEnergy = .16f,
                            LightSpecular = .12f,
                            OmniRange = lamp ? 3.27f : alarm ? 2.32f : 2.64f,
                            OmniAttenuation = .93f,
                            DistanceFadeEnabled = true,
                            DistanceFadeBegin = 18,
                            DistanceFadeLength = 7,
                            DistanceFadeShadow = 9,
                            ShadowCasterMask = ShadowCasters,
                            ShadowBlur = 1.33f,
                            ShadowNormalBias = .23f,
                            Position = root.Transform.AffineInverse() * (origin + facing * offset + Vector3.Up * (screen ? .099f : 0))
                        };
                        root.AddChild(light);
                        if (lamp) LampShadows.Join(light);
                    }
                }
            }
        }
    }

    // A lamp throws the shadows of its room. Brush and rocks of the open land stand in one piece round the whole horizon: a lamp that asked
    // for theirs would draw all of them again for each side it shines to.
    private const uint ShadowCasters = 0xfffff & ~ClassicWorldPreview.PresentationLayer;

    internal static void BindFixtures(Node3D parent)
    {
        var lights = parent.GetChildren().OfType<OmniLight3D>().Where(light => light.HasMeta("source_serial")).ToList();
        foreach (var node in parent.GetChildren().OfType<Node3D>().Where(node => node.HasMeta("fire_socket")))
        {
            var socket = node.GetMeta("fire_socket").AsVector3();
            var wick = node.Transform * socket;
            if (!node.HasMeta("source_animated_overlay"))
                ClassicFlame.Attach(node, socket, .39f, node.GetMeta("source_serial").AsInt32());
            var nearest = lights.MinBy(light => light.Position.DistanceSquaredTo(wick));
            if (nearest is not null && nearest.Position.DistanceSquaredTo(wick) < 9)
            {
                lights.Remove(nearest);
                nearest.SetMeta("source_light_origin", nearest.Position);
                nearest.SetMeta("fixture_serial", node.GetMeta("source_serial"));
                nearest.Position = wick + Vector3.Up * .16f;
                nearest.LightColor = new Color("ffad67");
                nearest.LightSize = 0;
                nearest.ShadowBlur = 1.45f;
                nearest.LightVolumetricFogEnergy = .72f;
                nearest.LightEnergy *= node.HasMeta("source_animated_overlay") ? 1f : .52f;
                nearest.OmniAttenuation = .88f;
                nearest.ShadowNormalBias = .26f;
            }
        }
    }

    internal static void Add(Node3D parent, Fallout1NativeMapObject placed, string artPath, ClassicBlockoutPolicy policy)
    {
        if (placed.LightRadius == 0 || placed.LightIntensity == 0 || (placed.Flags & 1) != 0) return;
        if (placed.LightRadius < 0 || placed.LightIntensity < 0)
            throw new InvalidDataException($"Source light {placed.Serial} has a negative radius or intensity.");
        var name = Path.GetFileName(artPath.Replace('\\', '/'));
        var fire = name.Equals("woodfire.frm", StringComparison.OrdinalIgnoreCase) ||
            name.Equals("barrel.frm", StringComparison.OrdinalIgnoreCase);
        var offset = ClassicMapProjection.World(4816 + placed.PixelX, 11 + placed.PixelY);
        var light = new OmniLight3D
        {
            Name = $"SourceLight_{placed.Serial}",
            Position = Fo1HexMath.Center(placed.Tile) + new Vector3((float)offset.X,
                fire ? policy.FireLightHeight : Math.Min(policy.FixtureLightHeight, placed.LightRadius * 0.45f), (float)offset.Z),
            OmniRange = placed.LightRadius,
            OmniAttenuation = 1.32f,
            LightSize = 0,
            ShadowBlur = 1.32f,
            LightEnergy = placed.LightIntensity / 65536f * policy.SourceLightEnergy,
            LightColor = new Color(fire ? "ffad5e" : "ffe1b0"),
            ShadowBias = 0.04f,
            ShadowNormalBias = 0.3f,
            DistanceFadeEnabled = true,
            DistanceFadeBegin = 32,
            DistanceFadeLength = 16,
            DistanceFadeShadow = 13,
            ShadowCasterMask = ShadowCasters,
        };
        LampShadows.Join(light);
        light.SetMeta("source_serial", placed.Serial);
        light.SetMeta("source_tile", placed.Tile);
        light.SetMeta("source_light_radius", placed.LightRadius);
        light.SetMeta("source_light_intensity", placed.LightIntensity);
        if (name.Equals("block.frm", StringComparison.OrdinalIgnoreCase)) light.SetMeta("light_marker", true);
        light.SetMeta("presentation", "classic-source-light-3d-adaptation");
        parent.AddChild(light);
    }
}
