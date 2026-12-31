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


class Launch:
    """Own at most one new directory entry, never an existing DLL."""
    def __init__(self):
        self.link = None
        self.running = False

    def begin(self, game, resolve):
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
            self.running = True
            return 'TTWVR'
        # The loader can import D3D9 before virtual game data is available.
        # link is exclusive, and requires the mod and the game on the same volume.
        identity = binary.stat()
        if not identity.st_ino or binary.is_symlink():
            raise RuntimeError('Cannot verify the identity of the flat graphics DLL')
        os.link(binary, target)
        self.link = target, identity
        self.running = True
        return 'flat'

    def finish(self):
        if self.link is None:
            self.running = False
            return
        target, identity = self.link
        if os.path.lexists(target):
            if not os.path.samestat(identity, target.lstat()):
                raise RuntimeError('The staged DLL changed. Leaving it untouched.')
            target.unlink()
        self.link = None
        self.running = False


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
