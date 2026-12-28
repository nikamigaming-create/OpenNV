"""film.py <name> <seconds> <from yaw> <to yaw> [pitch]: a slow look round, both eyes, as the headset shows it."""
import json, subprocess, sys, time
from wire import *
name, seconds, a, b = sys.argv[1], float(sys.argv[2]), float(sys.argv[3]), float(sys.argv[4]); down = float(sys.argv[5]) if len(sys.argv) > 5 else -8
print(headset('capture layers off', 'capture off', 'video on', f'head pose 0 1.65 0 {a} {down} 0')); time.sleep(1.5); headset(f'head to 0 1.65 0 {b} {down} 0 {int(seconds * 1000)}')
r = subprocess.run([sys.executable, 'D:/code/ttwvr-seated-controls/tests/record-eyes.py', '--eye', 'left', '--fps', '30', '--pid', state()['process'], '--out', f'shots/{name}.mp4', '--seconds', str(seconds)], capture_output=True, text=True, env=dict(os.environ, BVR_XRSIM_DIR=str(WIRE / 'xr'))); print(r.returncode, r.stdout[-600:], r.stderr[-600:])
headset('video off')
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', f'shots/{name}.mp4', '-vf', 'fps=1.5,scale=640:-2,tile=3x2', '-frames:v', '1', f'shots/{name}.jpg'])
