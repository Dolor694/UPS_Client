class Ship:
    _isSunk : bool
    _coordinates : list[tuple[int, int]]

    def __init__(self, coordinates : list[tuple[int, int]], sunk : bool = False) -> None:
        self._isSunk = sunk
        self._coordinates = coordinates

    @classmethod
    def fromStartEnd(cls, start : tuple[int, int], end : tuple[int, int]) -> "Ship":
        if (start[0] < 0 or start[1] < 0):
            raise ValueError("Invalid starting coordinates")
        elif (end[0] < 0 or end[1] < 0):
            raise ValueError("Invalid ending coordinates")

        startRow, startCol = start
        endRow, endCol = end
        coords : list[tuple[int, int]] = list()
        
        if (startRow == endRow):
            for i in range(min(startCol, endCol), max(startCol, endCol)):
                coords.append((startRow, i))
        elif (startCol == endCol):
            for i in range(min(startRow, endRow), max(startRow,endRow)):
                coords.append((i, startCol))
        else:
            raise ValueError("Ship can't be diagonal")

        return cls(coords)

    @property
    def isSunk(self) -> bool:
        return self._isSunk

    @property
    def coordinates(self) -> list[tuple[int, int]]:
        return self._coordinates

    def sink(self) -> None:
        self._isSunk = True