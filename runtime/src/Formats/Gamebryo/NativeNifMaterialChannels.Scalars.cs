using Godot;

namespace OpenNV.Runtime.Formats.Gamebryo;

internal sealed partial class RuntimeNativeNifMaterialChannels
{
    // A colour key has one controller priority and three independently blended
    // components. Each published component preserves the other two. Capture
    // reads the live source colour before the shader's emission multiplier.
    private sealed class ColourComponent(FalloutNifPoint3Animation source, int component) : IFalloutNifScalarSampler
    {
        public float Sample(float sourceTime)
        {
            var value = source.Sample(sourceTime);
            return component switch { 0 => value.X, 1 => value.Y, _ => value.Z };
        }
    }

    private static float ReadUniform(ShaderMaterial[] materials, Func<ShaderMaterial, float> read)
    {
        if (materials.Length == 0) throw new InvalidDataException("Animated property has no live material.");
        var value = read(materials[0]);
        if (!float.IsFinite(value) || materials.Skip(1).Any(material => read(material) != value))
            throw new InvalidDataException("Animated property has no single finite snapshot value.");
        return value;
    }

    private static Vector3 ReadEmission(ShaderMaterial material) =>
        material.ResourceName == NativeNifEffectMaterial.ResourceIdentity
            ? NativeNifEffectMaterial.ReadEmissiveColor(material) : material.GetShaderParameter(EmissiveColorParameter).AsVector3();

    private static void WriteEmission(ShaderMaterial material, int component, float value)
    {
        var colour = ReadEmission(material);
        colour[component] = value;
        if (material.ResourceName == NativeNifEffectMaterial.ResourceIdentity)
            NativeNifEffectMaterial.ApplyEmissiveColor(material, colour);
        else material.SetShaderParameter(EmissiveColorParameter, colour);
    }

    internal RuntimeNifScalarBinding[]? BindScalars(FalloutNifFile source, FalloutNifControllerLink link)
    {
        bool uv = link.ControllerType == "NiTextureTransformController" && link.PropertyType == "NiTexturingProperty";
        bool emission = link.ControllerType == "NiMaterialColorController" && link.Variable1 == "SELF_ILLUM" &&
            link.PropertyType == "NiMaterialProperty";
        if ((!uv && !emission) || !_targets.ContainsKey((link.NodeName, link.PropertyType))) return null;
        uint operation = uv ? TextureOperation(link.Variable1) : 0;
        ShaderMaterial[] Resolve()
        {
            if (!_targets.TryGetValue((link.NodeName, link.PropertyType), out var targets) ||
                targets.Count != 1 || link.Variable2.Length != 0)
                throw new NotSupportedException("External KF material has no unique source property.");
            var property = targets[0];
            var controllers = Controllers(property);
            if (uv)
            {
                if (property.Property is not FalloutNifTexturingProperty ||
                    controllers.OfType<FalloutNifTextureTransformController>().Count(controller =>
                        !controller.ShaderMap && controller.TextureSlot == 0 && controller.Operation == operation) != 1)
                    throw new InvalidDataException("External KF texture operation has no unique source controller.");
                return EffectMaterials(property);
            }
            if (property.Property is not FalloutNifMaterialProperty ||
                controllers.OfType<FalloutNifMaterialColorController>().Count(controller => controller.TargetColor == 3) != 1)
                throw new InvalidDataException("External KF emissive channel has no unique source colour controller.");
            return property.Materials.Select(material => material is ShaderMaterial shader && material.ResourceName is
                NativeNifEffectMaterial.ResourceIdentity or NativeNifLightingMaterial.ResourceIdentity ? shader :
                throw new NotSupportedException("External KF emissive material is unsupported.")).ToArray();
        }

        var materials = Resolve();
        var revision = _revision;
        ShaderMaterial[] Current()
        {
            if (revision != _revision)
            {
                materials = Resolve();
                revision = _revision;
            }
            return materials;
        }

        if (uv)
            return [new(new(FalloutNifScalarKind.TextureTransform, link.NodeName, link.Variable1), link.Priority,
                new FalloutNifFloatAnimation(source, link.Interpolator),
                () => ReadUniform(Current(), material => NativeNifTextureTransform.Read(material, operation)),
                value =>
                {
                    foreach (var material in Current()) NativeNifTextureTransform.Apply(material, operation, value);
                })];

        var colour = new FalloutNifPoint3Animation(source, link.Interpolator);
        return Enumerable.Range(0, 3).Select(index => new RuntimeNifScalarBinding(
            new(FalloutNifScalarKind.EmissiveColor, link.NodeName, "SELF_ILLUM." + "RGB"[index]), link.Priority,
            new ColourComponent(colour, index),
            () => ReadUniform(Current(), material => ReadEmission(material)[index]),
            value =>
            {
                foreach (var material in Current()) WriteEmission(material, index, value);
            })).ToArray();
    }

    private static uint TextureOperation(string variable) => variable switch
    {
        "0-0-TT_TRANSLATE_U" => 0,
        "0-0-TT_TRANSLATE_V" => 1,
        "0-0-TT_ROTATE" => 2,
        "0-0-TT_SCALE_U" => 3,
        "0-0-TT_SCALE_V" => 4,
        _ => throw new NotSupportedException("External KF texture operation is unsupported."),
    };
}
