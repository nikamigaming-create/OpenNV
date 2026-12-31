"""Run a bounded, private TTW comparison using the installed OpenNV integration tools."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys


HERE = Path(__file__).resolve().parent
LOCAL = Path('D:/code/OpenNV/local')
WIRE = HERE.parent / 'game-wire'
LANE = HERE.parent / 'bench/lane.sh'
DEFAULT = HERE.parents[2] / 'local/dxvk/current/mods/OpenNV Smooth Land'


def arguments(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('flat', 'stereo', 'switch', 'windows', 'reference', 'present', 'adapter'))
    parser.add_argument('--mod', type=Path, default=DEFAULT)
    parser.add_argument('--reference', type=Path, help='absolute path to an unmodified x86 DXVK d3d9.dll')
    parser.add_argument('--flights', type=int, choices=range(1, 6), default=3)
    parser.add_argument('--rate', type=int, default=90, help='flat DXVK limit, 0 for uncapped diagnostics')
    parser.add_argument('--trace', action='store_true', help='enable bounded clock correlation')
    parser.add_argument('--storage', action='store_true', help='include aggregate Windows disk reads and memory pressure')
    parser.add_argument('--wait-outside-lock', action='store_true', help='let workers use D3D9 during frame pacing')
    parser.add_argument('--stock-chunks', action='store_true', help='use upstream x86 texture backing sizes')
    parser.add_argument('--totals', action='store_true', help='matched process counters without renderer or engine spans')
    parser.add_argument('--stock-game', action='store_true', help='omit Smooth Land for a matched control')
    cell = parser.add_mutually_exclusive_group()
    cell.add_argument('--no-cell-index', action='store_true', help='leave every native cell lookup unchanged')
    cell.add_argument('--audit-cells', action='store_true', help='check installed tables with the C# plugin reader after exit')
    parser.add_argument('--ground', action='store_true', help='terrain following at 154 km/h')
    parser.add_argument('--walk', action='store_true', help='check grounded controls after each save or restore in switch')
    parser.add_argument('--large', action='store_true', help='verify 4224 MiB of synthetic managed texture data')
    parser.add_argument('--wrapped', action='store_true', help='exercise the private display path')
    parser.add_argument('--record-to', type=Path, help='only for the local, single-pass comparison video')
    parser.add_argument('--system-pair', action='store_true', help='Windows 9Ex control versus the direct combined mod, 60 Hz')
    parser.add_argument('--profile', choices=['OpenNV'], help='use this load order in a disposable profile')
    parser.add_argument('--headset-parts', type=Path, help='updated companion mod for both modes of the existing profile')
    args = parser.parse_args(argv)
    if args.walk and args.mode != 'switch':
        parser.error('Use --walk only with switch and its disposable characters')
    if args.system_pair and (args.mode not in ('windows', 'flat') or args.stock_game != (args.mode == 'windows')
            or not args.totals or args.rate != 60 or args.wrapped or args.wait_outside_lock or args.stock_chunks):
        parser.error('A system pair needs a Windows control or the direct combined mod at 60 FPS')
    if args.headset_parts and not args.profile:
        parser.error('The headset compatibility overlay requires --profile OpenNV')
    if args.record_to:
        capture = args.record_to.resolve(strict=True)
        if (capture.parent != LOCAL or not capture.name.startswith('opennv-comparison-')
                or args.mode not in (('windows', 'flat') if args.system_pair else ('reference', 'flat'))
                or args.stock_game != (args.mode != 'flat')
                or args.flights != 1 or args.rate != 60 or not args.totals or args.storage or args.wrapped
                or args.trace or args.profile or args.wait_outside_lock or args.stock_chunks):
            parser.error('Record through video.py with a fresh temporary folder and the matched 60 FPS controls')
    if args.large and args.mode != 'present':
        parser.error('Use --large only with the synthetic present test')
    if (args.mode == 'reference') != bool(args.reference):
        parser.error('reference requires --reference and is the only mode accepting it')
    if args.reference and not args.reference.is_absolute():
        parser.error('Provide an absolute reference DLL path')
    if args.mode in ('stereo', 'switch', 'present') and args.wrapped:
        parser.error('The flat wrapper cannot accompany TTWVR')
    if args.mode in ('switch', 'present') and (args.ground or args.trace):
        parser.error('This check runs separately from a flight')
    if args.totals and (args.trace or args.mode in ('switch', 'present') or args.wrapped):
        parser.error('Use --totals for a direct flight without --trace')
    if args.stock_game and not args.totals:
        parser.error('Use --totals for a matched --stock-game control')
    if args.wait_outside_lock and args.mode != 'flat':
        parser.error('--wait-outside-lock applies to our flat DXVK only')
    if args.stock_chunks and args.mode != 'flat':
        parser.error('--stock-chunks applies to our flat DXVK only')
    if args.profile and ((not args.totals and args.mode not in ('switch', 'flat', 'stereo')) or args.wrapped):
        parser.error('Use --profile with switch or a direct flight using the combined mod')
    if args.trace and args.mode == 'reference':
        parser.error('The unmodified reference DLL has no clock instrumentation')
    if args.storage and not (args.trace or args.totals):
        parser.error('--storage requires --trace or --totals')
    if (args.no_cell_index or args.audit_cells) and (not args.trace or args.mode not in ('flat', 'stereo')):
        parser.error('Cell lookup checks require a traced flat or stereo flight')
    if args.rate < 0:
        parser.error('The rate must be zero or positive')
    return args


def trial(args):
    env = {k: v for k, v in os.environ.items()
           if not k.upper().startswith(('FC_', 'DXVK_', 'OPENNV_WIRE'))}
    env.update(PYTHONDONTWRITEBYTECODE='1', PYTHONUTF8='1', FC_WIRE_LOCAL=str(LOCAL),
               FC_FAR='1', FC_SMOOTH='1', FC_RAY='off', FC_RT_PHASE='probe', FC_UNPACED='1')
    app = [Path(sys.executable), '-B', '-u']
    if args.mode == 'adapter':
        return [*app, HERE / 'adapter.py'], env, 1
    if args.headset_parts:
        env['FC_HEADSET_PARTS'] = str(args.headset_parts.resolve(strict=True))
    if args.mode == 'present':
        extra = ['--large'] if args.large else []
        dll = (args.mod / 'OpenNV/Graphics/d3d9.dll').resolve(strict=True)
        return [*app, HERE / 'test_present.py', dll, *extra], env, 2
    if args.mode == 'switch':
        loadout = ['--profile', args.profile] if args.profile else []
        if args.walk:
            env['FC_SWITCH_WALK'] = '1'
        return [*app, WIRE / 'round_trip.py', args.mod.resolve(strict=True), *loadout], env, 10
    env.update(FC_TRAVERSAL_XR=str(int(args.mode == 'stereo')), FC_QUICK=str(args.flights),
               FC_FINISH_ROUTE='1', FC_RESTORE='1', FC_FLIGHT_TRACE=str(int(args.trace)),
               FC_SMOOTH_MOD=str(args.mod.resolve(strict=True)))
    if args.ground:
        env['FC_LOW'] = '600'
    if args.storage:
        env['FC_HOST_STORAGE'] = '1'
    if args.totals:
        env['FC_ROUTE_TOTALS'] = '1'
    if args.system_pair:
        env['FC_SYSTEM_PAIR'] = '1'
        if args.mode == 'windows':
            # The private Windows projector supplies its own 60 Hz limit.
            # No custom renderer or DXVK configuration goes into this leg.
            del env['FC_UNPACED']
    if args.totals or args.trace:
        env['FC_ROUTE_CLOCK'] = '1'
    if args.record_to:
        env['FC_FILM'] = str(args.record_to.resolve(strict=True))
    if args.stock_game:
        env['FC_SMOOTH'] = '0'
    if args.no_cell_index:
        env['FC_SKIP_CELL_INDEX'] = '1'
    if args.audit_cells:
        env['FC_CELL_AUDIT'] = '1'
    if args.profile:
        env['FC_PLAYER_LOADOUT'] = args.profile
    # Windows D3D9 cannot initialize its ordinary adapter on the private
    # desktop. Both Windows legs use the same system 9Ex camera backend.
    if args.stock_game and args.mode == 'flat':
        env['FC_GRAPHICS'] = str((args.mod / 'OpenNV/Graphics/d3d9.dll').resolve(strict=True))
        env['FC_GRAPHICS_DIRECT'] = '1'
    elif args.mode in ('flat', 'stereo') and not args.wrapped and not args.stock_game:
        env['FC_GRAPHICS_MOD'] = str(args.mod.resolve(strict=True))
    elif args.mode == 'reference':
        env['FC_GRAPHICS'] = str(args.reference.resolve(strict=True))
        env['FC_GRAPHICS_DIRECT'] = str(int(not args.wrapped))
    elif args.mode == 'flat':
        env['FC_GRAPHICS'] = str((args.mod / 'OpenNV/Graphics/d3d9.dll').resolve(strict=True))
    if args.mode in ('flat', 'reference'):
        env['DXVK_CONFIG'] = f'd3d9.maxFrameRate = {args.rate}'
    if args.wait_outside_lock:
        env['DXVK_CONFIG'] += '; d3d9.openNvWaitOutsideLock = True'
    if args.stock_chunks:
        env['DXVK_CONFIG'] += '; d3d9.openNvTexturePacking = False'
    if args.mode == 'reference':
        # Upstream matches the retail installation path, absent in this slot.
        env['DXVK_CONFIG'] += '; d3d9.floatEmulation = Strict; d3d9.customVendorId = 1002'
    minutes = 6 + (args.flights * (42 if args.ground else 20) + 59) // 60
    if args.audit_cells:
        minutes += 2
    return [*app, WIRE / 'private_run.py', 'graphics_wire', '--target', 'ttw'], env, minutes


def main():
    args = arguments(sys.argv[1:])
    command, environment, minutes = trial(args)
    tool = LOCAL / 'cast-runtime/tools/OpenNV.FlatCapture/headless.py'

    def preflight(check):
        return json.loads(subprocess.check_output([sys.executable, '-B', tool, check],
                          cwd=tool.parents[2], env=environment, text=True, encoding='utf-8'))

    if preflight('status').get('state') != 'idle' or not preflight('doctor').get('ready'):
        raise RuntimeError('The private launcher is not ready')
    bash = Path(os.environ['ProgramFiles']) / 'Git/bin/bash.exe'
    result = subprocess.run([bash, LANE.as_posix(), '20', str(minutes),
                             *(Path(x).as_posix() if isinstance(x, Path) else x for x in command)],
                            cwd=HERE.parents[2], env=environment)
    return result.returncode


if __name__ == '__main__':
    sys.exit(main())
