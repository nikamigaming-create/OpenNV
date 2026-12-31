using System.Globalization;

namespace OpenNV.Runtime.Content;

internal sealed class FalloutInstallationSettings
{
    private static readonly System.Runtime.CompilerServices.ConditionalWeakTable<RuntimeLiveContentSource, FalloutInstallationSettings> Instances = new();
    private readonly Dictionary<string, string> _values = new(StringComparer.OrdinalIgnoreCase);
    private Lazy<IReadOnlyDictionary<string, float>> _floatDefaults = null!;
    private Lazy<IReadOnlyDictionary<string, bool>> _booleanDefaults = null!;
    private Lazy<IReadOnlyDictionary<string, string>> _stringDefaults = null!;
    private Lazy<FalloutRendererConfiguration> _renderer = null!;
    private readonly List<FalloutIniLayer> _iniLayers = [];
    private Lazy<FalloutNumericIniSettings> _numericIni = null!;
    private Lazy<IReadOnlyDictionary<string, (byte Keyboard, byte Mouse)>>? _controlDefaults;
    internal FalloutRendererConfiguration Renderer => _renderer.Value;
    internal FalloutNumericIniSettings NumericIni => _numericIni.Value;
    private Lazy<IReadOnlyDictionary<string, uint>> _hardSystemColors = new(() =>
        throw new NotSupportedException("Hard system-color declarations have no executable owner."));
    internal IReadOnlyDictionary<string, uint> HardSystemColors => _hardSystemColors.Value;

    internal static FalloutInstallationSettings Read(RuntimeLiveContentSource source) => Instances.GetValue(source, ReadInstallation);

    private static FalloutInstallationSettings ReadInstallation(RuntimeLiveContentSource source)
    {
        var settings = new FalloutInstallationSettings();
        settings._controlDefaults = new(() => FalloutExecutableStringTable.ReadControlDefaults(source.FalloutExecutablePath));
        settings._hardSystemColors = new(() => FalloutExecutableStringTable.ReadHardSystemColors(source.FalloutExecutablePath));
        settings._stringDefaults = new(() => FalloutExecutableStringTable.ReadIniStringDefaults(source.FalloutExecutablePath));
        settings._floatDefaults = new(() => FalloutExecutableStringTable.ReadFloatDefaults(
            Path.Combine(Path.GetDirectoryName(source.ContentRoot)!,
                source.Game == RuntimeLiveContentSource.FalloutNewVegasGame ? "FalloutNV.exe" : "Fallout3.exe")));
        settings._booleanDefaults = new(() => FalloutExecutableStringTable.ReadBooleanDefaults(
            Path.Combine(Path.GetDirectoryName(source.ContentRoot)!,
                source.Game == RuntimeLiveContentSource.FalloutNewVegasGame ? "FalloutNV.exe" : "Fallout3.exe")));
        settings._numericIni = new(() => settings.ReadNumericIni(source));
        settings.Add(Path.Combine(Path.GetDirectoryName(source.ContentRoot)!, "Fallout_default.ini"), true, FalloutIniCollection.Main);
        var gameFolder = source.Game == RuntimeLiveContentSource.FalloutNewVegasGame ? "FalloutNV" : "Fallout3";
        var documents = Environment.GetFolderPath(Environment.SpecialFolder.MyDocuments);
        var user = Path.Combine(documents, "My Games", gameFolder);
        settings._renderer = new(() => FalloutRendererConfiguration.Read(File.ReadAllText(Path.Combine(user, "RendererInfo.txt"))));
        var ini = source.LocalIniDirectory ?? user;
        settings.Add(Path.Combine(ini, "Fallout.ini"), source.LocalIniDirectory is not null, FalloutIniCollection.Main);
        settings.Add(Path.Combine(ini, "FalloutPrefs.ini"), source.LocalIniDirectory is not null, FalloutIniCollection.Prefs, FalloutIniCollection.Renderer);
        settings.Add(Path.Combine(ini, "FalloutCustom.ini"), false, FalloutIniCollection.Main);
        if (source.LocalIniDirectory is not null)
            settings.Add(Path.Combine(ini, "initweaks.ini"), false, FalloutIniCollection.Main, FalloutIniCollection.Prefs);
        settings.Apply(source.Settings);
        return settings;
    }

    private FalloutNumericIniSettings ReadNumericIni(RuntimeLiveContentSource source)
    {
        var executable = Path.Combine(Path.GetDirectoryName(source.ContentRoot)!,
            source.Game == RuntimeLiveContentSource.FalloutNewVegasGame ? "FalloutNV.exe" : "Fallout3.exe");
        var bytes = File.ReadAllBytes(executable);
        var hash = Convert.ToHexString(System.Security.Cryptography.SHA256.HashData(bytes)).ToLowerInvariant();
        return new(FalloutExecutableStringTable.ReadIniDeclarations(bytes), _iniLayers, source.StackId + ":" + executable + ":" + hash)
        {
            IncludeRenderer = source.Game == RuntimeLiveContentSource.FalloutNewVegasGame &&
                source.LooseFiles.ResolveFile(@"nvse\plugins\jip_nvse.dll") is not null,
        };
    }

    internal static FalloutInstallationSettings ReadLayers(IEnumerable<string> paths, IEnumerable<FalloutInstallationSetting>? profile = null,
        IReadOnlyDictionary<string, uint>? hardSystemColors = null)
    {
        var settings = new FalloutInstallationSettings();
        foreach (var path in paths) settings.Add(path, true);
        settings._floatDefaults = new(() => new Dictionary<string, float>());
        settings._booleanDefaults = new(() => new Dictionary<string, bool>());
        settings._stringDefaults = new(() => new Dictionary<string, string>());
        settings._numericIni = new(() => throw new NotSupportedException("INI declarations have no bound executable owner."));
        settings.Apply(profile ?? []);
        if (hardSystemColors is not null)
        {
            var captured = new System.Collections.ObjectModel.ReadOnlyDictionary<string, uint>(
                hardSystemColors.ToDictionary(pair => pair.Key, pair => pair.Value, StringComparer.OrdinalIgnoreCase));
            settings._hardSystemColors = new(() => captured);
        }
        return settings;
    }

    internal static FalloutInstallationSettings ReadIniLayers(Func<IReadOnlyList<FalloutIniDeclaration>> declarations,
        IReadOnlyList<FalloutIniLayer> layers, string source)
    {
        var settings = new FalloutInstallationSettings();
        var captured = layers.Select(layer => layer with { Values = Array.AsReadOnly(layer.Values.ToArray()) }).ToArray();
        settings._numericIni = new(() => new(declarations(), captured, source));
        return settings;
    }

    private void Apply(IEnumerable<FalloutInstallationSetting> profile)
    {
        var rows = profile.ToArray();
        foreach (var setting in rows)
        {
            if (string.IsNullOrWhiteSpace(setting.Section) || string.IsNullOrWhiteSpace(setting.Key) || setting.Value is null ||
                setting.Section.IndexOfAny(['/', '\r', '\n']) >= 0 || setting.Key.IndexOfAny(['/', '=', '\r', '\n']) >= 0 ||
                setting.Value.IndexOfAny(['\r', '\n']) >= 0)
                throw new InvalidDataException("Profile installation setting has an invalid identity or value.");
            _values[setting.Section + "/" + setting.Key] = setting.Value;
        }
        if (rows.Length != 0) _iniLayers.Add(new("profile", null, Array.AsReadOnly(rows)));
    }

    internal string Require(string section, string key) => _values.TryGetValue(section + "/" + key, out var value)
        ? value : throw new InvalidDataException($"Owned installation setting is missing: [{section}] {key}.");
    internal string String(string section, string key) => _values.TryGetValue(section + "/" + key, out var value) ? value :
        _stringDefaults.Value.TryGetValue(key + ":" + section, out var fallback) ? fallback :
        throw new NotSupportedException($"Owned string setting has no admitted default: [{section}] {key}.");
    internal float Number(string section, string key)
    {
        if (_numericIni.IsValueCreated && NumericIni.Written(key + ":" + section)?.Number is { } written)
            return (float)written;
        if (_values.TryGetValue(section + "/" + key, out var value)) return float.Parse(value, CultureInfo.InvariantCulture);
        return _floatDefaults.Value.TryGetValue(key + ":" + section, out var number)
            ? number : throw new NotSupportedException($"Owned float setting has no admitted default: [{section}] {key}.");
    }
    internal uint Unsigned(string section, string key)
    {
        if (_numericIni.IsValueCreated && NumericIni.Written(key + ":" + section)?.Number is { } written)
            return checked((uint)written);
        if (_values.TryGetValue(section + "/" + key, out var value)) return uint.Parse(value, CultureInfo.InvariantCulture);
        var identity = key + ":" + section;
        var declaration = NumericIni.Find(FalloutIniCollection.Prefs, identity) ?? NumericIni.Find(FalloutIniCollection.Main, identity);
        if (declaration is not { Declaration.Kind: 'u', Number: { } number } || !double.IsFinite(number) ||
            number < 0 || number > uint.MaxValue || number != Math.Truncate(number))
            throw new NotSupportedException($"Owned unsigned setting has no admitted default: [{section}] {key}.");
        return checked((uint)number);
    }
    internal bool Boolean(string section, string key)
    {
        if (_numericIni.IsValueCreated && NumericIni.Written(key + ":" + section)?.Number is { } written)
            return written != 0;
        if (_values.TryGetValue(section + "/" + key, out var value))
            return int.Parse(value, CultureInfo.InvariantCulture) != 0;
        return _booleanDefaults.Value.TryGetValue(key + ":" + section, out var enabled)
            ? enabled : throw new NotSupportedException($"Owned Boolean setting has no admitted default: [{section}] {key}.");
    }
    internal bool Contains(string section, string key) => _values.ContainsKey(section + "/" + key);
    internal (byte Keyboard, byte Mouse) ControlDefault(string key) =>
        _controlDefaults?.Value.TryGetValue(key, out var value) == true ? value :
            throw new NotSupportedException($"Owned input default is unbound: {key}.");
    internal float Number(string identity)
    {
        var separator = identity.LastIndexOf(':');
        if (separator <= 0 || separator == identity.Length - 1) throw new InvalidDataException("INI setting identity requires a section.");
        return Number(identity[(separator + 1)..], identity[..separator]);
    }

    private void Add(string path, bool required, params FalloutIniCollection[] collections)
    {
        if (!File.Exists(path))
        {
            if (required) throw new FileNotFoundException("Owned installation defaults are missing.", path);
            return;
        }
        var section = "";
        var rows = new Dictionary<string, FalloutInstallationSetting>(StringComparer.OrdinalIgnoreCase);
        foreach (var raw in File.ReadLines(path))
        {
            var line = raw.Trim();
            if (line.Length == 0 || line.StartsWith(';') || line.StartsWith('#')) continue;
            if (line.StartsWith('[') && line.EndsWith(']'))
            {
                section = line[1..^1];
                continue;
            }
            var separator = line.IndexOf('=');
            if (separator <= 0) continue;
            var key = line[..separator].Trim();
            var value = line[(separator + 1)..].Trim();
            _values[section + "/" + key] = value;
            rows[section + "/" + key] = new(section, key, value);
        }
        foreach (var collection in collections) _iniLayers.Add(new(Path.GetFullPath(path), collection, Array.AsReadOnly(rows.Values.ToArray())));
    }
}
