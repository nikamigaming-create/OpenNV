using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.SceneGraph;
using static OpenNV.Runtime.Campaigns.Classic.Films.ClassicFilmLight;

namespace OpenNV.Runtime.Campaigns.Classic.Films;

/// <summary>Those who wait outside: soldiers in black armour, their aircraft, and the gun.</summary>
internal sealed partial class ClassicLeavingFilm
{
    private const string Aircraft = "meshes/vehicles/nvnavarrovertibirdstatic.nif";
    private static readonly Vector3 AircraftAt = new(3.6f, 0, -13);
    // He stands in the mouth of the cave, and its black edge frames the night behind him.
    private static readonly Vector3 Watches = new(-1.0f, 0, 5.4f);
    private static readonly Color Amber = new("ff8a26"), Lamp = new("ffb870");

    // He looks at them as one looks at insects: without haste, the head a little to one side.
    private static readonly ClassicBearing[] Regarding =
    [
        new("Bip01 Spine1", new(-5, 6, 0), Wanders: new(1, 2, 1)),
        new("Bip01 Neck", new(-6, 4, 0), Stresses: new(-2, -6, 8), Wanders: new(1, 2, 1)),
        new("Bip01 Head", new(-4, 6, 0), Stresses: new(-4, -10, 13), Wanders: new(1.5f, 3, 1.5f)),
    ];

    private static readonly ClassicBearing[] Guards =
    [
        new("Bip01 Spine", new(-5, 0, 3), Wanders: new(1.5f, 4, 2)),
        new("Bip01 Head", new(-4, 0, 0), Wanders: new(4, 18, 3)),
    ];

    // Fire at the mouth of a gun: a long torn tongue that is another one at every picture.
    private const string Muzzle = """
        shader_type spatial;
        render_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled, fog_disabled;
        uniform float clock;
        uniform float power;
        float spot(vec2 p) { p = fract(p * vec2(.1031, .1030)); p += dot(p, p.yx + 33.33); return fract((p.x + p.y) * p.x); }
        float grain(vec2 p) {
            vec2 c = floor(p), f = fract(p); f = f * f * (3. - 2. * f);
            return mix(mix(spot(c), spot(c + vec2(1, 0)), f.x), mix(spot(c + vec2(0, 1)), spot(c + vec2(1, 1)), f.x), f.y);
        }
        void fragment() {
            // A small number: with a large one the noise tears along its squares.
            float tick = mod(floor(clock * 30.), 61.);
            float along = 1. - UV.x, across = abs(UV.y * 2. - 1.);
            float reach = .72 + .28 * spot(vec2(tick, 4.));
            float wide = mix(.16, .80, smoothstep(0., .35, along)) * (1. - smoothstep(.45, 1., along / reach));
            // The noise must not carry the flame over the edge of its sheet.
            float edge = smoothstep(1., .70, across);
            float torn = grain(vec2(along * 7. - tick * 3.1, UV.y * 9. + tick)) * .6 + grain(vec2(along * 17. - tick * 5.3, UV.y * 23.)) * .4;
            float heat = clamp((wide - across) * 2.2 + (torn - .5) * 1.1, 0., 1.) * smoothstep(reach, reach * .55, along) * edge;
            vec3 colour = mix(vec3(.9, .16, .015), vec3(1., .50, .10), smoothstep(0., .45, heat));
            colour = mix(colour, vec3(1., .90, .62), smoothstep(.45, .95, heat));
            ALBEDO = colour * power * heat * 3.;
        }
        """;

    private readonly List<(ClassicPlayerBody Body, ClassicActing Acts)> _guards = [];
    private ClassicPlayerBody _soldier = null!;
    private ClassicActing _regards = null!;
    private SpotLight3D _onHim = null!;
    private OmniLight3D _flash = null!, _gunFlash = null!;
    private OmniLight3D[] _eyes = [];
    private GpuParticles3D _hot = null!, _shells = null!;
    private ShaderMaterial _muzzle = null!;
    private Node3D _barrels = null!;
    private readonly Node3D _brow = new() { Name = "Brow" };

    private void WaitingOutside()
    {
        var moon = new DirectionalLight3D { LightColor = new("7f8cff"), LightEnergy = .22f, ShadowEnabled = true, DirectionalShadowMaxDistance = 60 };
        moon.LookAtFromPosition(new(-.6f, .7f, -1), Vector3.Zero);
        var air = Indoors(new("3a3f78"), .07f);
        (air.BackgroundMode, air.Sky) = (
            Godot.Environment.BGMode.Sky,
            ClassicFilmSky.Evening(
                new(High: new("0d0e2c"), Low: new("343a78"), Glow: new("4a4880"), Shaded: new("14142e"), Lit: new("3e3e78"), Cover: .55f),
                moon.Basis.Z));
        (air.VolumetricFogDensity, air.VolumetricFogLength) = (.012f, 40);
        var scene = Place(Night, air);
        scene.AddChild(moon);
        Stand(scene, "film_photo_arch", Vector3.Zero, 0);
        scene.AddChild(new MeshInstance3D
        {
            Mesh = NativeHold.Keep(new PlaneMesh
            {
                Size = new(300, 300),
                Material = NativeHold.Keep(new StandardMaterial3D { AlbedoColor = new("1c1a22"), Roughness = 1 }),
            }),
            Position = Vector3.Down * .02f,
        });
        var aircraft = Stage.Assets.Placed(Aircraft);
        (aircraft.Position, aircraft.Rotation) = (AircraftAt, new(0, .8f, 0));
        scene.AddChild(aircraft);
        foreach (var (x, y, z) in new[] { (-2.2f, 1.9f, 4.2f), (3.1f, 1.3f, 3.6f), (4.6f, 1.3f, 4.0f) })
        {
            var at = AircraftAt + new Vector3(x, y, z);
            scene.AddChild(new OmniLight3D { Position = at, LightColor = Lamp, LightEnergy = 3, OmniRange = 8, LightVolumetricFogEnergy = 3 });
            scene.AddChild(Halo(at, size: 1.1f, Lamp with { A = .5f }));
        }
        scene.AddChild(Vapour(AircraftAt + new Vector3(-1, .8f, 5), new(8, .5f, 3), size: 4, new Color(.32f, .28f, .46f, .16f)));
        foreach (var (number, x, z) in new[] { (31, 1.5f, -5f), (32, 2.9f, -6.2f), (33, 4.1f, -5.2f), (34, -2.6f, -8f) })
        {
            var guard = Extra("hanpwr", number);
            guard.Position = new(x, 0, z);
            scene.AddChild(guard);
            _guards.Add((guard, new(guard, Guards)));
        }
        _soldier = Extra("hanpwr", number: 30);
        _soldier.Position = Watches;
        scene.AddChild(_soldier);
        _regards = new(_soldier, Regarding);
        _soldier.Wear(_brow, "Bip01 Head", Basis.Identity, new(0, .09f, 0));
        DimGlass(_soldier);
        // What falls on him at last is the light from inside the vault.
        scene.AddChild(_onHim = Beam(Watches + new Vector3(2.4f, .9f, 3.3f), Watches + Vector3.Up * 1.85f, new("c3d0e0"), energy: 1, angle: 22, haze: .05f));
        scene.AddChild(Beam(Watches + new Vector3(-2.2f, 2.9f, -1.9f), Watches + Vector3.Up * 1.85f, new("4c62ff"), energy: 4, angle: 26, haze: .1f));
        scene.AddChild(Beam(Watches + new Vector3(2.1f, 1.5f, .5f), Watches + Vector3.Up * 1.85f, Lamp, energy: .35f, angle: 24, haze: 0));
        scene.AddChild(_flash = new OmniLight3D { Position = Watches + new Vector3(1.4f, 1.4f, .9f), LightColor = new("ffb050"), OmniRange = 4 });
        _eyes = [new() { LightColor = Amber, OmniRange = .22f }, new() { LightColor = Amber, OmniRange = .22f }];
        foreach (var eye in _eyes) scene.AddChild(eye);
        scene.AddChild(_hot = Embers(Watches + new Vector3(.3f, 1.7f, .5f), around: new(.3f, .3f, .1f), size: .004f));
    }

    // Amber glass lit from within by little more than an instrument, not two lamps.
    private static void DimGlass(Node3D body)
    {
        foreach (var mesh in body.FindChildren("*", nameof(MeshInstance3D), true, false).OfType<MeshInstance3D>())
            for (var surface = 0; surface < mesh.GetSurfaceOverrideMaterialCount(); surface++)
                if (mesh.GetActiveMaterial(surface) is ShaderMaterial look && look.GetShaderParameter("source_color_multiplier").VariantType != Variant.Type.Nil)
                {
                    var dim = NativeHold.Keep((ShaderMaterial)look.Duplicate());
                    dim.SetShaderParameter("source_color_multiplier", look.GetShaderParameter("source_color_multiplier").AsVector4() * new Vector4(.62f, .26f, .06f, 1));
                    mesh.SetSurfaceOverrideMaterial(surface, dim);
                }
    }

    private void Wait(float seconds)
    {
        var tilts = Mathf.SmoothStep(SoldierLit + .5f, SoldierLit + 1.5f, seconds);
        _regards.Play(seconds, seconds > EyesSeen ? 0 : tilts);
        _soldier.Publish(false, 0, new Vector3(.85f, 0, 1).Normalized());
        for (var number = 0; number < _guards.Count; number++)
        {
            var (body, acts) = _guards[number];
            acts.Play(seconds + number * 17, 0);
            body.Publish(false, 0, new Vector3(number - 1.5f, 0, 3).Normalized());
        }
        if (Shown(seconds) != Night) return;
        var face = _soldier.FacePosition;
        var close = seconds > EyesSeen;
        // The way his helmet looks, however he holds his head.
        var ahead = -_brow.GlobalBasis.Orthonormalized().Z;
        var visor = _brow.GlobalPosition + ahead * .16f;
        for (var side = 0; side < _eyes.Length; side++)
        {
            _eyes[side].Position = visor + ahead.Cross(Vector3.Up) * (side == 0 ? -.05f : .05f);
            _eyes[side].LightEnergy = close ? .06f : .05f;
        }
        var shakes = close ? new Vector3(Mathf.Sin(seconds * 61), Mathf.Sin(seconds * 47), 0) * .0008f : new Vector3(
            .004f * Mathf.Sin(seconds),
            .004f * Mathf.Sin(seconds * 1.3f),
            0);
        if (close)
        {
            Camera.Fov = 24;
            Camera.Position = visor + shakes + ahead * .28f;
            Camera.LookAt(visor + shakes);
        }
        else
        {
            Camera.Position = face + shakes + new Vector3(.40f, .0f, .74f);
            Camera.LookAt(face + shakes + new Vector3(.20f, .04f, 0));
        }
        _onHim.LightEnergy = close ? 2.2f : seconds > SoldierLit ? 4.2f : .05f;
        _hot.Visible = close;
        _flash.LightEnergy = close && Mathf.PosMod(seconds * 15, 1) < .6f ? .9f : 0;
    }

    // Seen from the side, a hand's breadth away: the bundle of barrels turns and spits.
    private void TheGun()
    {
        var scene = Place(Gun, Indoors(new("4a4a70"), .12f));
        var gun = Stand(scene, "minigun", Vector3.Zero, Mathf.Pi);
        _barrels = (Node3D)gun.FindChild("barrels", recursive: true, owned: false);
        scene.AddChild(new MeshInstance3D
        {
            Mesh = NativeHold.Keep(new QuadMesh { Size = new(9, 5), Material = ClassicGreyDay.Plaster(new("2c2824")) }),
            Position = new(0, 0, -1.6f),
        });
        _muzzle = NativeHold.Keep(new ShaderMaterial { Shader = NativeHold.Keep(new Shader { Code = Muzzle }) });
        foreach (var turn in new[] { 0f, .9f, -.9f })
            scene.AddChild(new MeshInstance3D
            {
                Mesh = NativeHold.Keep(new QuadMesh { Size = new(1.30f, .26f), Material = _muzzle }),
                Position = new(-1.56f, -.07f, 0),
                Rotation = new(turn, 0, 0),
                CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
            });
        scene.AddChild(_gunFlash = new OmniLight3D { Position = new(-1.15f, .06f, .25f), LightColor = new("ff9a3c"), OmniRange = 5, LightVolumetricFogEnergy = 2 });
        scene.AddChild(Beam(new(-.2f, 1.4f, 1.0f), new(-.6f, 0, 0), new("c4ccff"), energy: 9, angle: 30, haze: 0));
        scene.AddChild(_shells = Sparks(new(-.70f, 0, .08f), throws: 9));
        (_shells.OneShot, _shells.Explosiveness, _shells.Emitting, _shells.LocalCoords, _shells.Scale) = (false, 0, true, true, Vector3.One * .075f);
        // Empty cases, not sparks.
        var brass = NativeHold.Keep(new StandardMaterial3D { AlbedoColor = new("c89a4a"), Metallic = .9f, Roughness = .3f });
        _shells.DrawPass1 = NativeHold.Keep(new CylinderMesh { TopRadius = .055f, BottomRadius = .07f, Height = .42f, RadialSegments = 10, Material = brass });
        _shells.TransformAlign = GpuParticles3D.TransformAlignEnum.YToVelocity;
        scene.AddChild(Vapour(new(-1.1f, .12f, 0), new(.25f, .1f, .1f), size: .5f, new Color(.4f, .36f, .34f, .12f)));
    }

    private void Shoot(float seconds)
    {
        var since = seconds - Fires;
        _barrels.Rotation = new(since * 31, 0, 0);
        var fires = since > .06f;
        _muzzle.SetShaderParameter("clock", seconds);
        _muzzle.SetShaderParameter("power", fires ? 1.5f : 0);
        _gunFlash.LightEnergy = fires ? .5f + .6f * Mathf.PosMod(Mathf.Sin(MathF.Floor(seconds * 30) * 12.9898f) * 43758.5f, 1) : 0;
    }
}
