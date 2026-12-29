"""Check localized movement in one uncut 24 fps process capture. No media is written.

Supply full-frame X Y WIDTH HEIGHT boxes from the first selected frame.
All seconds refer to the MP4 timeline. Give each cue 0.4 s of quiet lead-in.
This measures a visual timing proxy against supplied audio times. It cannot
identify a speaker, hear the recording or verify phonemes.
"""
import argparse
from itertools import islice
import json
import math
from pathlib import Path

import cv2
import numpy as np


FPS = 24


def require(condition, message):
    if not condition:
        raise ValueError(message)


def interval(start, end, cues):
    require(0 <= start < end and math.isfinite(end) and end - start <= 30,
            'Select a finite window of at most 30 seconds')
    first = math.ceil(start * FPS)
    stop = math.ceil(end * FPS)
    require(cues, 'Supply at least one speech interval')
    previous = first / FPS
    for onset, offset in cues:
        require(onset - previous >= .4 - 1e-7 and onset + .4 <= offset <= end,
                'Each cue needs 0.4 seconds of quiet followed by at least 0.4 seconds of speech')
        previous = offset
    return first, stop


def frames(path, first, stop):
    path = Path(path)
    require(path.suffix.lower() == '.mp4' and not path.as_posix().startswith('//')
            and ':' not in str(path)[len(path.drive):], 'Expected a local MP4')
    path = path.resolve()
    require(not path.as_posix().startswith('//') and path.is_file(), 'Expected a local MP4')
    # Avoid handing a mislabeled URL playlist to the multimedia backend.
    with path.open('rb') as stream:
        require(stream.read(12)[4:8] == b'ftyp', 'Missing MP4 file type box')
    capture = cv2.VideoCapture(str(path), cv2.CAP_FFMPEG)
    try:
        require(capture.isOpened(), 'Could not open the capture')
        require(abs(capture.get(cv2.CAP_PROP_FPS) - FPS) < .001, 'Expected a 24 fps capture')
        require(capture.get(cv2.CAP_PROP_FRAME_COUNT) >= stop, 'Window exceeds the capture')
        if first:
            require(capture.set(cv2.CAP_PROP_POS_FRAMES, first), 'Could not seek to the window')
        for index in range(first, stop):
            ok, image = capture.read()
            require(ok and image is not None, 'Incomplete capture')
            stamp = capture.get(cv2.CAP_PROP_POS_MSEC) * FPS / 1000
            require(abs(stamp - index) < .25, 'Missing or uneven presentation timestamps')
            yield image
    finally:
        capture.release()


def rms(pixels):
    return float(np.sqrt(np.mean(np.square(pixels, dtype=np.float32))))


def motion(images, head, mouth):
    """Fit a similarity transform to the original context, never to the mouth."""
    x, y, width, height = head
    left, top, w, h = mouth
    u, v = left - x, top - y
    pad = max(5, h // 4)
    require(min(width, height) >= 48 and w >= 16 and h >= 8,
            'Head or mouth box too small')
    require(min(u, v, width - u - w, height - v - h) >= pad + 5,
            'Leave stable context around the mouth inside the head')

    previous_view = None
    for index, full in enumerate(images):
        if index == 0:
            shape = full.shape
            require(x >= 0 and y >= 0 and x + width <= shape[1] and y + height <= shape[0],
                    'Head box outside frame')
            # Track through a small margin so a pan does not clip the controls.
            border = min(width, height) // 4
            x0, y0 = max(0, x - border), max(0, y - border)
            crop = np.s_[y0:y + height + border, x0:x + width + border]
            u, v = left - x0, top - y0
            lips = np.s_[v:v + h, u:u + w]
            dx, dy = max(1, w // 10), max(1, h // 8)
            rim = (np.s_[:dy, :], np.s_[-dy:, :], np.s_[:, :dx], np.s_[:, -dx:])
            corners = np.float32([[[u, v], [u + w, v], [u + w, v + h], [u, v + h]]])
        require(full.shape == shape, 'Frame size changed')
        # A cut can preserve the subject while replacing its surroundings.
        view = cv2.resize(full, (48, 27))
        if previous_view is not None:
            require((cv2.absdiff(view, previous_view) > 48).mean() < .55, 'Cut or full-frame flash')
        previous_view = view
        patch = full[crop]
        gray = cv2.cvtColor(patch, cv2.COLOR_BGR2GRAY) if patch.ndim == 3 else patch
        gray = cv2.GaussianBlur(gray, (3, 3), .8)
        if index == 0:
            ref = gray
            mask = np.zeros_like(gray)
            centre = (x - x0 + width // 2, y - y0 + height // 2)
            cv2.ellipse(mask, centre, (width * 45 // 100, height * 45 // 100), 0, 0, 360, 255, -1)
            mask[v - pad:v + h + pad, u - pad:u + w + pad] = 0
            rows, cols = np.nonzero(mask)
            # Separate cheek and upper/lower controls. A single blinking
            # patch must not be the only reference for the whole frame.
            groups = (cols >= centre[0]).astype(int) + 2 * (rows >= centre[1])
            controls = [(rows[groups == n], cols[groups == n]) for n in range(4)]
            require(min(len(r) for r, _ in controls) >= 60 and gray[mask > 0].std() >= 6,
                    'Not enough textured context')
            require(ref[lips].std() >= 3, 'Mouth obscured or too flat')
            points = cv2.goodFeaturesToTrack(ref, 100, .012, max(3, width // 36), mask=mask)
            require(points is not None and len(points) >= 12, 'Too few tracking points')
            guess = points.copy()
            previous = ref.astype(np.float32)
            continue

        tracked, found, error = cv2.calcOpticalFlowPyrLK(
            ref, gray, points, guess, winSize=(11, 11), maxLevel=2, flags=cv2.OPTFLOW_USE_INITIAL_FLOW)
        good = (found[:, 0] == 1) & (error[:, 0] < 21)
        require(good.sum() >= 8, 'Cut or lost head tracking')
        transform, fit = cv2.estimateAffinePartial2D(points[good], tracked[good], ransacReprojThreshold=1.5)
        require(transform is not None and fit.sum() >= max(8, .56 * len(points)),
                'Cut or inconsistent head movement')
        inliers = points[good][fit.ravel() > 0, 0]
        require(np.all(np.ptp(inliers, axis=0) >= np.array((width, height)) * .34),
                'Tracking points too concentrated')
        bounds = cv2.transform(corners, transform)
        require(np.all(bounds >= 1) and np.all(bounds < np.array(gray.shape[::-1]) - 1),
                'Mouth moved outside tracking window')
        guess = cv2.transform(points, transform)
        aligned = cv2.warpAffine(gray, transform, gray.shape[::-1],
                                 flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP).astype(np.float32)
        # Remove common changes in brightness, but reject a changed shot.
        aligned -= np.median(aligned[rows, cols] - ref[rows, cols])
        context = aligned[rows, cols]
        original = ref[rows, cols]
        require(rms(context - original) < max(9., .67 * original.std()),
                'Cut, occlusion or unstable head context')
        require(aligned[lips].std() >= 3, 'Mouth obscured or too flat')
        # Check each edge independently. A hand entering on one side
        # should not be averaged away by three unchanged borders.
        border_delta = aligned[lips] - ref[lips]
        require(all(rms(border_delta[side]) <= 16 for side in rim),
                'Unstable mouth border or partial occlusion')
        delta = aligned - previous
        require((np.abs(delta[lips]) > 32).mean() < .48, 'Abrupt mouth change or occlusion')
        scores = sorted(rms(delta[c]) for c in controls)
        yield rms(delta[lips] - np.median(delta[lips])), scores[-2]
        previous = aligned


def assess(times, signal, onset, offset):
    mouth, control = signal.T
    lead = (times >= onset - .4) & (times < onset - .125)
    speech = (times >= onset) & (times < offset)
    require(lead.sum() >= 5 and speech.sum() >= 8, 'Incomplete speech or lead-in')
    # Units are RMS luma changes per frame on an 8-bit scale. Demand
    # separation from both quiet mouth movement and simultaneous controls.
    floor = np.median(mouth[lead])
    deviation = np.median(np.abs(mouth[lead] - floor))
    distinct = mouth > np.maximum(2.2, 1.7 * control + .8)
    active = distinct & (mouth > floor + max(.8, 4 * deviation))
    window = (times >= onset - .4) & (times < offset)
    hits = np.flatnonzero(active & window)
    # The first of three changes in four frames, followed by further motion.
    runs = hits[:-2][hits[2:] - hits[:-2] <= 3]
    first = float(times[runs[0]]) if len(runs) else None
    lag = first - onset if first is not None else None
    count = int((active & speech).sum())
    if (distinct & lead).sum() >= 3:
        reason = 'Unquiet lead-in'
    elif first is None or count < max(5, speech.sum() * .15):
        reason = 'No sustained distinct mouth motion'
    elif times[hits[-1]] - first < .25:
        reason = 'Only a brief gesture'
    elif abs(lag) > 5 / FPS + 1e-7:
        reason = 'Movement onset outside five frames'
    else:
        reason = None
    return dict(cue_s=[onset, offset], onset_s=None if first is None else round(first, 4),
                lag_ms=None if lag is None else round(lag * 1000, 1),
                mouth_rms_p90=round(float(np.percentile(mouth[speech], 90)), 2),
                control_rms_p90=round(float(np.percentile(control[speech], 90)), 2),
                excess_rms_p90=round(float(np.percentile((mouth - control)[speech], 90)), 2),
                active_frames=count, speech_frames=int(speech.sum()), reason=reason)


def check(images, first, stop, head, mouth, cues):
    require(cues and 0 <= first < stop <= first + 30 * FPS, 'Expected a bounded window and speech cues')
    signal = np.asarray(list(motion(islice(images, stop - first), head, mouth)))
    require(len(signal) == stop - first - 1, 'Incomplete selected window')
    times = np.arange(first + 1, stop) / FPS
    results = [assess(times, signal, *cue) for cue in cues]
    passed = all(item['reason'] is None for item in results)
    return dict(status='localized motion' if passed else 'not proven', fps=FPS, cues=results)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('clip', type=Path, help='local MP4 with continuous presentation timestamps')
    for option in ('start', 'end'):
        parser.add_argument('--' + option, required=True, type=float, help='clip seconds, maximum 30 s window')
    for option in ('head', 'mouth'):
        parser.add_argument('--' + option, required=True, type=int, nargs=4, metavar=('X', 'Y', 'W', 'H'))
    parser.add_argument('--cue', required=True, type=float, nargs=2, action='append', metavar=('ONSET', 'END'),
                        help='speech seconds in the MP4, repeat for separate lines')
    args = parser.parse_args()
    try:
        first, stop = interval(args.start, args.end, args.cue)
        movie = frames(args.clip, first, stop)
        try:
            report = check(movie, first, stop, args.head, args.mouth, args.cue)
        finally:
            movie.close()
    except (ValueError, OSError, cv2.error) as error:
        print(json.dumps(dict(status='not proven', reason=str(error))))
        return 2
    print(json.dumps(report))
    return 0 if report['status'] == 'localized motion' else 1


if __name__ == '__main__':
    raise SystemExit(main())
