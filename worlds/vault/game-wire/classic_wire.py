"""Run the original quest checks in the disposable desktop. No player saves or process management."""
import importlib
import os
from pathlib import Path
import re
import sys
import time
from types import SimpleNamespace

import machine_wire as desk
import private_keys
import room

LOCAL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LOCAL.parent / 'worlds/tests'))
story = importlib.import_module('play-old-quests')
from meet_old_worlds import FORWARD, STARTERS, USE
from worlds.classic.target import BUILT

CAMPAIGN = os.environ['FC_CLASSIC']
NUMBER = {'fallout-1': '1', 'fallout-2': '2'}[CAMPAIGN]
PLUGINS = (f'FCFallout{NUMBER}.esp',)
DATA = BUILT / CAMPAIGN / 'Data'
DISPLAY = (1600, 900)
WISHES = (('bDisable360Controller', 1), ('fDefaultMasterVolume', 0))
WIRE_MOD = Path(__file__).resolve().parent / 'obj/timing'
SCENARIO = os.environ.get('FC_QUEST', 'scripts')
NATIVE_SOUND = SCENARIO != 'scripts'
# The full second campaign can still be parsing records on a cold start
# after the normal wire deadline. Keep the outer lane and PID checks.
START_SECONDS = 240 if CAMPAIGN == 'fallout-2' else 75


def say(*words):
    print('Classic', *words, flush=True)


def report_worker(root):
    """Keep the compiler's reasons while the disposable NVSE log still exists."""
    log = root / 'game/nvse.log'
    if not log.is_file():
        return
    problems = set()
    for line in log.read_text(encoding='cp1252', errors='replace').splitlines():
        line = line.strip()
        if not re.search(r'invalid|could not|error|expected|failed|unable|not found|not a valid|unknown command', line, re.I):
            continue
        if len(problems) >= 96 or line in problems or ':\\' in line:
            continue
        problems.add(line)
        say('compiler', line[:210])


def prepare(root):
    if not (DATA / PLUGINS[0]).is_file():
        raise FileNotFoundError('Missing classic plugin')
    if SCENARIO not in story.STORIES['FCF' + NUMBER]:
        raise ValueError('No such quest in this campaign')
    return {CAMPAIGN: DATA, 'Test keyboard': private_keys.adapter()}


class PrivateStory(private_keys.Controls, story.Story):
    def __init__(self):
        self.bind_controls(FORWARD, USE)
        plugin = story.Plugin(DATA)
        if plugin.file.name != PLUGINS[0]:
            raise ValueError('Wrong classic plugin')
        self.world = SimpleNamespace(key='FCF' + NUMBER, plugin=PLUGINS[0])
        self.read_story(DATA, plugin, None, ('WastelandNV', -70000, -2000, 9000))

    def check(self, words, true):
        say('OK' if true else 'FAILED', words)
        if not true:
            self.faults.append(words)
            if self.ask('player.GetDead') != '0':
                self.shot('death')
                raise RuntimeError(f'Player died during {words}')
        return true

    def help(self, words):
        say('assistance', words)
        self.helped.append(words)

    def shot(self, name):
        say(name, 'cell', self.state()['cell'], 'health', self.ask('player.GetAV Health'),
            'floor', self.value('Floor'), 'pending', self.value('Pending'), 'timer clock', self.value('Seconds'))
        if os.environ.get('FC_DIAGNOSTICS') == 'current-classic' and self.shots < 10:
            self.shots += 1
            desk.diagnostic_frame(f'classic-{self.shots}-{name}')

    def awake(self):
        """Take earned levels before crossing a cell boundary. Preserve and report unknown menus."""
        end = time.monotonic() + 30
        completed = set()
        while time.monotonic() < end:
            if self.ask('player.GetDead') != '0':
                self.shot('death')
                raise RuntimeError('Player died before the next action')
            if self.state()['any_menu'] == '0':
                return
            menu = self.ask('GetActiveMenuMode')
            say('blocked by menu', menu)
            if menu == '1027':
                self.level_up(say)
                level = int(self.number('player.GetLevel'))
                if level in completed:
                    raise RuntimeError(f'Level {level} reopened after spending its skill points')
                completed.add(level)
                # One award can span several levels. Each verified level
                # starts its own wait for the next screen to settle.
                end = time.monotonic() + 30
                time.sleep(.8)
            elif menu == '1001':
                self.close_messages(quiet=1)
            else:
                time.sleep(.5)
        self.shot('blocking-menu')
        raise RuntimeError(f'Unexpected menu {self.ask("GetActiveMenuMode")} in {self.state()}')

    def begin(self):
        say(CAMPAIGN, SCENARIO, 'private start, tgm off, collision on, keys', self.keys)
        self.run('SetInCharGen 0\nToggleFirstPerson 1\nEnablePlayerControls')
        stem = Path(self.world.plugin).stem
        for part in STARTERS:
            script = f'ln_{stem}{part}.txt'
            if not (DATA / 'NVSE/plugins/scripts' / script).is_file():
                raise FileNotFoundError(script)
            if self.run(f'RunBatchScript "Data/NVSE/plugins/scripts/{script}"') != '1':
                raise RuntimeError('Starter failed ' + script)
        if SCENARIO != 'scripts':
            # COC skips all starting equipment. Use the actual armour item
            # and normal damage calculation, including its condition.
            worn = self.answer('''let rSuit := GetFormFromMod "FalloutNV.esm" "020420"
player.AddItem rSuit 1 1
player.EquipItem rSuit 0 1
SetFunctionValue (player.GetItemCount rSuit)''', 'ref rSuit')
            if worn != '1' or not self.until(lambda: self.ask(
                    'player.GetEquipped (GetFormFromMod "FalloutNV.esm" "020420")') == '1', 3):
                raise RuntimeError('No verified starting armour')
            self.help('the player equipped one suit of combat armour for the quest test')
            before = self.state()
            self.press(FORWARD, .9)
            after = self.state()
            if max(abs(float(after[k]) - float(before[k])) for k in 'xy') < 50:
                raise RuntimeError('No movement from the private keyboard')
            time.sleep(.5)


def run(profile):
    if profile.name != 'new-vegas':
        raise RuntimeError('Expected private New Vegas')
    room.enter('Goodsprings')
    game = PrivateStory()
    try:
        game.begin()
        story.STORIES[game.world.key][SCENARIO](game)
        if game.faults or game.ask('player.GetDead') != '0':
            raise RuntimeError(f'Unfinished checks {game.faults}')
        say('finished', CAMPAIGN, SCENARIO, 'assisted steps', len(game.helped))
    finally:
        game.hold(0)
