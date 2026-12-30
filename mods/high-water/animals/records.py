"""What the plugin says about our animals: their bodies, what they do, how they fight and sound."""
from kit.creature import HEAD, LEFT_LEG, RIGHT_LEG, WALKS, SWIMS, Creature, Part, body_parts, creature
from kit.records import P, field, record

FOLDER = 'creatures\\highwater\\'
SPECIAL = 0x47                            # the kind of movement that a script asks for by name

LEGS = [Part('Left Leg', 'Bip01 L Calf', LEFT_LEG, .8, 40), Part('Right Leg', 'Bip01 R Calf', RIGHT_LEG, .8, 40)]
BODIES = {
    'gator': [Part('Torso', 'Bip01 Spine1'), Part('Head', 'Bip01 Head', HEAD, 1.5, 35), Part('Second Head', 'Bip01 Head 2', harm=1.8), Part('Growths', 'Bip01 Growth3', harm=2.), Part('Tail', 'Bip01 Tail2', harm=.6), *LEGS],
    'pelican': [Part('Torso', 'Bip01 Pelvis'), Part('Head', 'Bip01 Head', HEAD, 2., 30), Part('Bag', 'Bip01 Sac', harm=1.6), *LEGS],
    'flamingo': [Part('Torso', 'Bip01 Pelvis'), Part('Head', 'Bip01 Head', HEAD, 2., 25), Part('Goitre', 'Bip01 Goitre', harm=1.8), *LEGS]}
ACTS = {
    'gator': ('deathroll', 'glide', 'quarrel'),
    'pelican': ('leave', 'arrive', 'fly', 'snatch', 'gulp'),
    'flamingo': ('lookup', 'quarrel')}


def body(animal, form, key): return body_parts(form, f'{key}{animal.capitalize()}Parts', f'{FOLDER}{animal}\\skeleton.nif', BODIES[animal])


def acts(animal, first, key):
    """One record for every movement that a script can ask for. Gives the records and {movement: form}."""
    forms = {act: first + n for n, act in enumerate(ACTS[animal])}
    said = [record('IDLE', form, field('EDID', f'{key}{animal.capitalize()}{act.capitalize()}') + field('MODL', f'{FOLDER}{animal}\\idleanims\\specialidle_{act}.kf') + field('ANAM', bytes(8)) + field('DATA', bytes((SPECIAL,)) + bytes(7))) for act, form in forms.items()]
    return b''.join(said), forms


def gator(form, name, parts, title='Gator', size=1., health=340, harm=36, model='gator.nif', aggression=2, **more):
    return creature(form, Creature(name, title, FOLDER + 'gator', (model,), parts, WALKS | SWIMS, health, harm, reach=165, weight=300., turning=130., size=size, aggression=aggression, confidence=4, level=10, box=((-60, -230, 0), (60, 170, 110)), **more))


def pelican(form, name, parts, title='Pelican', **more):
    return creature(form, Creature(name, title, FOLDER + 'pelican', ('pelican.nif',), parts, WALKS, 130, 18, reach=82, weight=40., turning=220., size=1.45, confidence=3, level=6, box=((-16, -35, 0), (16, 40, 84)), **more))


def flamingo(form, name, parts, title='Flamingo', **more):
    return creature(form, Creature(name, title, FOLDER + 'flamingo', ('flamingo.nif',), parts, WALKS, 120, 24, reach=120, weight=60., turning=130., confidence=4, level=8, box=((-22, -46, 0), (22, 60, 290)), **more))
