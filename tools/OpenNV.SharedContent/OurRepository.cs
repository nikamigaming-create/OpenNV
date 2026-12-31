namespace OpenNV.SharedContent;

/// <summary>Finds the repository this program was built in.</summary>
internal static class OurRepository
{
    internal static string Root { get; } = Find();

    private static string Find()
    {
        for (var folder = new DirectoryInfo(AppContext.BaseDirectory); folder is not null; folder = folder.Parent)
            if (File.Exists(Path.Combine(folder.FullName, "runtime", "project.godot"))) return folder.FullName;
        throw new InvalidOperationException("This program has to lie inside the OpenNV repository.");
    }
}
