using Godot;
using OpenNV.Runtime.SceneGraph;
using static OpenNV.Runtime.Campaigns.Classic.Films.ClassicFilmLight;

namespace OpenNV.Runtime.Campaigns.Classic.Films;

/// <summary>Where the crane is: across and along the hall, how high its head hangs, how far its fingers are closed, and how it swings.</summary>
internal readonly record struct ClassicClawPlace(float Across, float Along, float Head, float Closed, Vector2 Swing);

/// <summary>The hall under the Military Base where people are dipped: six vats that light it from below, a catwalk between them, and a claw on a crane.</summary>
internal sealed partial class ClassicVatHall(ClassicFilmSet set) : Node3D
{
    internal const float Deck = 4, FluidLevel = 2.25f, BridgeHeight = 12.05f;
    /// <summary>How far below the claw's head its closed fingers hold something.</summary>
    internal const float Grip = .72f;
    // The claw is made for barrels. For a person it is smaller.
    private const float ClawSize = .62f, CableTop = 11.49f, TrolleyHeight = 11.63f, CableEnd = .30f, CableLong = 3.64f, HalfOpen = -.12f, Shut = .30f;
    private const float ChainSwing = .055f, ChainLong = 2.9f, RoofBeams = 12.6f, WallAt = 19.8f, RipplePace = .07f;

    internal static readonly Vector3 Platform = new(2.55f, Deck, 12);
    internal static readonly Color Glow = new("8ee36a"), Lamp = new("ffe6bd"), Red = new("ff2412");

    // Light that comes up through a fluid that moves: bright threads with dark between them.
    private static readonly Lazy<NoiseTexture2D> Threads = new(() => NativeHold.Keep(new NoiseTexture2D
    {
        Width = 512,
        Height = 512,
        Seamless = true,
        Noise = NativeHold.Keep(new FastNoiseLite { NoiseType = FastNoiseLite.NoiseTypeEnum.Cellular, Frequency = .022f, CellularReturnType = FastNoiseLite.CellularReturnTypeEnum.Distance2Sub, DomainWarpEnabled = true, DomainWarpAmplitude = 40 }),
        ColorRamp = NativeHold.Keep(new Gradient { Offsets = [0, .22f, .6f, 1], Colors = [Colors.White, new(.55f, .55f, .55f), new(.16f, .16f, .16f), new(.07f, .07f, .07f)] }),
    }));

    private readonly ClassicVatFluid[] _fluids = new ClassicVatFluid[6];
    private readonly OmniLight3D[] _glows = new OmniLight3D[6];
    private readonly float[] _lives = [1, 1, 1, 1, 1, 1];
    private readonly List<(SpotLight3D Light, Basis Faces, float Turns, int Vat, float Energy)> _ripples = [];
    private readonly List<(SpotLight3D Light, float Energy, float Own)> _lamps = [];
    private readonly List<(Node3D Chain, float Own)> _chains = [];
    private readonly Node3D[] _fingers = new Node3D[3];
    private readonly Vector3[] _hinges = new Vector3[3];
    private Node3D _hall = null!, _bridge = null!, _trolley = null!, _cable = null!, _head = null!;
    private OmniLight3D _red = null!;
    private readonly StandardMaterial3D _bulbs = NativeHold.Keep(new StandardMaterial3D { AlbedoColor = new("2a2620"), EmissionEnabled = true, Emission = Lamp });
    private readonly StandardMaterial3D _windows = NativeHold.Keep(new StandardMaterial3D { AlbedoColor = new("2a2620"), EmissionEnabled = true, Emission = new("b89a72") });

    /// <summary>How brightly the lamps burn, from 0 to 1.</summary>
    internal float Power { get; set; } = 1;

    /// <summary>How hard the hall shakes, for everything that hangs in it.</summary>
    internal float Shaken { get; set; }

    internal ClassicVatFluid Fluid(int number) => _fluids[number - 1];
    internal Node3D Part(string name) => _hall.GetNode<Node3D>(name);
    internal Node3D Loose(string name) => Rigging(set, name);

    internal static Godot.Environment Air(Godot.Environment air)
    {
        (air.VolumetricFogDensity, air.VolumetricFogLength, air.VolumetricFogAlbedo) = (.015f, 42, new Color("ccd0c8"));
        (air.GlowIntensity, air.GlowBloom, air.TonemapExposure) = (.45f, .02f, 1.1f);
        return air;
    }

    public override void _Ready()
    {
        AddChild(_hall = set.Own("film_vat_hall"));
        (_bridge, _trolley, _cable, _head) = (Part("claw_rail"), Part("claw_trolley"), Part("claw_cable"), Part("claw_head"));
        for (var finger = 0; finger < _fingers.Length; finger++)
        {
            _fingers[finger] = Part($"claw_{finger + 1}");
            _hinges[finger] = _fingers[finger].Position - _head.Position;
        }
        Dress(_hall, "vat_slime", NativeHold.Keep(new StandardMaterial3D { AlbedoColor = new("223d0c"), Roughness = .18f, EmissionEnabled = true, Emission = new("1c5a0c"), EmissionEnergyMultiplier = .10f }));
        Dress(_hall, "lamp_glow", _bulbs);
        // The paint is old. The fluid is what shines here, not the railings; and the claw is bare worn iron.
        Tone(_hall, "paint_yellow", new("847c6c"));
        var iron = NativeHold.Keep(new StandardMaterial3D { AlbedoColor = new("565a5a"), Metallic = .35f, Roughness = .42f });
        foreach (var part in new[] { "claw_head", "claw_1", "claw_2", "claw_3" }) Dress(Part(part), "paint_yellow", iron);
        FillVats();
        HangLamps();
        HangChains();
        Fill();
        Furnish();
    }

    /// <summary>Everything in the hall that moves by itself.</summary>
    internal void Advance(float seconds)
    {
        for (var vat = 0; vat < _glows.Length; vat++) _glows[vat].LightEnergy = 1.1f * _lives[vat] * (.92f + .08f * Mathf.Sin(seconds * 1.7f + vat * 2.1f));
        foreach (var (light, faces, turns, vat, energy) in _ripples)
        {
            light.Basis = faces * new Basis(Vector3.Back, seconds * turns * RipplePace);
            light.LightEnergy = energy * _lives[vat];
        }
        foreach (var (light, energy, own) in _lamps) light.LightEnergy = energy * Power * (.96f + .04f * Mathf.Sin(seconds * 11 + own * 5));
        _bulbs.EmissionEnergyMultiplier = .15f + 5 * Power;
        _windows.EmissionEnergyMultiplier = .06f + .7f * Power;
        _red.LightEnergy = 1.7f * (.85f + .15f * Mathf.Sin(seconds * 2.6f));
        foreach (var (chain, own) in _chains)
        {
            var reach = ChainSwing * (.35f + 9 * Shaken);
            chain.Rotation = new(reach * Mathf.Sin(seconds * 1.72f + own), own, reach * .7f * Mathf.Sin(seconds * 1.49f + own * 2));
        }
    }

    /// <summary>How much a vat still shines, from 0 for one that is broken to 1.</summary>
    internal void Live(int number, float share)
    {
        _lives[number - 1] = share;
        Fluid(number).Power = ClassicVatFluid.Shines * Mathf.Lerp(.05f, 1, share);
    }

    /// <summary>Puts the crane somewhere. Gives the place between its fingers, turned as the cable hangs.</summary>
    internal Transform3D Hang(ClassicClawPlace place)
    {
        _bridge.Transform = new(Basis.Identity, new(0, BridgeHeight, place.Along));
        _trolley.Transform = new(Basis.Identity, new(place.Across, TrolleyHeight, place.Along));
        var hangs = new Transform3D(Basis.FromEuler(new(place.Swing.Y, 0, place.Swing.X)), new(place.Across, CableTop, place.Along));
        var below = place.Head - CableTop;
        _cable.Transform = hangs * new Transform3D(Basis.FromScale(new(ClawSize, (-below - CableEnd * ClawSize) / CableLong, ClawSize)), Vector3.Zero);
        _head.Transform = hangs * new Transform3D(Basis.FromScale(Vector3.One * ClawSize), Vector3.Up * below);
        for (var finger = 0; finger < _fingers.Length; finger++)
        {
            var hinge = _hinges[finger];
            var axis = Vector3.Up.Cross(hinge with { Y = 0 }).Normalized();
            var bend = new Basis(axis, Mathf.Lerp(HalfOpen, Shut, place.Closed)).Scaled(Vector3.One * ClawSize);
            _fingers[finger].Transform = hangs * new Transform3D(bend, Vector3.Up * below + hinge * ClawSize);
        }
        return hangs * new Transform3D(Basis.Identity, Vector3.Up * (below - Grip));
    }

    /// <summary>One of the loose things that were made for this hall.</summary>
    internal static Node3D Rigging(ClassicFilmSet set, string name) => Part(set, "film_vat_rigging", name);

    private static Node3D Part(ClassicFilmSet set, string model, string name)
    {
        var all = set.Own(model);
        var wanted = all.GetNode<Node3D>(name);
        all.RemoveChild(wanted);
        all.QueueFree();
        (wanted.Owner, wanted.Position) = (null, Vector3.Zero);
        return wanted;
    }

    private void FillVats()
    {
        for (var vat = 0; vat < _fluids.Length; vat++)
        {
            var was = Part($"fluid_{vat + 1}");
            was.Visible = false;
            var middle = was.Position;
            var side = Math.Sign(middle.X);
            AddChild(_fluids[vat] = new(fineness: vat == 1 ? 230 : 70) { Position = middle });
            AddChild(_glows[vat] = new OmniLight3D
            {
                Position = middle + Vector3.Up * .75f,
                LightColor = Glow,
                OmniRange = 8.5f,
                OmniAttenuation = 1.3f,
                LightVolumetricFogEnergy = .45f,
                LightSpecular = 0,
                ShadowEnabled = vat is 1 or 2 or 3,
            });
            foreach (var (turns, energy) in new[] { (1f, 5f), (-1.7f, 4f) })
            {
                var light = Beam(middle + Vector3.Up * .1f, middle + new Vector3(-side * 1.2f, 7, .4f * turns), Glow, energy, angle: 58, haze: .14f);
                light.LightSpecular = .3f;
                light.LightProjector = Threads.Value;
                light.SpotRange = 13;
                light.ShadowEnabled = vat is 1 or 3;
                AddChild(light);
                _ripples.Add((light, light.Basis, turns, vat, energy));
            }
            // The mouth of the filling pipe is never quite dry.
            AddChild(Drops(middle + new Vector3(side * 1.15f, .86f, 0), around: .10f, falls: .42f, ClassicVatFluid.Drop()));
            AddChild(Vapour(middle + Vector3.Up * .35f, around: new(1.6f, .1f, 1.6f), size: 1.5f, new Color(.16f, .42f, .10f, .055f)));
        }
    }

    private void HangLamps()
    {
        for (var number = 1; number <= 8; number++)
        {
            var from = Part($"lamp_{number}").Position;
            var inward = -Math.Sign(from.X);
            var light = Beam(from + new Vector3(inward * .1f, -.15f, 0), from + new Vector3(inward * 1.6f, -5, 0), Lamp, energy: 0, angle: 52, haze: .8f);
            (light.ShadowEnabled, light.LightSpecular) = (false, .3f);
            AddChild(light);
            _lamps.Add((light, 7, number));
        }
        AddChild(_red = new OmniLight3D
        {
            Position = Part("red_1").Position + Vector3.Down * .35f,
            LightColor = Red,
            OmniRange = 2.3f,
            ShadowEnabled = true,
            LightVolumetricFogEnergy = .5f,
            LightSpecular = .2f,
        });
    }

    // What little light there is everywhere, so that walls and girders can be made out to the very end, and red lamps under the stairs.
    private void Fill()
    {
        foreach (var z in new[] { -15f, -5f, 5f, 15f })
            AddChild(new OmniLight3D
            {
                Position = new(0, 9, z),
                LightColor = new("b3b0a4"),
                LightEnergy = 1.5f,
                OmniRange = 14,
                OmniAttenuation = .8f,
                LightSpecular = .15f,
                LightVolumetricFogEnergy = .7f,
            });
        foreach (var at in new[] { new Vector3(-1.6f, 2.4f, 6), new Vector3(1.6f, 2.4f, -6), new Vector3(0, 2.6f, 17) })
            AddChild(new OmniLight3D
            {
                Position = at,
                LightColor = Red,
                LightEnergy = 1.2f,
                OmniRange = 3.6f,
                LightSpecular = .2f,
                LightVolumetricFogEnergy = .4f,
            });
    }

    // The control galleries at both ends, with their lit windows, and the girders that carry the roof.
    private void Furnish()
    {
        var screens = NativeHold.Keep(new StandardMaterial3D { AlbedoColor = new("10180f"), EmissionEnabled = true, Emission = new("7fc07a"), EmissionEnergyMultiplier = .8f });
        var column = NativeHold.Keep(new StandardMaterial3D { AlbedoColor = new("23451a"), Roughness = .15f, EmissionEnabled = true, Emission = new("5a9c40"), EmissionEnergyMultiplier = .7f });
        foreach (var end in new[] { -1, 1 })
            foreach (var side in new[] { -1, 1 })
            {
                var gallery = Part(set, "film_vat_gallery", "gallery");
                (gallery.Position, gallery.Rotation) = (new(side * 5.3f, Deck + .3f, end * WallAt), new(0, end > 0 ? Mathf.Pi : 0, 0));
                AddChild(gallery);
                Dress(gallery, "window_glow", _windows);
                Dress(gallery, "screen_glow", screens);
                Dress(gallery, "vat_fluid", column);
                AddChild(new OmniLight3D
                {
                    Position = new(side * 5.3f, Deck + 2.4f, end * (WallAt - 1.5f)),
                    LightColor = new("e8d2b0"),
                    LightEnergy = 1.1f,
                    OmniRange = 6,
                    LightSpecular = .3f,
                    LightVolumetricFogEnergy = .6f,
                });
            }
        foreach (var z in new[] { -16f, -10.5f, -5f, .5f, 6f, 16f })
        {
            var girder = Part(set, "film_vat_gallery", "truss");
            girder.Position = new(0, RoofBeams + .5f, z);
            AddChild(girder);
        }
    }

    /// <summary>The platform at the end of the catwalk, on which they put whoever is next.</summary>
    internal Vector3 Podium(float along)
    {
        var podium = Part(set, "film_vat_gallery", "podium");
        podium.Position = new(0, Deck + 1.15f, along);
        AddChild(podium);
        return podium.Position;
    }

    /// <summary>A way out from the gallery to the edge of a vat, for somebody to stand on. Gives the place where they do.</summary>
    internal Vector3 Jetty(float across)
    {
        const int Lengths = 2;
        for (var length = 0; length < Lengths; length++)
            foreach (var name in new[] { "walk_00", "walk_06", "walk_12" })
            {
                var piece = (Node3D)Part(name).Duplicate();
                piece.Position = new(across + piece.Position.X, piece.Position.Y + .3f, WallAt - 2.5f - length * 1.5f);
                AddChild(piece);
            }
        return new(across, Deck + .3f, WallAt - 3.7f);
    }

    private void HangChains()
    {
        foreach (var (x, z) in new[] { (-2.2f, 8.6f), (4.6f, 15.2f), (-4.4f, 1.6f), (3.3f, -2.4f), (-3.1f, -9.5f), (5.1f, 7.4f) })
        {
            var upper = Loose("chain");
            upper.Position = new(x, RoofBeams, z);
            AddChild(upper);
            _chains.Add((upper, x * 2.3f + z));
            // A second one hangs in its hook and lags behind it.
            var lower = Loose("chain");
            lower.Position = Vector3.Down * ChainLong;
            upper.AddChild(lower);
            _chains.Add((lower, x * 2.3f + z - .9f));
        }
    }
}
