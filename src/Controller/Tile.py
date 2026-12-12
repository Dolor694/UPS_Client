from enum import Enum

class TileType(Enum):
    EMPTY = 0,
    SHIP = 1,
    MINE = 2

class TileState(Enum):
    UNKNOWN = 0,
    KNOWN = 1,
    REVEALED = 2,
    SHOT = 3

class Tile:
    type : TileType
    state : TileState

    def __init__(self, type : TileType, state : TileState) -> None:
        self.type = type
        self.state = state