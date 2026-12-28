"""fold.py <file.cs…>: lays every overlong statement out over several lines. Changes whitespace only."""
import re, sys
WIDE = 170
PAIRS = {'(': ')', '{': '}', '[': ']'}

def groups(text):
    """Every outermost bracket group as (start, end, where its commas stand)."""
    found, stack, commas, quoted, i = [], [], [], False, 0
    while i < len(text):
        c = text[i]
        if quoted:
            if c == '\\': i += 1
            elif c == '"': quoted = False
        elif c == '"': quoted = True
        elif text.startswith('//', i): break
        elif c in PAIRS:
            if not stack: commas = []
            stack.append(i)
        elif c in ')}]' and stack:
            start = stack.pop()
            if not stack: found.append((start, i, commas))
        elif c == ',' and len(stack) == 1: commas.append(i)
        i += 1
    return found

def fold(line):
    if len(line) <= WIDE or line.lstrip().startswith('//'): return [line]
    pad = line[:len(line) - len(line.lstrip())]
    text = line[len(pad):]
    loop = re.match(r'(for|foreach|if) \(', text)
    if loop:
        end = groups(text)[0][1]
        if text[end + 1:].strip():
            return fold(pad + text[:end + 1]) + fold(pad + '    ' + text[end + 1:].strip())
    offset, found = 0, groups(text)
    while found:
        start, end, commas = max(found, key=lambda g: g[1] - g[0])
        if commas: break
        offset += start + 1
        inner = text[offset:offset + end - start - 1]
        found = groups(inner)
    if not found: return [line]
    start, end, commas = start + offset, end + offset, [c + offset for c in commas]
    if end - start < 60: return [line]
    edges = [start] + commas + [end]
    items = [text[a + 1:b].strip() for a, b in zip(edges, edges[1:])]
    if text[start] == '{':
        out = [pad + text[:start].rstrip(), pad + '{']
        for item in items:
            if item: out += fold(pad + '    ' + item + ',')
        return out + [pad + '}' + text[end + 1:]]
    out = [pad + text[:start + 1]]
    for number, item in enumerate(items):
        last = number == len(items) - 1
        out += fold(pad + '    ' + item + (text[end:] if last else ','))
    return out

for name in sys.argv[1:]:
    old = open(name, encoding='utf-8', newline='').read()
    ends = '\r\n' if '\r\n' in old else '\n'
    raw = False
    lines = []
    for line in old.replace('\r\n', '\n').split('\n'):
        if line.count('"""') % 2: raw = not raw; lines.append(line); continue
        lines += [line] if raw else fold(line)
    new = ends.join(lines)
    bare = lambda s: re.sub(r',(?=[}])', '', re.sub(r'\s+', '', s))
    assert bare(old) == bare(new), name
    if new != old: open(name, 'w', encoding='utf-8', newline='').write(new); print(name, len(lines))
