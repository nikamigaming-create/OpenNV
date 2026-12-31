"""One MO2 profile. The presence of the virtual TTWVR plugin selects stereo."""
import hashlib
import json
import os
from pathlib import Path
import sys

FLAT = 'OpenNV/Graphics/d3d9.dll'
LAND = 'NVSE/Plugins/OpenNVSmoothLand.dll'
VR = 'NVSE/Plugins/TTWVR.dll'
LAUNCHERS = {'falloutnv.exe', 'nvse_loader.exe'}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def package(resolve):
    """Only opt in when this profile enables the combined mod."""
    selected = resolve(FLAT)
    if not selected:
        return None
    binary = Path(selected)
    plugin = resolve(LAND)
    if not binary.is_file() or not plugin or not Path(plugin).is_file():
        raise RuntimeError('Incomplete OpenNV graphics mod')
    plugin = Path(plugin)
    manifest = json.loads(binary.with_name('build.json').read_text(encoding='utf-8'))
    if not plugin.samefile(binary.parents[2] / LAND):
        raise RuntimeError('Another mod wins the shared Smooth Land plugin')
    if manifest != {FLAT: digest(binary), LAND: digest(plugin)}:
        raise RuntimeError('The OpenNV graphics pair does not match this build')
    stereo = resolve(VR)
    if stereo and not Path(stereo).is_file():
        raise RuntimeError('Missing TTWVR plugin')
    return binary, bool(stereo)


RAY_FILES = ('d3d9.dll', 'OpenNVRay.exe')


def lighting_files(folder):
    paths = [folder / name for name in RAY_FILES]
    if (folder.is_symlink() or any(file.is_symlink() or not file.is_file() for file in paths)
            or json.loads((folder / 'ray.json').read_text(encoding='utf-8')) != {p.name: digest(p) for p in paths}):
        raise RuntimeError('Experimental renderer and lighting worker do not match')
    return paths


class Launch:
    """Own only newly created links. The optional lighting pair is flat-only."""
    def __init__(self):
        self.links = []
        self.running = False

    def begin(self, game, resolve, lighting=None):
        if self.running:
            raise RuntimeError('An OpenNV game is still active')
        selection = package(resolve)
        if selection is None:
            return 'inactive'
        binary, stereo = selection
        if not (game / 'FalloutNV.exe').is_file():
            raise RuntimeError('Missing FalloutNV.exe')
        target = game / 'd3d9.dll'
        if os.path.lexists(target):
            raise RuntimeError('Existing game d3d9.dll left untouched. Resolve the conflict before launching.')
        if stereo:
            if lighting is not None:
                raise RuntimeError('Flat lighting cannot run in stereo')
            self.running = True
            return 'TTWVR'
        # The loader can import D3D9 before virtual game data is available.
        # link is exclusive, and requires the mod and the game on the same volume.
        files = lighting_files(lighting) if lighting is not None else [binary]
        try:
            for source in files:
                identity = source.stat()
                if not identity.st_ino or source.is_symlink():
                    raise RuntimeError('Cannot verify the identity of ' + source.name)
                target = game / source.name
                os.link(source, target)
                self.links.append((target, identity))
        except BaseException:
            self.finish()
            raise
        self.running = True
        return 'flat'

    def finish(self):
        changed = []
        while self.links:
            target, identity = self.links[-1]
            if os.path.lexists(target):
                if os.path.samestat(identity, target.lstat()):
                    target.unlink()
                else:
                    changed.append(target.name)
            self.links.pop()
        self.running = False
        if changed:
            raise RuntimeError('Staged files changed. Left untouched: ' + ', '.join(changed))


def createPlugin():
    import mobase

    class Graphics(mobase.IPlugin):
        def name(self):
            return 'OpenNV Graphics'

        def author(self):
            return 'OpenNV'

        def description(self):
            return 'Select OpenNV flat DXVK or TTWVR from the enabled mods in the current profile.'

        def version(self):
            return mobase.VersionInfo(1, 0, 0, 0)

        def settings(self):
            return []

        def init(self, organizer):
            self.organizer = organizer
            self.launch = Launch()
            self.app = None
            return organizer.onFinishedRun(self.finished) and organizer.onAboutToRun(self.starting)

        # MO2 exposes both one- and three-argument overloads to the same
        # interpreter. Either may be selected when binding a Python callable.
        def starting(self, application, working_directory=None, arguments=None):
            if Path(application).name.casefold() not in LAUNCHERS:
                return True
            try:
                game = Path(self.organizer.managedGame().gameDirectory().absolutePath())
                app = Path(application)
                if app.parent != Path('.') and app.parent.resolve() != game.resolve():
                    return True
                mode = self.launch.begin(game, self.organizer.resolvePath)
                if mode != 'inactive':
                    self.app = app
                    print('OpenNV Graphics selected', mode)
                return True
            except Exception as error:
                print('OpenNV Graphics stopped launch.', error, file=sys.stderr)
                return False

        def finished(self, application, result):
            if self.app != Path(application):
                return
            try:
                self.launch.finish()
                self.app = None
            except Exception as error:
                print('OpenNV Graphics could not release its link.', error, file=sys.stderr)

    return Graphics()
