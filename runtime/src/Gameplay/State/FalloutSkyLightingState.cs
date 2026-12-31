using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Gameplay.State;

internal sealed record FalloutRegionWeatherSnapshot(FalloutFormKey Region, FalloutFormKey? Weather);
internal sealed record FalloutSkyLightingSnapshot(FalloutFormKey Climate, IReadOnlyList<FalloutRegionWeatherSnapshot> Regions,
    FalloutFormKey? ForcedWeather = null, FalloutFormKey? ExteriorWeather = null, ulong? RandomState = null,
    FalloutFormKey? ClimateWeather = null, bool RegionWeatherInitialized = false);

/// <summary>Shared sky/climate identity and region weather caches; renderers only sample this state.</summary>
internal sealed class FalloutSkyLightingState
{
    private readonly FalloutPluginStack _records;
    private readonly Dictionary<FalloutFormKey, FalloutFormKey?> _regions = [];
    private bool _regionWeatherInitialized;
    private readonly Dictionary<FalloutFormKey, FalloutWeatherLighting> _weather = [];
    private readonly Dictionary<FalloutFormKey, FalloutWeatherImageSpace> _weatherImageSpaces = [];
    private readonly float _daytimeExtension;
    private FalloutClimateLighting _climate;
    private string? _unbound;
    private readonly FalloutSoundRandomState _random = new(BitConverter.ToUInt64(System.Security.Cryptography.RandomNumberGenerator.GetBytes(sizeof(ulong))));
    internal FalloutFormKey? ExteriorWeather { get; private set; }
    private FalloutFormKey? _climateWeather;
    internal FalloutWeatherLighting ActiveWeather => Weather(ForcedWeather ?? ExteriorWeather ?? DefaultWeather);
    internal string? Unbound => _unbound;
    internal FalloutFormKey DefaultWeather { get; }
    internal FalloutClimateLighting Climate => _climate;
    internal float DaytimeExtension => _daytimeExtension;
    /// <summary>What is seen of the weather. Which weather there is changes at once; the look of it follows.</summary>
    internal FalloutWeatherChange Change { get; }

    internal IReadOnlyList<FalloutWeatherImageModifier> ImageSpaceModifiers(float hour) =>
        [.. Change.Parts.SelectMany(part => ImageSpaceOf(part.Weather.Form).Sample(_climate, hour, _daytimeExtension, part.Weather.TimeSamples)
            .Select(modifier => modifier with { Strength = modifier.Strength * part.Share }))];

    private FalloutWeatherImageSpace ImageSpaceOf(FalloutFormKey weather)
    {
        if (!_weatherImageSpaces.TryGetValue(weather, out var source))
            _weatherImageSpaces.Add(weather, source = FalloutWeatherImageSpace.Read(_records, _records.GetEffective(weather)));
        return source;
    }

    /// <summary>One colour of the weather as it is seen now.</summary>
    internal float[] SampleColor(int kind, float hour)
    {
        var color = new float[3];
        foreach (var (weather, share) in Change.Parts)
        {
            var part = weather.Sample(TimeOf(weather, hour), kind);
            for (var channel = 0; channel < color.Length; channel++) color[channel] += part[channel] * share;
        }
        return color;
    }

    internal FalloutWeatherTimeWeights TimeOf(FalloutWeatherLighting weather, float hour) =>
        FalloutWeatherTimeWeights.Sample(_climate, hour, _daytimeExtension, weather.TimeSamples);

    internal FalloutFormKey? ForcedWeather { get; private set; }
    /// <param name="atOnce">Whether it is there in the next picture, rather than drawing in.</param>
    internal void ForceWeather(FalloutFormKey weather, bool overrideWeather = false, bool atOnce = true)
    {
        _ = Weather(weather);
        ExteriorWeather = weather;
        ForcedWeather = overrideWeather ? weather : null;
        if (atOnce) Change.Settle(ActiveWeather);
    }
    internal void ReleaseWeatherOverride() => ForcedWeather = null;

    internal static bool ReadForceWeatherOverride(IReadOnlyList<string> arguments)
    {
        if (arguments.Count is < 1 or > 2)
            throw new InvalidDataException("ForceWeather requires a weather form and an optional override flag.");
        if (arguments.Count == 1) return false;
        if (!double.TryParse(arguments[1], System.Globalization.NumberStyles.Float,
                System.Globalization.CultureInfo.InvariantCulture, out var value) || value is not (0 or 1))
            throw new InvalidDataException("ForceWeather override flag must be zero or one.");
        return value == 1;
    }

    internal FalloutSkyLightingState(FalloutPluginStack records, float daytimeExtension)
    {
        _records = records;
        if (!float.IsFinite(daytimeExtension) || daytimeExtension < 0)
            throw new InvalidDataException("Sky daytime colour extension is invalid.");
        _daytimeExtension = daytimeExtension;
        // Reserved engine bootstrap forms use normal master/override resolution.
        // A region without an initialized weather cache uses the default weather,
        // rather than choosing a weighted REGN entry merely because a light loads.
        DefaultWeather = records.RuntimeFormKey(0x15e);
        _climate = FalloutClimateLighting.Read(records.GetEffective(records.RuntimeFormKey(0x15f)));
        Change = new(Weather(DefaultWeather));
    }

    internal FalloutSkyLightingSnapshot Capture()
    {
        RequireBound();
        return new(_climate.Form, _regions.OrderBy(pair => pair.Key.ToString(), StringComparer.Ordinal)
            .Select(pair => new FalloutRegionWeatherSnapshot(pair.Key, pair.Value)).ToArray(), ForcedWeather, ExteriorWeather, _random.State, _climateWeather,
            _regionWeatherInitialized);
    }

    internal void Restore(FalloutSkyLightingSnapshot snapshot)
    {
        ValidateSnapshot(_records, snapshot);
        var climate = FalloutClimateLighting.Read(_records.GetEffective(snapshot.Climate));
        var regions = new Dictionary<FalloutFormKey, FalloutFormKey?>();
        foreach (var row in snapshot.Regions)
        {
            RequireRegion(row.Region);
            if (row.Weather is { } weather) _ = Weather(weather);
            if (!regions.TryAdd(row.Region, row.Weather)) throw new InvalidDataException("Saved sky repeats a region weather cache.");
        }
        _climate = climate;
        ForcedWeather = snapshot.ForcedWeather;
        ExteriorWeather = snapshot.ExteriorWeather;
        _climateWeather = snapshot.ClimateWeather;
        if (snapshot.RandomState is { } random) _random.Restore(random);
        _regions.Clear();
        foreach (var row in regions) _regions.Add(row.Key, row.Value);
        _regionWeatherInitialized = snapshot.RegionWeatherInitialized;
        _unbound = null;
    }

    internal static void ValidateSnapshot(FalloutPluginStack records, FalloutSkyLightingSnapshot snapshot)
    {
        _ = FalloutClimateLighting.Read(records.GetEffective(snapshot.Climate));
        if (snapshot.ForcedWeather is { } forced) _ = FalloutWeatherLighting.Read(records.GetEffective(forced));
        if (snapshot.ClimateWeather is { } climateWeather) _ = FalloutWeatherLighting.Read(records.GetEffective(climateWeather));
        if (snapshot.ExteriorWeather is { } exterior)
        {
            _ = FalloutWeatherLighting.Read(records.GetEffective(exterior));
            if (snapshot.RandomState is null) throw new InvalidDataException("Saved exterior sky has no random continuation.");
        }
        if (snapshot.Regions is null) throw new InvalidDataException("Saved sky has no region cache collection.");
        var seen = new HashSet<FalloutFormKey>();
        foreach (var row in snapshot.Regions)
        {
            if (!seen.Add(row.Region) || records.GetEffective(row.Region) is not { Signature: "REGN", IsDeleted: false })
                throw new InvalidDataException("Saved sky repeats a region or refers to another record type.");
            if (row.Weather is { } weather) _ = FalloutWeatherLighting.Read(records.GetEffective(weather));
        }
        if (snapshot.RegionWeatherInitialized && (snapshot.RandomState is null ||
            !seen.SetEquals(records.EffectiveRecords("REGN").Where(record => !record.IsDeleted).Select(record => record.FormKey))))
            throw new InvalidDataException("Saved initialized sky does not retain every winning region cache and its random continuation.");
    }

    internal void RefreshRegionWeather(FalloutGlobalState? globals)
    {
        // Sky initialization/reselection visits every loaded region, including
        // nonspatial emittance regions. Null is a retained selection, distinct
        // from the default weather used later by the RGB consumer.
        var selected = new Dictionary<FalloutFormKey, FalloutFormKey?>();
        var random = _random.State;
        try
        {
            foreach (var record in _records.EffectiveRecordsInRegistrationOrder("REGN").Where(record => !record.IsDeleted))
                selected.Add(record.FormKey, FalloutExteriorClimate.SelectRegionWeather(_records, record.FormKey, globals, _random));
        }
        catch
        {
            _random.Restore(random);
            throw;
        }
        _regions.Clear();
        foreach (var row in selected) _regions.Add(row.Key, row.Value);
        _regionWeatherInitialized = true;
    }

    internal void EnterCell(FalloutCellDefinition cell, FalloutGlobalState? globals = null, float[]? position = null)
    {
        // The sky lifecycle owns initialization, never a material lookup. Old
        // sparse snapshots have no initialization marker and receive one full
        // refresh from their restored RNG when the sky first enters a cell.
        var initializeRegions = !_regionWeatherInitialized;
        if (initializeRegions) RefreshRegionWeather(globals);
        if ((cell.Flags & 1) == 0)
        {
            var world = cell.Worldspace ?? throw new InvalidDataException("Exterior CELL has no worldspace.");
            var climate = FalloutExteriorClimate.Resolve(_records, world);
            var changed = _climate.Form != climate;
            _climate = FalloutClimateLighting.Read(_records.GetEffective(climate));
            if (changed || _climateWeather is null)
            {
                if (!initializeRegions) RefreshRegionWeather(globals);
                _climateWeather = FalloutExteriorClimate.SelectWeather(_records, climate, globals, _random);
            }
            ExteriorWeather = _climateWeather;
            if (position is { Length: 3 } && FalloutExteriorClimate.WeatherRegion(_records, cell, position[0], position[1]) is { } region)
            {
                if (!_regions.TryGetValue(region, out var selected))
                    throw new InvalidOperationException("Spatial region has no initialized sky weather cache.");
                if (selected is { } weather) ExteriorWeather = weather;
            }
            _unbound = null;
            return;
        }
        var fields = _records.GetEffective(cell.FormKey).ReadSubrecords().Where(field => field.Signature == "XCCM").ToArray();
        if (fields.Length > 1) throw new InvalidDataException("CELL repeats its climate override.");
        if (fields.Length == 0) return; // An ordinary interior retains the shared sky's existing climate.
        if (fields[0].Data.Length != 4) throw new InvalidDataException("CELL climate override requires one FormID.");
        var record = _records.GetEffective(cell.FormKey);
        var form = record.Plugin.AdjustOptionalFormId(System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(fields[0].Data.Span));
        if (form is { } value) _climate = FalloutClimateLighting.Read(_records.GetEffective(value));
    }

    internal void MarkUnbound(string reason) => _unbound = reason;

    internal float[] RegionEmittance(FalloutFormKey region, float gameHour)
    {
        RequireBound();
        RequireRegion(region);
        var weather = Weather(ForcedWeather ?? _regions.GetValueOrDefault(region) ?? DefaultWeather);
        return weather.Sample(FalloutWeatherTimeWeights.Sample(_climate, gameHour, _daytimeExtension, weather.TimeSamples));
    }

    private FalloutWeatherLighting Weather(FalloutFormKey key)
    {
        if (!_weather.TryGetValue(key, out var weather))
            _weather.Add(key, weather = FalloutWeatherLighting.Read(_records.GetEffective(key)));
        return weather;
    }

    private void RequireRegion(FalloutFormKey key)
    {
        if (_records.GetEffective(key).Signature != "REGN") throw new InvalidDataException("Region emittance requires REGN.");
    }

    private void RequireBound()
    {
        if (_unbound is not null) throw new NotSupportedException(_unbound);
    }
}
