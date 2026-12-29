"""What every test of the ring begins with, and how it asks, measures and looks."""
import mmap, os, struct, subprocess, sys, threading, time
from pathlib import Path
import cv2
import wire
from wire import WIRE, order, state, up
sys.path.append('D:/code/ttwvr-seated-controls/tests')
from game_sound import mux
EAR = 'D:/code/ttwvr-seated-controls/build/game-audio.exe'           # hears this one game, and nothing else that this PC plays
SHOTS, FILMS = Path(__file__).resolve().parent / 'shots', Path(__file__).resolve().parent / 'films'
LOG = Path('D:/SteamLibrary/steamapps/common/Fallout New Vegas/FCRing.log')

def script(text, seconds=20):
    """As in wire, but a game that has fallen ends the test at once, with the question at which it fell."""
    said = wire.script(text, seconds)
    if said.startswith('no answer') and not up(25):
        faults = WIRE / 'faults.txt'
        print('THE GAME FELL AT:', text, '\n', faults.read_text(errors='replace')[-1500:] if faults.exists() else 'no faults written', '\n', LOG.read_text(errors='replace')[-1500:], flush=True)
        wire.stop()
        raise SystemExit(1)
    return said
def do(*lines, refs=''): return script(refs + 'begin function {}\n' + '\n'.join(lines) + '\nSetFunctionValue 1\nend', 8)
def ask(words): return do(f'player.AuxVarSetStr "*FCRingAsk" "{words}"')
def number(what):
    said = script(what, 8)
    try: return float(said)
    except ValueError: return said
def quiet():
    """Boxes of the add-ons close, until eight seconds stay still."""
    still = time.time()
    began = still
    while time.time() - still < 8 and time.time() - began < 60:
        if state().get('any_menu') not in ('0', None):
            do('CloseActiveMenu')
            still = time.time()
        time.sleep(.4)
def enter(cell='FCRing'):
    if not up(400): raise SystemExit('no game')
    steady = 0
    began = time.time()
    while time.time() - began < 120 and steady < 4:
        steady = steady + 1 if script('MenuMode 1013', 3) in ('1', '1.0') else 0
        time.sleep(1)
    print('menu', order('console', f'coc {cell}'))
    time.sleep(8)
    up(60)
    print('cell', state().get('cell'), flush=True)
    quiet()

def shot(name, wide=1000):
    """A picture of the game, kept small."""
    said = order('picture', str(WIRE / 'sight.bmp'))
    if said != 'taken': return said
    picture = cv2.imread(str(WIRE / 'sight.bmp'))
    (WIRE / 'sight.bmp').unlink()
    cv2.imwrite(str(SHOTS / f'{name}.jpg'), cv2.resize(picture, (wide, wide * picture.shape[0] // picture.shape[1]), interpolation=cv2.INTER_AREA), [1, 88])
    return True

class Film:
    """What the game draws and plays, as a film in films/: with Film('jab'): ... It is taken from shared memory, sixty pictures a second."""
    RATE, TICKS, LONGEST = 60, 10_000_000, 200
    def __init__(self, name): self.path = FILMS / f'{name}.mp4'
    def __enter__(self):
        FILMS.mkdir(exist_ok=True)
        tag = f'FCRing{time.time_ns()}'
        self.wide, self.tall = map(int, order('film', tag).split())
        self.size = 8 + self.wide * self.tall * 4
        self.map = mmap.mmap(-1, 24 + 8 * self.size, tagname=tag)
        self.ends = threading.Event()
        self.quiet = self.path.with_suffix('.stop')
        self.quiet.unlink(missing_ok=True)
        self.ear = subprocess.Popen([EAR, state()['process'], str(self.path.with_suffix('.packets')), str(self.LONGEST), str(self.quiet)], stdout=subprocess.PIPE, env=dict(os.environ, FC_AUDIO_FLOAT='1'))
        self.ear.stdout.readline()
        self.hand = threading.Thread(target=self._run)
        self.hand.start()
        return self
    def __exit__(self, *_):
        self.ends.set()
        self.hand.join()
        order('end film', '')
        self.map.close()
        self.quiet.touch()
        self.ear.wait(15)
        self.quiet.unlink(missing_ok=True)
        frames = [{'sourceQpc': int((self.began + k / self.RATE) * self.TICKS), 'qpcFrequency': self.TICKS, 'frame': k} for k in range(self.count)]
        mux(self.path, {'frames': frames, 'encodedFrames': self.count, 'fps': self.RATE})
    def _run(self):
        out = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgra', '-s', f'{self.wide}x{self.tall}', '-r', str(self.RATE), '-i', '-', '-vf', 'scale=1280:-2', '-c:v', 'h264_nvenc', '-cq', '21', '-pix_fmt', 'yuv420p', str(self.path)], stdin=subprocess.PIPE)
        self.began = began = time.perf_counter()
        count = 0
        whole = memoryview(self.map)
        while not self.ends.is_set():
            wait = began + count / self.RATE - time.perf_counter()
            if wait > 0:
                time.sleep(min(wait, .004))
                continue
            newest = struct.unpack_from('<q', self.map, 16)[0] - 1
            if newest >= 0:
                place = 32 + newest % 8 * self.size
                out.stdin.write(whole[place:place + self.size - 8])
            count += 1
        self.count = count
        whole.release()
        out.stdin.close()
        out.wait()

def frames(name, every, crop=(0, 0, 1, 1), wide=300, across=6, begins=0., lasts=99.):
    """A sheet of small pictures out of a film, so that its movements can be judged one after the other."""
    a, b, c, d = crop
    seconds = f"select='gte(t,{begins})*lt(t,{begins + lasts})*(isnan(prev_selected_t)+gte(t-prev_selected_t,{every - .004}))'"
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(FILMS / f'{name}.mp4'), '-vf', f"{seconds},crop=iw*{c - a}:ih*{d - b}:iw*{a}:ih*{b},scale={wide}:-2,tile={across}x{max(1, round(min(lasts, 30) / every / across + .49))}", '-frames:v', '1', '-fps_mode', 'vfr', str(SHOTS / f'{name}.jpg')])
