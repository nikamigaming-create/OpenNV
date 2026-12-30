extern alias Native;
using Godot;
using Native::OpenNV.Runtime.Content;
using Native::OpenNV.Runtime.Formats.Gamebryo;
using Native::OpenNV.Runtime.Gameplay.State;
using Native::OpenNV.Runtime.Presentation.Rendering;

public partial class Atlas
{
    private readonly HashSet<ShaderMaterial> skin = [];
    private FalloutSkyLightingState? sky;
    private FalloutExteriorSun? sunlight;
    private DirectionalLight3D? atlasSun;
    private Godot.Environment? atmosphere;
    private Color exteriorAmbient;
    private float sampledHour = -1;

    private void BindWeather(Landscape map, (float X, float Y) target)
    {
        if (records == null) return;
        uint cell = map.CellForms.GetValueOrDefault((Mathf.FloorToInt(target.X), Mathf.FloorToInt(target.Y)), map.PersistentCell);
        if (cell == 0) throw new InvalidDataException("No owning exterior cell at the observation point");
        var source = FalloutCellSceneReader.ReadDefinition(records, records.RuntimeFormKey(cell));
        sky = new(records, FalloutGameSettingFloats.ReadRetained(records, "fDaytimeColorExtension", nameof(FalloutSkyLightingState)));
        sky.EnterCell(source, globals, [target.X * 4096, target.Y * 4096, 0]);
        sunlight = FalloutExteriorSun.Read(records);
        RefreshLight();
        GD.Print($"Light {source.Worldspace} {sky.ActiveWeather.Form} hour={clock!.Hour:F2} ambient={exteriorAmbient}");
    }

    // Instance colours are owned by the winning XEMI source. Keep a separate
    // draw per emittance and let the same OpenNV scene binding follow the clock.
    private int externalDraws;
    private Node3D EmissionGroup(uint key)
    {
        if (records == null || clock == null) throw new InvalidOperationException("Missing emittance owners");
        var source = new FalloutExternalEmittance(records, records.RuntimeFormKey(key), region =>
        {
            sky ??= new(records, FalloutGameSettingFloats.ReadRetained(records, "fDaytimeColorExtension", nameof(FalloutSkyLightingState)));
            return sky.RegionEmittance(region, clock.Hour);
        });
        var owner = new Node3D();
        var binding = new RuntimeNativeReferenceEmittance { Name = "NativeMaterialEmittance" };
        binding.Configure(source.Sample);
        binding.SetMeta("opennv_material_emittance_source", source.Source.ToString());
        owner.AddChild(binding);
        if (externalDraws++ < 6)
            GD.Print($"External emittance {source.Source} at {clock.Hour:F2} {string.Join(",", source.Sample())}");
        return owner;
    }

    private void RefreshLight(bool force = false)
    {
        if (sky == null || clock == null || (!force && Math.Abs(sampledHour - clock.Hour) < 1f / 60)) return;
        sampledHour = clock.Hour;
        var weather = sky.ActiveWeather;
        var weights = FalloutWeatherTimeWeights.Sample(sky.Climate, sampledHour, sky.DaytimeExtension, weather.TimeSamples);
        Color At(int kind)
        {
            var c = weather.Sample(weights, kind);
            return new(c[0], c[1], c[2]);
        }
        var a = exteriorAmbient = At(3);
        var fog = At(1);
        // Aerial maps have a different far plane from a street-level player. Fog stays
        // disabled here. Skin and all other NIF surfaces share the live ambient sample.
        NativeNifMaterialEnvironment.PublishExterior(new(a.R, a.G, a.B), new(fog.R, fog.G, fog.B), Vector3.Zero, Units);
        foreach (var face in skin) NativeFaceGenMaterial.SetSourceAmbient(face, a);
        if (atlasSun == null || atmosphere == null) return;
        var ray = sunlight!.RayDirection(sky.Climate, sampledHour);
        atlasSun.Basis = RetailLighting.DirectionalLightBasis(-GamebryoCoordinate.ConvertVector(new(ray.X, ray.Y, ray.Z)));
        atlasSun.LightColor = RetailLighting.GodotLightColor(At(4));
        atmosphere.AmbientLightColor = RetailLighting.GodotLightColor(a);
        atmosphere.AmbientLightEnergy = 1;
    }
}
