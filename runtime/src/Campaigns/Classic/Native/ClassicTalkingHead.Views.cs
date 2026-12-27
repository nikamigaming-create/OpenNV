using Godot;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

internal sealed partial class ClassicTalkingHead
{
    private string? _originalRoom;
    private ClassicArtCache? _art;
    private ClassicPortraitStyle[] _styles = [ClassicPortraitStyle.Sculpt];

    internal ClassicPortraitStyle Style { get; private set; }
    internal bool Switchable => _styles.Length > 1;
    internal string Label => Style switch
    {
        ClassicPortraitStyle.Sculpt => "Sculpt",
        ClassicPortraitStyle.Skin => "Sculpt + skin",
        ClassicPortraitStyle.Original => "Original",
        ClassicPortraitStyle.FaceGen => "FNV FaceGen",
        _ => throw new InvalidOperationException("Unknown portrait choice."),
    };

    internal void SelectPortrait(ClassicPortraitStyle preferred)
    {
        var list = new List<ClassicPortraitStyle> { ClassicPortraitStyle.Sculpt };
        if (_speaker is ClassicPlayerBody { Skin: not null }) list.Add(ClassicPortraitStyle.Skin);
        if (_performance is not null && _art is not null && _originalRoom is not null) list.Add(ClassicPortraitStyle.Original);
        if (_speaker is ClassicPlayerBody { Actor.OffersFaceGen: true }) list.Add(ClassicPortraitStyle.FaceGen);
        _styles = [.. list];
        Apply(_styles.Contains(preferred) ? preferred : _styles[0]);
    }
    internal void NextPortrait()
    {
        if (!Switchable) return;
        Apply(_styles[(Array.IndexOf(_styles, Style) + 1) % _styles.Length]);
        ClassicPortraitPreference.Remember(Style);
    }

    private void Apply(ClassicPortraitStyle style)
    {
        if (_speaker is ClassicPlayerBody human)
        {
            human.Actor.ShowFaceGen(style == ClassicPortraitStyle.FaceGen);
            human.Skin?.Enable(style == ClassicPortraitStyle.Skin);
        }
        Style = style;
        RenderTargetUpdateMode = style == ClassicPortraitStyle.Original ? UpdateMode.Disabled : UpdateMode.Always;
        GD.Print($"OPENNV_PORTRAIT style={Style} choices={string.Join(',', _styles)}");
    }

    private void RestoreHead()
    {
        if (_speaker is not ClassicPlayerBody human) return;
        human.Actor.ShowFaceGen(false);
        human.Skin?.Enable(false);
    }

    internal void DrawOriginal(CanvasItem canvas, Rect2 glass)
    {
        if (_performance is null || _art is null || _originalRoom is null)
            throw new InvalidOperationException("The script has no original performance.");
        var (path, index) = _performance.Current;
        var (texture, frame) = _art.Frame(path, 0, index);
        var (left, top) = ClassicPortraitPerformance.Origin(frame);
        var full = new Rect2(0, 0, ClassicPortraitPlate.Width, ClassicPortraitPlate.Height);
        var source = new Rect2(left, top, frame.Width, frame.Height);
        var clip = source.Intersection(full);
        var scale = glass.Size / full.Size;
        canvas.DrawTextureRect(_art.Frame(_originalRoom).Texture, glass, false);
        if (!clip.HasArea()) return;
        canvas.DrawTextureRectRegion(texture, new Rect2(glass.Position + clip.Position * scale, clip.Size * scale),
            new Rect2(clip.Position - source.Position, clip.Size));
    }
}
