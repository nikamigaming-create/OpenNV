"""How do clothes look on the driver, from the front and from behind? Each argument: a name, then the numbers of its pieces in FalloutNV.esm, joined by commas."""
import sys, time
from room import SHOTS, do, enter
from wire import WIRE, order, sight, stop
from PIL import Image

enter(); order('console', 'tm'); do('player.SetPos Y (0 - 1760)', 'player.SetAngle X 9'); files, pieces = [], []
for look in sys.argv[1:]:
    before = pieces; name, *pieces = look.split(',')
    off = [line for piece in before for line in (f'let rThing := GetFormFromMod "FalloutNV.esm" "{piece}"', 'player.UnequipItem rThing 0 1', 'player.RemoveItem rThing 1 1')]
    on = [line for piece in pieces for line in (f'let rThing := GetFormFromMod "FalloutNV.esm" "{piece}"', 'player.AddItem rThing 1 1', 'player.EquipItem rThing 0 1')]
    print(name, 'dressed', do(*off, *on, 'ToggleFirstPerson 1', 'player.SetPos X 280', 'player.SetAngle Z 270', refs='ref rThing\n'), flush=True); time.sleep(1.2)
    do('ToggleFirstPerson 0'); time.sleep(1); file = SHOTS / f'dress-{name}-played.png'; sight(file); files.append(file)              # as somebody playing sees it
    order('console', 'tfc'); do('ToggleFirstPerson 0', 'player.SetPos X 0'); time.sleep(.6)                                       # the camera stays, the driver goes to the middle of the room
    for side, turn in (('front', 90), ('back', 270)):
        do(f'player.SetAngle Z {turn}'); time.sleep(1.2); file = SHOTS / f'dress-{name}-{side}.png'; print(name, side, sight(file), flush=True); files.append(file)
    order('console', 'tfc'); time.sleep(.3)
stop(); (WIRE / 'end').touch(); time.sleep(3)
pictures = [Image.open(f).convert('RGB') for f in files if f.exists()]; w, h = pictures[0].size; cut = (int(w * .36), int(h * .04), int(w * .64), h); one = (300, round(300 * (cut[3] - cut[1]) / (cut[2] - cut[0])))
sheet = Image.new('RGB', (one[0] * 9, one[1] * -(-len(pictures) // 9)))
for k, p in enumerate(pictures): sheet.paste(p.crop(cut).resize(one), (k % 9 * one[0], k // 9 * one[1]))
sheet.save(SHOTS / 'dress.jpg', quality=90); [f.unlink() for f in files if f.exists()]
