using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.SharedContent;

namespace OpenNV.SharedContent;

/// <summary>What the command line asks for.</summary>
internal sealed record ExportRequest(string Game, string Install, string Stage, string To, string? Godot = null, string? LocalFaces = null);

/// <summary>One run of the exporter for one game: the owned games it reads and the folders its parts are made in.</summary>
internal sealed class ExportJob : IDisposable
{
    private readonly Lazy<IFalloutClassicOwnedSource> _game;
    private readonly Lazy<RuntimeLiveContentSource> _stage;

    internal ExportJob(ExportRequest request, string repository)
    {
        Request = request;
        Repository = repository;
        Folder = Path.Combine(Path.GetFullPath(request.To), request.Game);
        Staging = Path.Combine(Folder, ".staging");
        _game = new(() => NotedGameSource.Open(request.Game, request.Install));
        _stage = new(() => RuntimeLiveContentSource.Open(request.Stage, RuntimeLiveContentSource.FalloutNewVegasGame,
            activePlugins: RuntimeLiveContentSource.ResolveVanillaPlugins(request.Stage), includeImplicitPlugins: false));
    }

    internal ExportRequest Request { get; }

    internal string Game => Request.Game;

    /// <summary>The root of this repository.</summary>
    internal string Repository { get; }

    /// <summary>The export of this game.</summary>
    internal string Folder { get; }

    /// <summary>Where parts are made before they are complete.</summary>
    internal string Staging { get; }

    /// <summary>The owned classic game, read without noting what is read.</summary>
    internal IFalloutClassicOwnedSource Owned => _game.Value;

    /// <summary>The owned New Vegas data that dresses the old games.</summary>
    internal RuntimeLiveContentSource Stage => _stage.Value;

    /// <summary>Begins a part in an empty folder of its own.</summary>
    internal SharedPart Begin(IContentModule module, string part) => new(module.Name, StagingOf(module, part));

    internal string StagingOf(IContentModule module, string part) => Path.Combine(Staging, module.Name, part);

    /// <summary>The owned classic game for one part. Whatever the part reads from it is noted.</summary>
    internal ClassicMapCatalog OpenGame(SharedPart part) => new(new NotedGameSource(Owned, part), Game);

    public void Dispose()
    {
        if (_game.IsValueCreated) _game.Value.Dispose();
        if (_stage.IsValueCreated) _stage.Value.Dispose();
        if (Directory.Exists(Staging)) Directory.Delete(Staging, recursive: true);
    }
}
