"""Optional host counters for the interval around each measured game wait.

The disk counters cover all processes. A quiet disk is useful evidence
against physical reads on the critical path. Activity alone cannot assign
a device read to the game. Never collect paths, handles or file contents.
"""
from contextlib import contextmanager
import ctypes as c
from dataclasses import dataclass
import threading
import time


@dataclass(frozen=True)
class Sample:
    begin: float
    end: float
    reads: int
    read_bytes: int
    page_ins: int
    available_mib: int
    idle: int
    cpu: int


class Counter(c.Structure):
    # PDH_RAW_COUNTER, including the two DWORDs of FILETIME.
    _fields_ = [('status', c.c_uint32), ('stamp', c.c_uint32 * 2),
                ('first', c.c_int64), ('second', c.c_int64), ('multi', c.c_uint32)]


def check(status):
    if status:
        raise OSError(f'Windows performance counter error {status & 0xffffffff:#x}')


def select(samples, start, end):
    left = next((i for i in range(len(samples) - 1, -1, -1) if samples[i].end <= start), None)
    right = next((i for i, point in enumerate(samples) if point.begin >= end), None)
    if left is None or right is None or left >= right or not 0 < start < end:
        raise ValueError('Host samples did not bracket the game interval')
    rows = samples[left:right + 1]
    for a, b in zip(rows, rows[1:]):
        if (not a.begin <= a.end <= b.begin <= b.end or a.reads > b.reads
                or a.read_bytes > b.read_bytes or a.page_ins > b.page_ins):
            raise ValueError('Out of order host telemetry')
    a, b = rows[0], rows[-1]
    elapsed, idle = b.cpu - a.cpu, b.idle - a.idle
    if elapsed <= 0 or not 0 <= idle <= elapsed:
        raise ValueError('Invalid processor group times')
    return dict(reads=b.reads - a.reads, read_bytes=b.read_bytes - a.read_bytes,
                group_busy_pct=round(100 * (elapsed - idle) / elapsed, 1),
                page_ins=b.page_ins - a.page_ins, free_min_mib=min(p.available_mib for p in rows),
                before_ms=round(1000 * (start - a.begin), 2), after_ms=round(1000 * (b.end - end), 2),
                largest_gap_ms=round(1000 * max(q.end - p.begin for p, q in zip(rows, rows[1:])), 2))


@contextmanager
def collect(enabled):
    if not enabled:
        yield None
        return
    pdh = c.windll.pdh
    query = c.c_void_p()
    check(pdh.PdhOpenQueryW(None, 0, c.byref(query)))
    counters, rows, errors = [], [], []
    stop = threading.Event()

    def sample():
        begin = time.perf_counter()  # The private Windows controller and game both use QPC.
        check(pdh.PdhCollectQueryData(query))
        values = []
        for handle in counters:
            raw = Counter()
            check(pdh.PdhGetRawCounterValue(handle, None, c.byref(raw)))
            if raw.status not in (0, 1):  # VALID_DATA or NEW_DATA
                raise OSError(f'Invalid host sample {raw.status:#x}')
            values.append(raw.first)
        # GetSystemTimes includes idle in kernel time. On machines with
        # multiple processor groups this covers the sampler's group.
        idle, kernel, user = c.c_uint64(), c.c_uint64(), c.c_uint64()
        if not c.windll.kernel32.GetSystemTimes(c.byref(idle), c.byref(kernel), c.byref(user)):
            raise c.WinError()
        rows.append(Sample(begin, time.perf_counter(), *values, idle.value, kernel.value + user.value))

    def poll():
        try:
            while not stop.wait(.05):
                sample()
        except Exception as error:
            errors.append(error)

    try:
        for path in (r'\PhysicalDisk(_Total)\Disk Reads/sec', r'\PhysicalDisk(_Total)\Disk Read Bytes/sec',
                     r'\Memory\Pages Input/sec', r'\Memory\Available MBytes'):
            handle = c.c_void_p()
            check(pdh.PdhAddEnglishCounterW(query, path, 0, c.byref(handle)))
            counters.append(handle)
        sample()
        thread = threading.Thread(target=poll)
        thread.start()
        try:
            yield rows
        finally:
            stop.set()
            thread.join()
        if errors:
            raise errors[0]
        sample()
    finally:
        check(pdh.PdhCloseQuery(query))
