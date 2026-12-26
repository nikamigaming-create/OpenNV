using System.Text.Json;
using Godot;

using OpenNV.Runtime.Gameplay.State;

namespace OpenNV.Runtime.Gameplay.Settings;

public sealed class RuntimeSettingsState
{
    public const string Schema = "opennv-runtime-settings/v1";
    public const float NeutralMouseSensitivityScale = 1.0f;
    private readonly string _path;

    private RuntimeSettingsState(string path, float mouseSensitivityScale, bool connectedLand = true, RoadEncounterChoice encounters = RoadEncounterChoice.InHexView,
        FalloutDifficultyLevel difficulty = FalloutDifficultyLevel.Normal, bool stagedFilms = true)
    {
        ConnectedLand = connectedLand;
        Encounters = encounters;
        Difficulty = difficulty;
        StagedFilms = stagedFilms;
        _path = path;
        MouseSensitivityScale = RequireScale(mouseSensitivityScale);
    }

    public float MouseSensitivityScale { get; private set; }
    public string Path => _path;

    /// <summary>The classic campaigns lie in one land that is crossed on foot or by car. Without it their towns are joined by the travel map alone.</summary>
    public bool ConnectedLand { get; private set; }

    /// <summary>Whether travelling over the map in Fallout 3 and New Vegas can be interrupted on the way.</summary>
    internal RoadEncounterChoice Encounters { get; private set; }

    /// <summary>How hard Fallout 3 and New Vegas are asked to be.</summary>
    internal FalloutDifficultyLevel Difficulty { get; private set; }

    /// <summary>The classic campaigns' films play as real scenes wherever one has been made. Without it the original films play.</summary>
    public bool StagedFilms { get; private set; }

    public static RuntimeSettingsState Load(string? configuredPath = null)
    {
        var path = ResolvePath(configuredPath ?? "user://settings/runtime-settings-v1.json");
        if (!File.Exists(path))
            return new RuntimeSettingsState(path, NeutralMouseSensitivityScale);
        using var document = JsonDocument.Parse(File.ReadAllBytes(path));
        var root = document.RootElement;
        if (root.GetProperty("schema").GetString() != Schema)
            throw new InvalidOperationException("OpenNV settings use an unsupported schema.");
        return new RuntimeSettingsState(
            path,
            root.GetProperty("mouseSensitivityScale").GetSingle(),
            !root.TryGetProperty("connectedLand", out var land) || land.GetBoolean(),
            root.TryGetProperty("roadEncounters", out var met) && Enum.TryParse<RoadEncounterChoice>(met.GetString(), out var choice) ? choice : RoadEncounterChoice.InHexView,
            root.TryGetProperty("difficulty", out var hard) && Enum.TryParse<FalloutDifficultyLevel>(hard.GetString(), out var level) && Enum.IsDefined(level) ? level : FalloutDifficultyLevel.Normal,
            !root.TryGetProperty("stagedFilms", out var staged) || staged.GetBoolean());
    }

    public void SetMouseSensitivityScale(float value)
    {
        var validated = RequireScale(value);
        Save(validated, ConnectedLand, Encounters, Difficulty, StagedFilms);
        MouseSensitivityScale = validated;
    }

    public void SetConnectedLand(bool value)
    {
        Save(MouseSensitivityScale, value, Encounters, Difficulty, StagedFilms);
        ConnectedLand = value;
    }
    internal void SetEncounters(RoadEncounterChoice value)
    {
        Save(MouseSensitivityScale, ConnectedLand, value, Difficulty, StagedFilms);
        Encounters = value;
    }
    internal void SetDifficulty(FalloutDifficultyLevel value)
    {
        Save(MouseSensitivityScale, ConnectedLand, Encounters, value, StagedFilms);
        Difficulty = value;
    }
    public void SetStagedFilms(bool value)
    {
        Save(MouseSensitivityScale, ConnectedLand, Encounters, Difficulty, value);
        StagedFilms = value;
    }

    public void RestoreMouseSensitivityDefault() =>
        SetMouseSensitivityScale(NeutralMouseSensitivityScale);

    public float ApplyMouseSensitivity(float configuredRadiansPerPixel)
    {
        if (!float.IsFinite(configuredRadiansPerPixel) || configuredRadiansPerPixel < 0.0f)
            throw new ArgumentOutOfRangeException(
                nameof(configuredRadiansPerPixel),
                "Configured mouse sensitivity must be nonnegative and finite.");
        var result = configuredRadiansPerPixel * MouseSensitivityScale;
        return float.IsFinite(result) ? result : throw new InvalidOperationException("Effective mouse sensitivity is too large.");
    }

    private void Save(float value, bool connectedLand, RoadEncounterChoice encounters, FalloutDifficultyLevel difficulty, bool stagedFilms)
    {
        var directory = System.IO.Path.GetDirectoryName(_path) ?? throw new InvalidOperationException(
            "OpenNV settings path has no parent directory.");
        Directory.CreateDirectory(directory);
        var temporary = _path + "." + Guid.NewGuid().ToString("N") + ".tmp";
        try
        {
            File.WriteAllText(
                temporary,
                JsonSerializer.Serialize(
                    new
                    {
                        schema = Schema,
                        mouseSensitivityScale = value,
                        connectedLand,
                        roadEncounters = encounters.ToString(),
                        difficulty = difficulty.ToString(),
                        stagedFilms,
                    },
                    new JsonSerializerOptions { WriteIndented = true }) + System.Environment.NewLine);
            File.Move(temporary, _path, overwrite: true);
        }
        finally { File.Delete(temporary); }
    }

    private static float RequireScale(float value) =>
        !float.IsFinite(value) || value <= 0.0f
            ? throw new InvalidOperationException(
                "OpenNV mouse-sensitivity scale must be positive and finite.")
            : value;

    private static string ResolvePath(string path) =>
        path.StartsWith("user://", StringComparison.Ordinal)
            ? ProjectSettings.GlobalizePath(path)
            : System.IO.Path.GetFullPath(path);
}
