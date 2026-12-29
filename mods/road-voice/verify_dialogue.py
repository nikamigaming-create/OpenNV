"""Match one stock voice response against a private process mix.

The archive stays open only for a directory pass and one bounded Ogg read.
Pass the result directly to check_take.find_cues as one entry in its cues.
"""
import os
from pathlib import Path
import re
import stat
import struct
import subprocess

import numpy as np


_HEADER = struct.Struct("<4s8I")
_RECORD = struct.Struct("<QII")
_MASTERS = {
    "falloutnv.esm", "deadmoney.esm", "honesthearts.esm", "oldworldblues.esm",
    "lonesomeroad.esm", "gunrunnersarsenal.esm", "fallout3.esm", "anchorage.esm",
    "thepitt.esm", "brokensteel.esm", "pointlookout.esm", "zeta.esm",
    "taleoftwowastelands.esm",
}
_RATE = 44100
_MAX_SECONDS = 30


def _require(valid, reason):
    if not valid:
        raise ValueError(reason)


def _open(archive):
    path = Path(archive).absolute()
    _require(path.suffix.lower() == ".bsa" and ".." not in path.parts
             and not path.as_posix().startswith("//"), "Expected a local BSA")
    for part in (*reversed(path.parents), path):
        entry = part.lstat()
        _require(not stat.S_ISLNK(entry.st_mode)
                 and not getattr(entry, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT,
                 "Refusing a redirected archive")
    _require(stat.S_ISREG(entry.st_mode), "Expected an archive file")
    # Avoid buffering a neighbouring recording on the last directory read.
    return path.open("rb", buffering=0)


def _read(stream, size):
    data = stream.read(size)
    _require(len(data) == size, "Truncated archive")
    return data


def _recording(stream, speaker_folder, suffix):
    size = stream.seek(0, os.SEEK_END)
    stream.seek(0)
    header = _HEADER.unpack(_read(stream, _HEADER.size))
    magic, version, offset, flags, folders, files, paths_size, names_size, _ = header
    _require((magic, version, flags) == (b"BSA\0", 104, 3), "Expected a named, uncompressed v104 BSA")
    _require(_HEADER.size <= offset <= 4096 and 0 < folders <= files <= 500_000,
             "Invalid directory counts")
    names_start = offset + (folders + files) * _RECORD.size + folders + paths_size
    data_start = names_start + names_size
    _require(data_start <= 32 * 1024**2 and data_start < size, "Invalid directory extent")
    stream.seek(offset)
    table = list(_RECORD.iter_unpack(_read(stream, folders * _RECORD.size)))
    _require(sum(count for _, count, _ in table) == files, "Inconsistent file count")

    seen = set()
    entries = []
    selection = range(0)
    for _, count, at in table:
        # v104 folder offsets include the filename table, which is stored later.
        _require(count and at == stream.tell() + names_size and stream.tell() < names_start,
                 "Invalid folder offset")
        length = _read(stream, 1)[0]
        _require(stream.tell() + length + count * _RECORD.size <= names_start, "Invalid folder extent")
        raw = _read(stream, length)
        _require(raw.endswith(b"\0") and len(raw) > 1, "Invalid folder name")
        folder = raw[:-1].lower().replace(b"/", b"\\")
        valid = all(re.fullmatch(rb"[a-z0-9_][a-z0-9_. -]*", part) for part in folder.split(b"\\"))
        _require(folder not in seen and valid, "Invalid or duplicate folder")
        seen.add(folder)
        if folder == speaker_folder:
            selection = range(len(entries), len(entries) + count)
        records = _read(stream, count * _RECORD.size)
        for _, length, start in _RECORD.iter_unpack(records):
            _require(0 < length < 0x40000000 and data_start <= start <= size - length,
                     "Invalid or compressed file extent")
            entries.append((start, start + length))

    _require(stream.tell() == names_start, "Incorrect folder table length")
    previous = data_start
    for start, end in sorted(entries):
        _require(start >= previous, "Overlapping file extents")
        previous = end
    names = _read(stream, names_size).split(b"\0", files)
    _require(len(names) == files + 1 and not names[-1].strip(b"\0"), "Malformed filename table")
    matches = []
    for index in range(files):
        name = names[index].lower()
        _require(re.fullmatch(rb"[a-z0-9_][a-z0-9_. -]*", name), "Invalid member name")
        if index in selection and name.endswith(suffix):
            _require(re.fullmatch(rb"[a-z0-9_]+", name[:-len(suffix)]), "Invalid response name")
            matches.append(entries[index])
    _require(len(matches) == 1, "Expected exactly one matching response")
    start, end = matches[0]
    _require(end - start <= 8 * 1024**2, "Oversized response")
    stream.seek(start)
    return _read(stream, end - start)


def _decode(data):
    _require(data.startswith(b"OggS\0\2") and data[28:35] == b"\1vorbis", "Expected a Vorbis response")
    # Require one complete logical stream. A truncated Ogg can otherwise
    # produce a successful partial decode, even with strict decoder flags.
    pos = 0
    sequence = 0
    serial = data[14:18]
    while pos < len(data):
        page = data[pos:pos + 27]
        _require(len(page) == 27 and page[:5] == b"OggS\0" and page[14:18] == serial
                 and int.from_bytes(page[18:22], "little") == sequence, "Invalid Ogg page")
        sizes = data[pos + 27:pos + 27 + page[26]]
        pos += 27 + page[26] + sum(sizes)
        _require(pos <= len(data) and bool(page[5] & 4) == (pos == len(data)), "Incomplete response")
        sequence += 1
    rate = int.from_bytes(data[40:44], "little")
    frames = int.from_bytes(page[6:14], "little")
    _require(8000 <= rate <= 96000 and 0 < frames <= rate * _MAX_SECONDS, "Invalid response duration")

    command = ["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-protocol_whitelist", "pipe",
               "-f", "ogg", "-i", "pipe:0", "-map", "0:a:0", "-ac", "1", "-ar", str(_RATE),
               "-t", str(_MAX_SECONDS + 1), "-f", "f64le", "pipe:1"]
    env = os.environ.copy()
    env.pop("FFREPORT", None)
    decoded = subprocess.run(command, input=data, capture_output=True, timeout=15, env=env,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    _require(decoded.returncode == 0 and not decoded.stderr, "Could not decode the complete response")
    audio = np.frombuffer(decoded.stdout, dtype="<f8")
    _require(0 < len(audio) <= _RATE * _MAX_SECONDS and abs(len(audio) / _RATE - frames / rate) < .1
             and np.isfinite(audio).all() and np.ptp(audio) > 0, "Missing or invalid voice samples")
    return audio


def reference(archive: Path, speaker: str, info: int, number: int = 1,
              master: str = "falloutnv.esm") -> np.ndarray:
    """Return one 44.1 kHz mono float64 response in memory. INFO uses the archive's ID."""
    _require(isinstance(master, str) and master.isascii() and master.lower() in _MASTERS,
             "Expected a known voice master")
    _require(isinstance(speaker, str) and re.fullmatch(r"[a-zA-Z0-9_]+", speaker), "Invalid voice type")
    _require(type(info) is int and 0 < info <= 0xFFFFFFFF and type(number) is int and 1 <= number <= 255,
             "Invalid INFO or response number")
    folder = f"sound\\voice\\{master}\\{speaker}".lower().encode("ascii")
    suffix = f"_{info:08x}_{number}.ogg".encode("ascii")
    with _open(archive) as stream:
        data = _recording(stream, folder, suffix)
    return _decode(data)
