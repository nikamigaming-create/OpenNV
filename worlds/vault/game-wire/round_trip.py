"""Exercise the flat mod and TTWVR on the same disposable save in three fresh processes."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile


def private_controls(env, leg):
    """Only the flat legs get our picture settings, and with the walk also the simulated input devices."""
    isolated = {k: v for k, v in env.items() if k not in ('FC_PRIVATE_KEYS', 'FC_TURN_TEST')}
    if isolated.get('FC_SWITCH_WALK') == '1' and leg in ('flat-out', 'flat-in'):
        isolated.update(FC_PRIVATE_KEYS='activate', FC_TURN_TEST='1')
    if leg == 'stereo':
        isolated.pop('FC_PLAYER_LOOK', None)
    return isolated


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mod', type=Path)
    parser.add_argument('--profile', choices=['OpenNV'])
    args = parser.parse_args()
    local = Path(os.environ['FC_WIRE_LOCAL']).resolve(strict=True)
    mod = args.mod.resolve(strict=True)
    if local != Path('D:/code/OpenNV/local') or not (mod / 'OpenNV/Graphics/build.json').is_file():
        raise ValueError('Use the private integration checkout and the built graphics mod')
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(('DXVK_', 'FC_GRAPHICS', 'FC_FLIGHT_', 'FC_CODE_', 'FC_FILM', 'FC_DIRECT3D'))}
    env.update(FC_GRAPHICS_MOD=str(mod), FC_FAR='1', FC_SMOOTH='1', FC_RAY='off', FC_RT_PHASE='probe')
    env['FC_PLAYER_LOADOUT'] = args.profile or ''
    with tempfile.TemporaryDirectory(dir=local, prefix='opennv-round-trip-') as folder:
        for leg in ('flat-out', 'stereo', 'flat-in'):
            print('Round trip', leg, flush=True)
            env.update(FC_ROUND_TRIP=folder, FC_ROUND_LEG=leg, FC_TRAVERSAL_XR='1' if leg == 'stereo' else '0')
            subprocess.run([sys.executable, '-B', '-u', Path(__file__).with_name('private_run.py'),
                            'graphics_wire', '--target', 'ttw'], env=private_controls(env, leg), check=True)
    print('Round trip passed. Temporary saves removed.')


if __name__ == '__main__':
    main()
