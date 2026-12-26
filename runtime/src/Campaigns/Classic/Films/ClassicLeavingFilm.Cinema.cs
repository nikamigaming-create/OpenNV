using Godot;
using OpenNV.Runtime.SceneGraph;
using static OpenNV.Runtime.Campaigns.Classic.Films.ClassicFilmLight;

namespace OpenNV.Runtime.Campaigns.Classic.Films;

/// <summary>The vault's cinema with nobody in it, and the strip that runs there.</summary>
internal sealed partial class ClassicLeavingFilm
{
    private static readonly Color Warm = new("ffd29a");

    private readonly List<OmniLight3D> _lamps = [];
    private Node3D _fan = null!, _curtainLeft = null!, _curtainRight = null!, _film = null!, _filmTail = null!;
    private Node3D[] _reels = [];
    private ShaderMaterial _lampGlass = null!, _sign = null!;
    private OmniLight3D _fromScreen = null!, _fill = null!;
    private SpotLight3D _projects = null!;

    private void VaultCinema()
    {
        var air = Indoors(new("77746a"), .10f);
        // Nobody has painted here for eighty years. All colours have gone out of the place.
        (air.AdjustmentEnabled, air.AdjustmentSaturation) = (true, .42f);
        var scene = Place(Cinema, air);
        var room = Stand(scene, "film_cinema", Vector3.Zero, 0);
        foreach (var (surface, colour) in new[]
        {
            ("wall_left", "6f7263"),
            ("wall_right", "6f7263"),
            ("wall_back", "62645a"),
            ("ceiling", "6c6d60"),
            ("porcelain", "6a6b5f"),
            ("wood_red", "2f2c26"),
            ("carpet", "2c2b27"),
        })
            Dress(room.GetNode<Node3D>("hall"), surface, ClassicGreyDay.Plaster(new(colour)));
        Dress(room.GetNode<Node3D>("screen"), "screen", _show.Look);
        (_fan, _curtainLeft, _curtainRight) = (room.GetNode<Node3D>("fan"), room.GetNode<Node3D>("curtain_left"), room.GetNode<Node3D>("curtain_right"));
        (_film, _filmTail, _reels) = (room.GetNode<Node3D>("film"), room.GetNode<Node3D>("film_tail"), [room.GetNode<Node3D>("reel_1"), room.GetNode<Node3D>("reel_2")]);
        (_lampGlass, _sign) = (Shine(room.GetNode<Node3D>("lamps"), "lamp_glow"), Shine(room.GetNode<Node3D>("sign"), "lamp_glow"));
        foreach (var side in new[] { -1, 1 })
            foreach (var z in new[] { 2.55f, 5.35f, 8.15f, 10.95f })
            {
                var lamp = new OmniLight3D
                {
                    Position = new(side * 4.26f, 3.2f, z),
                    LightColor = Warm,
                    OmniRange = 4.5f,
                    OmniAttenuation = 1.4f,
                    LightVolumetricFogEnergy = .5f,
                };
                scene.AddChild(lamp);
                _lamps.Add(lamp);
            }
        scene.AddChild(_fromScreen = new OmniLight3D
        {
            Position = new(0, 2.7f, 1.6f),
            OmniRange = 11,
            OmniAttenuation = 1.2f,
            ShadowEnabled = true,
            LightVolumetricFogEnergy = .3f,
        });
        scene.AddChild(_fill = new OmniLight3D { Position = new(1.6f, 3.6f, 10.2f), LightColor = new("9a8a70"), OmniRange = 9 });
        // Lamps shine in through slats: on the wall with the loudspeaker, and from above on the cloth of the screen.
        var slats = Slats();
        foreach (var (from, to, energy, angle) in new[]
        {
            (new Vector3(2.2f, 1.6f, 6.4f), new Vector3(-4.6f, 3.5f, 4.1f), 9f, 22f),
            (new(0, 4.9f, 2.6f), new(0, 2.9f, 0), .7f, 42),
        })
        {
            var lamp = Beam(from, to, Warm, energy, angle, haze: .15f);
            lamp.LightProjector = slats;
            scene.AddChild(lamp);
        }
        scene.AddChild(_projects = Beam(new(0, 2.62f, 11.1f), new(0, 2.72f, 0), new("fff2dc"), energy: 1, angle: 11.5f, haze: 9));
        scene.AddChild(Specks(new(0, 2.7f, 6), around: new(1.6f, .9f, 3.5f)));
    }

    /// <summary>What a lamp throws on a wall through a blind that hangs a little askew.</summary>
    private static ImageTexture Slats()
    {
        const int Side = 1024, Bars = 27;
        using var picture = Image.CreateEmpty(Side, Side, false, Image.Format.Rgb8);
        for (var y = 0; y < Side; y++)
            for (var x = 0; x < Side; x++)
            {
                var bar = Mathf.PosMod((x + y * .16f) * Bars / Side, 1);
                var light = Mathf.SmoothStep(.30f, .55f, bar) * (1 - Mathf.SmoothStep(.80f, 1, bar));
                picture.SetPixel(x, y, ClassicGreyDay.Grey(.05f + .95f * light));
            }
        return NativeHold.Keep(ImageTexture.CreateFromImage(picture));
    }

    private void TheStrip() => Place(Strip, Indoors(Colors.White, 0)).AddChild(new MeshInstance3D
    {
        Mesh = NativeHold.Keep(new QuadMesh { Size = new(4 / 3f, 1), Material = _show.Look }),
    });

    private void RunCinema(float seconds)
    {
        var torn = seconds > Tears ? 1 : 0;
        // Before the strip begins the bare lamp stands on the cloth. Then the house goes dark and the first card comes.
        var waits = seconds < StripBegins;
        var power = waits ? .55f * (1 - Mathf.SmoothStep(LampsGoOut, LampsGoOut + 1.2f, seconds)) : Mathf.SmoothStep(StripBegins, StripBegins + .5f, seconds);
        if (torn > 0) power = seconds < BackInTheRoom ? 1.4f : .62f * (.93f + .07f * Mathf.Sin(seconds * 41));
        var full = seconds is > FullPicture and < BackInTheRoom;
        var light = _show.Show(seconds, power * (full ? .95f : .42f), waits ? 1 : torn);
        var strength = Math.Max(light.R, Math.Max(light.G, light.B));
        (_fromScreen.LightColor, _fromScreen.LightEnergy) = (strength > 0 ? light / strength : Colors.White, 1.5f * strength);
        _projects.LightEnergy = 1.1f * strength;
        var house = (1 - Mathf.SmoothStep(LampsGoOut, LampsGoOut + 1.2f, seconds)) * .09f + .004f;
        foreach (var lamp in _lamps) lamp.LightEnergy = .8f * house;
        _lampGlass.SetShaderParameter("power", 3 * house);
        _sign.SetShaderParameter("power", .1f);
        _fill.LightEnergy = 5 * house + .04f;
        _fan.Rotation = new(0, seconds * 1.7f, 0);
        (_curtainLeft.Scale, _curtainRight.Scale) = (Vector3.One, Vector3.One);
        (_film.Visible, _filmTail.Visible) = (torn == 0, torn > 0);
        var runs = waits ? 0 : seconds - StripBegins;
        (_reels[0].Rotation, _reels[1].Rotation, _filmTail.Rotation) = (new(-runs * 2.2f, 0, 0), new(-runs * (torn > 0 ? 9 : 2.6f), 0, 0), new(-runs * 9, 0, 0));
    }
}
