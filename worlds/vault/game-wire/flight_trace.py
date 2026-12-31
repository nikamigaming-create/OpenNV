"""Join short-lived CPU scopes to the actual game loop, using the same Windows counter."""
from collections import Counter
from dataclasses import dataclass
import math
from struct import Struct

HEADER = Struct('<IIq48xII56x')
PREVIOUS = Struct('<IIqII')
EVENT = Struct('<IIqq32sQ')
LIMIT = 65536


@dataclass(frozen=True)
class Span:
    thread: int
    begin: float
    end: float
    label: str
    detail: int

    def clipped(self, left, right):
        return max(0., min(self.end, right) - max(self.begin, left)) * 1000


def read(path, pid, left, right):
    """Take a bounded snapshot. A writer can reserve a slot just before publishing it."""
    size = path.stat().st_size
    header, revision = (PREVIOUS, 1) if size == PREVIOUS.size + LIMIT * EVENT.size else (HEADER, 2)
    if size != header.size + LIMIT * EVENT.size:
        raise ValueError(f'Bad timeline size in {path.name}')
    with path.open('rb') as stream:
        version, owner, rate, count, capacity = header.unpack(stream.read(header.size))
        if (version, owner, capacity) != (revision, pid, LIMIT) or rate <= 0 or count > capacity:
            raise ValueError(f'Unexpected timeline, owner or overflow in {path.name}: '
                             f'{version=} {owner=} {pid=} {rate=} {count=} {capacity=}')
        raw = stream.read(count * EVENT.size)
        if len(raw) != count * EVENT.size:
            raise ValueError('Truncated timeline')
        for i, data in enumerate(EVENT.iter_unpack(raw), 1):
            if data[0] != i:
                stream.seek(header.size + (i - 1) * EVENT.size)
                data = EVENT.unpack(stream.read(EVENT.size))
            seq, thread, begin, end, label, detail = data
            if seq != i or not thread or not 0 < begin <= end or not label[0] or label[-1]:
                raise ValueError(f'Invalid event {i} in {path.name}')
            if end > left * rate and begin < right * rate:
                yield Span(thread, begin / rate, end / rate, label.split(b'\0', 1)[0].decode('ascii'), detail)


def summary(values, main, start, finish, events, *, dxvk):
    """Report nested timings separately. Durations are wall times, never summed as CPU use."""
    if (not main or not math.isfinite(start) or not math.isfinite(finish) or not 0 < start < finish
            or not values or any(not math.isfinite(x) or x <= 0 for x in values)
            or abs((finish - start) * 1000 - sum(values)) > .25):
        raise ValueError('Trace and game timing windows differ')
    presents = [e for e in events if e.label == 'Present']
    if dxvk and not any(e.thread == main for e in presents):
        raise ValueError('No DXVK Present calls in the timed flight')
    if any(e.label == 'CellCounterError' for e in events):
        raise ValueError('Could not read the process I/O counters')
    if any(e.label == 'UnknownLoader' for e in events):
        raise ValueError('Unexpected owner of the cell queue')
    land_frames = [e for e in events if e.label == 'LandFrame']
    if land_frames and (len(land_frames) != len(values)
                        or any(e.thread != main for e in land_frames)
                        or any((b.detail - a.detail) % 2**32 != 1 for a, b in zip(land_frames, land_frames[1:]))):
        raise ValueError('Unexpected terrain frame count, sequence or thread')
    counts = Counter(e.label for e in events)
    backing = {}
    if dxvk and (counts['TextureAllocated'] or counts['TextureUsed'] or counts['TextureMapped'] or len(presents) >= 16):
        if not counts['TextureAllocated'] or abs(counts['TextureAllocated'] * 16 - len(presents)) > 15:
            raise ValueError('Missing texture sampling interval')
        fields = ('Allocated', 'Used', 'Mapped', 'Views') if counts['TextureViews'] else ('Allocated', 'Used', 'Mapped')
        for field in fields:
            measured = [s.detail for s in events if s.thread == main and s.label == 'Texture' + field]
            if len(measured) != counts['TextureAllocated']:
                raise ValueError('Incomplete texture allocator sample')
            backing[field.lower() + '_peak_bytes'] = max(measured)
        backing['samples'] = counts['TextureAllocated']
    pacing = [e for e in events if e.thread == main and e.label == 'SyncFrameLatency']
    contested = [e for e in events if e.thread != main and e.label == 'lockContested']
    # This is the total over waiting threads, not lost frame time. Two
    # threads waiting in the same millisecond contribute two thread-ms.
    worker_ms = sum(e.clipped(start, finish) for e in contested)
    overlap = sum(p.clipped(max(start, e.begin), min(finish, e.end))
                  for e in contested for p in pacing if e.end > p.begin and e.begin < p.end)
    waits = []
    naps = [e for e in events if e.label == 'CellNap' and e.thread == main]
    for e in events:
        if e.label != 'CellWait' or e.thread != main:
            continue
        durations = [n.clipped(start, finish) for n in naps if n.begin >= e.begin and n.end <= e.end]
        waits.append(dict(at_s=round(e.begin - start, 3), ms=round(e.clipped(start, finish), 3),
                          priority=e.detail, naps=len(durations), asleep_ms=round(sum(durations), 3),
                          longest_nap_ms=round(max(durations, default=0), 3)))
        queue = {}
        for label in ('CellTasks', 'Urgent', 'FinishQueue', 'QueuedCells', 'NearbyCritical'):
            points = [s.detail for s in events if s.thread == main and e.begin <= s.begin <= s.end <= e.end
                      and s.label == label]
            if points:
                if len(points) != len(durations) + 2:
                    raise ValueError('Missing cell queue sample')
                queue[label] = points
        if queue:
            if not {'CellTasks', 'Urgent', 'FinishQueue', 'QueuedCells'} <= queue.keys():
                raise ValueError('Incomplete cell queue owner set')
            waits[-1]['queue'] = queue
            waits[-1]['before'] = [s.detail for s in events if s.thread == main and s.end <= e.begin
                                   and s.label == 'LoadTasks'][-20:]
        samples = [s for s in events if s.thread == main and e.begin <= s.begin <= s.end <= e.end
                   and s.label in ('CellReads', 'CellBytes')]
        if samples:
            for label, key in (('CellReads', 'reads'), ('CellBytes', 'bytes')):
                points = sorted((s.begin, s.detail) for s in samples if s.label == label)
                if len(points) != len(durations) + 2 or any(a[1] > b[1] for a, b in zip(points, points[1:])):
                    raise ValueError('Incomplete or decreasing cell I/O samples')
                waits[-1][key] = points[-1][1] - points[0][1]
                if key == 'reads':
                    waits[-1]['polls_with_reads'] = sum(a[1] < b[1] for a, b in zip(points, points[1:]))
    peaks = {}
    for e in events:
        name = ('main/' if e.thread == main else 'worker/') + e.label
        peaks[name] = max(peaks.get(name, 0.), round(e.clipped(start, finish), 3))
    worst = []
    left = start
    maximum = max(values)
    for i, ms in enumerate(values):
        right = left + ms / 1000
        if ms >= 25 or ms == maximum:
            spans = [e for e in events if e.end > left and e.begin < right]
            spans.sort(key=lambda e: e.clipped(left, right), reverse=True)
            def top(foreground):
                return [[e.label, round(e.clipped(left, right), 2), e.detail] for e in spans
                        if (e.thread == main) == foreground][:6]
            worst.append(dict(frame=i + 1, at_s=round(left - start, 6), ms=round(ms, 2),
                              main=top(True), worker=top(False)))
        left = right
    return dict(counts=dict(counts), longest_ms=peaks, cell_waits=waits, texture_backing=backing,
                worker_lock_ms=round(worker_ms, 3), worker_lock_during_pacing_ms=round(overlap, 3),
                frames=sorted(worst, key=lambda row: -values[row['frame'] - 1])[:5],
                late=[[row['at_s'], row['ms']] for row in worst if values[row['frame'] - 1] > 25])


def peak_work(rows, values, totals):
    """The controller retains five adjacent counter deltas, with ties in frame order."""
    indices = sorted(range(len(values)), key=lambda index: -values[index])[:5]
    if len(rows) != len(indices):
        raise ValueError('Missing or extra slow-frame counters')
    result = {}
    for i, line in zip(indices, rows, strict=True):
        fields = line.split()
        if len(fields) != 6 or not all(value.isdecimal() for value in fields):
            raise ValueError('Malformed slow-frame counters')
        frame, cpu, main, cycles, reads, size = map(int, fields)
        if frame != i + 1:
            raise ValueError('Slow-frame counter and clock order differ')
        result[frame] = dict(cpu_ticks=cpu, main_ticks=main, main_cycles=cycles, reads=reads, read_bytes=size)
    for key, total in zip(('cpu_ticks', 'reads', 'read_bytes'), totals, strict=True):
        if sum(work[key] for work in result.values()) > total:
            raise ValueError('Frame work exceeds route total')
    for row in result.values():
        row['process_cpu_ms'] = round(row.pop('cpu_ticks') / 10000, 2)
        row['main_cpu_ms'] = round(row.pop('main_ticks') / 10000, 2)
    return result


def report(wire, pid, values, *, land, dxvk, host=None, gpu=None):
    window, *peaks = (wire / 'flight.window').read_text().splitlines()
    owner, main, start, finish, cpu, reads, count = window.split()
    if int(owner) != pid:
        raise ValueError('Trace belongs to a different process')
    start, finish = float(start), float(finish)
    events = []
    for name, active in [('land', land), ('dxvk', dxvk)]:
        if active:
            events.extend(read(wire / (name + '.events'), pid, start, finish))
    if not all(value.isdecimal() for value in (cpu, reads, count)):
        raise ValueError('Invalid process counters')
    result = summary(values, int(main), start, finish, events, dxvk=dxvk)
    if gpu is not None:
        import gpu_trace
        result['gpu'] = gpu_trace.select(gpu, start, finish)
    if land or dxvk:
        work = peak_work(peaks, values, (int(cpu), int(reads), int(count)))
        for frame in result['frames']:
            frame['work'] = work[frame['frame']]
    elif peaks:
        raise ValueError('Unexpected instrumentation during an endpoint comparison')
    if host is not None:
        import storage_trace
        result['host'] = storage_trace.select(host, start, finish)
        for frame in result['frames']:
            # Reconstruct the actual window before rounding elapsed times
            # for output. Different renderers rarely share a frame number.
            index = frame['frame'] - 1
            left = start + sum(values[:index]) / 1000
            right = min(finish, left + values[index] / 1000)
            frame['host'] = storage_trace.select(host, left, right)
        measured = [e for e in events if e.thread == int(main) and e.label == 'CellWait']
        for wait, span in zip(result['cell_waits'], measured, strict=True):
            wait['host'] = storage_trace.select(host, max(start, span.begin), min(finish, span.end))
    if land and not result['counts'].get('LandFrame'):
        raise ValueError('Missing terrain frame trace')
    if land and any('bytes' not in w for w in result['cell_waits']):
        raise ValueError('Missing cell I/O samples')
    result.update(cpu_ms=round(int(cpu) / 10000, 2), read_ops=int(reads), read_bytes=int(count))
    return result
