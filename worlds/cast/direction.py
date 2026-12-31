"""Turns a scene into scripts of the game: one that begins it, one that plays it on every frame, one that ends it."""
import math
import re

EYES = 117.4                                     # the player's eyes over the feet
DEEP = 900
SETTLE = -1.7                                    # seconds that people get to appear before the first picture
MOVES = -.6                                      # when they begin to move, still in the dark
USUAL = 75                                       # degrees that the game shows


def form(numbers, name, plugin):
    return f'GetFormFromMod "{plugin}" "{numbers[name] & 0xffffff:06X}"'


def indented(rows, deep=1):
    return ['    ' * deep + row for row in rows]


def seen(place, shot):
    """Eye, turn and tilt at both ends of a shot, and how much of each it goes through."""
    ends = []
    for at, height in zip((shot.start, shot.end), shot.look):
        x, y, z = place.around(*at)
        east, north = place.middle[0] - x, place.middle[1] - y
        ends.append((x, y, z, math.degrees(math.atan2(east, north)), -math.degrees(math.atan2(place.middle[2] + height - z, math.hypot(east, north)))))
    first, last = ends
    turn = (last[3] - first[3] + 180) % 360 - 180
    return first, (*(b - a for a, b in zip(first[:3], last[:3])), turn, last[4] - first[4])


def camera(place):
    """The shots, one after the other. Every one starts and ends softly."""
    rows, start = ['let fNow := fTime', 'if fNow < 0', '    let fNow := 0', f'elseif fNow > {place.seconds:.2f}', f'    let fNow := {place.seconds:.2f}', 'endif'], 0.
    for k, shot in enumerate(place.shots):
        first, way = seen(place, shot)
        rows.append(f'{"else" if k else ""}if fNow < {start + shot.seconds:.2f}' if k < len(place.shots) - 1 else 'else')
        rows += indented([f'let fPart := (fNow - {start:.2f}) / {shot.seconds:.2f}'])
        rows += indented([f'let {name} := {a:.2f} + ({b:.2f}) * fPart * fPart * (3 - 2 * fPart)'
                          for name, a, b in zip(('fX', 'fY', 'fZ', 'fTurn', 'fTilt', 'fWide'), (*first, shot.wide[0]), (*way, shot.wide[1] - shot.wide[0]))])
        start += shot.seconds
    return [*rows, 'endif']


def put_away(place):
    """Where the blind and the floor lie while nothing plays: deep under the scene."""
    return *place.middle[:2], place.middle[2] - DEEP


def standing(place):
    """Where somebody in a headset stands the whole time, and which way is ahead."""
    x, y, z = place.around(*place.stand)
    return x, y, z, (place.facing + place.stand[0] + 180) % 360


def rolled(roll, numbers):
    """The wheel rolls as far as it goes, then it is pushed home. It turns about its own middle, not about the corner that the game turns it by."""
    x, _, z = roll.middle
    begins, pushed = roll.start + roll.begins, roll.start + roll.pushes[0]
    return ['let fRoll := (fTime - %.2f) / %.2f' % (begins, roll.rolls),
            'if fRoll < 0', '    let fRoll := 0', 'elseif fRoll > 1', '    let fRoll := 1', 'endif',
            f'let fRoll := {roll.far} * (1 - fRoll * fRoll * (3 - 2 * fRoll))',
            'let fPush := (fTime - %.2f) / %.2f' % (pushed, roll.pushes[1]),
            'if fPush < 0', '    let fPush := 0', 'elseif fPush > 1', '    let fPush := 1', 'endif',
            f'let fSpin := fRoll / {z - 13:.1f} * 57.296',
            f'rDoor.SetNifBlockRotation "Door" 0 fSpin 0 0',
            f'let fSide := fRoll + {x} - {x} * (Cos fSpin) - {z} * (Sin fSpin)',
            f'let fRise := {z} + {x} * (Sin fSpin) - {z} * (Cos fSpin)',
            f'let fPush := {-roll.before} * (1 - fPush)',
            'rDoor.SetNifBlockTranslation "Door" fSide fPush fRise 0']


def acted(place, number, numbers, plugin):
    """People appear in the dark, move, and turn away when they are done with the player."""
    rows = []
    for k, actor in enumerate(place.actors):
        rows += [f'let rWho := {form(numbers, f"actor {number} {k}", plugin)}', 'if rWho.GetDisabled', '    rWho.Enable 0', '    rWho.SetGhost 1', '    rWho.SetRestrained 1', 'endif']
        if actor.motion:
            rows += [f'if fTime >= {MOVES} && fTime - fStep < {MOVES}', f'    let rThing := GetFormFromMod "FalloutNV.esm" "{actor.motion:06X}"', '    rWho.PlayIdleEx rThing', 'endif']
        if actor.turns:
            rows += [f'if fTime >= {actor.turns} && fTime - fStep < {actor.turns}', f'    rWho.SetAngle Z {(place.facing + actor.faces + 180) % 360:.1f}', 'endif']
    return rows


def spoken(place, number, scene, numbers, plugin):
    """Each line once and in its turn, by whoever has that voice in this place."""
    voices = {actor.voice: k for k, actor in reversed(list(enumerate(place.actors)))}
    rows = []
    for k, cue in enumerate(place.cues):
        who = voices[scene.LINES[cue.line].voice]
        rows += [f'if iCue == {k} && fTime >= {cue.at}', f'    let rWho := {form(numbers, f"actor {number} {who}", plugin)}', f'    let rThing := {form(numbers, f"topic {cue.line}", plugin)}',
                 '    rWho.Say rThing 1', f'    player.AuxVarSetFlt "*FCCastCue" {k + 1}', 'endif']
    return rows


def heard(place):
    return [row for at, sound in place.sounds for row in
            (f'if fTime >= {at} && fTime - fStep < {at}', f'    let rThing := GetFormFromMod "FalloutNV.esm" "{sound:06X}"', '    player.PlaySound3D rThing', 'endif')]


def staged(place, number, scene, numbers, plugin):
    """Everything that happens in one place on one frame."""
    x, y, z, ahead = standing(place)
    rows = [f'let rFloor := {form(numbers, f"floor {number}", plugin)}', f'let rBlind := {form(numbers, f"blind {number}", plugin)}',
            'if eval (player.GetParentCell) != (rFloor.GetParentCell)', '    return', 'endif', *acted(place, number, numbers, plugin)]
    if place.roll:
        roll = place.roll
        rows += [f'let rDoor := GetFormFromMod "{scene.LAND}" "{roll.door:06X}"', *rolled(roll, numbers),
                 f'if fTime >= {roll.start} && fTime - fStep < {roll.start}', f'    let rThing := GetFormFromMod "FalloutNV.esm" "{roll.sound:06X}"', '    rDoor.PlaySound3D rThing', 'endif']
    rows += [*heard(place), *spoken(place, number, scene, numbers, plugin),
             'if iWorn', f'    rFloor.SetPosEx {x:.1f} {y:.1f} {z:.1f}', f'    if fTime - fStep <= {SETTLE}', f'        player.SetPosEx {x:.1f} {y:.1f} {z + .1:.1f}', f'        player.SetAngle Z {ahead:.1f}', '    endif',
             'else', *indented(camera(place)),
             f'    rFloor.SetPosEx fX fY (fZ - {EYES})', f'    player.SetPosEx fX fY (fZ - {EYES - .1:.1f})', '    player.SetAngle Z fTurn', '    player.SetAngle X fTilt', '    SetCameraFOV fWide', 'endif',
             'if fTime < 0', f'    rBlind.SetPosEx (player.GetPos X) (player.GetPos Y) ((player.GetPos Z) + {EYES})', 'else', '    rBlind.SetPosEx %.1f %.1f %.1f' % put_away(place), 'endif',
             f'if fTime >= {place.seconds:.2f}', f'    let iNext := {number + 1}', 'endif']
    return rows


NAMES = ('int iPlace', 'int iNext', 'int iCue', 'int iDown', 'int iWorn', *(f'float f{n}' for n in ('Time', 'Now', 'Step', 'Part', 'X', 'Y', 'Z', 'Turn', 'Tilt', 'Wide', 'Roll', 'Push', 'Spin', 'Side', 'Rise')),
         *(f'ref r{n}' for n in ('Who', 'Thing', 'Floor', 'Blind', 'Door', 'Call')))
NEGATIVE = re.compile(r'(?<![\w).])-(\d+(?:\.\d+)?)')
KEYS = 'GetNumKeysPressed || GetNumMouseButtonsPressed || (IsButtonPressed 4096) || (IsButtonPressed 8192) || (IsButtonPressed 16384) || (IsButtonPressed 32768) || (IsButtonPressed 16)'


def playing(scene, numbers, plugin):
    rows = ['let iPlace := player.AuxVarGetFlt "*FCCastPlace"', 'if iPlace == 0 || MenuMode', '    return', 'endif', 'let iNext := iPlace', 'let iWorn := player.AuxVarGetFlt "*FCCastWorn"',
            'let iCue := player.AuxVarGetFlt "*FCCastCue"', 'let fStep := GetSecondsPassed', 'if fStep > 0.1', '    let fStep := 0.1', 'endif', 'let fTime := (player.AuxVarGetFlt "*FCCastTime") + fStep',
            '; One key ends it, from the first picture on. A key that was already down is not a request.', f'let iDown := {KEYS}',
            'if iDown && player.AuxVarGetFlt "*FCCastDown" == 0', f'    let iNext := {len(scene.PLACES) + 1}', 'endif', 'player.AuxVarSetFlt "*FCCastDown" iDown']
    for number, place in enumerate(scene.PLACES, 1):
        rows += [f'{"else" if number > 1 else ""}if iPlace == {number} && iNext == {number}', *indented(staged(place, number, scene, numbers, plugin))]
    rows += ['endif', 'player.AuxVarSetFlt "*FCCastTime" fTime', 'if iNext != iPlace', '    let rCall := CompileScript "FCCast/Change.txt"', '    Call rCall iNext', 'endif']
    return script('Plays the scene, on every frame. FCCastPlace: 0 nothing plays, or the number of the place.', NAMES, '', rows)


def changing(scene, numbers, plugin):
    """From one place to the next, and out of the last one into the story."""
    last = len(scene.PLACES)
    rows = ['if iNext == 1', '    DisablePlayerControls 1 1 1 0 1 1 1', '    player.AuxVarSetFlt "*FCCastDown" 1', '    player.AuxVarSetFlt "*FCCastWorn" (FileExists "Data\\NVSE\\Plugins\\TTWVR.dll")', '    if IsPC1stPerson == 0', '        ToggleFirstPerson 1', '    endif', 'endif']
    for number, place in enumerate(scene.PLACES, 1):
        rows += [f'if iNext != {number}', *indented(line for k in range(len(place.actors)) for line in
                 (f'let rThing := {form(numbers, f"actor {number} {k}", plugin)}', 'if rThing.GetDisabled == 0', '    rThing.Disable 0', 'endif')), 'endif']
    x, y, z, ahead = standing(scene.PLACES[-1])
    away = put_away(scene.PLACES[-1])
    rows += ['player.AuxVarSetFlt "*FCCastCue" 0', f'player.AuxVarSetFlt "*FCCastTime" {SETTLE}', f'if iNext > {last}',
             *indented([f'let rThing := {form(numbers, f"floor {last}", plugin)}', 'if eval (player.GetParentCell) != (rThing.GetParentCell)', f'    player.MoveTo rThing {x - away[0]:.1f} {y - away[1]:.1f} {z + 6 - away[2]:.1f}', 'else',
                        f'    player.SetPosEx {x:.1f} {y:.1f} {z + 6:.1f}', 'endif', f'player.SetAngle Z {ahead:.1f}', 'player.SetAngle X 0'])]
    for number, place in enumerate(scene.PLACES, 1):
        rows += indented(line for name in ('blind', 'floor') for line in (f'let rThing := {form(numbers, f"{name} {number}", plugin)}', 'rThing.SetPosEx %.1f %.1f %.1f' % put_away(place)))
    door = scene.PLACES[-1].roll
    if door:
        rows += indented([f'let rThing := GetFormFromMod "{scene.LAND}" "{door.door:06X}"', 'rThing.SetNifBlockRotation "Door" 0 0 0 0', 'rThing.SetNifBlockTranslation "Door" 0 0 0 0'])
    rows += [*indented([f'SetCameraFOV {USUAL}', 'EnablePlayerControls 1 1 1 1 1 1 1', 'player.AuxVarErase "*FCCastPlace"']), 'else', '    player.AuxVarSetFlt "*FCCastPlace" iNext', 'endif']
    for number in range(1, last + 1):
        rows += [f'if iNext == {number}', f'    let rThing := {form(numbers, f"floor {number}", plugin)}', '    player.MoveTo rThing', 'endif']
    return script('Into the next place of the scene, 1 to begin with. After the last one the player stands where the story goes on.', ('int iNext', 'ref rThing'), 'iNext', rows)


def script(about, names, given, rows):
    rows = [NEGATIVE.sub(r'(0 - \1)', row) for row in rows]        # the game's own scripts know no number below zero
    return '\n'.join([f'; Made by worlds/cast/direction.py. {about}', *names, f'begin function {{{given}}}', *indented(rows), 'end']) + '\n'


def scripts(scene, numbers, plugin):
    return {'Play.txt': playing(scene, numbers, plugin), 'Change.txt': changing(scene, numbers, plugin)}


LISTENS = '''; Made by worlds/cast/direction.py. The scene listens on every frame. It begins with: Call Change.txt 1
ref rPlay
let rPlay := CompileScript "FCCast/Play.txt"
SetGameMainLoopCallback rPlay 1 1 1
'''
