using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Godot;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Presentation.Ui;

internal sealed record GodotLauncherProfile(
    string CampaignId,
    string InstallRoot,
    string SavePath,
    string? BaseInstallRoot = null,
    IReadOnlyList<string>? DependencyRoots = null,
    IReadOnlyList<string>? EnabledMods = null,
    bool AutomaticModOrder = true,
    string? Mo2Profile = null);

/// <summary>
/// Stores only user-selected installation roots and OpenNV save locations.
/// Retail files remain read-only inputs and are never copied into this file.
/// </summary>
internal sealed class GodotLauncherProfileStore
{
    private const string Schema = "opennv-godot-launcher-profiles/v1";
    private readonly string _path;
    private readonly string _saveRoot;
    internal string? SelectedGame { get; private set; }
    private static readonly JsonSerializerOptions JsonOptions = new()
    {
        PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
        PropertyNameCaseInsensitive = true,
        WriteIndented = true,
    };
    private readonly Dictionary<string, GodotLauncherProfile> _profiles =
        new(StringComparer.OrdinalIgnoreCase);

    private GodotLauncherProfileStore(string path, string saveRoot) => (_path, _saveRoot) = (path, saveRoot);

    internal static GodotLauncherProfileStore Load(string? profileRoot = null)
    {
        GodotLauncherProfileStore store;
        if (profileRoot is not null)
        {
            if (!Path.IsPathFullyQualified(profileRoot))
                throw new ArgumentException("The launcher profile root must be an absolute directory.", nameof(profileRoot));
            var root = Path.GetFullPath(profileRoot);
            var profilePath = Path.Combine(root, "launcher", "profiles-v1.json");
            var defaultUserPath = ProjectSettings.GlobalizePath("user://launcher/profiles-v1.json");
            if (!File.Exists(profilePath) && File.Exists(defaultUserPath) && !profilePath.Equals(defaultUserPath, StringComparison.OrdinalIgnoreCase))
            {
                try
                {
                    Directory.CreateDirectory(Path.GetDirectoryName(profilePath)!);
                    File.Copy(defaultUserPath, profilePath, overwrite: false);
                }
                catch
                {
                    // Best effort copy
                }
            }
            store = Open(profilePath, Path.Combine(root, "profiles"));
        }
        else
        {
            var path = ProjectSettings.GlobalizePath("user://launcher/profiles-v1.json");
            store = Open(path, ProjectSettings.GlobalizePath("user://profiles"));
        }
        store.ImportLegacyRegistrations();
        store.AutoDiscoverInstallations();
        return store;
    }

    internal static GodotLauncherProfileStore Open(string path, string saveRoot)
    {
        var store = new GodotLauncherProfileStore(Path.GetFullPath(path), Path.GetFullPath(saveRoot));
        store.Read();
        return store;
    }

    internal bool TryGet(string campaignId, out GodotLauncherProfile profile) =>
        _profiles.TryGetValue(campaignId, out profile!);

    internal GodotLauncherProfile Save(string campaignId, string installRoot, string? baseInstallRoot = null,
        IReadOnlyList<string>? dependencyRoots = null)
    {
        campaignId = campaignId.ToLowerInvariant();
        var previous = _profiles.GetValueOrDefault(campaignId);
        var profile = new GodotLauncherProfile(
            campaignId,
            Path.GetFullPath(installRoot),
            SavePath(campaignId),
            baseInstallRoot is null ? null : Path.GetFullPath(baseInstallRoot),
            dependencyRoots?.Select(Path.GetFullPath).Distinct(StringComparer.OrdinalIgnoreCase).ToArray(),
            previous?.EnabledMods,
            previous?.AutomaticModOrder ?? true,
            previous?.Mo2Profile);
        _profiles[campaignId] = profile;
        try { Persist(); }
        catch
        {
            if (previous is null) _profiles.Remove(campaignId);
            else _profiles[campaignId] = previous;
            throw;
        }
        return profile;
    }

    internal IReadOnlyList<string> EnabledMods(string campaignId) =>
        _profiles.GetValueOrDefault(campaignId)?.EnabledMods ?? [];

    internal void SelectGame(string campaignId)
    {
        if (campaignId is not ("newvegas" or "fallout3" or "fallout1" or "fallout2"))
            throw new ArgumentException("Select a base game before launching.", nameof(campaignId));
        if (SelectedGame == campaignId) return;
        var previous = SelectedGame;
        SelectedGame = campaignId;
        try { Persist(); }
        catch
        {
            SelectedGame = previous;
            throw;
        }
    }

    internal bool AutomaticModOrder(string campaignId) => _profiles.GetValueOrDefault(campaignId)?.AutomaticModOrder ?? true;

    internal void SetAutomaticModOrder(string campaignId, bool automatic)
    {
        if (!_profiles.TryGetValue(campaignId, out var previous))
            throw new InvalidOperationException("Choose your game folder first.");
        var ids = previous.EnabledMods ?? [];
        if (!automatic && previous.AutomaticModOrder && ModStack(campaignId) is { } stack)
            ids = FalloutModLoadOrder.OrderMods(stack.Mods).Select(mod => mod.Id).ToArray();
        _profiles[campaignId] = previous with { AutomaticModOrder = automatic, EnabledMods = ids };
        try { Persist(); }
        catch
        {
            _profiles[campaignId] = previous;
            throw;
        }
    }

    internal void SetEnabledMods(string campaignId, IReadOnlyList<string> ids)
    {
        if (campaignId != "newvegas") throw new ArgumentException("These mods require New Vegas.");
        if (!_profiles.TryGetValue(campaignId, out var previous))
            throw new InvalidOperationException("Choose your New Vegas game folder first.");
        if (ids.Count != 0 && previous.Mo2Profile is not null)
            throw new InvalidOperationException("Disconnect the Mod Organizer profile before enabling individual mods.");
        foreach (var id in ids) _ = FalloutModCatalog.Get(id);
        if (ids.Distinct(StringComparer.OrdinalIgnoreCase).Count() != ids.Count)
            throw new ArgumentException("A mod can only be enabled once.");
        _profiles[campaignId] = previous with { EnabledMods = ids.ToArray() };
        try { Persist(); }
        catch
        {
            _profiles[campaignId] = previous;
            throw;
        }
    }

    internal void SetMo2Profile(string campaignId, string? directory)
    {
        if (campaignId is not ("newvegas" or "fallout3") || !_profiles.TryGetValue(campaignId, out var previous))
            throw new InvalidOperationException("Choose your Fallout 3 or New Vegas installation first.");
        if (directory is not null)
        {
            if (previous.EnabledMods?.Count > 0)
                throw new InvalidOperationException("Disable individual mods before connecting a Mod Organizer profile.");
            directory = Path.TrimEndingDirectorySeparator(Path.GetFullPath(directory));
            _ = FalloutMo2Profile.Read(directory);
        }
        _profiles[campaignId] = previous with { Mo2Profile = directory };
        try { Persist(); }
        catch
        {
            _profiles[campaignId] = previous;
            throw;
        }
    }

    internal FalloutModStackSelection? ModStack(string campaignId)
    {
        var ids = EnabledMods(campaignId);
        if (ids.Count == 0) return null;
        if (campaignId != "newvegas") throw new InvalidDataException("This game cannot use New Vegas mods.");
        return new(ids.Select(id =>
        {
            _ = FalloutModCatalog.Get(id);
            if (!_profiles.TryGetValue(id, out var profile))
                throw new InvalidDataException($"Choose a folder for {FalloutModCatalog.Get(id).Title}.");
            return new FalloutModSelection(id, profile.InstallRoot, profile.DependencyRoots ?? []);
        }).ToArray(), AutomaticModOrder(campaignId));
    }

    internal string LaunchSavePath(string campaignId)
    {
        // Match Start-OpenNV.ps1 -Mo2Profile so both entry points resume the same session.
        if (_profiles[campaignId].Mo2Profile is { } directory)
        {
            var digest = SHA256.HashData(Encoding.UTF8.GetBytes(directory.ToUpperInvariant()));
            return Path.Combine(_saveRoot, campaignId, "mo2", Convert.ToHexStringLower(digest), SaveFileName(campaignId));
        }
        var stack = ModStack(campaignId);
        if (stack is null) return _profiles[campaignId].SavePath;
        var identity = JsonSerializer.Serialize(stack.AutomaticOrder ? FalloutModLoadOrder.OrderMods(stack.Mods) : stack.Mods);
        if (OperatingSystem.IsWindows()) identity = identity.ToUpperInvariant();
        var hash = Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(identity))).ToLowerInvariant()[..24];
        return Path.Combine(_saveRoot, campaignId, "mod-stacks", hash, SaveFileName(campaignId));
    }

    internal static string DefaultSavePath(string campaignId)
        => ProjectSettings.GlobalizePath($"user://profiles/{campaignId.ToLowerInvariant()}/{SaveFileName(campaignId)}");

    private string SavePath(string campaignId) => Path.Combine(_saveRoot, campaignId.ToLowerInvariant(), SaveFileName(campaignId));

    private static string SaveFileName(string campaignId)
    {
        var fileName = campaignId.ToLowerInvariant() switch
        {
            "fallout1" => "vault-dweller-v1.json",
            "fallout2" => "chosen-v1.json",
            "fallout3" => "capital-wasteland-v1.json",
            "newvegas" => "courier-v1.json",
            "jam" => "courier-jam-v1.json",
            "ttw" => "wastelands-v1.json",
            _ when FalloutModInstallation.IsMod(campaignId) => $"courier-{campaignId}-v1.json",
            _ => throw new ArgumentException($"Unknown campaign: {campaignId}", nameof(campaignId)),
        };
        return fileName;
    }

    private void Read()
    {
        if (!File.Exists(_path))
            return;
        try
        {
            using var document = JsonDocument.Parse(File.ReadAllBytes(_path));
            var root = document.RootElement;
            if (!root.TryGetProperty("schema", out var schema) || schema.GetString() != Schema)
                return;
            if (!root.TryGetProperty("profiles", out var profiles) || profiles.ValueKind != JsonValueKind.Object)
                return;
            if (root.TryGetProperty("selectedGame", out var selection) && selection.ValueKind == JsonValueKind.String &&
                selection.GetString() is "newvegas" or "fallout3" or "fallout1" or "fallout2")
                SelectedGame = selection.GetString();
            foreach (var property in profiles.EnumerateObject())
            {
                if (property.Value.ValueKind != JsonValueKind.Object)
                    continue;
                // Previous v1 writers emitted PascalCase record properties,
                // although the reader expected camelCase. Accept both.
                GodotLauncherProfile? profile;
                try { profile = property.Value.Deserialize<GodotLauncherProfile>(JsonOptions); }
                catch (JsonException) { continue; }
                if (profile is null || string.IsNullOrWhiteSpace(profile.CampaignId) ||
                    !property.Name.Equals(profile.CampaignId, StringComparison.OrdinalIgnoreCase) ||
                    !Path.IsPathFullyQualified(profile.InstallRoot ?? string.Empty) ||
                    !Path.IsPathFullyQualified(profile.SavePath ?? string.Empty) ||
                    profile.BaseInstallRoot is { } baseRoot && !Path.IsPathFullyQualified(baseRoot) ||
                    profile.DependencyRoots?.Any(path => !Path.IsPathFullyQualified(path ?? string.Empty)) == true)
                    continue;
                if (profile.Mo2Profile is { } portable && (property.Name is not ("newvegas" or "fallout3") ||
                    !Path.IsPathFullyQualified(portable) || profile.EnabledMods?.Count > 0)) continue;
                if (profile.EnabledMods is { } enabled && (property.Name != "newvegas" ||
                    enabled.Distinct(StringComparer.OrdinalIgnoreCase).Count() != enabled.Count ||
                    enabled.Any(id => !FalloutModInstallation.IsMod(id)))) continue;
                try { _ = SaveFileName(profile.CampaignId); }
                catch (ArgumentException) { continue; }
                _profiles[profile.CampaignId] = profile;
            }
        }
        catch (JsonException)
        {
            // A damaged launcher file must not prevent the user from selecting
            // a fresh installation. The old file remains recoverable on disk.
        }
        catch (IOException)
        {
            // Read-only or transient profile storage is reported when a user
            // explicitly registers a folder; startup stays usable.
        }
        catch (UnauthorizedAccessException)
        {
            // The folder picker must remain available when stored profiles
            // cannot be read. An attempted save reports the storage error.
        }
        catch (InvalidOperationException)
        {
            // A structurally invalid JSON value is treated like a stale profile
            // file; the picker remains available for a clean registration.
        }
    }

    private void ImportLegacyRegistrations()
    {
        var appData = System.Environment.GetFolderPath(System.Environment.SpecialFolder.ApplicationData);
        if (string.IsNullOrWhiteSpace(appData))
            return;
        var legacy = Path.Combine(appData, "@open-nevada", "launcher");
        var changed = false;
        changed |= ImportDataRegistration(legacy, "newvegas", "newvegas-data-registration.json");
        changed |= ImportDataRegistration(legacy, "fallout3", "fallout3-data-registration.json");
        changed |= ImportFo1Profile(legacy);
        changed |= ImportFo2Profile(legacy);
        if (changed)
            Persist();
    }

    internal void AutoDiscoverInstallations()
    {
        var changed = false;
        foreach (var campaignId in new[] { "newvegas", "fallout3", "fallout1", "fallout2" })
        {
            if (_profiles.ContainsKey(campaignId))
                continue;

            var discoveredRoot = DiscoverInstallationRoot(campaignId);
            if (discoveredRoot is not null)
            {
                _profiles[campaignId] = new GodotLauncherProfile(campaignId, discoveredRoot, SavePath(campaignId));
                changed = true;
            }
        }

        if (changed)
        {
            if (SelectedGame is null || !_profiles.ContainsKey(SelectedGame))
            {
                if (_profiles.ContainsKey("newvegas"))
                    SelectedGame = "newvegas";
                else if (_profiles.Count > 0)
                    SelectedGame = _profiles.Keys.First();
            }
            Persist();
        }
    }

    private static string? DiscoverInstallationRoot(string campaignId)
    {
        var expectedGame = campaignId switch
        {
            "fallout1" => NativeGame.Fallout1,
            "fallout2" => NativeGame.Fallout2,
            "fallout3" => NativeGame.Fallout3,
            "newvegas" => NativeGame.FalloutNewVegas,
            _ => (NativeGame?)null,
        };
        if (expectedGame is null) return null;

        var candidates = new HashSet<string>(StringComparer.OrdinalIgnoreCase);

        if (OperatingSystem.IsWindows())
        {
            AddRegistryCandidates(campaignId, candidates);
        }

        AddFileSystemCandidates(campaignId, candidates);

        foreach (var candidate in candidates)
        {
            try
            {
                if (!Directory.Exists(candidate)) continue;
                var installation = NativeGameInstallation.Detect(candidate);
                if (installation.Game == expectedGame.Value)
                    return Path.GetFullPath(candidate);
            }
            catch
            {
                // Best effort: candidate is not a matching game installation
            }
        }

        return null;
    }

    private static void AddRegistryCandidates(string campaignId, HashSet<string> candidates)
    {
        if (!OperatingSystem.IsWindows()) return;
        try
        {
            if (campaignId == "newvegas")
            {
                AddRegistryValue(candidates, @"SOFTWARE\WOW6432Node\Bethesda Softworks\FalloutNV", "Installed Path");
                AddRegistryValue(candidates, @"SOFTWARE\Bethesda Softworks\FalloutNV", "Installed Path");
                AddRegistryValue(candidates, @"SOFTWARE\WOW6432Node\GOG.com\Games\1312824884", "path");
                AddRegistryValue(candidates, @"SOFTWARE\GOG.com\Games\1312824884", "path");
            }
            else if (campaignId == "fallout3")
            {
                AddRegistryValue(candidates, @"SOFTWARE\WOW6432Node\Bethesda Softworks\Fallout3", "Installed Path");
                AddRegistryValue(candidates, @"SOFTWARE\Bethesda Softworks\Fallout3", "Installed Path");
                AddRegistryValue(candidates, @"SOFTWARE\WOW6432Node\GOG.com\Games\1445589087", "path");
                AddRegistryValue(candidates, @"SOFTWARE\GOG.com\Games\1445589087", "path");
            }
            else if (campaignId == "fallout1")
            {
                AddRegistryValue(candidates, @"SOFTWARE\WOW6432Node\GOG.com\Games\1440163926", "path");
                AddRegistryValue(candidates, @"SOFTWARE\GOG.com\Games\1440163926", "path");
            }
            else if (campaignId == "fallout2")
            {
                AddRegistryValue(candidates, @"SOFTWARE\WOW6432Node\GOG.com\Games\1440163927", "path");
                AddRegistryValue(candidates, @"SOFTWARE\GOG.com\Games\1440163927", "path");
            }
        }
        catch
        {
            // Best effort
        }
    }

    private static void AddRegistryValue(HashSet<string> candidates, string subKeyName, string valueName)
    {
        if (!OperatingSystem.IsWindows()) return;
        try
        {
            using var key = Microsoft.Win32.Registry.LocalMachine.OpenSubKey(subKeyName);
            if (key?.GetValue(valueName) is string path && !string.IsNullOrWhiteSpace(path))
            {
                candidates.Add(path.TrimEnd('\\', '/'));
            }
        }
        catch
        {
            // Best effort
        }
    }

    private static void AddFileSystemCandidates(string campaignId, HashSet<string> candidates)
    {
        var gameSubdirs = campaignId switch
        {
            "newvegas" => new[] { "Fallout New Vegas", "Fallout: New Vegas", "Fallout New Vegas en" },
            "fallout3" => new[] { "Fallout 3 goty", "Fallout 3", "Fallout 3 - Game of the Year Edition" },
            "fallout1" => new[] { "Fallout", "Fallout 1" },
            "fallout2" => new[] { "Fallout 2", "Fallout2" },
            _ => [],
        };

        var commonPrefixes = new List<string>();
        try
        {
            foreach (var drive in DriveInfo.GetDrives())
            {
                if (!drive.IsReady) continue;
                var driveRoot = drive.RootDirectory.FullName;
                commonPrefixes.Add(Path.Combine(driveRoot, "SteamLibrary", "steamapps", "common"));
                commonPrefixes.Add(Path.Combine(driveRoot, "Program Files (x86)", "Steam", "steamapps", "common"));
                commonPrefixes.Add(Path.Combine(driveRoot, "Program Files", "Steam", "steamapps", "common"));
                commonPrefixes.Add(Path.Combine(driveRoot, "Steam", "steamapps", "common"));
                commonPrefixes.Add(Path.Combine(driveRoot, "Games", "Steam", "steamapps", "common"));
                commonPrefixes.Add(Path.Combine(driveRoot, "GOG Games"));
                commonPrefixes.Add(Path.Combine(driveRoot, "Games", "GOG Games"));
            }
        }
        catch
        {
            // Best effort
        }

        foreach (var prefix in commonPrefixes)
        {
            foreach (var subdir in gameSubdirs)
            {
                candidates.Add(Path.Combine(prefix, subdir));
            }
        }
    }

    private bool ImportDataRegistration(string legacyRoot, string campaignId, string fileName)
    {
        if (_profiles.ContainsKey(campaignId))
            return false;
        var path = Path.Combine(legacyRoot, fileName);
        var root = ReadJson(path);
        if (root is null || !root.Value.TryGetProperty("dataRoot", out var dataRoot))
            return false;
        var selected = dataRoot.GetString();
        if (string.IsNullOrWhiteSpace(selected))
            return false;
        _profiles[campaignId] = new GodotLauncherProfile(campaignId, selected, SavePath(campaignId));
        return true;
    }

    private bool ImportFo1Profile(string legacyRoot)
    {
        if (_profiles.ContainsKey("fallout1"))
            return false;
        var profile = ReadJson(Path.Combine(legacyRoot, "profiles", "fallout1", "fallout1-profile.json"));
        if (profile is null || !profile.Value.TryGetProperty("install", out var install) ||
            !install.TryGetProperty("root", out var root))
            return false;
        var selected = root.GetString();
        if (string.IsNullOrWhiteSpace(selected))
            return false;
        _profiles["fallout1"] = new GodotLauncherProfile("fallout1", selected, SavePath("fallout1"));
        return true;
    }

    private bool ImportFo2Profile(string legacyRoot)
    {
        if (_profiles.ContainsKey("fallout2"))
            return false;
        var registration = ReadJson(Path.Combine(legacyRoot, "fallout2-profile-registration.json"));
        if (registration is null || !registration.Value.TryGetProperty("manifest", out var manifest))
            return false;
        var manifestPath = manifest.GetString();
        if (string.IsNullOrWhiteSpace(manifestPath))
            return false;
        var profile = ReadJson(manifestPath);
        if (profile is null || !profile.Value.TryGetProperty("install", out var install) ||
            !install.TryGetProperty("root", out var root))
            return false;
        var selected = root.GetString();
        if (string.IsNullOrWhiteSpace(selected))
            return false;
        _profiles["fallout2"] = new GodotLauncherProfile("fallout2", selected, SavePath("fallout2"));
        return true;
    }

    private static JsonElement? ReadJson(string path)
    {
        try
        {
            if (!File.Exists(path))
                return null;
            using var document = JsonDocument.Parse(File.ReadAllBytes(path));
            return document.RootElement.Clone();
        }
        catch (JsonException)
        {
            return null;
        }
        catch (IOException)
        {
            return null;
        }
    }

    private void Persist()
    {
        var directory = Path.GetDirectoryName(_path) ?? throw new InvalidOperationException(
            "Godot launcher profile path has no parent directory.");
        Directory.CreateDirectory(directory);
        var temporary = _path + "." + Guid.NewGuid().ToString("N") + ".next";
        var document = new
        {
            schema = Schema,
            selectedGame = SelectedGame,
            profiles = _profiles,
        };
        try
        {
            File.WriteAllText(temporary, JsonSerializer.Serialize(document, JsonOptions) + System.Environment.NewLine);
            File.Move(temporary, _path, overwrite: true);
        }
        finally { File.Delete(temporary); }
    }
}
