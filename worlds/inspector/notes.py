"""What eyes said about a land, kept beside what the rays said, and the page and the list that come out of both."""
import base64
import hashlib
import html
import io
import json
import time
from pathlib import Path

from PIL import Image, ImageDraw

PAGES = Path('D:/code/OpenNV/outputs/Inspections')
GOOD, FAULTY, UNSEEN = 'good', 'faulty', 'not seen'
CHECK = 'found by rays, not yet looked at'
DIAGONAL = 2 ** -.5
SIDES = (('from the north', 0, 1), ('from the northeast', DIAGONAL, DIAGONAL),
         ('from the east', 1, 0), ('from the southeast', DIAGONAL, -DIAGONAL),
         ('from the south', 0, -1), ('from the southwest', -DIAGONAL, -DIAGONAL),
         ('from the west', -1, 0), ('from the northwest', -DIAGONAL, DIAGONAL))
CRITICS = ('terrain', 'identity', 'legibility', 'craft', 'light', 'story', 'movement', 'distance', 'immersive')


def _read(file, otherwise):
    return json.loads(file.read_text(encoding='utf-8')) if file.exists() else otherwise


def picture_set(plan, square):
    """The views a complete capture must supply, including numbered close-ups."""
    views = ['from above', 'from below', *(name for name, _, _ in SIDES)]
    if plan['squares'][square]['eyes']:
        views.append('by day')
        if plan['day']:
            views.append('at night')
    files = {f'{square} {view}.jpg': None for view in views}
    files[f'{square}.jpg'] = None
    for number, fault in enumerate(plan['faults']):
        if fault['square'] == square:
            files[f'fault-{number:03d}.jpg'] = fault
    return files


def evidence(folder, plan, square):
    """A retake, even from the same build, must go back to the reviewers."""
    h = hashlib.sha256()
    h.update(json.dumps([plan.get('build'), plan['squares'][square]['digest'], picture_set(plan, square)],
                        sort_keys=True).encode())
    for name in sorted(picture_set(plan, square)):
        path = (folder / 'pictures').absolute() / name
        if path.resolve() != path or not path.is_file() or path.stat().st_nlink != 1:
            raise ValueError(f'Missing or linked picture {name}')
        data = path.read_bytes()
        if not data:
            raise ValueError(f'Empty picture {name}')
        h.update(hashlib.sha256(data).digest())
    return h.hexdigest()


class Notes:
    def __init__(self, folder):
        self.folder, self.file = folder, folder / 'notes.json'
        self.plan = json.loads((folder / 'plan.json').read_text())
        self.pictured = _read(folder / 'pictured.json', {})
        said = _read(self.file, {})
        self.squares, self.rays = said.get('squares', {}), said.get('rays', {})

    def save(self):
        self.file.write_text(json.dumps({'squares': self.squares, 'rays': self.rays}, indent=1), encoding='utf-8')

    def current(self, square):
        saved = self.pictured.get(square, {})
        if saved.get('digest') != self.plan['squares'][square]['digest']:
            return False
        required = picture_set(self.plan, square)
        if saved.get('views') != required:
            return False
        try:
            return saved.get('evidence') == evidence(self.folder, self.plan, square)
        except (ValueError, OSError):
            return False

    def looked(self, square):
        """Its pictures were looked at, and they still show what is there."""
        return self.current(square) and self.squares.get(square, {}).get('evidence') == self.pictured[square]['evidence']

    def good(self, *squares):
        """Notes that somebody looked and found nothing. Faults found earlier in the same picture stay."""
        for square in squares:
            if not self.current(square):
                raise ValueError(f'{square} needs a complete set of current pictures')
            if not self.looked(square):
                self.squares[square] = {'digest': self.pictured[square]['digest'], 'faults': [],
                                        'evidence': self.pictured[square]['evidence'], 'critics': {}}

    def review(self, square, subject, reviewer, what):
        """Record one named review of the current views. Findings are kept with fault()."""
        if subject not in CRITICS or not reviewer.strip() or not what.strip():
            raise ValueError('A review needs a subject, a reviewer and an observation')
        self.good(square)
        critics = self.squares[square]['critics']
        if any(item['by'].casefold() == reviewer.strip().casefold() and other != subject
               for other, item in critics.items()):
            raise ValueError('Each subject needs an independent reviewer')
        critics[subject] = {'by': reviewer.strip(), 'observed': what.strip()}

    def outstanding(self, square):
        critics = self.squares[square]['critics'] if self.looked(square) else {}
        return [subject for subject in CRITICS if subject not in critics]

    def fault(self, square, bad, what, picture='', *box):
        """``bad``: 1 to 9, 9 is the worst. ``picture``: a view of the square, such as 'from above', and a box in it as four parts of one."""
        if not 1 <= int(bad) <= 9 or not what.strip():
            raise ValueError('A picture fault needs a rating of 1 to 9 and a description')
        self.good(square)
        faults = self.squares[square]['faults']
        faults[:] = [old for old in faults if old['what'] != what]
        faults.append({'what': what, 'bad': int(bad), 'picture': picture, 'box': [float(k) for k in box]})

    def ray(self, number, bad, what=''):
        """Says about a fault of the rays, by its number in the plan, how bad it is, from 1 to 9, or 0 and why it is none."""
        if not 0 <= int(number) < len(self.plan['faults']):
            raise ValueError('Use a ray number from this plan')
        if not 0 <= int(bad) <= 9:
            raise ValueError('Rate the finding from 0 to 9')
        if int(bad) == 0 and not what.strip():
            raise ValueError('A dismissed finding needs a reason')
        fault = self.plan['faults'][int(number)]
        self.rays[self.key(fault)] = {'bad': int(bad), 'what': what}

    def key(self, fault):
        """A review belongs to one observation of one version of the square."""
        digest = self.plan['squares'][fault['square']]['digest']
        return json.dumps([digest, fault], sort_keys=True)

    def found(self):
        """Everything that is wrong: square, how bad, what, and its picture. The worst first."""
        rows = []
        for k, fault in enumerate(self.plan['faults']):
            said = self.rays.get(self.key(fault))
            if said and said['bad'] == 0:
                continue
            what = said['what'] if said and said['what'] else f'{fault["thing"]}: {fault["what"]}'.removeprefix(': ')
            rows.append({'square': fault['square'], 'bad': said['bad'] if said else 0, 'what': what,
                         'file': f'fault-{k:03d}.jpg', 'box': [], 'where': fault['where'], 'ray': k,
                         'feet': fault.get('seen_from', [])})
        for square, said in self.squares.items():
            if square in self.plan['squares'] and self.looked(square):
                for fault in said['faults']:
                    file = f'{square} {fault["picture"]}.jpg' if fault['picture'] else f'{square}.jpg'
                    rows.append({'square': square, 'bad': fault['bad'], 'what': fault['what'], 'file': file, 'box': fault['box'], 'where': []})
        return sorted(rows, key=lambda row: -row['bad'])

    def verdicts(self):
        rows = self.found()
        wrong = {row['square'] for row in rows if row['bad']}
        pending = {row['square'] for row in rows if not row['bad']}
        result = {}
        for square in self.plan['squares']:
            if square in wrong:
                result[square] = FAULTY
            elif square in pending or self.outstanding(square):
                result[square] = UNSEEN
            else:
                result[square] = GOOD
        return result

    def list(self, include_warnings=True):
        """What goes to the builder."""
        lines = []
        if include_warnings:
            lines.extend(f'Warning: {message}' for message in self.plan.get('warnings', []))
        for row in self.found():
            rating = f'rating {row["bad"]}' if row['bad'] else 'unreviewed'
            source = f'ray {row["ray"]}' if 'ray' in row else 'picture'
            where = ', '.join(str(round(v)) for v in row['where'])
            location = f' [at {where}]' if where else ''
            if row.get('feet'):
                xyz = ', '.join(f'{v:.1f}' for v in row['feet'])
                location += f' [feet {xyz}]'
            lines.append(f'{row["square"]}, {source}, {rating}: {row["what"]}{location}')
        return '\n'.join(lines)

    def picture(self, file, box=(), wide=720):
        """A picture as text for the page, with a box round what is wrong."""
        path = self.folder / 'pictures' / file
        if not path.exists():
            return ''
        view = Image.open(path).convert('RGB')
        if box:
            a, b, c, d = (part * size for part, size in zip(box, view.size * 2))
            ImageDraw.Draw(view).rectangle([a, b, c, d], outline=(255, 60, 40), width=max(3, view.width // 300))
        view.thumbnail((wide, wide))
        raw = io.BytesIO()
        view.save(raw, 'JPEG', quality=78)
        return 'data:image/jpeg;base64,' + base64.b64encode(raw.getvalue()).decode()

    def page(self, *, private=False):
        """Keep private review pages with their diagnostic images."""
        verdicts, rows = self.verdicts(), self.found()
        count = {word: list(verdicts.values()).count(word) for word in (GOOD, FAULTY, UNSEEN)}
        letters = sorted({name.rstrip('0123456789') for name in verdicts}, key=lambda name: (len(name), name))
        lines = sorted({int(name[len(name.rstrip('0123456789')):]) for name in verdicts}, reverse=True)
        grid = ''.join(f'<tr><th>{line}</th>' + ''.join(f'<td class="{verdicts[f"{letter}{line}"].replace(" ", "-")}"><a href="#{letter}{line}">{letter}{line}</a></td>' for letter in letters) + '</tr>' for line in lines)
        faults = ''.join(self._row(row) for row in rows if row['bad'])
        waiting = ''.join(self._row(row) for row in rows if not row['bad'])
        squares = ''.join(f'<figure id="{name}"><figcaption><b>{name}</b> {verdicts[name]}</figcaption>{self._sheet(name)}</figure>' for name in sorted(verdicts, key=lambda name: (len(name), name)))
        rest = f'<h2>{CHECK.capitalize()}</h2><div class="faults">{waiting}</div>' if waiting else ''
        warnings = self.plan.get('warnings', [])
        if warnings:
            details = ''.join(f'<li>{html.escape(message)}</li>' for message in warnings)
            rest = f'<h2>Plugin warnings</h2><ul>{details}</ul>' + rest
        if private:
            file = self.folder / 'inspection.html'
        else:
            PAGES.mkdir(parents=True, exist_ok=True)
            file = PAGES / f'{self.plan["title"]}.html'
        page = PAGE.format(title=html.escape(self.plan['title']), day=time.strftime('%d %B %Y, %H:%M'),
                           good=count[GOOD], faulty=count[FAULTY], unseen=count[UNSEEN], grid=grid,
                           letters=''.join(f'<th>{letter}</th>' for letter in letters),
                           faults=faults or '<p>None.</p>', rest=rest, squares=squares)
        with file.open('x' if private else 'w', encoding='utf-8') as output:
            output.write(page)
        return file

    def _row(self, row):
        shown = self.picture(row['file'], row['box']) if self.current(row['square']) else ''
        image = f'<img loading="lazy" src="{shown}" alt="">' if shown else '<p>No picture yet.</p>'
        return f'<figure>{image}<figcaption><a href="#{row["square"]}"><b>{row["square"]}</b></a> {html.escape(row["what"])}</figcaption></figure>'

    def _sheet(self, name):
        shown = self.picture(f'{name}.jpg', wide=1400) if self.current(name) else ''
        return f'<img loading="lazy" src="{shown}" alt="">' if shown else '<p>No picture yet.</p>'


PAGE = '''<!DOCTYPE html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>{title}, inspected</title><style>
body{{margin:0 auto;max-width:1500px;padding:28px;background:#14130f;color:#ece5d3;font:16px/1.45 "Segoe UI",sans-serif}}h1{{margin:0}}h2{{color:#f2b544;margin-top:36px}}a{{color:inherit}}
table{{border-spacing:4px}}td{{width:64px;height:44px;text-align:center;border-radius:4px}}td a{{text-decoration:none}}.good{{background:#2f5d3a}}.faulty{{background:#8c3420}}.not-seen{{background:#3a362b}}
.key span{{padding:3px 10px;border-radius:4px;margin-right:10px}}.faults{{display:grid;grid-template-columns:repeat(auto-fill,minmax(320px,1fr));gap:18px}}figure{{margin:0 0 18px}}img{{width:100%;border-radius:6px}}figcaption{{padding:6px 0}}
</style><h1>{title}</h1><p>Static rays and available flat-game pictures. Last written {day}. Row 1 is in the south, column A in the west.</p>
<p class="key"><span class="good">{good} good</span><span class="faulty">{faulty} faulty</span><span class="not-seen">{unseen} not seen</span></p>
<table><tr><th></th>{letters}</tr>{grid}</table><h2>Faults, the worst first</h2><div class="faults">{faults}</div>{rest}<h2>Every square</h2>{squares}</html>'''
