"""The names the public sees, each in one place. Game names only say which games a player has to own."""
MAKER='OpenNV by Filthy Casuals'
ROAD='The Long Haul'                    # the land between the Mojave and the Capital
ROAD_PLUGIN='FCTheLongHaul.esp'
SOUTH,NEW='Southern California','New California'        # what is built from Fallout and from Fallout 2

def mod(name):
    """How a mod of ours is called in the mod manager."""
    return f'{MAKER} - {name}'
