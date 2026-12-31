using Godot;
using OpenNV.Runtime.SharedContent;

namespace OpenNV.Runtime.Tools.SharedContent;

/// <summary>A world of a film while the film goes on: the film's own, or one that is only seen on a picture.</summary>
/// <param name="viewport">What such a picture is taken by. The film's own world has none here.</param>
internal sealed class ViewWatch(SubViewport? viewport)
{
    private readonly TrackLine _air = new(1, steps: true), _over = new(1);
    private readonly List<TextureRect> _sheets = [];

    /// <summary>What gives this world its air.</summary>
    internal WorldEnvironment? Surroundings { get; set; }

    internal bool Of(Texture2D picture) => viewport is not null && viewport.GetTexture().GetInstanceId() == picture.GetInstanceId();

    /// <summary>A sheet lies flat over the film's picture and shows this world.</summary>
    internal void Cover(TextureRect sheet) => _sheets.Add(sheet);

    internal void Add(int sample, int? air)
    {
        if (air is { } number) _air.Add(sample, [number]);
        if (viewport is not null) _over.Add(sample, [_sheets.Where(sheet => sheet.IsVisibleInTree()).Select(sheet => sheet.Modulate.A).DefaultIfEmpty(0).Max()]);
    }

    internal FilmTrack? Air(SharedArrays file) => _air.IsEmpty ? null : _air.Write(file, 0);

    internal FilmView Write(SharedPictures pictures, SharedArrays file, FilmBounds bounds) =>
        new(pictures.Number(viewport!.GetTexture())!.Value, Air(file), _over.Is(0) ? null : _over.Write(file, bounds.Share));
}
