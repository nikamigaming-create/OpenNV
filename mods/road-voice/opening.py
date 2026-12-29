"""Wren's original lines for the interactive opening. Leave room for the machine."""
# These groups share the pilot's designed voice. Isolate groups so low-memory
# systems do not need a single long generation batch.
COUNTER = {
    "WrenDesk": "Hey, driver. Put your name on that plate.",
    "WrenLens": "Look up at the little black lens. Hold still.",
    "WrenDials": "See those seven switches? Give one a push.",
    "WrenLever": "Pull the red handle. Keep what comes out.",
    "WrenMap": "See the lights on the map? Pick a load.",
}
NIGHT = {
    "WrenGoods": "Goodsprings. Green felt, three slabs of slate, sixteen balls.",
    "WrenSlip": "Funny thing. The receipt's already got your name on it.",
    "WrenLamp": "There. That boy with the lamp. Slow down.",
    "WrenWhite": "Driver, wake her up! She's in your lane!",
    "WrenGone": "Driver? Come on, talk to me.",
}
WITNESS = {
    "WrenCapital": "Two copying machines for the Capital. I only got one receipt.",
    "WrenBridge": "Get her off the bridge! It's going under!",
    "WrenCold": "That's a heartbeat. Somebody's in that cold box.",
    "WrenMercy": "Let him read the card. He'll fill it in for you.",
    "WrenReturn": "When you're ready, ask for a ride back to the stop.",
}
UNUSUAL = {
    "WrenGhoul": "Toll booth ahead. She's been waiting for you since the war.",
    "WrenMutant": "Six prisoners. Those hinges ought to come right off in your hands.",
    "WrenRobot": "That beacon thinks you're spare parts. Don't give it your number.",
}
SCENES = {"counter": COUNTER, "night": NIGHT, "witness": WITNESS, "unusual": UNUSUAL}
