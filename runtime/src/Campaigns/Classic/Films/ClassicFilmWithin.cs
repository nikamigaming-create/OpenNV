using Godot;

namespace OpenNV.Runtime.Campaigns.Classic.Films;

/// <summary>A moment of another film, shown inside this one. The other film keeps its own world, light and camera, and rests while it is not seen.</summary>
internal sealed partial class ClassicFilmWithin(ClassicStagedFilm film) : CanvasLayer
{
    private readonly SubViewport _world = new() { OwnWorld3D = true, RenderTargetUpdateMode = SubViewport.UpdateMode.Disabled };
    private readonly TextureRect _seen = new() { MouseFilter = Control.MouseFilterEnum.Ignore, ExpandMode = TextureRect.ExpandModeEnum.IgnoreSize };

    public override void _Ready()
    {
        // It takes the place of this film's own picture, below all that is laid over it.
        Layer = 0;
        _world.AddChild(film);
        AddChild(_world);
        _seen.Texture = _world.GetTexture();
        _seen.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        AddChild(_seen);
        Hide();
    }

    /// <summary>Shows the other film as it is so many seconds after its beginning.</summary>
    internal void Show(float seconds)
    {
        Visible = true;
        var size = (Vector2I)GetViewport().GetVisibleRect().Size;
        if (_world.Size != size) _world.Size = size;
        _world.RenderTargetUpdateMode = SubViewport.UpdateMode.Always;
        film.Show(TimeSpan.FromSeconds(seconds));
    }

    internal void Rest()
    {
        Visible = false;
        _world.RenderTargetUpdateMode = SubViewport.UpdateMode.Disabled;
    }

    internal void Strike() => film.Strike();
}
