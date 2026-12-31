"""Read native arrival cue metadata in the private Flat TTW profile.

Run with python -B capital_voices.py <OpenNV/local>. No extraction, game launch,
dialogue, script text, machine paths or filenames in the report. Exit 2 means
coverage is incomplete. Timings are source durations, never an instruction to
interrupt a native scene. Both the quest and the speaker still own playback.
"""
import io
import json
import math
import mmap
from pathlib import Path, PureWindowsPath
import re
import stat
import struct
import sys
import wave
import zlib


# The clinic is a separate timing control, never a substitute for Capital audio.
TOPICS = {
    "cg00dadspeech": ("CG00", "birth_father"),
    "cg00momspeech": ("CG00", "birth_mother"),
    "cg01dadspeech": ("CG01", "nursery_father"),
    "cg04amataspeech": ("CG04", "adult_wake"),
    "vcg01docfarewelltransition": ("VCG01", "clinic_control"),
}
QUESTS = {q for q, _ in TOPICS.values()}
ENTRY = {"CG00": 80, "CG01": 10, "CG04": 2, "VCG01": 115}
SPEAKERS = {
    "cg00dadref": "birth_father", "cg00momref": "birth_mother",
    "cg00doctorliref": "birth_clinician", "cg01dadref": "nursery_father",
    "cg04amataref": "adult_wake", "docmitchellref": "clinic_control",
}
CORE = ("falloutnv.esm", "fallout3.esm", "taleoftwowastelands.esm", "yupttw.esm")
U32 = struct.Struct("<I")


def require(ok):
    if not ok:
        raise ValueError("invalid private metadata")


def direct(path, directory=False):
    """Inspect each component before descending. Never follow profile junctions."""
    if str(path).startswith(("\\\\", "//")) or ".." in path.parts or path.drive and not path.root:
        raise ValueError("invalid private root")
    path = path.absolute()
    here = Path(path.anchor)
    for name in path.parts[1:]:
        win = PureWindowsPath(name)
        require(len(win.parts) == 1 and not win.drive and not win.root and
                ":" not in name and not win.is_reserved() and name == name.rstrip(" ."))
        here /= name
        try:
            st = here.lstat()
        except FileNotFoundError:
            return None
        if stat.S_ISLNK(st.st_mode) or getattr(st, "st_file_attributes", 0) & 0x400:
            return None
    require(here != Path(path.anchor))
    return here if (stat.S_ISDIR if directory else stat.S_ISREG)(st.st_mode) else None


def child(root, name, directory=False):
    require(name not in ("", ".", "..") and not any(c in name for c in "/\\:\0"))
    return direct(root / name, directory)


def profile(local):
    player = local / "route-2077/player"
    base = player / "profiles/Flat TTW"

    def lines(name):
        path = child(base, name + ".txt")
        require(path is not None)
        lines = path.read_text(encoding="utf-8-sig").splitlines()
        return [s.strip() for s in lines if s.strip() and not s.lstrip().startswith("#")]

    names = [s.lstrip("*") for s in lines("plugins")]
    plugins = [s.lower() for s in names]
    require(plugins and len(plugins) < 256 and len(plugins) == len(set(plugins)))
    require(all(s.endswith((".esm", ".esp")) for s in plugins))
    mods = [child(player / "mods", s[1:], True) for s in lines("modlist") if s.startswith("+")]
    mods.append(direct(local / "cast-runtime/local/flat-capture/game/Data", True))
    roots = [p for p in mods if p]

    def locate(name):
        for root in roots:
            if path := child(root, name):
                return path
        return None

    archives = [locate(s.lstrip("*")) for s in lines("archives") if s.lower().endswith(".bsa")]
    sources = [locate(name) for name in names]
    coverage = {
        "skipped_roots": mods.count(None), "missing_archives": archives.count(None),
        "missing_plugins": sources.count(None),
        "core_slots": {s: plugins.index(s) if s in plugins and sources[plugins.index(s)] else None
                       for s in CORE},
    }
    return plugins, roots, sources, archives, coverage


def u32(raw, at=0):
    return U32.unpack_from(raw, at)[0]


def inflate(raw):
    size = u32(raw)
    data = zlib.decompress(raw[4:])
    require(len(data) == size)
    return data


def fields(data):
    pos = 0
    extended = None
    while pos < len(data):
        tag, size = struct.unpack_from("<4sH", data, pos)
        pos += 6
        if tag == b"XXXX":
            require(extended is None and size == 4)
            extended = u32(data, pos)
        else:
            size = size if extended is None else extended
            extended = None
            require(pos + size <= len(data))
            yield tag, data[pos:pos + size]
        pos += size
    require(pos == len(data) and extended is None)


def records(blob, groups, at=0, end=None, topic=None):
    """Read only the groups relevant to speaker identity and admission gates."""
    end = len(blob) if end is None else end
    while at < end:
        require(at + 24 <= end)
        tag, size, flags, number = struct.unpack_from("<4sIII", blob, at)
        start = at + 24
        if tag == b"GRUP":
            at += size
            require(start <= at <= end)
            if number or blob[start - 16:start - 12] in groups:
                yield from records(blob, groups, start, at, flags if number == 7 else topic)
        else:
            at = start + size
            require(at <= end)
            if tag in groups or tag in (b"TES4", b"ACHR", b"INFO"):
                raw = blob[start:at]
                yield tag, number, flags, topic, inflate(raw) if flags & 0x40000 else raw


def text(raw):
    return raw.rstrip(b"\0").decode("latin1").lower()


def form(n):
    return f"{n:08X}" if n else None


class Catalog:
    def __init__(self):
        self.quests = {}
        self.voices = {}
        self.actors = {}
        self.refs = {}
        self.roles = {}
        self.topics = {}
        self.infos = {}

    def read(self, path, index, plugins, dialogue=False):
        groups = {b"DIAL"} if dialogue else {b"NPC_", b"VTYP", b"QUST", b"CELL", b"WRLD"}
        with path.open("rb") as file, mmap.mmap(file.fileno(), 0, access=mmap.ACCESS_READ) as blob:
            rows = records(blob, groups)
            first = next(rows)
            require(first[0] == b"TES4")
            slots = [plugins.index(text(v)) for k, v in fields(first[4]) if k == b"MAST"]
            require(all(i < index for i in slots))
            slots.append(index)

            def remap(n):
                return (slots[n >> 24] << 24) | (n & 0xFFFFFF) if n else 0

            maps = {b"QUST": self.quests, b"VTYP": self.voices, b"NPC_": self.actors,
                    b"ACHR": self.refs, b"DIAL": self.topics, b"INFO": self.infos}
            for tag, fid, flags, parent, raw in rows:
                if tag not in maps:
                    continue
                key = remap(fid)
                maps[tag].pop(key, None)
                if tag == b"ACHR":
                    self.roles.pop(key, None)
                if flags & 0x20:
                    continue
                parts = list(fields(raw))
                values = dict(parts)

                def ref(k):
                    return remap(u32(values[k])) if k in values else 0

                if tag == b"INFO":
                    topic = remap(parent)
                    quest = ref(b"QSTI")
                    name = self.quests.get(quest, ("",))[0]
                    anchor = TOPICS.get(self.topics.get(topic))
                    # Include non-eponymous birth/clinician lines and the first
                    # forcegreet, without indexing the subsequent adult menu.
                    if not anchor and name not in ("CG00", "CG01") and not (
                            name == "CG04" and self.topics.get(topic) == "greeting"):
                        continue
                    detail = analyse(parts, remap)
                    self.infos[key] = (index, topic, quest, ref(b"ANAM"), detail)
                elif tag == b"ACHR":
                    self.refs[key] = ref(b"NAME")
                    role = SPEAKERS.get(text(values.get(b"EDID", b"")))
                    if role:
                        self.roles[key] = role
                elif tag == b"NPC_":
                    traits = values.get(b"ACBS", b"")
                    require(len(traits) >= 24)
                    inherited = ref(b"TPLT") if traits[22] & 1 else 0
                    self.actors[key] = (ref(b"VTCK"), inherited or None)
                elif tag == b"QUST":
                    name = text(values.get(b"EDID", b"")).upper()
                    if name in QUESTS:
                        self.quests[key] = (name, sorted({struct.unpack_from("<h", v)[0]
                                                        for k, v in parts if k == b"INDX"}))
                else:
                    maps[tag][key] = text(values.get(b"EDID", b""))

    def speaker(self, explicit, gates):
        actors, voices = set(), set()
        if explicit:
            actors.add(explicit)
        for op, arg in gates:
            if op == 427:
                voices.add(arg)
            else:
                actors.add(self.refs.get(arg, 0) if op == 136 else arg)
        if len(actors) > 1:
            return None, None
        base = next(iter(actors), None)
        actor = base
        seen = set()
        while actor is not None:
            if actor not in self.actors or actor in seen:
                return base, None
            seen.add(actor)
            voice, actor = self.actors[actor]
            if actor is None:
                voices.add(voice)
        return base, next(iter(voices)) if len(voices) == 1 else None


def analyse(parts, remap):
    """A gate inventory, not a substitute for running the condition evaluator."""
    gates, stage, risks, responses = [], [], set(), []
    previous_or = False
    for k, v in parts:
        if k == b"TRDT":
            require(len(v) >= 13 and v[12] not in responses)
            responses.append(v[12])
            if len(v) >= 20 and u32(v, 16):
                risks.add("sound_override")
        elif k in (b"SCDA", b"SCTX") and v.strip(b"\x00 \t\r\n"):
            risks.add("result_script")
        elif k == b"DATA":
            require(len(v) >= 3)
            if v[2] & 4 or len(v) > 3 and v[3] & 1:
                risks.add("limited_history")
            if v[2] & 2:
                risks.add("random_selection")
        elif k == b"CTDA":
            require(len(v) >= 20)
            op = struct.unpack_from("<H", v, 8)[0]
            cmp = v[0] >> 5
            value = struct.unpack_from("<f", v, 4)[0]
            complex_gate = (previous_or or v[0] & 31 or cmp > 5 or not math.isfinite(value)
                            or len(v) >= 24 and u32(v, 20))
            previous_or = bool(v[0] & 1)
            if complex_gate:
                risks.add("compound_condition")
            elif op in (58, 59):
                condition = {"quest": form(remap(u32(v, 12))), "op": ("=", "!=", ">", ">=", "<", "<=")[cmp],
                             "value": value}
                if op == 59:
                    condition["done"] = u32(v, 16)
                stage.append(condition)
            elif op in (72, 136, 427) and (cmp, value) in ((0, 1), (1, 0)):
                gates.append((op, remap(u32(v, 12))))
            else:
                risks.add("other_condition")
    if not stage:
        risks.add("stage_unspecified")
    if len(responses) > 1:
        risks.add("multi_response")
    return gates, stage, risks, responses


def entry_risk(quest, name, conditions):
    """Negative evidence only. Conditions never prove a line will be chosen."""
    stage = ENTRY.get(name)
    if stage is None:
        return "unknown"
    for c in conditions:
        if c["quest"] != form(quest) or "done" in c:
            continue
        v = c["value"]
        allowed = {"=": stage == v, "!=": stage != v, ">": stage > v, ">=": stage >= v,
                   "<": stage < v, "<=": stage <= v}
        if not allowed[c["op"]]:
            return "blocked_by_stage"
    return "possible"


def duration(data):
    """One complete Vorbis logical stream or PCM WAVE. No external decoders."""
    try:
        if data.startswith(b"RIFF"):
            with wave.open(io.BytesIO(data), "rb") as audio:
                frames = audio.getnframes()
                require(frames and len(audio.readframes(frames)) ==
                        frames * audio.getnchannels() * audio.getsampwidth())
                return round(frames / audio.getframerate(), 3)
        pos, count, serial = 0, 0, None
        while pos < len(data):
            magic, version, flags, end, ident, seq, _, segments = struct.unpack_from("<4sBBQIIIB", data, pos)
            require(magic == b"OggS" and version == 0 and seq == count)
            start = pos + 27 + segments
            pos = start + sum(data[pos + 27:start])
            require(pos <= len(data))
            if not count:
                require(flags & 2 and pos >= start + 30 and data[start:start + 7] == b"\x01vorbis")
                serial = ident
                rate = u32(data, start + 12)
                require(rate)
            require(ident == serial)
            count += 1
            if flags & 4:
                require(pos == len(data) and count > 1 and 0 < end < 2**63)
                return round(end / rate, 3)
    except (EOFError, wave.Error, ValueError, struct.error, ZeroDivisionError):
        return None


def archive_entries(path, target_dirs):
    """Scan the named-file index only. Payloads are read after an exact match."""
    with path.open("rb") as file:
        magic, version, start, flags, folders, files, _, size, _ = struct.unpack("<4s8I", file.read(36))
        require(magic == b"BSA\0" and version == 104 and flags & 3 == 3)
        file.seek(start)
        counts = [struct.unpack("<QII", file.read(16))[1] for _ in range(folders)]
        require(sum(counts) == files)
        wanted = {}
        index = 0
        for count in counts:
            folder = text(file.read(file.read(1)[0])).replace("\\", "/")
            if folder in target_dirs:
                for i in range(count):
                    _, stored, offset = struct.unpack("<QII", file.read(16))
                    wanted[index + i] = (folder, (path, flags, stored, offset))
            else:
                file.seek(16 * count, 1)
            index += count
        if wanted:
            names = file.read(size).split(b"\0")
            # Some v104 name tables include trailing NUL padding.
            require(len(names) > files and not any(names[files:]) and all(names[:files]))
            for index, (folder, entry) in wanted.items():
                yield folder, text(names[index]), entry


def payload(entry):
    path, flags, stored, offset = entry
    if stored is None:
        return path.read_bytes()
    with path.open("rb") as file:
        file.seek(offset)
        data = file.read(stored & 0x3FFFFFFF)
        require(len(data) == stored & 0x3FFFFFFF)
    if flags & 0x100:
        data = data[1 + data[0]:]
    return inflate(data) if bool(flags & 4) != bool(stored & 0x40000000) else data


class Bank:
    # Match exactly the defining plugin, inherited voice, local INFO and TRDT number.
    suffix = re.compile(r".+_([0-9a-f]{8})_(\d+)\.(ogg|mp3|wav|lip)$")

    def __init__(self, wanted, roots, archives):
        self.candidates = {}
        self.conflicts = set()
        dirs = {k[0] for k in wanted}
        for folder in dirs:
            for root in roots:
                directory = direct(root / folder, True)
                if directory:
                    for item in directory.iterdir():
                        if path := child(directory, item.name):
                            self.add(folder, item.name.lower(), (path, 0, None, 0), wanted)
        for archive in archives:
            if archive and dirs:
                for folder, name, entry in archive_entries(archive, dirs):
                    self.add(folder, name, entry, wanted)

    def add(self, folder, name, entry, wanted):
        match = self.suffix.fullmatch(name)
        if match:
            key = folder, int(match[1], 16), int(match[2])
            if key in wanted:
                found = self.candidates.setdefault(key, {})
                if name in found and found[name][2] is not None:
                    self.conflicts.add(key)
                found.setdefault(name, entry)

    def response(self, folder, info, number):
        key = folder, info & 0xFFFFFF, number
        matches = self.candidates.get(key, {})
        files = [name for name in matches if not name.endswith(".lip")]
        result = {"response": number, "seconds": None, "lip": False}
        if not folder:
            result["status"] = "unknown_speaker"
        elif not files:
            result["status"] = "unavailable"
        elif len(files) != 1 or key in self.conflicts:
            result["status"] = "ambiguous"
        else:
            name = files[0]
            result["lip"] = name[:-4] + ".lip" in matches
            result["seconds"] = duration(payload(matches[name]))
            result["status"] = "timed" if result["seconds"] else "untimed"
        return result


def inspect_profile(local):
    plugins, roots, sources, archives, coverage = profile(Path(local))
    catalog = Catalog()
    for dialogue in (False, True):
        for index, path in enumerate(sources):
            if path:
                catalog.read(path, index, plugins, dialogue)
    topics = {form(i): TOPICS[name][1] for i, name in catalog.topics.items() if name in TOPICS}
    speakers = {}
    for ref, role in catalog.roles.items():
        base, voice = catalog.speaker(catalog.refs[ref], [])
        speakers.setdefault(role, []).append({"ref": form(ref), "base": form(base), "voice_type": form(voice)})
    pending, wanted = [], set()
    for info, (slot, topic, quest, speaker, details) in sorted(catalog.infos.items()):
        if topic not in catalog.topics:
            continue
        gates, stages, risks, numbers = details
        if not numbers:
            continue
        name, _ = catalog.quests.get(quest, ("unknown", []))
        role = topics.get(form(topic), name + "_other")
        base, voice = catalog.speaker(speaker, gates)
        if role == "CG00_other" and base and any(
                actor["base"] == form(base) for actor in speakers.get("birth_clinician", [])):
            role = "birth_clinician"
        if (not speaker and not gates and "compound_condition" not in risks
                and len(speakers.get(role, [])) == 1):
            # A named topic's actor is only a candidate without a positive gate.
            actor = speakers[role][0]
            if actor["base"]:
                base, voice = catalog.speaker(int(actor["base"], 16), [])
                risks.add("speaker_inferred")
        elif role in speakers and (voice or base) and all(
                a["base"] != form(base) if base else a["voice_type"] != form(voice) for a in speakers[role]):
            risks.add("speaker_mismatch")
            voice = None
        voice_name = catalog.voices.get(voice)
        folder = None
        if voice_name and re.fullmatch(r"[a-z0-9_ -]+", voice_name):
            folder = f"sound/voice/{plugins[info >> 24]}/{voice_name}"
            wanted.update((folder, info & 0xFFFFFF, number) for number in numbers)
        pending.append((info, folder, numbers, {
            "role": role, "quest": form(quest), "topic": form(topic), "info": form(info),
            "winning_slot": slot, "base": form(base), "voice_type": form(voice),
            "entry_stage": ENTRY.get(name), "overlap_at_entry": entry_risk(quest, name, stages),
            "conditions": stages, "risks": sorted(risks),
        }))
    bank = Bank(wanted, roots, archives)
    rows = []
    for info, folder, numbers, row in pending:
        row["responses"] = [bank.response(folder, info, n) for n in numbers]
        rows.append(row)
    timed = {row["role"] for row in rows if all(r["status"] == "timed" for r in row["responses"])
             and not {"speaker_inferred", "sound_override"}.intersection(row["risks"])}
    gaps = sorted({role for q, role in TOPICS.values() if q != "VCG01"} - timed)
    coverage["untimed_roles"] = gaps
    coverage["unresolved_speakers"] = sorted(role for role in SPEAKERS.values()
                                             if len(speakers.get(role, [])) != 1 or
                                             not speakers[role][0]["voice_type"])
    coverage["clinician_cue_confirmed"] = "birth_clinician" in timed
    coverage["untimed_responses"] = sum(r["status"] != "timed" for row in rows for r in row["responses"])
    complete = (all(i is not None for i in coverage["core_slots"].values()) and not gaps and
                coverage["clinician_cue_confirmed"] and
                not any(coverage[k] for k in ("missing_plugins", "missing_archives", "unresolved_speakers",
                                             "skipped_roots", "untimed_responses")))
    return {
        "coverage": coverage, "complete": complete, "game_playback": "not proven",
        "overlap": "Native scheduling unknown. Never sum alternatives or use a duration to advance a stage.",
        "quests": {name: {"form": form(n), "stages": stages}
                   for n, (name, stages) in catalog.quests.items()},
        "topics": topics, "speakers": speakers, "cues": rows,
    }


def main(args):
    if len(args) != 1:
        print("Usage: python -B capital_voices.py <OpenNV/local>")
        return 2
    try:
        report = inspect_profile(args[0])
    except (IndexError, KeyError, StopIteration, OSError, RecursionError,
            struct.error, ValueError, zlib.error):
        print(json.dumps({"complete": False, "error": "private inputs invalid or unavailable"}))
        return 2
    print(json.dumps(report, indent=2))
    return 0 if report["complete"] else 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
