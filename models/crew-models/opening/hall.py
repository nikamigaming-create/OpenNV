from edit import *
g=rd('ClassicGearDoor.cs')
g=sub(g,'    private static readonly Vector3 Box = new(-3.45f, 1.65f, 1.6f);','''    private static readonly Vector3 Box = new(-3.45f, 1.65f, 1.6f);
    /// <summary>How the box that moves the door hangs. One looks at its face from its own +Z.</summary>
    internal static readonly Transform3D Panel = new(new Basis(Vector3.Up, .34f).Scaled(Vector3.One * BoxGrows), Box);''')
g=sub(g,'        (box.Position, box.Rotation, box.Scale) = (Box, new(0, .34f, 0), Vector3.One * BoxGrows);','        box.Transform = Panel;')
g=sub(g,'        Shine(box.GetNode<Node3D>("eye"), "screen").SetShaderParameter("power", .25f);\n','        _glass = box.GetNode<Node3D>("eye");\n        Shine(_glass, "screen").SetShaderParameter("power", .25f);\n')
g=sub(g,'    private readonly Transform3D _shut;','    private readonly Node3D _glass;\n    private readonly Transform3D _shut;')
g=sub(g,'    /// <summary>How the lamps burn','''    /// <summary>What the glass of the box shows.</summary>
    internal void Watch(Material picture) => Dress(_glass, "screen", picture);

    /// <summary>How the lamps burn''')
s=rd('ClassicOverrunFilm.cs')
s=sub(s,'Box = new(1.15f, 1.02f, -12.5f), ',''); s=sub(s,', Warm = new("ffd9a0")','')
s=re.sub(r'        new\(0, Outside, .*\n','        new(0, Outside, new(.55f, 1.75f, 7.6f), new(.15f, 2.45f, 0), new(.45f, 1.8f, 7.1f), new(.10f, 2.45f, 0), 48),\n',s)
i=s.index('    /// <summary>A place before the control box'); j=s.index('    internal override void Hear')
s=s[:i]+'''    /// <summary>A place before the box that moves the door: so far to its right, above its middle and before its face.</summary>
    private static Vector3 Before(float right, float up, float away) => ClassicGearDoor.Panel * new Vector3(right, up, away);

'''+s[j:]
i=s.index('    // The cave before the open door.'); j=s.index('    private void InThePassage(')
s=s[:i]+'''    // The hall before the open door. A little light comes out of the vault, and the box has a lamp of its own.
    private void AtTheDoor(Node3D scene)
    {
        scene.AddChild(_door = new(Stage));
        _door.Move(pulled: 1, rolled: 1);
        // Through the opening one sees the first tubes of the way in, and no farther.
        var way = Stand(scene, "film_overseer_corridor", new(0, .95f, -3.4f), 0);
        _shine = Shine(way, "lamp_glow");
        foreach (var z in new[] { -2.4f, -5 })
        {
            var tube = new OmniLight3D { Position = new(-.9f, 3.0f, z), LightColor = Tube, OmniRange = 4, LightVolumetricFogEnergy = 1.2f };
            _tubes.Add((tube, .22f));
            scene.AddChild(tube);
        }
        // What falls out through the opening cuts its teeth into the dust before it.
        scene.AddChild(Beam(new(-.6f, 3.2f, -2.6f), new(.5f, .3f, 2.6f), Tube, energy: 1.6f, angle: 30, haze: 1.2f));
        _monitor = NativeHold.Keep(new ShaderMaterial { Shader = NativeHold.Keep(new Shader { Code = Monitor }) });
        _monitor.SetShaderParameter("seen", _inside.GetTexture());
        _door.Watch(_monitor);
        // The lamp over the box is weak, and what comes from the side only draws the edges of its switches.
        scene.AddChild(Beam(Before(.75f, .45f, .7f), Before(0, 0, 0), new("9fb6cf"), energy: .5f, angle: 24, haze: 0));
        scene.AddChild(_glow = new OmniLight3D { Position = Before(-.13f, .09f, .16f), LightColor = new("dfe8e2"), OmniRange = .9f });
        scene.AddChild(Specks(new(.2f, 1.6f, 1), around: new(2, 1.2f, 1.4f)));
        scene.AddChild(Vapour(new(0, .5f, .8f), new(3, .2f, .5f), size: 1.6f, new Color(.3f, .32f, .33f, .10f)));
    }

'''+s[j:]
s=sub(s,'_shine.SetShaderParameter("power", 5 * (1 - .8f * loud));','_shine.SetShaderParameter("power", 1.6f * (1 - .8f * loud));')
s,n=re.subn(r'        _lamp\.LightEnergy = .*\n        _pilot\.SetShader.*\n','        _door.Burn(above: .16f * (1 - .4f * loud), floor: .8f, box: .22f * (.95f + .05f * Mathf.Sin(seconds * 23)) * (1 - .35f * loud));\n',s); assert n==1
s=sub(s,'_glow.LightEnergy = .10f + .12f * loud;','_glow.LightEnergy = .03f + .06f * loud;')
s=sub(s,'_monitor = null!, _pilot = null!, _shine = null!;','_monitor = null!, _shine = null!;'); s=sub(s,'    private SpotLight3D _lamp = null!;\n','    private ClassicGearDoor _door = null!;\n')
s=sub(s,'EMISSION = vec3(.80, 1., .88) * max(light, 0.) * (1. - 1.3 * dot(rim, rim)) * 1.25;','EMISSION = vec3(.95, 1., .96) * max(light, 0.) * (1. - 1.3 * dot(rim, rim)) * .62;')
s=sub(s,'AtTheDoor(Place(Outside, Indoors(new Color("39434e"), .07f)));','AtTheDoor(Place(Outside, Indoors(new Color("4a524c"), .10f)));')
wr('ClassicGearDoor.cs',g); wr('ClassicOverrunFilm.cs',s); print('done')
