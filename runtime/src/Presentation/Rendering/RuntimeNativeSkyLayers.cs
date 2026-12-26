using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.Gameplay.State;

namespace OpenNV.Runtime.Presentation.Rendering;

internal partial class RuntimeNativeSkyLayers : Node3D
{
    private readonly List<ShaderMaterial> _atmosphere = [];
    private readonly List<ShaderMaterial> _stars = [];
    private readonly List<(MeshInstance3D Mesh, ShaderMaterial Material, int Layer)> _clouds = [];
    private readonly Dictionary<string, Texture2D> _textures = new(StringComparer.OrdinalIgnoreCase);
    private readonly Dictionary<FalloutFormKey, Clouds> _weathers = [];
    private readonly double[] _cloudOffsets = new double[4];
    private readonly float[] _cloudRates = new float[4];

    internal void BindScale(float value)
    {
        foreach (var material in _atmosphere) material.SetShaderParameter("rgb_multiplier", value);
        foreach (var cloud in _clouds) cloud.Material.SetShaderParameter("rgb_multiplier", value);
    }

    internal void Build(FalloutPluginStack records, FalloutSkyLightingState sky, float units)
    {
        // Engine sky resources are read from the same loose/BSA namespace as
        // scene NIFs. Their shader object types identify their rendering roles.
        AddModel("meshes\\sky\\atmosphere.nif", units);
        AddModel("meshes\\sky\\clouds.nif", units);
        var climate = records.GetEffective(sky.Climate.Form);
        var night = climate.ReadSubrecords().SingleOrDefault(field => field.Signature == "MODL").Data;
        if (!night.IsEmpty)
        {
            var path = FalloutDialogueTopic.Text(night.Span).Replace('/', '\\');
            if (!path.StartsWith("meshes\\", StringComparison.OrdinalIgnoreCase)) path = "meshes\\" + path;
            AddModel(path, units);
        }
        SetMeta("opennv_source_sky_layers", $"atmosphere={_atmosphere.Count};clouds={_clouds.Count};stars={_stars.Count}");
    }

    private void AddModel(string path, float units)
    {
        var content = RuntimeLiveContentSource.Current ?? throw new InvalidOperationException("Sky has no owned source.");
        if (!content.TryRead(path, null, out var bytes, out var identity)) throw new FileNotFoundException(path);
        var source = FalloutNifFile.Read(bytes);
        var scene = RuntimeNativeNifMeshBuilder.Build(source, units);
        scene.Root.SetMeta("opennv_source_model", path);
        scene.Root.SetMeta("opennv_source_resource", identity);
        AddChild(scene.Root);
        foreach (var mesh in scene.Root.FindChildren("*", "", true, false).OfType<MeshInstance3D>().ToArray())
        {
            mesh.CastShadow = GeometryInstance3D.ShadowCastingSetting.Off;
            mesh.ExtraCullMargin = mesh.Mesh.GetAabb().Size.Length();
            for (var surface = 0; surface < mesh.Mesh.GetSurfaceCount(); surface++)
            {
                if (mesh.GetActiveMaterial(surface) is not ShaderMaterial material || material.ResourceName != NativeNifSkyMaterial.Identity)
                    throw new NotSupportedException($"Sky surface in {path} has no source sky shader.");
                switch (material.GetMeta("opennv_sky_object_type").AsUInt32())
                {
                    case 2:
                        _atmosphere.Add(material);
                        break;
                    case 5:
                        _stars.Add(material);
                        break;
                    case 3:
                        if (mesh.Mesh.GetSurfaceCount() != 1) throw new NotSupportedException("Cloud layer has multiple material surfaces.");
                        if (source.Roots.Count() != 1)
                            throw new NotSupportedException("Cloud layers require one authored root child array.");
                        var block = mesh.GetMeta("opennv_nif_geometry_block").AsInt32();
                        var layer = source.ReadNode(source.Roots.Single()).Children.ToList().IndexOf(block);
                        if (layer is < 0 or >= 4)
                            throw new NotSupportedException("Cloud geometry has no supported authored root child slot.");
                        // The source already contains the layer geometries.
                        // Its root child slot selects the WTHR texture, tint and
                        // motion; neither traversal order nor a name suffix does.
                        var layerMaterial = (ShaderMaterial)material.Duplicate();
                        layerMaterial.RenderPriority = -126 + layer;
                        mesh.MaterialOverride = layerMaterial;
                        mesh.SetMeta("opennv_weather_cloud_layer", layer);
                        _clouds.Add((mesh, layerMaterial, layer));
                        break;
                }
            }
        }
        GD.Print($"OPENNV_NATIVE_SKY_RESOURCE source={identity} surfaces={scene.Surfaces} vertices={scene.Vertices} pixels=unverified");
    }

    public override void _Process(double delta)
    {
        if (GetViewport().GetCamera3D() is { } camera) GlobalPosition = camera.GlobalPosition;
        for (var layer = 0; layer < _cloudOffsets.Length; layer++)
            _cloudOffsets[layer] = (_cloudOffsets[layer] + delta * _cloudRates[layer]) % 1.0;
        foreach (var (_, material, layer) in _clouds)
            material.SetShaderParameter("uv_offset_y", (float)_cloudOffsets[layer]);
    }

    // What a weather puts into the sky: a picture for each layer, or none, their colours, and how fast they drift.
    private sealed record Clouds(Texture2D?[] Pictures, ReadOnlyMemory<byte> Colors, FalloutWeatherMotion Motion);

    private static readonly string[] CloudSlots = ["DNAM", "CNAM", "ANAM", "BNAM"];

    private Clouds CloudsOf(FalloutPluginStack records, FalloutFormKey weather)
    {
        if (_weathers.TryGetValue(weather, out var known)) return known;
        var record = records.GetEffective(weather);
        var fields = record.ReadSubrecords().ToArray();
        return _weathers[weather] = new([.. CloudSlots.Select(slot => Picture(fields.SingleOrDefault(field => field.Signature == slot).Data))],
            fields.Single(field => field.Signature == "PNAM").Data,
            FalloutWeatherMotion.Read(record, FalloutGameSettingFloats.ReadRetained(records, "fWeatherCloudSpeedMax", nameof(RuntimeNativeSkyLayers))));
    }

    private Texture2D? Picture(ReadOnlyMemory<byte> declaration)
    {
        var path = declaration.IsEmpty ? string.Empty : FalloutDialogueTopic.Text(declaration.Span).Replace('/', '\\');
        if (path.Length == 0) return null;
        if (!path.StartsWith("textures\\", StringComparison.OrdinalIgnoreCase)) path = "textures\\" + path;
        if (!_textures.TryGetValue(path, out var texture)) _textures.Add(path, texture = NativeOwnedMediaLoader.LoadTexture(path));
        return texture;
    }

    internal void Sample(FalloutPluginStack records, FalloutSkyLightingState sky, float hour, float multiplier)
    {
        Vector3 Color(int kind)
        {
            var rgb = sky.SampleColor(kind, hour);
            return new(rgb[0], rgb[1], rgb[2]);
        }
        var upper = Color(0);
        var lower = Color(7);
        var horizon = Color(8);
        var stars = Color(6);
        foreach (var material in _atmosphere)
        {
            material.SetShaderParameter("sky_upper_encoded", upper);
            material.SetShaderParameter("sky_lower_encoded", lower);
            material.SetShaderParameter("horizon_encoded", horizon);
            material.SetShaderParameter("rgb_multiplier", multiplier);
        }
        var weights = sky.TimeOf(sky.ActiveWeather, hour);
        var night = (weights.First == 3 ? weights.FirstWeight : 0) + (weights.Second == 3 ? weights.SecondWeight : 0);
        foreach (var material in _stars) material.SetShaderParameter("stars_encoded", new Vector4(stars.X, stars.Y, stars.Z, night));

        var change = sky.Change;
        var (old, next) = (CloudsOf(records, change.From.Form), CloudsOf(records, change.To.Form));
        for (var layer = 0; layer < _cloudRates.Length; layer++)
            _cloudRates[layer] = Mathf.Lerp(old.Motion.CloudUvPerSecond[layer], next.Motion.CloudUvPerSecond[layer], change.Share);
        SetMeta("opennv_source_wind_speed", next.Motion.WindSpeed);
        SetMeta("opennv_source_cloud_uv_rates", _cloudRates);
        foreach (var (mesh, material, layer) in _clouds)
        {
            Vector3 Tint(Clouds clouds, FalloutWeatherLighting weather)
            {
                var rgb = weather.SampleCloud(clouds.Colors.Span, sky.TimeOf(weather, hour), layer);
                return new(rgb[0], rgb[1], rgb[2]);
            }
            var (before, after) = (old.Pictures[layer], next.Pictures[layer]);
            mesh.Visible = (before ?? after) is not null;
            if (!mesh.Visible) continue;
            material.SetShaderParameter("cloud_map", (before ?? after)!);
            material.SetShaderParameter("next_cloud_map", (after ?? before)!);
            material.SetShaderParameter("cloud_shares", new Vector2(before is null ? 0 : 1 - change.Share, after is null ? 0 : change.Share));
            material.SetShaderParameter("cloud_color_encoded", before is null ? Tint(next, change.To) : after is null ? Tint(old, change.From) :
                Tint(old, change.From).Lerp(Tint(next, change.To), change.Share));
            material.SetShaderParameter("sky_upper_encoded", upper);
            material.SetShaderParameter("sky_lower_encoded", lower);
            material.SetShaderParameter("rgb_multiplier", multiplier);
        }
    }
}
