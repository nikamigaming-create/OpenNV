using System.Text;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Presentation.Ui;

internal static class ModContentContracts
{
    internal static void Run()
    {
        var root = Path.Combine(Path.GetTempPath(), $"opennv-mod-layers-{Guid.NewGuid():N}");
        var game = Path.Combine(root, "Game");
        var data = Path.Combine(game, "Data");
        var mod = Path.Combine(root, "Mod");
        var patch = Path.Combine(root, "Patch");
        foreach (var directory in new[] { data, mod, patch }) Directory.CreateDirectory(directory);
        try
        {
            ModInstallationContracts.WritePlugin(data, "FalloutNV.esm");
            ModInstallationContracts.WritePlugin(data, "Dlc.esm", "FalloutNV.esm");
            File.WriteAllText(Path.Combine(data, "Dlc.nam"), "Owned DLC");
            ModInstallationContracts.WritePlugin(data, "Inactive.esp");
            ModInstallationContracts.WritePlugin(mod, "Dependency.esm", "FalloutNV.esm");
            ModInstallationContracts.WritePlugin(mod, "Selected.esp", "Dependency.esm");
            WriteArchive(Path.Combine(data, "Base.bsa"), "base");
            WriteArchive(Path.Combine(mod, "Base.bsa"), "replacement base archive");
            WriteArchive(Path.Combine(mod, "Selected-Main.bsa"), "selected mod");
            WriteArchive(Path.Combine(mod, "Inactive.bsa"), "inactive archive must stay out");
            var ini = Path.Combine(game, "Archives.ini");
            File.WriteAllText(ini, "[Archive]\nsArchiveList=Base.bsa\n");
            PortableProfile(root, game, ini);
            RootMembers(root);
            using (var source = Open([mod]))
            {
                Require(source.PluginSources.Select(value => value.Name).SequenceEqual(
                    ["FalloutNV.esm", "Dlc.esm", "Dependency.esm", "Selected.esp"]), "Selected masters or NAM DLC order changed.");
                Require(source.ArchivePaths.SequenceEqual([Path.Combine(mod, "Base.bsa"), Path.Combine(mod, "Selected-Main.bsa")]),
                    "Archive folder precedence, compact suffix, or inactive archive admission differs.");
                Read(source, "selected mod", "Selected-Main.bsa");
                source.ArchiveWarmup.GetAwaiter().GetResult();
                Read(source, "selected mod", "Selected-Main.bsa");
                Require(source.ResourcePathsUnder("TeXtUrEs").SequenceEqual(["textures\\shared.dds"]), "Archive inventory changed logical identity.");
            }
            var textureDirectory = Path.Combine(patch, "Textures");
            Directory.CreateDirectory(textureDirectory);
            File.WriteAllText(Path.Combine(textureDirectory, "SHARED.DDS"), "loose patch");
            File.WriteAllText(Path.Combine(textureDirectory, "extra.dds"), "patch-only member");
            string identity;
            using (var source = Open([mod, patch]))
            {
                Read(source, "loose patch", "SHARED.DDS");
                identity = source.SaveCompatibilityId;
                Require(source.ResourcePathsUnder("textures").SequenceEqual(["textures\\extra.dds", "textures\\shared.dds"]),
                    "Loose inventory lost patch members or repeated overridden paths.");
            }
            using (var cold = Open([mod, patch]))
            {
                Read(cold, "loose patch", "SHARED.DDS");
                Require(cold.SaveCompatibilityId == identity, "Cold source reopen changed the same selected stack.");
            }
            using (var reordered = Open([patch, mod]))
                Require(reordered.SaveCompatibilityId != identity, "Changing selected folder priority retained a compatible save identity.");
            var layers = new FalloutContentLayers([mod, patch, mod]);
            Require(layers.Roots.SequenceEqual([patch, mod]), "A repeated folder silently retained its earlier priority.");
            Reject(() => layers.ResolveFile("../outside"));
            Reject(() => RuntimeLiveContentSource.ResolveSelectedPluginOrder(layers, NativeGame.FalloutNewVegas, ["../Selected.esp"]));
            Reject(() => RuntimeLiveContentSource.ResolveSelectedPluginOrder(new FalloutContentLayers([data, mod]),
                NativeGame.FalloutNewVegas, ["Selected.esp", "SELECTED.ESP"]));
            File.Delete(Path.Combine(mod, "Dependency.esm"));
            Reject(() => Open([mod]));
            Console.WriteLine("OPENNV_MOD_CONTENT_CONTRACT_PASS folders=ordered archives=effective loose=effective masters=closed coldSelection=stable");

            RuntimeLiveContentSource Open(string[] additional) => RuntimeLiveContentSource.Open(game,
                RuntimeLiveContentSource.FalloutNewVegasGame, additional, ["Selected.esp"], ini);
        }
        finally { Directory.Delete(root, recursive: true); }
    }

    private static void RootMembers(string root)
    {
        var path = Path.Combine(root, "root.bsa");
        foreach (var folder in new[] { Array.Empty<byte>(), new byte[] { 0 } })
            foreach (var payload in new[] { "", "data" })
            {
                WriteArchive(path, payload, folder);
                foreach (var offset in new[] { false, true })
                {
                    using var archive = new FalloutBsaArchive(path, offset);
                    Require(archive.MemberPaths.SequenceEqual(["shared.dds"]) &&
                        Encoding.UTF8.GetString(archive.Read("SHARED.DDS")) == payload, "Root BSA member extent changed.");
                }
            }
        WriteArchive(path, "", [65]);
        Reject(() => new FalloutBsaArchive(path).Dispose());
        Reject(() => new FalloutBsaArchive(path, true).Dispose());
        WriteArchive(path, "", []);
        using (var file = File.OpenWrite(path))
        {
            file.Position = 24;
            file.WriteByte(2);
        }
        Reject(() => new FalloutBsaArchive(path).Dispose());
    }

    private static void PortableProfile(string root, string game, string ini)
    {
        var profile = Path.Combine(root, "profiles", "Test Profile");
        var low = Path.Combine(root, "mods", "First");
        var high = Path.Combine(root, "mods", "Last");
        var overwrite = Path.Combine(root, "overwrite");
        Directory.CreateDirectory(profile);
        foreach (var directory in new[] { low, high, overwrite }) Directory.CreateDirectory(Path.Combine(directory, "Textures"));
        File.Copy(ini, Path.Combine(game, "Fallout_default.ini"));
        File.Copy(ini, Path.Combine(profile, "Fallout.ini"));
        File.WriteAllText(Path.Combine(profile, "settings.ini"), "[General]\nLocalSettings=true\n");
        File.WriteAllText(Path.Combine(profile, "FalloutPrefs.ini"), "[Controls]\nForward=0011FF13\n");
        File.WriteAllText(Path.Combine(profile, "FalloutCustom.ini"), "[Controls]\nForward=001FFF13\n");
        File.WriteAllText(Path.Combine(profile, "modlist.txt"), "# High priority first\n+Last\n-Disabled\n+First\n");
        var active = Path.Combine(profile, "plugins.txt");
        var order = Path.Combine(profile, "loadorder.txt");
        File.WriteAllText(active, "FalloutNV.esm\nAdditional.esp\n");
        File.WriteAllText(order, "FalloutNV.esm\nInactive.esp\nAdditional.esp\n");
        ModInstallationContracts.WritePlugin(low, "Additional.esp", "FalloutNV.esm");
        File.WriteAllText(Path.Combine(low, "Textures", "shared.dds"), "low");
        File.WriteAllText(Path.Combine(high, "Textures", "shared.dds"), "high");
        var storeFile = Path.Combine(root, "portable-launcher.json");
        var saveRoot = Path.Combine(root, "portable-saves");
        var launcher = GodotLauncherProfileStore.Open(storeFile, saveRoot);
        var vanilla = launcher.Save("newvegas", game);
        launcher.SetMo2Profile("newvegas", profile + Path.DirectorySeparatorChar);
        var hash = Convert.ToHexStringLower(System.Security.Cryptography.SHA256.HashData(
            Encoding.UTF8.GetBytes(profile.ToUpperInvariant())));
        var save = Path.Combine(saveRoot, "newvegas", "mo2", hash, "courier-v1.json");
        launcher = GodotLauncherProfileStore.Open(storeFile, saveRoot);
        Require(launcher.TryGet("newvegas", out var connected) && connected.Mo2Profile == profile &&
            launcher.LaunchSavePath("newvegas") == save && launcher.ModStack("newvegas") is null,
            "Portable selection and direct-launch save namespace did not survive restart.");
        try { launcher.SetEnabledMods("newvegas", ["ttw"]); }
        catch (InvalidOperationException) { }
        Require(launcher.EnabledMods("newvegas").Count == 0, "Two simultaneous mod order owners were permitted.");
        launcher.SetMo2Profile("newvegas", null);
        Require(launcher.LaunchSavePath("newvegas") == vanilla.SavePath, "Disconnect replaced the standalone save.");
        var selection = FalloutMo2Profile.Read(profile);
        const string campaign = RuntimeLiveContentSource.FalloutNewVegasGame;
        using (var source = selection.Open(game, campaign))
        {
            Read(source, "high", "Last");
            Require(source.PluginSources.Count == 2 && FalloutInstallationSettings.Read(source).Require("Controls", "Forward") == "001FFF13",
                "Profile activated an implicit DLC or lost local preferences.");
        }
        File.WriteAllText(Path.Combine(overwrite, "Textures", "shared.dds"), "winner");
        try
        {
            RuntimeLiveContentSource.ConfigureProfile(game, campaign, selection);
            var selected = RuntimeLiveContentSource.Current!;
            Read(selected, "winner", "overwrite");
            File.WriteAllText(active, "Additional.esp\n");
            Reject(() => RuntimeLiveContentSource.ConfigureProfile(game, campaign, FalloutMo2Profile.Read(profile)));
            Require(ReferenceEquals(selected, RuntimeLiveContentSource.Current), "Rejected profile retired the active source.");
            File.WriteAllText(active, "FalloutNV.esm\nAdditional.esp\n");
            File.WriteAllText(order, "Additional.esp\nFalloutNV.esm\n");
            Reject(() => FalloutMo2Profile.Read(profile));
            File.WriteAllText(Path.Combine(profile, "modlist.txt"), "+../outside\n");
            Reject(() => FalloutMo2Profile.Read(profile));
            Reject(() => launcher.SetMo2Profile("newvegas", profile));
            Require(launcher.LaunchSavePath("newvegas") == vanilla.SavePath, "An invalid profile displaced the standalone save.");
        }
        finally { RuntimeLiveContentSource.Clear(); }
        Console.WriteLine("OPENNV_PORTABLE_PROFILE_PASS order=true overwrite=true settings=true missingMasterRefused=true");
    }

    private static void Read(RuntimeLiveContentSource source, string expected, string origin)
    {
        Require(source.TryRead("TEXTURES/shared.dds", "Base.bsa", out var bytes, out var resolved) &&
            Encoding.UTF8.GetString(bytes) == expected && resolved.Contains(origin, StringComparison.Ordinal),
            "An archive hint or base folder bypassed the selected winning resource.");
    }

    internal static void WriteArchive(string path, string value, byte[]? folder = null)
    {
        folder ??= Encoding.ASCII.GetBytes("textures\0");
        var name = Encoding.ASCII.GetBytes("shared.dds\0");
        var payload = Encoding.UTF8.GetBytes(value);
        using var writer = new BinaryWriter(File.Create(path));
        writer.Write(0x00415342u);
        writer.Write(104u);
        writer.Write(36u);
        writer.Write(3u);
        writer.Write(1u);
        writer.Write(1u);
        writer.Write((uint)Math.Max(1, folder.Length));
        writer.Write((uint)name.Length);
        writer.Write(2u);
        writer.Write(0ul);
        writer.Write(1u);
        writer.Write((uint)(52 + name.Length));
        writer.Write((byte)folder.Length);
        writer.Write(folder);
        writer.Write(0ul);
        writer.Write((uint)payload.Length);
        writer.Write((uint)(52 + 1 + folder.Length + 16 + name.Length));
        writer.Write(name);
        writer.Write(payload);
    }

    private static void Require(bool passed, string message)
    {
        if (!passed) throw new InvalidOperationException(message);
    }

    private static void Reject(Action action)
    {
        try { action(); }
        catch (Exception error) when (error is IOException or InvalidDataException or ArgumentException) { return; }
        throw new InvalidOperationException("Invalid mod content was accepted.");
    }
}
