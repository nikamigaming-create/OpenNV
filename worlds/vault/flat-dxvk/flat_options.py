"""Use the same renderer settings in the player's slot and the private benchmarks."""
from configparser import ConfigParser
from dataclasses import dataclass, replace
from pathlib import Path
import re


SIZES = {'2160p': (3840, 2160), '1440p': (2560, 1440), '1080p': (1920, 1080)}
LOOKS = ('profile', 'quality', 'performance')


def wishes(look, light=0):
    if look not in LOOKS:
        raise ValueError(f'Unknown picture preset {look}')
    common = (('iPresentInterval', 0), ('uGridsToLoad', 5), ('uExterior Cell Buffer', 36))
    if look == 'profile':
        return common
    high = look == 'quality'
    # With traced light everybody throws real shadows. The game's own would lie beside them.
    own = 0 if light else 5 if high else 2
    # The game sows one tuft on each square of this size. Its own 80 leaves much of the ground bare.
    tufts = 50 if high else 80
    return (*common, ('iMinGrassSize', tufts), ('iMultiSample', 0), ('bTransparencyMultisampling', 0), ('iTexMipMapSkip', 0),
            ('bDoHighDynamicRange', 1), ('bUseBlurShader', 0), ('iMaxAnisotropy', 16),
            ('iShadowMapResolution', 2048 if high else 1024), ('iShadowFilter', 2),
            ('bDrawShadows', int(not light)), ('iActorShadowCountInt', own),
            ('iActorShadowCountExt', own), ('bUseWaterShader', 1),
            ('bUseWaterReflections', int(high)), ('bUseWaterRefractions', 1),
            ('bUseWaterDepth', int(high)), ('bUseWaterHiRes', int(high)),
            ('bUseWaterDisplacements', int(high)))


def edit(text, settings):
    # Preserve order, comments, unknown sections and game-specific duplicate keys.
    for key, value in settings:
        text = re.sub(rf'(?im)^({re.escape(key)}[ \t]*=)[^\r\n]*',
                      lambda m: m[1] + str(value), text)
    return text


@dataclass(frozen=True)
class Options:
    resolution: str
    look: str
    fullscreen: bool
    fps: int
    hud: bool
    vsync: bool
    light: int = 0

    @classmethod
    def load(cls, path: Path):
        config = ConfigParser(interpolation=None)
        config.read_string(path.read_text(encoding='utf-8-sig'))
        keys = {'resolution', 'look', 'fullscreen', 'fps', 'hud', 'vsync'}
        if (config.sections() != ['Flat'] or config.defaults()
                or set(config['Flat']) - {'light'} != keys):
            raise ValueError('Check the [Flat] settings in Flat.ini')
        v = config['Flat']
        item = cls(v['resolution'].lower(), v['look'].lower(), v.getboolean('fullscreen'),
                   v.getint('fps'), v.getboolean('hud'), v.getboolean('vsync'), v.getint('light', 0))
        if item.resolution not in SIZES or item.look not in LOOKS or not 30 <= item.fps <= 60:
            raise ValueError('Use a listed resolution, picture preset and a cap between 30 and 60')
        return item.with_light(item.light)

    def with_light(self, strength):
        if not 0 <= strength <= 150 or (strength and self.look == 'profile'):
            raise ValueError('Light accepts 0 to 150. Choose quality or performance for traced light.')
        return replace(self, light=strength)

    def display(self):
        width, height = SIZES[self.resolution]
        return (*wishes(self.look, self.light), ('iSize W', width), ('iSize H', height),
                ('bFull Screen', int(self.fullscreen)), ('iPresentInterval', int(self.vsync)),
                ('SLocalSavePath', '__MO_Saves\\'), ('bAlwaysActive', 0),
                ('bBackground Keyboard', 0), ('bBackground Mouse', 0))

    def renderer(self):
        config = f'd3d9.maxFrameRate = {self.fps}'
        if self.light:
            # View 5 in rays/exchange.hpp: shadows, room lamps and bounced light.
            config += f'; d3d9.openNvRayQueries = True; d3d9.openNvRayView = 5; d3d9.openNvRayStrength = {self.light}'
        return {'DXVK_CONFIG': config, 'DXVK_HUD': 'fps,frametimes' if self.hud else '0'}
