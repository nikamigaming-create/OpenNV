namespace OpenNV.Runtime.Content;

internal sealed partial class RuntimeLiveContentSource
{
    internal static void ConfigureProfile(string root, string campaign, FalloutMo2Profile profile) =>
        Publish(profile.Open(root, campaign));
}

// Portable instances use sibling mods, overwrite and profiles directories.
// The active plugin order is authoritative, including the master partition.
internal sealed record FalloutMo2Profile(string[] Roots, string[] Plugins, string? LocalSettings)
{
    internal static FalloutMo2Profile Read(string directory)
    {
        var profile = new DirectoryInfo(directory);
        if (!string.Equals(profile.Parent?.Name, "profiles", StringComparison.OrdinalIgnoreCase) ||
            profile.Parent?.Parent is not { } instance || !profile.Exists)
            throw new InvalidDataException("Expected an existing portable Mod Organizer profile directory.");
        string[] Rows(string name) => File.ReadLines(Path.Combine(profile.FullName, name))
            .Select(line => line.Trim()).Where(line => line.Length > 0 && !line.StartsWith('#') && !line.StartsWith(';')).ToArray();
        static string Leaf(string name) => name.Length > 0 && name is not ("." or "..") &&
            name.IndexOfAny(['/', '\\', ':']) < 0 && !name.EndsWith('.') && name == name.Trim()
            ? name : throw new InvalidDataException("Expected a single profile file or folder name.");
        var mods = Rows("modlist.txt");
        if (mods.Any(row => row[0] is not ('+' or '-')))
            throw new InvalidDataException("Unsupported Mod Organizer mod list entry.");
        var enabled = mods.Where(row => row[0] == '+').Select(row => Leaf(row[1..])).ToArray();
        if (enabled.Distinct(StringComparer.OrdinalIgnoreCase).Count() != enabled.Length)
            throw new InvalidDataException("An enabled mod is duplicated.");
        var roots = enabled.Reverse().Select(name => Path.Combine(instance.FullName, "mods", name))
            .Append(Path.Combine(instance.FullName, "overwrite")).ToArray();
        var plugins = Rows("plugins.txt").Select(Leaf).ToArray();
        var active = plugins.ToHashSet(StringComparer.OrdinalIgnoreCase);
        if (plugins.Length == 0 || active.Count != plugins.Length ||
            !Rows("loadorder.txt").Where(active.Contains).SequenceEqual(plugins, StringComparer.OrdinalIgnoreCase))
            throw new InvalidDataException("Profile activation and load order disagree.");

        var local = false;
        if (File.Exists(Path.Combine(profile.FullName, "settings.ini")))
        {
            var general = false;
            foreach (var line in Rows("settings.ini"))
            {
                if (line.StartsWith('[')) general = line.Equals("[General]", StringComparison.OrdinalIgnoreCase);
                if (!general) continue;
                var pair = line.Split('=', 2, StringSplitOptions.TrimEntries);
                if (pair.Length == 2 && pair[0].Equals("LocalSettings", StringComparison.OrdinalIgnoreCase))
                {
                    if (!bool.TryParse(pair[1], out local))
                        throw new InvalidDataException("Invalid Mod Organizer LocalSettings value.");
                }
            }
        }
        return new(roots, plugins, local ? profile.FullName : null);
    }

    internal RuntimeLiveContentSource Open(string gameRoot, string campaign)
    {
        var archiveIni = LocalSettings is null ? null : Path.Combine(LocalSettings, "Fallout.ini");
        var source = RuntimeLiveContentSource.Open(gameRoot, campaign, Roots, Plugins, archiveIni, includeImplicitPlugins: false,
            localIniDirectory: LocalSettings);
        try
        {
            if (!source.PluginSources.Select(plugin => plugin.Name).SequenceEqual(Plugins, StringComparer.OrdinalIgnoreCase))
                throw new InvalidDataException("The engine's resolved masters or order differ from the active profile.");
            if (LocalSettings is not null) _ = FalloutInstallationSettings.Read(source);
            return source;
        }
        catch
        {
            source.Dispose();
            throw;
        }
    }
}
