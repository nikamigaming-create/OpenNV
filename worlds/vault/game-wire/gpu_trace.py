"""Sample only the private game's WDDM 3D engines, with recording disabled."""
from contextlib import contextmanager
import ctypes as c
from dataclasses import dataclass
import math
import threading
import time

from storage_trace import check


@dataclass(frozen=True)
class Sample:
    start: float
    end: float
    engines: dict


class Formatted(c.Structure):
    _fields_ = [('status', c.c_uint32), ('percent', c.c_double)]


class Item(c.Structure):
    _fields_ = [('name', c.c_wchar_p), ('value', Formatted)]


def select(samples, start, end):
    # PDH samples describe intervals. Exclude both partial intervals and report
    # their size. Never translate these engine percentages into per-frame times.
    rows = [r for r in samples if r.start >= start and r.end <= end]
    if (len(rows) < 4 or rows[0].start - start > .5 or end - rows[-1].end > .5
            or any(b.start != a.end for a, b in zip(rows, rows[1:]))):
        raise ValueError('Incomplete 3D engine sampling')
    busy, elapsed = [], rows[-1].end - rows[0].start
    for row in rows:
        if (not 0 < row.end - row.start <= .5 or not row.engines
                or any(not math.isfinite(v) or not 0 <= v <= 100 for v in row.engines.values())):
            raise ValueError('Missing or invalid 3D engine')
        busy.append(max(row.engines.values()))
    weighted = sum((r.end - r.start) * v for r, v in zip(rows, busy, strict=True)) / elapsed
    return dict(samples=len(busy), engines=len(set().union(*(r.engines for r in rows))),
                mean_pct=round(weighted, 2), p95_pct=round(sorted(busy)[math.ceil(.95 * len(busy))-1], 2),
                peak_pct=round(max(busy), 2), covered_pct=round(100 * elapsed / (end-start), 1),
                max_period_ms=round(1000 * max(r.end - r.start for r in rows), 1))


def engines(pdh, handle, pid):
    size, count = c.c_uint32(), c.c_uint32()
    for _ in range(4):
        result = pdh.PdhGetFormattedCounterArrayW(handle, 0x200, c.byref(size), c.byref(count), None)
        if result & 0xffffffff != 0x800007d2:  # PDH_MORE_DATA
            check(result)
        data = c.create_string_buffer(size.value)
        result = pdh.PdhGetFormattedCounterArrayW(handle, 0x200, c.byref(size), c.byref(count), data)
        if result & 0xffffffff == 0x800007d2:
            continue  # The set of engines can change between these calls.
        check(result)
        if count.value * c.sizeof(Item) > len(data):
            raise ValueError('Truncated GPU counter array')
        values = {}
        for item in (Item * count.value).from_buffer(data):
            name = item.name.lower()
            if name.startswith(f'pid_{pid}_') and name.endswith('_engtype_3d'):
                if name in values or item.value.status not in (0, 1):
                    raise ValueError('Invalid WDDM sample')
                values[name] = item.value.percent
        return values
    raise RuntimeError('Unstable GPU counters')


@contextmanager
def collect(pid, enabled):
    if not enabled:
        yield None
        return
    if int(pid) <= 0:
        raise ValueError('Need a live private process')
    pdh, query, handle = c.windll.pdh, c.c_void_p(), c.c_void_p()
    check(pdh.PdhOpenQueryW(None, 0, c.byref(query)))
    rows, errors, stop = [], [], threading.Event()

    def poll(previous):
        try:
            while not stop.wait(.1):
                check(pdh.PdhCollectQueryData(query))
                now = time.perf_counter()
                rows.append(Sample(previous, now, engines(pdh, handle, int(pid))))
                previous = now
        except Exception as error:
            errors.append(error)

    try:
        check(pdh.PdhAddEnglishCounterW(query, r'\GPU Engine(*)\Utilization Percentage', 0, c.byref(handle)))
        check(pdh.PdhCollectQueryData(query))
        thread = threading.Thread(target=poll, args=(time.perf_counter(),))
        thread.start()
        try:
            yield rows
        finally:
            stop.set()
            thread.join()
        if errors:
            raise errors[0]
    finally:
        check(pdh.PdhCloseQuery(query))
