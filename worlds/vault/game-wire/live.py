"""Hold the game open in a room, so that single orders can be given from outside: python wire.py script ... It ends with the file wire/end."""
import sys, time
from room import enter
from wire import WIRE, alive, stop
if __name__ == '__main__':
    enter(sys.argv[1]); print('ready', flush=True)
    while alive() and not (WIRE / 'end').exists(): time.sleep(1)
    stop()
