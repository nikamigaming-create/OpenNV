from edit import *
s=rd('ClassicOverseerFilm.cs')
s=sub(s,'Before(-.98f, .78f, .74f), Before(0, -.10f, 0), Warm, energy: 1.6f','Before(-.98f, .98f, .62f), Before(0, -.10f, 0), Warm, energy: 1.5f')
s=sub(s,'office.AdjustmentSaturation) = (true, .85f)','office.AdjustmentSaturation) = (true, .70f)')
s=sub(s,'_onWheel.LightEnergy = 6 * alarm','_onWheel.LightEnergy = 2.6f * alarm')
s=sub(s,'new(0, 1.5f, Wall), Rust, energy: 6,','new(0, 1.5f, Wall), new("ff5a40"), energy: 2.6f,')
wr('ClassicOverseerFilm.cs',s)
