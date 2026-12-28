"""film.py <story> <seconds>: a story of the map as a film, sixty pictures a second, with the game's own sound and nothing else that this PC plays. Flat New Vegas."""
import json, mmap, os, struct, subprocess, sys, threading, time
from room import SHOTS, do, enter
from wire import WIRE, order, script, state, stop
import flat_game as flat
from game_sound import mux
FPS, TICKS = 60, 10_000_000; SAID = flat.GAME / 'OpenNVStage.log'; EAR = 'D:/code/ttwvr-seated-controls/build/game-audio.exe'

class Recorder(threading.Thread):
    """Takes the pictures that the plugin hands over in shared memory, and says how many came late."""
    def __init__(self, clip, most):
        super().__init__(daemon=True); self.clip, self.over, self.frames, self.late, self.lost = clip, threading.Event(), [], 0, 0
        tag = f'FCFilm{time.time_ns()}'; wide, tall = map(int, order('film', tag).split()); self.size = 8 + wide * tall * 4; self.map = mmap.mmap(-1, 24 + 8 * self.size, tagname=tag)
        self.stop = clip.with_suffix('.stop'); self.stop.unlink(missing_ok=True)
        self.ear = subprocess.Popen([EAR, state()['process'], str(clip.with_suffix('.packets')), str(most), str(self.stop)], stdout=subprocess.PIPE, env=dict(os.environ, FC_AUDIO_FLOAT='1')); print('sound', self.ear.stdout.readline())
        self.out = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr0', '-s', f'{wide}x{tall}', '-r', str(FPS), '-i', '-', '-c:v', 'h264_nvenc', '-preset', 'p5', '-rc', 'vbr', '-cq', '18', '-b:v', '0', '-maxrate', '24M', '-bufsize', '36M', '-pix_fmt', 'yuv420p', str(clip)], stdin=subprocess.PIPE)
        self.start()

    def written(self): return struct.unpack_from('<q', self.map, 16)[0]

    def run(self):
        at, first, before = self.written(), None, None
        while not self.over.is_set():
            newest = self.written()
            if newest <= at: time.sleep(.001); continue
            if newest - at > 6: self.lost += newest - at - 6; at = newest - 6
            place = 24 + at % 8 * self.size; stamp = struct.unpack_from('<q', self.map, place)[0]; picture = self.map[place + 8:place + self.size]; at += 1; first = first or stamp
            due = round((stamp - first) / TICKS * FPS)
            while before and len(self.frames) < due: self.late += 1; self.keep(*before)          # the game was too slow: its last picture stays
            if len(self.frames) <= due: self.keep(picture, stamp)
            before = picture, stamp

    def keep(self, picture, stamp): self.out.stdin.write(picture); self.frames.append({'sourceQpc': stamp, 'qpcFrequency': TICKS, 'frame': len(self.frames)})

    def end(self):
        self.over.set(); self.join(); self.out.stdin.close(); self.out.wait(); order('end film', ''); time.sleep(.2); self.stop.touch(); self.ear.wait(15); self.stop.unlink(missing_ok=True)
        print(self.clip.name, len(self.frames), 'pictures, repeated', self.late, 'lost', self.lost, flush=True)
        mux(self.clip, {'frames': self.frames, 'encodedFrames': len(self.frames), 'fps': FPS}); self.map.close()

def said(what): return SAID.read_text(errors='replace').count(what)

enter(); order('console', 'tm'); print('dressed', do('let rKit := CompileScript "FCVault/Kit.txt"', 'Call rKit 0', refs='ref rKit\n')); print('devices', order('keys', '')); story, most = sys.argv[1], float(sys.argv[2]); dressed, over = said('Everybody is dressed'), said('The story is over')
print(story, script(f'begin function {{}}\nplayer.AuxVarSetStr "*FCPlay" "{story}"\nSetFunctionValue 1\nend', 5), flush=True)
while said('Everybody is dressed') == dressed: time.sleep(.02)
recorder = Recorder(SHOTS / f'{story}.mp4', int(most + 20)); began = time.time()
while said('The story is over') == over and time.time() - began < most: time.sleep(.1)
time.sleep(.6); recorder.end(); stop(); (WIRE / 'end').touch()
