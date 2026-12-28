"""Cuts the filmed shots into one clip and lays High Water's own sounds under it: python cut.py <name>=<from>-<to>[@<times closer>] ..."""
import subprocess
import sys

from clip import HERE, SCRATCH

SOUNDS, FILM = SCRATCH / 'mod/sound/fx/highwater', SCRATCH / 'high-water-clip.mp4'
# For each shot: (sound, seconds after its start, loudness, runs on). They are added in the cut, not recorded from the game.
HEARD = {'driver': (('boat_run', 0, .5, True), ('sea', 0, .4, True)), 'outside': (('boat_run', 0, .45, True), ('sea', 0, .5, True)),
         'gator': (('sea', 0, .7, True), ('gator_hiss2', 2.5, .6, False)), 'pelican': (('sea', 0, .6, True), ('pelican_croak1', 1, .7, False)),
         'flamingos': (('sea', 0, .6, True), ('flamingo_honk1', 1, .5, False), ('flamingo_honk3', 4, .4, False)), 'neon': (('sea', 0, .6, True), ('sign_buzz', 0, .5, True), ('glory_deep', 2.5, .9, False))}


def main(asked):
    takes, inputs, chains, joined = [], [], [], ''
    for word in asked:
        name, span = word.split('=')
        span, _, closer = span.partition('@')
        takes.append((name, *map(float, span.split('-')), float(closer or 1)))
    count = 0
    def add(*order):
        nonlocal count
        inputs.extend(order)
        count += 1
        return count - 1
    for n, (name, start, end, closer) in enumerate(takes):
        long = end - start
        picture = add('-ss', str(start), '-t', str(long), '-i', str(HERE / f'{name}.mp4'))
        chains.append(f'[{picture}:v]setpts=PTS-STARTPTS,fps=60,crop=iw/{closer}:ih/{closer},scale=1920:1080:flags=lanczos,setsar=1[v{n}]')
        tracks = ''
        for sound, after, loud, runs_on in HEARD[name]:
            k = add(*(('-stream_loop', '-1') if runs_on else ()), '-i', str(SOUNDS / f'{sound}.wav'))
            chains.append(f'[{k}:a]aresample=48000,aformat=channel_layouts=stereo,volume={loud},adelay={int(after * 1000)}:all=1,apad,atrim=0:{long},asetpts=PTS-STARTPTS[s{k}]')
            tracks += f'[s{k}]'
        chains.append(f'{tracks}amix=inputs={len(HEARD[name])}:normalize=0,afade=t=in:d=0.15,afade=t=out:st={long - .2}:d=0.2[a{n}]')
        joined += f'[v{n}][a{n}]'
    total = sum(end - start for _, start, end, _ in takes)
    chains.append(f'{joined}concat=n={len(takes)}:v=1:a=1[v][a];[v]fade=t=in:d=0.6,fade=t=out:st={total - 1}:d=1[picture];[a]alimiter=limit=0.9,afade=t=out:st={total - 1}:d=1[sound]')
    subprocess.run(['ffmpeg', '-y', '-v', 'error', *inputs, '-filter_complex', ';'.join(chains), '-map', '[picture]', '-map', '[sound]', '-c:v', 'libx264', '-crf', '18', '-preset', 'fast', '-threads', '8', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '160k', '-movflags', '+faststart', str(FILM)], check=True)
    print(FILM, f'{total:.1f} s, {FILM.stat().st_size >> 20} MB')


if __name__ == '__main__': main(sys.argv[1:])
