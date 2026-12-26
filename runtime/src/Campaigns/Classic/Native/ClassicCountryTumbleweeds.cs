using Godot;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>Shows the dry bushes that the wind drives over the open land.</summary>
internal sealed partial class ClassicCountryTumbleweeds : Node3D, IClassicWindyGround
{
    private const string Bush = "meshes/clutter/tumbleweednv.nif";
    private const int Seed = 1997;
    // One that has only just come grows out of the haze in so many seconds.
    private const float Arrives = 1.5f;
    private readonly List<MeshInstance3D> _shown = [];
    private ClassicCountry _country = null!;
    private ClassicCountryModel _model = null!;
    private Vector2 _eye;

    internal ClassicTumbleweeds Drifting { get; private set; } = null!;

    internal void Configure(ClassicCountry country, ClassicOwnedWorldAssets assets)
    {
        Name = "ClassicCountryTumbleweeds";
        _country = country;
        _model = new(assets.Parts(Bush, false));
        Begin();
    }

    /// <summary>Lets them drift from the start again.</summary>
    internal ClassicTumbleweeds Begin() => Drifting = Another();

    /// <summary>The same bushes once more, for whoever wants to know where the wind will take them.</summary>
    internal ClassicTumbleweeds Another() => new(this, Seed);

    float IClassicWindyGround.HeightAt(Vector2 at) => _country.Map.HeightAt(ClassicCountryMap.Map(at));
    bool IClassicWindyGround.Open(Vector2 at, float girth) => !_country.Blocks(ClassicCountryMap.Map(at), girth);
    bool IClassicWindyGround.Wild(Vector2 at)
    {
        var spot = ClassicCountryMap.Map(at);
        var map = _country.Map;
        return spot.X > 2 && spot.Y > 2 && spot.X < map.Width - 3 && spot.Y < map.Height - 3 && map.Dry(spot) &&
            map.Places.All(place => ClassicCountryMap.Outside(place, spot) >= ClassicCountryWildlife.Clear);
    }

    internal void Look(Vector3 from)
    {
        var local = from - _country.Position;
        _eye = new(local.X, local.Z);
    }

    public override void _Process(double delta)
    {
        Drifting.Advance((float)Math.Min(delta, .1), _eye);
        ShowAll();
    }

    internal void ShowAll()
    {
        while (_shown.Count < Drifting.All.Count) _shown.Add(NewBush());
        for (var one = 0; one < _shown.Count; one++)
        {
            var shown = _shown[one];
            shown.Visible = one < Drifting.All.Count;
            if (shown.Visible) Stand(shown, Drifting.All[one]);
        }
    }

    private MeshInstance3D NewBush()
    {
        var bush = new MeshInstance3D { Mesh = _model.Shape, Layers = ClassicWorldPreview.PresentationLayer };
        AddChild(bush);
        return bush;
    }

    private void Stand(MeshInstance3D shown, ClassicTumbleweed weed)
    {
        var size = weed.Round * 2 / Math.Max(_model.Box.Size.X, Math.Max(_model.Box.Size.Y, _model.Box.Size.Z)) * Math.Min(1, .05f + weed.Age / Arrives);
        var basis = weed.Turned.Scaled(Vector3.One * size);
        shown.Transform = new(basis, weed.At - basis * _model.Box.GetCenter());
    }
}
