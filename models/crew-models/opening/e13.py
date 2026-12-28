from edit import *
s=rd('ClassicOverseerFilm.cs')
s=sub(s,'Before(.02f, -.04f, 0), Before(.03f, -.07f, .62f), Before(.01f, -.03f, 0)','Before(.02f, .0f, 0), Before(.03f, -.07f, .62f), Before(.01f, .01f, 0)')
s=sub(s,'Before(-.03f, -.05f, 0), Before(-.06f, -.05f, .61f), Before(0, -.02f, 0)','Before(-.03f, -.02f, 0), Before(-.06f, -.05f, .61f), Before(0, .01f, 0)')
s=sub(s,'Before(.0f, -.03f, 0), Before(.08f, -.08f, .74f), Before(.02f, -.06f, 0)','Before(.0f, .015f, 0), Before(.08f, -.08f, .74f), Before(.02f, -.01f, 0)')
s=sub(s,'Warm, energy: 3.4f, angle: 24','Warm, energy: 1.6f, angle: 24')
s=sub(s,'new Vector3(-.12f, -.75f, .75f), down','new Vector3(-.12f, -.38f, .75f), down')
s=sub(s,'new("a8b09c"), energy: 2.2f','new("a8b09c"), energy: 3.4f')
s=sub(s,'_behind = null!, _dim = null!;','_behind = null!, _dim = null!, _onWheel = null!;')
s=sub(s,'''        _screen.LightEnergy = .05f''','''        _onWheel.LightEnergy = 6 * alarm * (.75f + .25f * Mathf.Sin(seconds * 5));
        _screen.LightEnergy = .05f''')
s=sub(s,'''        Terminal(scene, new(-1.34f''','''        // The wall round the wheel stands in the red of the last lamp.
        scene.AddChild(_onWheel = Beam(new(1.1f, 2.7f, Wall + 3), new(0, 1.5f, Wall), Rust, energy: 6, angle: 48, haze: .4f));
        Terminal(scene, new(-1.34f''')
wr('ClassicOverseerFilm.cs',s)
