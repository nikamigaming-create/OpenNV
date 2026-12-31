using OpenNV.Runtime.Tools.SharedContent;
using System.Security.Cryptography;
using OpenNV.Runtime.Campaigns.Tactics.Content;
using OpenNV.Runtime.Formats.Tactics;
using OpenNV.Runtime.SharedContent;

namespace OpenNV.SharedContent.Missions;

/// <summary>
/// The owned Fallout Tactics as the export reads it. Its rules, texts and campaign are read once and count as something that every
/// part was made from. Whatever a part reads after that is noted for that part alone.
/// </summary>
internal sealed class TacticsSource : IDisposable
{
    internal const string Game = CountryParts.Game;

    private readonly TacticsInstall _install;
    private readonly Dictionary<string, string?> _readFirst = new(StringComparer.Ordinal);

    internal TacticsSource(string folder)
    {
        _install = new(folder) { Observer = (name, bytes) => _readFirst[Spell(name)] = Hash(bytes) };
        Content = new(_install);
        _install.Observer = null;
    }

    internal TacticsContent Content { get; }

    /// <summary>Has everything that is read from now on noted for this part.</summary>
    internal TacticsContent OpenFor(SharedPart part)
    {
        foreach (var (name, hash) in _readFirst) part.MadeFrom(SharedStore.Game, name, hash);
        _install.Observer = (name, bytes) => part.MadeFrom(SharedStore.Game, Spell(name), Hash(bytes));
        return Content;
    }

    /// <summary>Null where there is no such file.</summary>
    internal string? HashOf(string name)
    {
        _install.Observer = null;
        return _install.Has(name) ? Hash(_install.Read(name)) : null;
    }

    public void Dispose() => _install.Dispose();

    private static string? Hash(byte[]? bytes) => bytes is null ? null : Convert.ToHexStringLower(SHA256.HashData(bytes));

    private static string Spell(string name) => name.Replace('\\', '/').ToLowerInvariant();
}
