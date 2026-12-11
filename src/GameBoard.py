from Tile import *
from Matrix import Matrix
from Ship import Ship

class GameBoard:
    _grid : Matrix[Tile]
    _ships : list[Ship]
    _sunkShips : list[Ship]

    def __init__(self, myBoard : bool, ships : list[Ship] = [], sunkShips : list[Ship] = [], boardSize : int = 10) -> None:
        if (boardSize <= 0):
            raise ValueError("Board has to have positive size")

        self._grid = Matrix[Tile].filled(boardSize, boardSize, Tile(TileType.EMPTY, (TileState.KNOWN if myBoard else TileState.UNKNOWN )))
        self._ships = ships
        self._sunkShips = sunkShips
        #TODO: Set ships

    