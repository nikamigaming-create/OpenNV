"""mate.py x0 y0 x1 y1 ours... out: the original cut from the sheet of Tactics and ours beside it at one height (local only)."""
import sys; from PIL import Image
a = sys.argv[1:]; o = Image.open('D:/code/OpenNV/.claude/worktrees/agent-a8ff0ac31e89f0675/local/b2.png').convert('RGB').crop([int(x) for x in a[:4]]); H = 700; S = [o.resize((o.width * H // o.height, H), Image.LANCZOS)] + [(lambda i: i.resize((i.width * H // i.height, H)))(Image.open(p).convert('RGB')) for p in a[4:-1]]; W = Image.new('RGB', (sum(i.width for i in S), H)); x = 0
for i in S: W.paste(i, (x, 0)); x += i.width
W.save(a[-1], quality=90)
