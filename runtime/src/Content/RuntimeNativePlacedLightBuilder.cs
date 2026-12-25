using Godot;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.Presentation.Rendering;

namespace OpenNV.Runtime.Content;

internal static class RuntimeNativePlacedLightBuilder
{
    internal static OmniLight3D Build(
        FalloutPlacedReference reference,
        FalloutBaseObjectDefinition baseObject,
        Transform3D transform,
        float gameUnitsToMeters,
        float energyScale,
        float minimumEnergy,
        FalloutPluginStack? records = null,
        Func<FalloutFormKey, float[]>? regionEmittance = null,
        Node3D? sourceModel = null)
    {
        if (!float.IsFinite(gameUnitsToMeters) || gameUnitsToMeters <= 0.0f ||
            !float.IsFinite(energyScale) || energyScale <= 0.0f ||
            !float.IsFinite(minimumEnergy) || minimumEnergy < 0.0f)
            throw new ArgumentOutOfRangeException(
                nameof(gameUnitsToMeters), "Native placed-light calibration is invalid.");
        NativeNifLightSocket? socket = null;
        if (baseObject.ModelPath is not null)
        {
            if (sourceModel is null ||
                sourceModel.GetMeta("opennv_reference_form_key", "").AsString() != reference.FormKey.ToString() ||
                sourceModel.GetMeta("opennv_source_form", "").AsString() != baseObject.FormKey.ToString() ||
                !FalloutBsaArchive.CanonicalPath(sourceModel.GetMeta("opennv_source_model", "").AsString())
                    .Equals(FalloutBsaArchive.CanonicalPath(baseObject.ModelPath), StringComparison.OrdinalIgnoreCase))
                throw new NotSupportedException($"Native LIGH {baseObject.FormKey} requires its actual source model owner.");
            socket = ModelAttachment(sourceModel) as NativeNifLightSocket;
        }
        else if (sourceModel is not null)
            throw new InvalidDataException("Model-free LIGH received a model attachment owner.");
        var source = FalloutPlacedLightResolver.Resolve(reference, baseObject, records, regionEmittance);
        // A model without a colour of its own to play leaves the light its written one, and so does a light that flickers or borrows its colour.
        if (socket is { HasChannel: false } || source.AnimationFlags != 0 || source.Emittance is not null) socket = null;
        var light = Shining(source, transform, gameUnitsToMeters, energyScale, minimumEnergy, regionEmittance, records, reference.FormKey);
        light.Name = $"LIGH_{reference.FormKey}";
        // The parent transform places the lamp socket. Strip scale from
        // the emitter's global basis only, preserving that world position.
        light.SetDisableScale(true);
        light.SetMeta("opennv_ligh_source_flags", baseObject.Light!.Flags);
        light.SetMeta("opennv_ligh_dynamic", (baseObject.Light!.Flags & FalloutPlacedLightResolver.DynamicFlag) != 0);
        light.SetMeta("opennv_ligh_reference", reference.FormKey.ToString());
        light.SetMeta("opennv_ligh_base", baseObject.FormKey.ToString());
        light.SetMeta("opennv_ligh_source_rgb", source.ColorRgb);
        light.SetMeta("opennv_ligh_shader_rgb", source.ShaderColorRgb);
        if (source.Emittance is { } emittance) light.SetMeta("opennv_ligh_emittance", emittance.ToString());
        light.SetMeta("opennv_ligh_radius_game_units", source.RadiusGameUnits);
        light.SetMeta("opennv_ligh_base_radius_game_units", baseObject.Light!.RadiusGameUnits);
        light.SetMeta(
            "opennv_ligh_radius_adjustment_game_units",
            reference.RadiusAdjustmentGameUnits ?? 0.0f);
        if (socket is not null)
        {
            light.LightEnergy *= Math.Max(0, socket.GetMeta("opennv_nif_ambient_dimmer").AsSingle());
            socket.Bind(sample =>
            {
                if (!GodotObject.IsInstanceValid(light)) return;
                light.LightColor = RetailLighting.GodotLightColor(sample);
            });
        }
        return light;
    }

    /// <summary>The light of a lamp that nobody is near, without the model it hangs in.</summary>
    internal static RuntimeNativePlacedLight Far(FalloutPlacedReference reference, FalloutBaseObjectDefinition baseObject, Transform3D place, float units, float energyScale,
        float minimumEnergy, FalloutPluginStack records, Func<FalloutFormKey, float[]> regionEmittance) =>
        Shining(FalloutPlacedLightResolver.Resolve(reference, baseObject, records, regionEmittance), place, units, energyScale, minimumEnergy, regionEmittance, records, null);

    /// <summary>Where in a model at rest its lamp hangs, as <see cref="ModelAttachment"/> finds it in one that has been built.</summary>
    internal static Vector3 RestingAttachment(FalloutNifFile model, float units)
    {
        // Where a thing is placed takes the place of its model's own root.
        if (!model.Roots.Any(IsNode)) return Vector3.Zero;
        var parts = Below(model.Roots.First(IsNode), Transform3D.Identity).ToArray();
        var socket = parts.FirstOrDefault(part => IsNode(part.Block) && model.ReadNode(part.Block).Name == "AttachLight", parts[0]);
        return Below(socket.Block, socket.Place).FirstOrDefault(part => !IsNode(part.Block), socket).Place.Origin;

        bool IsNode(int block) => model.Blocks[block].TypeName.EndsWith("Node", StringComparison.Ordinal);
        bool IsBulb(int block) => model.Blocks[block].TypeName == "NiPointLight";
        // Every node and bulb from one on downward, each with its place in the model.
        IEnumerable<(int Block, Transform3D Place)> Below(int block, Transform3D place)
        {
            yield return (block, place);
            if (!IsNode(block)) yield break;
            foreach (var child in model.ReadNode(block).Children.Where(child => child >= 0 && (IsNode(child) || IsBulb(child))))
                foreach (var part in Below(child, place * At(IsNode(child) ? model.ReadNode(child).Transform : ((FalloutNifPointLight)model.ReadObject(child)).Light.Transform)))
                    yield return part;
        }
        Transform3D At(FalloutNifTransform own) => new(GamebryoCoordinate.ConvertBasis(own.RotationRowMajor, own.Scale, "NIF local transform"),
            GamebryoCoordinate.ConvertVector(new(own.Translation.X, own.Translation.Y, own.Translation.Z)) * units);
    }

    private static RuntimeNativePlacedLight Shining(FalloutPlacedLight source, Transform3D place, float gameUnitsToMeters, float energyScale, float minimumEnergy,
        Func<FalloutFormKey, float[]>? regionEmittance, FalloutPluginStack? records, FalloutFormKey? near)
    {
        var color = new Color(
            source.ShaderColorRgb[0], source.ShaderColorRgb[1], source.ShaderColorRgb[2]);
        var flickerMovement = 0f;
        if ((source.AnimationFlags & FalloutLightFlicker.Flags) != 0)
        {
            var content = RuntimeLiveContentSource.Current ?? throw new InvalidOperationException("Animated light has no mounted owned source.");
            flickerMovement = FalloutInstallationSettings.Read(content).Number("bLightAttenuation", "fFlickerMovement");
            if (!float.IsFinite(flickerMovement)) throw new InvalidDataException("Source flicker movement is nonfinite.");
        }
        var light = new RuntimeNativePlacedLight
        {
            Reference = near,
            Transform = place,
            LightColor = RetailLighting.GodotLightColor(color),
            LightEnergy = MathF.Max(minimumEnergy, source.Intensity * energyScale),
            // The source shader radius is the resolved light radius. Geometry
            // scale changes its local coordinates, not its world-space reach.
            OmniRange = source.RadiusGameUnits * gameUnitsToMeters,
            OmniAttenuation = RetailLighting.GodotOmniDecayForRetailRemap,
        };
        if (source.AnimationFlags != 0)
            light.ConfigureAnimation(source, gameUnitsToMeters, flickerMovement, energyScale, minimumEnergy);
        if (source.Emittance is { } lent && records!.GetEffective(lent).Signature == "REGN")
            light.ConfigureRegionColor(() => FalloutPlacedLightResolver.ModulateColor(source.ColorRgb, regionEmittance!(lent)));
        return light;
    }

    // Native name lookup is ordinal and returns the first source-tree match.
    // A missing attachment uses the model root; it does not invent an offset.
    internal static Node3D ModelAttachment(Node3D sourceModel)
    {
        var roots = sourceModel.GetChildren().OfType<Node3D>()
            .Where(node => node.GetMeta("opennv_nif_source_node", false).AsBool()).ToArray();
        if (roots.Length != 1)
            throw new NotSupportedException("LIGH model requires one actual source NiNode root.");
        var sourceRoot = roots[0];
        var nodes = new[] { sourceRoot }.Concat(sourceRoot.FindChildren("*", "", true, false).OfType<Node3D>()).ToArray();
        var match = nodes.FirstOrDefault(node =>
            node.GetMeta("opennv_nif_source_name", "").AsString() == "AttachLight");
        // Native lookup returns an AVObject, then GetAsNiNode; a matching
        // geometry does not cause a second name search or accept a light child.
        var attachment = match is not null && match.GetMeta("opennv_nif_source_node", false).AsBool()
            ? match : sourceRoot;
        var subtree = new[] { attachment }.Concat(attachment.FindChildren("*", "", true, false).OfType<Node3D>());
        var points = subtree.Where(node => node.GetMeta("opennv_nif_unreferenced_point_light", false).AsBool()).ToArray();
        if (points.Length == 0) return attachment;
        // BuildPointLight has checked the effect lists and controller. Reuse the
        // authored local transform (including a moving ancestor), leaving the
        // winning LIGH in charge of the single visible emitter and its range.
        // Only an explicitly managed diffuse channel can take over its colour.
        // One of several, dimmed or switched off in the model: the record's own light burns there all the same.
        if (!points[0].HasMeta("opennv_nif_point_attenuation") || !points[0].Transform.IsFinite())
            throw new NotSupportedException("LIGH model has ambiguous or unsupported embedded NiPointLight state.");
        return points[0];
    }
}
