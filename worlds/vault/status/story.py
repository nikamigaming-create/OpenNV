"""Makes the page of the story out of worlds/docs/story.md and the drawings beside this file: python story.py"""
import html
import re
from pathlib import Path

HERE = Path(__file__).parent
TEXT = HERE.parents[1] / 'worlds/docs/story.md'


def inline(s):
    s = html.escape(s, quote=False)
    s = re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', s)
    s = re.sub(r'`(.+?)`', r'<code>\1</code>', s)
    return re.sub(r'\*(.+?)\*', r'<i>\1</i>', s)


def table(rows):
    cells = [[inline(c.strip()) for c in r.strip('|').split('|')] for r in rows if not re.match(r'^\|[-| ]+\|$', r)]
    head = ''.join(f'<th>{c}</th>' for c in cells[0])
    body = ''.join('<tr>' + ''.join(f'<td>{c}</td>' for c in row) + '</tr>' for row in cells[1:])
    return f'<table class="stack"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>'


def listed(lines):
    out, tag = [], 'ol' if re.match(r'\d+\.', lines[0]) else 'ul'
    for line in lines:
        start = re.match(r'(?:- |\d+\. )(.*)', line)
        if start: out.append([start[1]])
        elif re.match(r'\s+- ', line): out[-1].append('\n' + line.strip()[2:])
        else: out[-1].append(' ' + line.strip())
    items = []
    for parts in out:
        first, *inner = ''.join(parts).split('\n')
        items.append(f'<li>{inline(first)}' + (f'<ul>{"".join(f"<li>{inline(i)}</li>" for i in inner)}</ul>' if inner else '') + '</li>')
    return f'<{tag}>{"".join(items)}</{tag}>'


def blocks(text):
    for block in re.split(r'\n\s*\n', text.strip()):
        lines = block.split('\n')
        title = re.match(r'(#+) (.*)', lines[0])
        if title: yield len(title[1]), title[2]; lines = lines[1:]
        if not lines: continue
        if lines[0].startswith('|'): yield 0, table(lines)
        elif re.match(r'- |\d+\. ', lines[0]): yield 0, listed(lines)
        else:
            at = next((n for n, l in enumerate(lines) if n and re.match(r'- |\d+\. ', l)), len(lines))
            yield 0, f'<p>{inline(" ".join(lines[:at]))}</p>'
            if at < len(lines): yield 0, listed(lines[at:])


def main():
    drawing = {'Why you end up in these places': 'country.svg', 'What is there': 'stop.svg'}
    links, body, first, opened = [], [], [], False
    for level, piece in blocks(TEXT.read_text(encoding='utf-8')):
        if level == 1: continue
        if not level: (body if opened else first).append(piece); continue
        name = re.sub(r'[^a-z0-9]+', '-', piece.lower()).strip('-')
        if level == 2:
            body.append(('</section>' if opened else '') + f'<section id="{name}"><h2>{inline(piece)}</h2>'); opened = True
            links.append(f'<a href="#{name}">{inline(piece.split(":")[0])}</a>')
        else: body.append(f'<h{level}>{inline(piece)}</h{level}>')
        if piece in drawing: body.append(f'<div class="scroll draw">{(HERE / drawing[piece]).read_text(encoding="utf-8")}</div>')
    page = (HERE / 'story.html').read_text(encoding='utf-8')
    page = page.replace('<!--FIRST-->', ''.join(first)).replace('<!--LINKS-->', ''.join(links)).replace('<!--HERO-->', (HERE / 'hero.svg').read_text(encoding='utf-8')).replace('<!--BODY-->', '\n'.join(body) + '</section>')
    (HERE / 'story-page.html').write_text(page, encoding='utf-8')
    print(len(page), 'characters')


main()
