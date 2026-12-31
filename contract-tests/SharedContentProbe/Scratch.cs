namespace OpenNV.SharedContentProbe;

/// <summary>A folder for tries, gone when they are over.</summary>
internal sealed class Scratch : IDisposable
{
    private readonly string _root = Directory.CreateTempSubdirectory("opennv-shared-").FullName;
    private int _count;

    internal string Folder() => Directory.CreateDirectory(Path.Combine(_root, $"{++_count}")).FullName;

    internal string CopyOf(string folder)
    {
        var copy = Folder();
        foreach (var file in Directory.EnumerateFiles(folder, "*", SearchOption.AllDirectories))
        {
            var place = Path.Combine(copy, Path.GetRelativePath(folder, file));
            Directory.CreateDirectory(Path.GetDirectoryName(place)!);
            File.Copy(file, place);
        }
        return copy;
    }

    public void Dispose() => Directory.Delete(_root, recursive: true);
}

internal static class Expect
{
    internal static void That(bool holds, string complaint)
    {
        if (!holds) throw new InvalidDataException(complaint);
    }

    internal static void None(IEnumerable<string> complaints, string of)
    {
        var all = complaints.ToArray();
        That(all.Length == 0, $"{of}: {string.Join(' ', all.Take(10))}{(all.Length > 10 ? $" ... {all.Length} in all" : "")}");
    }
}
