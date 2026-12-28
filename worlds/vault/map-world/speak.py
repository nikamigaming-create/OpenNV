"""speak.py: gives the people of the stop their voices, with the movements of their mouths. Our own words through a voice program on this PC; no
actor and no sound of the game in it. Writes to ``voices/``; only what is new or changed is spoken again."""
import json, sys
from pathlib import Path
from types import SimpleNamespace
HERE = Path(__file__).parent; sys.path[:0] = ['D:/code/ttwvr-seated-controls', str(HERE)]
from wastes.crosscountry import cast                                     # brings the voice program and the lips
import build, folk

out = HERE / 'voices'; out.mkdir(exist_ok=True); book = out / 'said.json'; known = json.loads(book.read_text()) if book.exists() else {}
engine, kept = None, {}
for k, (number, person, topic, asked, said, shop) in enumerate(folk.spoken()):
    name = folk.sound(number, person, topic); kept[name] = [said, *person.voice]
    if known.get(name) == kept[name] and (out / (name + '.ogg')).exists(): continue
    engine = engine or cast.actor(); cast.sound = lambda *_: out / name; (out / name).parent.mkdir(exist_ok=True)
    cast.perform(engine, SimpleNamespace(number=0), SimpleNamespace(lead=person.name, female=person.woman, mix=person.voice), k % 9, said); book.write_text(json.dumps(kept, indent=1))
for old in [f for f in out.rglob('*_1.*') if f.relative_to(out).with_suffix('').as_posix() not in kept]: old.unlink()
book.write_text(json.dumps(kept, indent=1))
