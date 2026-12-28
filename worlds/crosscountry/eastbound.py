"""Original narration for The Long Haul. These lines are trailer-only."""
import argparse
from .booth import render

# Gus tells a story over a drink. The cuts to the radio and Room Six use
# Kit's and the resident's own performances, never a second narrator.
READS = (
    ("bet", "In Vegas, you can bet on damn near anything.",
     "quiet, world weary, dry humor, a slight smile"),
    ("wager", "I bet a man I could drive all the way to Dee Cee.",
     "telling a stranger a story, with a little pride"),
    ("ticket", "He handed me a train ticket.",
     "a private joke, let the last word hang"),
    ("gas", "I traded it for gas.",
     "amused, low and matter of fact, a small chuckle"),
    ("bend", "Last time I came through here, that road went left.",
     "confused, almost under his breath, a little worried"),
    ("load", "Had a trunk full of medicine. Enough to buy a house.",
     "remembering better times, proud, turning wistful"),
    ("loss", "Left it all out there. Car, too.",
     "comes out in a breath, matter of fact, very tired"),
    ("miles", "Walked the last hundred miles.",
     "quiet, reflective, the memory still hurts"),
    ("won", "You wanna know who won that bet?",
     "a playful challenge, a small smile"),
    ("back", "Ask me when I get back.",
     "very close and warm, with a hint of a laugh"),
)

def takes(wanted=()):
    for i,(key,line,direction) in enumerate(READS):
        for suffix in ('a','b'):
            name=key+'-'+suffix
            if wanted and name not in wanted:continue
            anchor='line-2-0' if suffix=='a' else False
            yield 'east-'+name,'ledger',line,'' if anchor else direction,1381+i*327+(suffix=='b'),anchor

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--device',choices=('cuda','cpu'),default='cpu')
    p.add_argument('wanted',nargs='*')
    a=p.parse_args()
    render(takes(a.wanted),14,a.device,True)
