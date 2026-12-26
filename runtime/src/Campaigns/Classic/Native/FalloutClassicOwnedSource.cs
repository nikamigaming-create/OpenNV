namespace OpenNV.Runtime.Campaigns.Classic.Native;

internal interface IFalloutClassicOwnedSource : IDisposable
{
    string ProfileId { get; }
    /// <summary>The installed game's folder, when this source reads one.</summary>
    string? InstallFolder => null;
    byte[] Read(string logicalPath, out int sourceIndex);
    IReadOnlyList<string> EffectiveLogicalPaths(string prefix, string extension);
}
