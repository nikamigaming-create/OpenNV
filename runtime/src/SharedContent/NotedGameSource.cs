using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Fallout2.Native;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.SharedContent;

/// <summary>
/// The owned classic game as one part of the export reads it. Each file read, or looked for in vain, is noted as something
/// the part was made from, so that the part is made again when that file changes. What a catalog has cached is not read
/// again and therefore not noted: open a catalog of its own for every part.
/// </summary>
internal sealed class NotedGameSource(IFalloutClassicOwnedSource source, SharedPart part) : IFalloutClassicOwnedSource
{
    internal static IFalloutClassicOwnedSource Open(string game, string install) => game switch
    {
        "fallout-1" => Fallout1OwnedContentSource.LoadInstall(install),
        "fallout-2" => Fo2NativeOwnedSource.LoadInstall(install),
        _ => throw new NotSupportedException($"No game is called {game}."),
    };

    public string ProfileId => source.ProfileId;

    public string? InstallFolder => source.InstallFolder;

    public byte[] Read(string logicalPath, out int sourceIndex)
    {
        try
        {
            var bytes = source.Read(logicalPath, out sourceIndex);
            part.MadeFrom(SharedStore.Game, Spell(logicalPath), bytes);
            return bytes;
        }
        catch (FileNotFoundException)
        {
            part.MadeFrom(SharedStore.Game, Spell(logicalPath), sha256: null);
            throw;
        }
    }

    public IReadOnlyList<string> EffectiveLogicalPaths(string prefix, string extension) => source.EffectiveLogicalPaths(prefix, extension);

    // Whoever opened the source closes it: the parts of a run share it.
    public void Dispose() { }

    private static string Spell(string path) => path.Replace('\\', '/').ToLowerInvariant();
}
