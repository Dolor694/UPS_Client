from typing import Iterable

class Ship:
    _isSunk : bool
    _coordinates : list[tuple[int, int]]
    _hitCoordinates : set[tuple[int, int]]

    def __init__(self, coordinates : Iterable[tuple[int, int]], sunk : bool = False) -> None:
        coordinateLIst : list[tuple[int, int]] = list(coordinates)

        if (not coordinateLIst or len(coordinateLIst) == 0):
            raise ValueError("Ship must have at least one coordinate")

        for rowIndex, columnIndex in coordinateLIst:
            if rowIndex < 0 or columnIndex < 0:
                raise ValueError("Ship coordinates must be non-negative")

        self._isSunk = sunk
        self._hitCoordinates = set()
        self._coordinates = coordinateLIst

    @classmethod
    def fromStartEnd(cls, start : tuple[int, int], end : tuple[int, int]) -> "Ship":
        if (start[0] < 0 or start[1] < 0):
            raise ValueError("Invalid starting coordinates")
        elif (end[0] < 0 or end[1] < 0):
            raise ValueError("Invalid ending coordinates")

        startRow, startCol = start
        endRow, endCol = end
        coords : list[tuple[int, int]] = []
        
        if (startRow == endRow):
            for i in range(min(startCol, endCol), max(startCol, endCol) + 1):
                coords.append((startRow, i))
        elif (startCol == endCol):
            for i in range(min(startRow, endRow), max(startRow,endRow) + 1):
                coords.append((i, startCol))
        else:
            raise ValueError("Ship can't be placed diagonally")

        return cls(coords)

    @property
    def isSunk(self) -> bool:
        return self._isSunk

    @property
    def coordinates(self) -> list[tuple[int, int]]:
        return list(self._coordinates)

    @property
    def length(self) -> int:
        return len(self._coordinates)

    def containsCoordinate(self, coordinate: tuple[int, int]) -> bool:
        return coordinate in self._coordinates

    def registerHits(self, coordinates: Iterable[tuple[int, int]]) -> bool:
        for coordinate in coordinates:
            registered = self.registerHit(coordinate)

            if (not registered):
                return False

        return True

    def registerHit(self, coordinate: tuple[int, int]) -> bool:
        if not self.containsCoordinate(coordinate):
            return False

        self._hitCoordinates.add(coordinate)
        if len(self._hitCoordinates) >= len(self._coordinates):
            self._isSunk = True

        return True

    def sink(self) -> None:
        self._isSunk = True