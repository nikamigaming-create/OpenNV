using Godot;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Formats.Gamebryo;

internal static class NativeNifMaterialEnvironment
{
    internal const string ShaderSource = """
        instance uniform vec3 source_ambient : instance_index(0);
        instance uniform vec3 source_fog_color : instance_index(1);
        instance uniform vec3 source_fog_range : instance_index(2);
        instance uniform float source_fog_game_units_per_meter : instance_index(3);
        instance uniform bool source_exterior_environment : instance_index(7) = true;
        global uniform vec3 opennv_exterior_ambient;
        global uniform vec3 opennv_exterior_fog_color;
        global uniform vec4 opennv_exterior_fog_range;
        global uniform vec4 opennv_submerged_color;
        global uniform vec4 opennv_submerged_range;
        vec3 owned_environment_ambient() { return source_exterior_environment ? opennv_exterior_ambient : source_ambient; }
        vec3 owned_environment_fog_color() { return opennv_submerged_color.w > 0.0 ? opennv_submerged_color.rgb : source_exterior_environment ? opennv_exterior_fog_color : source_fog_color; }
        vec3 owned_environment_fog_range() { return opennv_submerged_color.w > 0.0 ? opennv_submerged_range.xyz : source_exterior_environment ? opennv_exterior_fog_range.xyz : source_fog_range; }
        float owned_environment_fog_units() { return opennv_submerged_color.w > 0.0 ? opennv_submerged_range.w : source_exterior_environment ? opennv_exterior_fog_range.w : source_fog_game_units_per_meter; }
        """;
    // Keep the ordinary camera, shadow maps and actors intact. At the height of
    // this fragment, project the subject's feet and head toward the tactical eye.
    // Only scenery crossing that strip can obscure the subject on screen.
    internal const string TacticalVisibility = """
        global uniform vec4 opennv_tactical_cut;
        global uniform vec4 opennv_tactical_subject;
        global uniform vec4 opennv_tactical_partner;
        instance uniform bool opennv_tactical_actor : instance_index(8) = false;
        bool owned_obstructs_body(vec3 p, vec3 eye, vec4 body) {
            float h = p.y - body.y;
            if (body.w <= 0.0 || h <= 0.08 || p.y >= eye.y) return false;
            float rise = max(eye.y - body.y, 0.001);
            vec2 toward_eye = eye.xz - body.xz;
            vec2 foot = toward_eye * ((h - 0.08) / max(rise - 0.08, 0.001));
            vec2 head = toward_eye * (max(h - body.w, 0.0) / max(rise - body.w, 0.001));
            vec2 delta = p.xz - body.xz;
            vec2 span = foot - head;
            float t = clamp(dot(delta - head, span) / max(dot(span, span), 0.0001), 0.0, 1.0);
            float radius = clamp(body.w * 0.68, 0.65, 1.32);
            return (h > body.w || dot(delta, toward_eye) > 0.0) &&
                length(delta - (head + span * t)) < radius;
        }
        bool owned_tactical_clip(vec3 p, vec3 eye) {
            if (opennv_tactical_actor || opennv_tactical_subject.w <= 0.0 ||
                    distance(eye, opennv_tactical_cut.xyz) >= 0.1) return false;
            return p.y > opennv_tactical_cut.w ||
                owned_obstructs_body(p, eye, opennv_tactical_subject) ||
                owned_obstructs_body(p, eye, opennv_tactical_partner);
        }
        """;

    private static readonly StringName TacticalActor = "opennv_tactical_actor";

    internal static void RetainActor(Node3D actor)
    {
        foreach (var child in actor.FindChildren("*", "GeometryInstance3D", true, false))
        {
            if (child is not GeometryInstance3D mesh) continue;
            var (lit, effect) = Roles(mesh);
            if (lit || effect) mesh.SetInstanceShaderParameter(TacticalActor, true);
        }
    }

    private static readonly StringName AmbientParameter = "source_ambient";
    private static readonly StringName FogParameter = "source_fog_color";
    private static readonly StringName RangeParameter = "source_fog_range";
    private static readonly StringName UnitsParameter = "source_fog_game_units_per_meter";
    private static readonly StringName ExteriorParameter = "source_exterior_environment";
    private static readonly StringName ExteriorAmbient = "opennv_exterior_ambient";
    private static readonly StringName ExteriorFog = "opennv_exterior_fog_color";
    private static readonly StringName ExteriorRange = "opennv_exterior_fog_range";
    internal static void Bind(GeometryInstance3D mesh, FalloutCellLighting lighting, float unitsToMeters)
        => Bind(mesh, Rgb(lighting.AmbientRgb), Rgb(lighting.FogRgb), new(lighting.FogNear, lighting.FogFar, lighting.FogPower), unitsToMeters);

    internal static void Bind(GeometryInstance3D mesh, Vector3 ambient, Vector3 fog, Vector3 range, float unitsToMeters)
    {
        var (lit, effect) = Roles(mesh);
        if (!lit && !effect) return;
        mesh.SetInstanceShaderParameter(ExteriorParameter, false);
        if (lit) mesh.SetInstanceShaderParameter(AmbientParameter, ambient);
        mesh.SetInstanceShaderParameter(FogParameter, fog);
        mesh.SetInstanceShaderParameter(RangeParameter, range);
        mesh.SetInstanceShaderParameter(UnitsParameter, 1f / unitsToMeters);
    }

    internal static void BindExterior(GeometryInstance3D mesh)
    {
        var (lit, effect) = Roles(mesh);
        if ((lit || effect) && mesh.GetInstanceShaderParameter(ExteriorParameter).VariantType != Variant.Type.Nil)
            mesh.SetInstanceShaderParameter(ExteriorParameter, true);
    }

    private static Vector3 _ambient = Vector3.One * .5f;
    internal static void PublishExterior(Vector3 ambient, Vector3 fog, Vector3 range, float unitsToMeters, Vector3? above = null)
    {
        _ambient = ambient;
        RenderingServer.GlobalShaderParameterSet("opennv_sky_above", above ?? fog);
        RenderingServer.GlobalShaderParameterSet(ExteriorAmbient, ambient);
        RenderingServer.GlobalShaderParameterSet(ExteriorFog, fog);
        RenderingServer.GlobalShaderParameterSet(ExteriorRange, new Vector4(range.X, range.Y, range.Z, 1f / unitsToMeters));
    }

    /// <summary>Below the surface everything is seen through the water; null brings the air back.</summary>
    internal static void Submerge(FalloutWaterLook? water, float unitsToMeters)
    {
        if (water is null) { RenderingServer.GlobalShaderParameterSet("opennv_submerged_color", Vector4.Zero); return; }
        Vector3 Three(float[] value) => new(value[0], value[1], value[2]);
        var color = Three(water.Shallow).Lerp(Three(water.Deep), .6f) * (_ambient + Vector3.One * .25f);
        RenderingServer.GlobalShaderParameterSet("opennv_submerged_range", new Vector4(water.UnderNear, water.UnderFar, 1, 1f / unitsToMeters));
        RenderingServer.GlobalShaderParameterSet("opennv_submerged_color", new Vector4(color.X, color.Y, color.Z, 1));
    }

    private static (bool Lit, bool Effect) Roles(GeometryInstance3D mesh)
    {
        var geometry = mesh switch { MeshInstance3D model => model.Mesh, MultiMeshInstance3D particles => particles.Multimesh?.Mesh, _ => null };
        if (geometry is null) return (false, false);
        var lit = false; var effect = false;
        for (var index = 0; index < geometry.GetSurfaceCount(); index++)
        {
            var material = mesh is MeshInstance3D model ? model.GetActiveMaterial(index) : mesh.MaterialOverride ?? geometry.SurfaceGetMaterial(index);
            var name = material?.ResourceName;
            lit |= name is NativeNifLightingMaterial.ResourceIdentity or RuntimeNativeLandscapeTransportBuilder.MaterialIdentity
                or NativeNifLodMaterial.ResourceIdentity or World.Actors.NativeToddlerRig.ClothIdentity;
            effect |= name == NativeNifEffectMaterial.ResourceIdentity;
        }
        return (lit, effect);
    }

    internal static Vector3 Rgb(byte[] value) => new(value[0] / 255f, value[1] / 255f, value[2] / 255f);
}
