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
LANE = LOCAL / 'bench/lane.sh'
PLACE, LONGEST = '17', 9                    # in the line that both halves of the project share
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
    parser.add_argument('--gpu', action='store_true', help='sample the private process 3D utilization under WDDM')
    parser.add_argument('--wait-outside-lock', action='store_true', help='let workers use D3D9 during frame pacing')
    parser.add_argument('--stock-chunks', action='store_true', help='use upstream x86 texture backing sizes')
    parser.add_argument('--stock-buffers', action='store_true', help='keep the second copy of every model in the address space, as upstream does')
    parser.add_argument('--totals', action='store_true', help='matched process counters without renderer or engine spans')
    parser.add_argument('--stock-game', action='store_true', help='omit Smooth Land for a matched control')
    cell = parser.add_mutually_exclusive_group()
    cell.add_argument('--no-cell-index', action='store_true', help='leave every native cell lookup unchanged')
    cell.add_argument('--audit-cells', action='store_true', help='check installed tables with the C# plugin reader after exit')
    parser.add_argument('--ground', action='store_true', help='terrain following at 154 km/h')
    parser.add_argument('--uhd', action='store_true', help='measure native 3840 by 2160 without recording')
    parser.add_argument('--reel-to', type=Path, help=argparse.SUPPRESS)
    parser.add_argument('--look', choices=('profile', 'quality', 'performance'), help='apply the same picture preset as the flat player')
    parser.add_argument('--opening', action='store_true', help='check New and the first room in a disposable slot without the intro movie')
    parser.add_argument('--views', type=Path, help='inspect the two 4K views after a single round trip, in an empty private folder')
    parser.add_argument('--ray-queries', type=int, metavar='STRENGTH', help='measure experimental contact shading from 1 to 150 percent')
    parser.add_argument('--light', type=Path, help='fixed views with the game\'s own meshes traced, off and on, in an empty private folder')
    parser.add_argument('--light-plan', type=Path, help='which views, a JSON list. Default light_views.json')
    parser.add_argument('--light-steps', action='store_true', help='with --light: does the light stay on through real doors, both views, menus, a talk, aiming and a loaded save')
    parser.add_argument('--grass', action='store_true', help='with --light: does the grass flicker, standing and walking, with the light off and on')
    parser.add_argument('--player-copy', type=Path, help='with --light: look at the lands with the mods, the load order and a copy of the newest save of this installed playtest')
    parser.add_argument('--hall', type=Path, help='with --light: views of our own rooms, from this build of them')
    parser.add_argument('--light-films', action='store_true', help='the plan holds films, taken in the ordinary window size, or in stereo from the right eye of the simulated headset')
    parser.add_argument('--light-modes', type=int, nargs='+', choices=(-1, 0, 2, 3, 4, 5, 6), default=[-1, 2, 3, 4],
                        help='off, contact shade, shadows, their share alone, where rays and picture agree, shadows with bounced light, and its share')
    parser.add_argument('--cast-trial', choices=('markers', 'still', 'away'), help='look for the crash with added people: only markers, nobody walks, or all gone before the next place')
    parser.add_argument('--turns', action='store_true', help='one grounded flat course with the private mouse and movement bindings')
    parser.add_argument('--turn-cell', nargs=2, type=int, metavar=('X', 'Y'), help='start a turn test in this Mojave cell')
    parser.add_argument('--corner', nargs=6, type=int, action='append',
                        metavar=('X', 'Y', 'RADIUS', 'EAST', 'NORTH', 'DIRECTION'),
                        help='walk around a cell intersection, repeat, reload and repeat again')
    parser.add_argument('--scout', action='store_true', help='one feasibility lap, with recording off')
    parser.add_argument('--doors', metavar='WORLD', help='test native doors from a named exterior in both directions')
    parser.add_argument('--door-range', type=int, nargs=2, metavar=('FIRST', 'COUNT'), help='zero-based range of linked entrances')
    parser.add_argument('--one-way', type=int, nargs='+', default=[], metavar='DOOR', help='doors whose return is not asked for, because somebody stops the player inside')
    parser.add_argument('--why', type=Path, help='note where the long frames of a door stand, or every frame of a light view, in an empty private folder. Not a measured run')
    parser.add_argument('--walk', action='store_true', help='check grounded controls after each save or restore in switch')
    parser.add_argument('--large', action='store_true', help='verify 4224 MiB of synthetic managed texture data')
    parser.add_argument('--wrapped', action='store_true', help='exercise the private display path')
    parser.add_argument('--record-to', type=Path, help='only for the local, single-pass comparison video')
    parser.add_argument('--system-pair', action='store_true', help='Windows 9Ex control versus the direct combined mod, 60 Hz')
    parser.add_argument('--profile', choices=['OpenNV'], help='use this load order in a disposable profile')
    parser.add_argument('--ttw-only', action='store_true', help='retail New Vegas with TTW and its masters, without the hall or extra LOD')
    parser.add_argument('--headset-parts', type=Path, help='updated companion mod for both modes of the existing profile')
    parser.add_argument('--keep-places', action='store_true', help='places that were left stay loaded, as the game does by itself (bPreemptivelyUnloadCells=0)')
    args = parser.parse_args(argv)
    if args.uhd and (args.record_to or args.mode not in ('windows', 'flat', 'reference')):
        parser.error('Use --uhd for a flat timing run without capture')
    if args.hall and (not args.light or args.profile):
        parser.error('Our own rooms are not in the player profile, and only --light looks at them')
    if args.look and (not (args.uhd or args.light_films or args.mode == 'switch') or not args.profile):
        parser.error('Use --look with --uhd, --light-films or switch and a copy of the player profile')
    if args.ray_queries is not None and (args.mode != 'flat' or not 1 <= args.ray_queries <= 150
            or args.system_pair or args.wrapped or args.record_to or args.stock_game or args.opening
            or not (args.trace or args.totals)):
        parser.error('Use a direct ray-query build with --totals or --trace, separate from the Windows comparison')
    if args.light:
        views = args.light.resolve(strict=True)
        if (bool(args.ray_queries) != (args.mode == 'flat') or args.mode == 'stereo' and not args.light_films or args.uhd == args.light_films or not args.totals or args.doors or args.turns or args.corner
                or views.parent != LOCAL / 'dxvk' or not views.name.startswith('views-') or any(views.iterdir())):
            parser.error('Use --light flat with --ray-queries or in stereo with films, --totals and one of --uhd and --light-films, and an empty local dxvk/views-* folder')
    if args.player_copy and (not args.light or args.light_steps or args.grass or not args.headset_parts):
        parser.error('Use --player-copy with --light and --headset-parts, without the other steps')
    if (args.light_steps or args.grass or args.player_copy) and (not args.light or args.mode != 'flat' or not args.uhd or not args.profile):
        parser.error('Use --light-steps and --grass with --light, flat, at 4K and with a copy of the player profile')
    if args.opening and (not args.look or args.turns or args.corner or args.ground or args.doors
                         or args.mode not in ('windows', 'flat') or not args.totals or not args.headset_parts
                         or (args.mode == 'windows' and not args.system_pair)):
        parser.error('Check New with a flat 4K preset, the player load order, companion overlay and --totals')
    if args.door_range and not args.doors:
        parser.error('A door range requires an exterior')
    if args.doors:
        first, count = args.door_range or (0, 32)
        if (not args.doors.isidentifier() or first < 0 or not 1 <= count <= 32 or args.turns or args.corner
                or args.turn_cell or (not args.system_pair and not args.ray_queries) or args.gpu):
            parser.error('Use a Windows pair, one flat course, a world editor ID and at most 32 door links')
        args.turns = True
    if args.one_way and not args.doors or args.why and not (args.doors or args.light):
        parser.error('--one-way belongs to --doors, --why to --doors or --light')
    if args.why:
        notes = args.why.resolve(strict=True)
        if notes.parent != LOCAL / 'dxvk' or not notes.name.startswith('why-') or any(notes.iterdir()) or args.record_to:
            parser.error('Use an empty local dxvk/why-* folder without recording')
    if args.views:
        views = args.views.resolve(strict=True)
        if (not args.doors or not args.door_range or args.door_range[1] != 1 or not args.uhd or args.record_to
                or views.parent != LOCAL / 'dxvk' or not views.name.startswith('views-') or any(views.iterdir())):
            parser.error('Use an empty local dxvk/views-* directory for one private 4K doorway check')
    if args.ttw_only and (args.mode not in ('flat', 'windows', 'reference') or args.profile or args.headset_parts):
        parser.error('Use --ttw-only only on a flat, isolated profile')
    if args.scout and (not args.corner or args.record_to):
        parser.error('Scout a corner without recording')
    if args.corner:
        if args.turns or args.turn_cell or len(args.corner) > 5:
            parser.error('Use at most five separate corners without the short turn course')
        for x, y, radius, sx, sy, direction in args.corner:
            if (not -32768 < min(x, y) <= max(x, y) <= 32767 or not 300 <= radius <= 800
                    or any(abs(v) != 1 for v in (sx, sy, direction))):
                parser.error('Expected a grid intersection, radius 300 to 800 and three signs')
        args.turns = True
    if args.turn_cell and (not args.turns or any(not -32768 <= v <= 32767 for v in args.turn_cell)):
        parser.error('--turn-cell requires --turns and two signed 16-bit cell coordinates')
    if args.turns and (args.mode not in ('flat', 'reference', 'windows') or args.ground or args.flights != 1
            or not (args.totals or args.trace) or args.wrapped or args.rate != 60
            or (args.mode == 'windows' and not args.system_pair)):
        parser.error('Use --turns with one flat pass at 60 FPS and --totals or --trace')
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
    if args.reel_to:
        folder = args.reel_to.resolve(strict=True)
        if (folder.parent != LOCAL or not folder.name.startswith('opennv-reel-') or any(folder.iterdir())
                or not args.uhd or not args.look or not args.profile or not args.headset_parts
                or not args.totals or not args.turns or args.record_to or args.mode != 'flat'
                or args.stock_game or args.opening or args.scout or args.gpu or args.storage or args.views
                or args.doors and (not args.door_range or args.door_range[1] != 1)
                or args.corner and len(args.corner) > 2):
            parser.error('Use the bounded UHD recorder for one or two laps or one door with the player settings')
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
    if (args.stock_chunks or args.stock_buffers) and args.mode != 'flat':
        parser.error('--stock-chunks and --stock-buffers apply to our flat DXVK only')
    if args.profile and ((not args.totals and args.mode not in ('switch', 'flat', 'stereo')) or args.wrapped):
        parser.error('Use --profile with switch or a direct flight using the combined mod')
    if args.trace and args.mode == 'reference':
        parser.error('The unmodified reference DLL has no clock instrumentation')
    if args.storage and not (args.trace or args.totals):
        parser.error('--storage requires --trace or --totals')
    if args.gpu and (not (args.trace or args.totals) or args.record_to or args.turns and not args.corner
                     or args.mode not in ('windows', 'flat', 'reference')):
        parser.error('Use --gpu on a measured flat flight or crossing without recording')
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
    if args.ttw_only:
        env.update(FC_TTW_ONLY='1', FC_FAR='0')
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
        if args.look:
            env['FC_PLAYER_LOOK'] = args.look
        return [*app, WIRE / 'round_trip.py', args.mod.resolve(strict=True), *loadout], env, 10
    env.update(FC_TRAVERSAL_XR=str(int(args.mode == 'stereo')), FC_QUICK=str(args.flights),
               FC_FINISH_ROUTE='1', FC_RESTORE='1', FC_FLIGHT_TRACE=str(int(args.trace)),
               FC_SMOOTH_MOD=str(args.mod.resolve(strict=True)))
    if args.ground:
        env['FC_LOW'] = '600'
    if args.turns:
        env.update(FC_TURN_TEST='1', FC_PRIVATE_KEYS='activate')
        if args.doors:
            env.update(FC_DOOR_TEST='1', FC_DOOR_WORLD=args.doors, FC_DOOR_RANGE=json.dumps(args.door_range or [0, 32]),
                       FC_DOOR_ONE_WAY=json.dumps(sorted(args.one_way)))
            if args.why:
                env['FC_DOOR_WHY'] = str(args.why.resolve(strict=True))
        if args.corner:
            env.update(FC_CORNER_TEST='1', FC_CORNER_SITES=json.dumps(args.corner), FC_SCOUT=str(int(args.scout)))
        if args.turn_cell:
            env['FC_TURN_CELL'] = ' '.join(map(str, args.turn_cell))
    if args.storage:
        env['FC_HOST_STORAGE'] = '1'
    if args.gpu:
        env['FC_GPU_ENGINE'] = '1'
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
    if args.reel_to:
        env.update(FC_FILM=str(args.reel_to.resolve(strict=True)), FC_UHD_REEL='1')
    if args.stock_game:
        env['FC_SMOOTH'] = '0'
    if args.keep_places:
        env['FC_DROP_PLACES'] = '0'
    if args.no_cell_index:
        env['FC_SKIP_CELL_INDEX'] = '1'
    if args.audit_cells:
        env['FC_CELL_AUDIT'] = '1'
    if args.profile:
        env['FC_PLAYER_LOADOUT'] = args.profile
    if args.uhd:
        env['FC_UHD'] = '1'
    if args.views:
        env['FC_DOOR_VIEWS'] = str(args.views.resolve(strict=True))
    if args.look:
        env['FC_PLAYER_LOOK'] = args.look
    if args.opening:
        env.update(FC_PLAYER_OPENING='1', FC_TURN_TEST='1', FC_PRIVATE_KEYS='activate')
        if args.mode == 'flat':
            env['DXVK_HUD'] = 'fps,frametimes'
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
    if args.stock_buffers:
        env['DXVK_CONFIG'] += '; d3d9.openNvBufferFiles = False'
    if args.light:
        env['FC_LIGHT_VIEWS'] = str(args.light.resolve(strict=True))
        env['FC_LIGHT_FILMS'] = str(int(args.light_films))
        env.update(FC_LIGHT_MODES=' '.join(map(str, args.light_modes)), FC_CAST_TRIAL=args.cast_trial or '')
        if args.player_copy:
            env['FC_PLAYER_COPY'] = str(args.player_copy.resolve(strict=True))
        if args.light_steps or args.grass or args.player_copy:
            env.update(FC_LIGHT_STEPS='lands' if args.player_copy else 'grass' if args.grass else '1', FC_QUICK='1', FC_TURN_TEST='1', FC_PRIVATE_KEYS='activate')
        if args.why:
            env['FC_LIGHT_WHY'] = str(args.why.resolve(strict=True))
        env['FC_LIGHT_PLAN'] = str((args.light_plan or HERE / 'light_views.json').resolve(strict=True))
    if args.ray_queries is not None:
        env['FC_RAY_CHECK'] = '1'
        env['DXVK_CONFIG'] += ('; d3d9.openNvRayQueries = True; d3d9.openNvRayTiming = True'
                              f'; d3d9.openNvRayStrength = {args.ray_queries}')
    if args.light and args.mode == 'stereo':
        env['FC_RAY'] = 'on'                                 # its rays against ours
    if args.light and args.mode == 'flat':
        env['DXVK_CONFIG'] += '; d3d9.openNvRayView = 5'          # as the player's launcher starts it
    if args.mode == 'reference':
        # Upstream matches the retail installation path, absent in this slot.
        env['DXVK_CONFIG'] += '; d3d9.floatEmulation = Strict; d3d9.customVendorId = 1002'
    minutes = 6 + (args.flights * (42 if args.ground else 20) + 59) // 60
    if args.opening:
        minutes = 5
    if args.corner:
        minutes = 4 + len(args.corner) * (1 if args.scout else 2)
    if args.doors:
        minutes = min(18, 5 + ((args.door_range or (0, 32))[1] + 1)//2)
    if args.light:
        minutes = LONGEST
    if args.audit_cells:
        minutes += 2
    minutes = min(minutes, LONGEST)
    rooms = ['--hall', args.hall.resolve(strict=True)] if args.hall else []
    return [*app, WIRE / 'private_run.py', 'graphics_wire', '--target', 'ttw', *rooms], env, minutes


def preflight(environment):
    tool = LOCAL / 'cast-runtime/tools/OpenNV.FlatCapture/headless.py'

    def query(check):
        # doctor also exits 1 when something is missing. Read what it says instead of only that.
        said = subprocess.run([sys.executable, '-B', tool, check], cwd=tool.parents[2], env=environment,
                              capture_output=True, text=True, encoding='utf-8').stdout
        return json.loads(said)

    if query('status').get('state') != 'idle':
        raise RuntimeError('The private launcher is busy')
    absent = missing(query('doctor'))
    if absent:
        raise RuntimeError(f'The private launcher is not ready: {absent}')


def missing(report):
    """PowerShell 7 only serves the launcher's own start command, which these runs do not use. Everything else has to be there."""
    checks = report['checks']
    if len(checks) < 10:
        raise ValueError('Unexpected launcher report')
    return [name for name, found in checks.items() if not found and name != 'pwsh']


def main():
    args = arguments(sys.argv[1:])
    command, environment, minutes = trial(args)
    preflight(environment)
    bash = Path(os.environ['ProgramFiles']) / 'Git/bin/bash.exe'
    result = subprocess.run([bash, LANE.as_posix(), PLACE, str(minutes),
                             *(Path(x).as_posix() if isinstance(x, Path) else x for x in command)],
                            cwd=HERE.parents[2], env=environment)
    return result.returncode


if __name__ == '__main__':
    sys.exit(main())
