"""Across America card print stock, menu overlay and the carried copy."""
from pathlib import Path
import struct

from PIL import Image

CARD = 0xA50
STOCK = 'mods/across-america/driver.png'
COLUMNS = (556, 704, 847, 991, 1134, 1277, 1422)
INK = '<red>24</red><green>51</green><blue>45</blue><systemcolor>0</systemcolor>'


def asset():
    # Use the same source when running the local builder or its clean mirror.
    for folder in Path(__file__).resolve().parents:
        source = folder / STOCK
        if source.is_file():
            return source
    raise FileNotFoundError(STOCK)


def dds(width, height, bgra):
    """One uncompressed A8R8G8B8 texture. The portrait plugin replaces GPU pixels only."""
    if len(bgra) != width * height * 4:
        raise ValueError('Wrong pixel count')
    header = struct.pack('<4s7I44x', b'DDS ', 124, 0x100F, height, width, width * 4, 0, 1)
    fmt = struct.pack('<2I4s5I', 32, 0x41, b'', 32, 0xff0000, 0xff00, 0xff, 0xff000000)
    return header + fmt + struct.pack('<5I', 0x1000, 0, 0, 0, 0) + bgra


def position(trait, value):
    # Work in the original 1536 x 1024 printing coordinates.
    return f'<{trait}><copy src="parent()" trait="width"/><mult>{value / 1536:.8f}</mult></{trait}>'


def panel():
    def text(name, x, y, font=2, value=''):
        return (f'    <text name="{name}"><depth>5</depth><font>{font}</font>'
                f'{position("x", x)}{position("y", y)}{INK}<string>{value}</string></text>\n')

    def image(name, filename, x, y, w, h, depth, alpha=255):
        return (f'    <image name="{name}"><filename>{filename}</filename><zoom>-1</zoom>'
                f'<depth>{depth}</depth><alpha>{alpha}</alpha><systemcolor>0</systemcolor>'
                '<red>255</red><green>255</green><blue>255</blue>'
                f'{position("x", x)}{position("y", y)}{position("width", w)}{position("height", h)}</image>\n')

    xml = """<rect name="FCVaultLicense">
    <locus>&true;</locus><depth>38</depth>
    <width><copy src="screen()" trait="width"/><mult>0.525</mult></width>
    <height><copy src="me()" trait="width"/><mult>0.66666667</mult></height>
    <x><copy src="screen()" trait="width"/><mult>0.023</mult></x>
    <y><copy src="screen()" trait="height"/><sub src="me()" trait="height"/><div>2</div></y>
"""
    xml += image('Paper', r'FCVault\license.dds', 0, 0, 1536, 1024, 1)
    xml += text('Pending', 100, 536, value='READING...')
    xml += image('Portrait', r'FCVault\license_photo.dds', 52, 327, 400, 500, 8, 0)
    xml += text('Driver', 515, 316)
    xml += text('Issue', 314, 882)
    for col, x in enumerate(COLUMNS):
        xml += text(f'Score{col}', x - 10, 781, value='5')
    return xml + '</rect>\n'


def make_art(out):
    textures = out / 'textures' / 'FCVault'
    prefabs = out / 'menus' / 'prefabs' / 'FCVault'
    for folder in (textures, prefabs):
        folder.mkdir(exist_ok=True, parents=True)
    with Image.open(asset()) as stock:
        if stock.size != (1536, 1024) or stock.mode != 'RGB':
            raise ValueError('Print stock must match the seven fixed columns')
        pixels = stock.convert('RGBA').tobytes('raw', 'BGRA')
    (textures / 'license.dds').write_bytes(dds(1536, 1024, pixels))
    (textures / 'license_photo.dds').write_bytes(dds(128, 160, bytes(128 * 160 * 4)))
    (prefabs / 'license.xml').write_text(panel(), encoding='ascii')


def inventory():
    """An Aid-tab reader, modeled on the existing reusable supply slip."""
    from wastes.crosscountry.records import rec, sub
    body = sub('EDID', 'FCLicense') + sub('OBND', bytes(12))
    body += sub('FULL', "Across America - Driver's License")
    body += sub('MODL', r'OpenNV\AcrossAmerica.nif')
    body += sub('ICON', r'Interface\Icons\PipboyImages\Items\items_note.dds')
    body += sub('ETYP', struct.pack('<i', -1)) + sub('DATA', struct.pack('<f', 0))
    body += sub('ENIT', struct.pack('<i4s3I', 0, b'\1\0\0\0', 0, 0, 0))
    body += sub('EFID', 0x14E) + sub('EFIT', struct.pack('<IIIIi', 0, 0, 0, 0, 0x10))
    return rec('ALCH', 0x01000000 | CARD, body, 0x400)  # quest item


def card_model():
    """Round-cornered laminate, raised print face and independent photo surface."""
    import build as b
    import numpy as np
    from io import BytesIO

    def panel(x0, y0, x1, y1, z, filename):
        p = np.array([(x0, y1), (x1, y1), (x1, y0), (x0, y0)], float)
        v = np.column_stack([p[:, 0] / 1536 * 22 - 11, (512 - p[:, 1]) / 1024 * 14.66, np.full(4, z)])
        return b.nif.Mesh(b.nif.Skin('textures\\FCVault\\' + filename + '.dds', b.art('flat_n')),
                          v, np.tile([0., 0., 1.], (4, 1)), np.array([[0., 1.], [1., 1.], [1., 0.], [0., 0.]]),
                          np.ones((4, 4)), np.array([[0, 1, 2], [0, 2, 3]]))

    # Outline in the XY plane, face up. Front edge emerges south toward the driver.
    radius = .78
    ring = []
    for corner, (x, y) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
        for angle in np.linspace(0, np.pi / 2, 6) + np.pi / 2 * corner:
            ring.append([x * (11 - radius) + radius * np.cos(angle),
                         y * (7.33 - radius) + radius * np.sin(angle)])
    sides = len(ring)
    vertices = np.array([(*p, z) for z in (-.225, .225) for p in ring])
    faces = []
    for a in range(sides):
        c = (a + 1) % sides
        faces.extend([(a, c, c + sides), (a, c + sides, a + sides)])
    for a in range(1, sides - 1):
        faces.extend([(0, a + 1, a), (sides, sides + a, sides + a + 1)])
    crease = vertices[np.array(faces)]
    normals = b.nif.unit(np.cross(crease[:, 1] - crease[:, 0], crease[:, 2] - crease[:, 0]))
    body = b.mesh(crease.reshape(-1, 3), normals.repeat(3, 0),
                  np.tile([.67, .46, .22], (len(faces) * 3, 1)),
                  np.arange(len(faces) * 3).reshape(-1, 3), shine=.3)
    stock = panel(0, 0, 1536, 1024, .24, 'IDPrint')
    stock.v = vertices[sides:].copy()
    stock.v[:, 2] = .24
    stock.uv = np.column_stack([stock.v[:, 0] / 22 + .5, .5 - stock.v[:, 1] / 14.66])
    stock.n = np.tile([0., 0., 1.], (sides, 1))
    stock.c = np.ones((sides, 4))
    stock.t = np.array([[0, k, k + 1] for k in range(1, sides - 1)])
    photo = panel(52, 327, 452, 827, .264, 'IDPhoto')
    raw = b.model('FCDriverCard', [b.Piece([body, stock, photo])], (vertices, np.array(faces)))
    doc, _ = b.nif.check(raw)
    shapes = {item.name: item for item in doc.roots[0].children}
    for k, name in enumerate((b'FCIDEdges', b'FCIDPrint', b'FCIDPhoto')):
        shapes[f'FCDriverCard:0:{k}'.encode()].name = name
    output = BytesIO()
    doc.write(output)
    return b.nif.check(output.getvalue())[1]


def physical(out, script):
    """Place a persistent, initially hidden card on the printer tray."""
    import build as b
    from wastes.crosscountry.records import rec, ref, sub

    (out / 'meshes' / b.FOLDER / 'AcrossAmerica.nif').write_bytes(card_model())
    files = out / 'textures' / 'FCVault'
    files.mkdir(exist_ok=True)
    (files / 'IDPrint.dds').hardlink_to(files / 'license.dds')
    (files / 'IDPhoto.dds').write_bytes(dds(128, 160, bytes((127, 159, 183, 255)) * 128 * 160))
    data = sub('EDID', 'FCPrintedLicense') + sub('OBND', struct.pack('<6h', -11, -8, -1, 11, 8, 1))
    data += sub('FULL', "Take driver's license") + sub('MODL', r'OpenNV\AcrossAmerica.nif')
    data += sub('SCRI', script)
    return (rec('ACTI', b.OWN | 0xA51, data),
            ref(b.OWN | 0xA52, b.OWN | 0xA51, (-322.5, -1656.5, 34.5),
                name='FCPrintedLicenseRef', persist=True, flags=0x800))
