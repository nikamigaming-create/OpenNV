"""Read-only Fallout/TTW NIF and BSA inputs for private Wastes renders."""
from __future__ import annotations
import argparse, hashlib, io, json, struct, time, zlib
from pathlib import Path, PureWindowsPath
if not __package__:
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from worlds import home

DEFAULT_MODS = home.place("organizer") / "mods"
TTW = "Tale of Two Wastelands 3.4"
CAR_INSTALL = "Uhmatt Drivable Cars 8b"
ROADSTER = r"Meshes\Creatures\MkTRoadster\Roadster.nif"
EXPECTED_CAR = "5e18254addd710b15ce17f52d781730f3df04f701a6e185e7d1b52286c6b8d9a"
ARCHIVES = ("Fallout", "Fallout3", "TaleOfTwoWastelands")
ARCH_TYPES = ("Meshes", "Main", "Textures", "Textures2")
OUTPUT = home.WORK / "cinematic/crossing_inputs"


def norm(path):
    return str(PureWindowsPath(path)).replace("\\", "/").lower()


def sha(bytes_):
    return hashlib.sha256(bytes_).hexdigest()


class BSA:
    def __init__(self, path):
        self.path = path
        self.index = {}
        with path.open("rb") as f:
            signature, version, offset, self.flags, folder_count, file_count, _, names_size, _ = struct.unpack("<4s8I", f.read(36))
            if signature != b"BSA\0" or version != 104 or self.flags & 3 != 3:
                raise ValueError(f"Unsupported BSA: {path.name} ({version})")
            f.seek(offset)
            folders = [struct.unpack("<QII", f.read(16))[1] for _ in range(folder_count)]
            items = []
            for count in folders:
                length = int.from_bytes(f.read(1), "little")
                folder = f.read(length).rstrip(b"\0").decode("cp1252")
                for _ in range(count):
                    _, size, at = struct.unpack("<QII", f.read(16))
                    items.append((folder, size, at))
            names = f.read(names_size).rstrip(b"\0").split(b"\0")
            if len(names) != file_count or len(items) != file_count:
                raise ValueError(f"Bad BSA filename index: {path.name}")
            for (folder, size, at), name in zip(items, names):
                self.index[norm(folder + "/" + name.decode("cp1252"))] = (size, at)
    def read(self, name):
        size, at = self.index[norm(name)]
        with self.path.open("rb") as f:
            f.seek(at)
            payload = f.read(size & 0x3fffffff)
        if self.flags & 0x100:
            payload = payload[1 + payload[0]:]
        if bool(self.flags & 4) != bool(size & 0x40000000):
            expected = struct.unpack("<I", payload[:4])[0]
            payload = zlib.decompress(payload[4:])
            if len(payload) != expected:
                raise ValueError(f"Bad decompressed size: {name}")
        return payload


class Library:
    def __init__(self, mods):
        self.mods = mods
        self.car = mods / CAR_INSTALL
        self.archives = {}
    def get(self, title, kind):
        key = (title, kind)
        if key not in self.archives:
            bsa = self.mods / TTW / (title + " - " + kind + ".bsa")
            self.archives[key] = BSA(bsa) if bsa.is_file() else None
        return self.archives[key]
    def read(self, title, path, *, fallback=False):
        if title == "roadster":
            loose = self.car.joinpath(*PureWindowsPath(path).parts)
            if loose.is_file():
                return loose.read_bytes(), f"{CAR_INSTALL}/{norm(path)}"
        if title == "roadster":
            order = ("Fallout3", "Fallout", "TaleOfTwoWastelands")
        else:
            order = (title, "TaleOfTwoWastelands") + tuple(x for x in ARCHIVES[:2] if x != title) if fallback else (title,)
        for prefix in order:
            for kind in (("Meshes", "Main") if norm(path).startswith("meshes") else ("Textures", "Textures2", "Main")):
                bsa = self.get(prefix, kind)
                if bsa is not None and norm(path) in bsa.index:
                    return bsa.read(path), f"{bsa.path.name}/{norm(path)}"
        raise FileNotFoundError(f"{title}: {path}")
    def list(self, title, query):
        from re import compile, IGNORECASE
        regex = compile(query, IGNORECASE)
        for kind in ("Meshes", "Main"):
            bsa = self.get(title, kind)
            if bsa:
                yield from (name for name in bsa.index if regex.search(name))


def material(library, region, textures, output, filelog):
    from PIL import Image
    result = []
    for role, path in zip(("base", "normal", "glow"), textures):
        if not path:
            result.append(None)
            continue
        key = (region, norm(path))
        if key in filelog:
            result.append(filelog[key]["converted"])
            continue
        try:
            contents, origin = library.read(region, path, fallback=True)
        except FileNotFoundError:
            result.append(None)
            filelog[key] = {"converted": None, "missing": True}
            continue
        sig = sha(contents)
        rel = f"textures/{sig[:18]}.png"
        if not (output / rel).exists():
            with Image.open(io.BytesIO(contents)) as original:
                image = original.convert("RGBA")
                image.thumbnail((2048, 2048), Image.Resampling.LANCZOS)
                image.save(output / rel)
        filelog[key] = {"converted": rel, "source": origin, "sha256": sig, "role": role}
        result.append(rel)
    return result


def convert(payload, library, region, output, filelog):
    time.clock = time.perf_counter
    from pyffi.formats.nif import NifFormat
    format_ = NifFormat.Data()
    format_.read(io.BytesIO(payload))
    pieces, wheels = [], {}
    def walk(node, matrix=None, bone=None):
        if isinstance(node, NifFormat.NiAVObject):
            transform = node.get_transform()
            matrix = transform if matrix is None else transform * matrix
        name = getattr(node, "name", b"").decode(errors="replace")
        if name.startswith("Bip01") and "Spine" not in name:
            wheels[name] = list(node.translation.as_tuple())
        if isinstance(node, NifFormat.NiGeometry) and node.data:
            geometry = node.data
            ps = list(geometry.get_triangles())
            if not ps:
                return
            vs = [list((v * matrix).as_tuple()) for v in geometry.vertices]
            uvs = None
            if geometry.uv_sets:
                uvs = [[uv.u, 1.0 - uv.v] for uv in geometry.uv_sets[0]]
            textures = []
            for prop in node.properties:
                if isinstance(prop, NifFormat.BSShaderPPLightingProperty) and prop.texture_set:
                    textures = [v.decode(errors="replace") for v in list(prop.texture_set.textures)[:3]]
                    break
                if isinstance(prop, NifFormat.NiTexturingProperty) and prop.has_base_texture and prop.base_texture.source:
                    textures = [prop.base_texture.source.file_name.decode(errors="replace")]
            if node.skin_instance and len(node.skin_instance.bones) == 1:
                bone = node.skin_instance.bones[0].name.decode(errors="replace")
            else:
                bone = None
            if region != "roadster" and not uvs:
                return
            alpha = any(isinstance(prop, NifFormat.NiAlphaProperty) for prop in node.properties)
            skin = None
            pivots = None
            if node.skin_instance and node.skin_instance.data and getattr(node.skin_instance.data, "has_vertex_weights", False):
                skin = [[] for unused in vs]
                pivots = {}
                for skel, weights in zip(node.skin_instance.bones, node.skin_instance.data.bone_list):
                    bname = skel.name.decode(errors="replace")
                    pivots[bname] = list(skel.get_transform().get_translation().as_tuple())
                    for vw in weights.vertex_weights:
                        skin[vw.index].append((bname, vw.weight))
            pieces.append({"name": name, "bone": bone, "skin": skin, "pivots": pivots, "vertices": vs, "faces": ps, "uv": uvs,
                           "materials": material(library, region, textures, output, filelog),
                           "alpha": alpha})
        for child in getattr(node, "children", []):
            if child:
                walk(child, matrix)
    for n in format_.roots:
        walk(n)
    if not pieces:
        raise ValueError("No visible NIF pieces")
    return {"pieces": pieces, "wheels": wheels, "nif_version": [format_.version, format_.user_version, format_.user_version_2]}


# Keep individually authored NIF names (no wildcard extraction). Region at left is ownership/source, not style.
ASSETS = {
    "goodsprings": ("Fallout", "meshes/clutter/signnv/nv_signgoodsprings.nif"),
    "primm": ("Fallout", "meshes/clutter/signnv/nv_highwaysignprimm.nif"),
    "i15": ("Fallout", "meshes/clutter/signnv/nvhighwaysigns/nvsignhighwayi15_01.nif"),
    "gasstop": ("Fallout", "meshes/scol/scolgsgasstation.nif"),
    "canyon_a": ("Fallout", "meshes/landscape/nv_rocks/nvn_rockcanyon09.nif"),
    "canyon_b": ("Fallout", "meshes/landscape/nv_rocks/nvn_rockcanyon05.nif"),
    "rubble_west": ("Fallout", "meshes/landscape/nv_rocks/nvn_rockcanyonrubblepile03.nif"),
    "agave": ("Fallout", "meshes/trees/nevada_agave/nv_nevadaagave01.nif"),
    "springvale": ("Fallout3", "meshes/architecture/urban/signage/signspringvaleelementary.nif"),
    "dc_house": ("Fallout3", "meshes/architecture/suburban/suburbanhouse01.nif"),
    "dc_brick": ("Fallout3", "meshes/architecture/urban/buildingscomplete/bldcapitolpost01.nif"),
    "dc_gnr": ("Fallout3", "meshes/architecture/urban/buildingscomplete/gnrbuilding01dupont.nif"),
    "dc_chunk": ("Fallout3", "meshes/architecture/urban/rubblepiles/rubbldchunk01.nif"),
    "dc_rubble": ("Fallout3", "meshes/architecture/urban/rubblepiles/rubblepile01b.nif"),
    "dc_capitol": ("Fallout3", "meshes/architecture/wasteland/wastelandcapitolbuilding01.nif"),
    "dc_monument": ("Fallout3", "meshes/architecture/washingtonmonument/washmonumentexterior01.nif"),
    "dc_row": ("Fallout3", "meshes/architecture/urban/buildingscomplete/classicbldcmall01.nif"),
    "dc_center": ("Fallout3", "meshes/architecture/urban/buildingscomplete/classicbldcoval01.nif"),
    "dc_angles": ("Fallout3", "meshes/architecture/urban/buildingscomplete/blddupontangled02.nif"),
    "dc_ruin": ("Fallout3", "meshes/architecture/urban/buildingscomplete/bldfuturedcworld16.nif"),
    "crew_m": ("Fallout", "meshes/armor/wastelandsettler02/m/outfit.nif"),
    "crew_m_l": ("Fallout", "meshes/armor/wastelandsettler02/m/glovel.nif"),
    "crew_m_r": ("Fallout", "meshes/armor/wastelandsettler02/m/glover.nif"),
    "crew_f": ("Fallout", "meshes/armor/wastelandsettler02/f/outfit.nif"),
    "crew_f_l": ("Fallout", "meshes/armor/wastelandsettler02/f/leftglove.nif"),
    "crew_f_r": ("Fallout", "meshes/armor/wastelandsettler02/f/rightglove.nif"),
    "crew_mask": ("Fallout", "meshes/armor/raiderarmor04/hatm.nif"),
    "crew_wrap": ("Fallout", "meshes/armor/headgear/headwrap/headwrap01.nif"),
    "crew_breath": ("Fallout", "meshes/armor/headgear/nvrebreather/nvrebreather.nif"),
    "crew_head_m": ("Fallout", "meshes/characters/head/headhuman.nif"),
    "crew_head_f": ("Fallout", "meshes/characters/head/headfemale.nif"),
    "parked_coupe": ("roadster", r"Meshes\Creatures\UmCorvegaCoupeB\UmCorvega.nif"),
    "flatbed": ("roadster", r"Meshes\Creatures\UmArmyTruckNEW\FlatbedOlive.nif"),
}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--mods", type=Path, default=DEFAULT_MODS)
    p.add_argument("--output", type=Path, default=OUTPUT)
    p.add_argument("--list", metavar=("TITLE", "RE"), nargs=2)
    p.add_argument("--car-only", action="store_true")
    p.add_argument("--refresh", nargs="+", choices=sorted(ASSETS),help="Rebuild selected local assets and update their provenance")
    opts = p.parse_args()
    assets = Library(opts.mods)
    if opts.list:
        print("\n".join(assets.list(*opts.list)))
        return
    opts.output.mkdir(parents=True, exist_ok=True)
    (opts.output / "textures").mkdir(exist_ok=True)
    raw, source = assets.read("roadster", ROADSTER)
    if sha(raw) != EXPECTED_CAR:
        raise ValueError("Roadster install differs from the measured source; re-audit the wheel rig")
    specs = {"roadster": ("roadster", ROADSTER)}
    if not opts.car_only:
        specs.update(ASSETS)
    filelog, proof, previous_textures = {}, {}, {}
    manifest=opts.output / "provenance.json"
    if opts.refresh:
        previous=json.loads(manifest.read_text(encoding="utf-8"))
        proof=previous["meshes"]
        previous_textures=previous["textures"]
        specs={key:specs[key] for key in opts.refresh}
    for id_, (region, path) in specs.items():
        payload, origin = assets.read(region, path)
        model = convert(payload, assets, region, opts.output, filelog)
        (opts.output / (id_ + ".json")).write_text(json.dumps(model, separators=(",", ":")), encoding="utf-8")
        proof[id_] = {"source": origin, "sha256": sha(payload), "group_count": len(model["pieces"]),
                      "triangles": sum(len(p["faces"]) for p in model["pieces"]), "wheel_centers": model["wheels"]}
        print(id_, proof[id_]["source"],proof[id_]["triangles"],flush=True)
    textures={**previous_textures,**{f"{k[0]}:{k[1]}":v for k,v in filelog.items()}}
    (opts.output / "provenance.json").write_text(json.dumps({"meshes": proof, "textures": textures}, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
