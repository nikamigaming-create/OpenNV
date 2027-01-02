"""The dead who are still on their feet. They look as they did when it happened, until somebody touches them."""
MAN, WOMAN, RAGS = 0x2ec65, 0x3dd2d, 0x1ede3
AS_PLACED = 0x20000000                          # the game leaves the joints alone until something moves them


def standing(stage, who, right, ahead, turn, scale=1):
    stage.put(who, right, ahead, 1, turn, scale, flags=AS_PLACED)
