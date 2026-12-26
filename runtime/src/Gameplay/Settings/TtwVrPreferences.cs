using System.Globalization;
using System.Text.Json;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Gameplay.Settings;

// OpenNV consumes only the settings it can apply. The selected mod stays read-only.
internal sealed record TtwVrValues(int UiScale, bool Smooth, int TurnSpeed)
{
    internal TtwVrValues Validate()
    {
        if (UiScale <= 0 || TurnSpeed <= 0)
            throw new InvalidDataException("TTWVR UI scale and turn speed must be positive.");
        return this;
    }

    internal static TtwVrValues Parse(IEnumerable<string> lines)
    {
        var active = false;
        var values = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
        foreach (var raw in lines)
        {
            var line = raw.Split(';', 2)[0].Trim();
            if (line.StartsWith('[')) active = line.Equals("[VR]", StringComparison.OrdinalIgnoreCase);
            else if (active && line.IndexOf('=') is var divider && divider > 0)
                values[line[..divider].Trim()] = line[(divider + 1)..].Trim();
        }
        var scale = values["UI Scale"];
        if (!scale.EndsWith('%')) throw new InvalidDataException("TTWVR UI Scale requires a percentage.");
        return new TtwVrValues(int.Parse(scale[..^1], CultureInfo.InvariantCulture),
            values["Turning"].ToLowerInvariant() switch
            {
                "smooth" => true,
                "snap" => false,
                _ => throw new NotSupportedException("Unrecognized TTWVR turning mode.")
            }, int.Parse(values["Turn Speed"], CultureInfo.InvariantCulture)).Validate();
    }

    internal float SmoothDegrees(float axis, float deadzone, double seconds) =>
        Smooth && MathF.Abs(axis) > deadzone
            ? MathF.CopySign((MathF.Min(1, MathF.Abs(axis)) - deadzone) / (1 - deadzone), axis) * TurnSpeed * (float)seconds
            : 0;
}

internal sealed class TtwVrPreferences
{
    private readonly string _path;
    internal TtwVrValues Installed { get; }
    internal TtwVrValues Current { get; private set; }

    internal TtwVrPreferences(TtwVrValues installed, string path)
    {
        _path = path;
        Installed = installed.Validate();
        Current = File.Exists(path) ? (JsonSerializer.Deserialize<TtwVrValues>(File.ReadAllBytes(path))
            ?? throw new InvalidDataException("Empty TTWVR settings override.")).Validate() : Installed;
    }

    internal static TtwVrPreferences? Load(RuntimeLiveContentSource? source, string settingsPath)
    {
        if (source is null || !source.TryResolve("NVSE/Plugins/TTWVR/TTWVR.ini", null, out var path)) return null;
        return new(TtwVrValues.Parse(File.ReadLines(path)), settingsPath + ".ttwvr.json");
    }

    internal void Save(TtwVrValues values)
    {
        values.Validate();
        Directory.CreateDirectory(Path.GetDirectoryName(_path)!);
        if (values == Installed) File.Delete(_path);
        else
        {
            var temp = _path + "." + Guid.NewGuid().ToString("N") + ".tmp";
            try
            {
                File.WriteAllBytes(temp, JsonSerializer.SerializeToUtf8Bytes(values));
                File.Move(temp, _path, overwrite: true);
            }
            finally { File.Delete(temp); }
        }
        Current = values;
    }
}
