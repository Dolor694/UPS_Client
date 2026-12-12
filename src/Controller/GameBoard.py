from typing import Iterable, Optional

from Controller.Matrix import Matrix
from Controller.Ship import Ship
from Controller.Tile import Tile, TileState, TileType


class GameBoard:
    _grid: Matrix[Tile]
    _ships: list[Ship]
    _sunkShips: list[Ship]
    _mineCoordinate: Optional[tuple[int, int]]
    _isOwnBoard: bool

    def __init__(
        self,
        isOwnBoard: bool,
        boardSize: int = 10,
        ships: Iterable[Ship] = (),
        sunkShips: Iterable[Ship] = (),
        mineCoordinate: Optional[tuple[int, int]] = None,
    ) -> None:
        """
        Constructs a game board.

        :param isOwnBoard: Indicates whether the board belongs to the local player.
        :param boardSize: Square dimension of the board grid.
        :param ships: Initial ships to place on the board.
        :param sunkShips: Initial ships marked as sunk.
        :param mineCoordinate: Optional initial coordinate of the mine.
        """
        if boardSize <= 0:
            raise ValueError("Board size must be positive")

        self._isOwnBoard = isOwnBoard
        self._grid = self._createEmptyGrid(boardSize, boardSize)
        self._ships = []
        self._sunkShips = []
        self._mineCoordinate = None

        for ship in ships:
            self.placeShip(ship)

        if mineCoordinate is not None:
            self.placeMine(mineCoordinate)

        for sunkShip in sunkShips:
            if sunkShip not in self._sunkShips:
                sunkShip.sink()
                self._sunkShips.append(sunkShip)


    @classmethod
    def createForPlacement(cls, boardSize: int = 10, isOwnBoard: bool = True) -> "GameBoard":
        """
        Create an empty board prepared for placing ships and a mine.

        :param boardSize: Square dimension of the board grid.
        :param isOwnBoard: Indicates whether the board belongs to the local player.
        :returns: Newly created board for placement.
        """
        return cls(isOwnBoard=isOwnBoard, boardSize=boardSize)


    @classmethod
    def createPrepared(
        cls,
        ships: Iterable[Ship],
        mineCoordinate: Optional[tuple[int, int]] = None,
        boardSize: int = 10,
        isOwnBoard: bool = True,
    ) -> "GameBoard":
        """
        Create a prepared board with ships and a mine.

        :param ships: Ships to place on the board.
        :param mineCoordinate: Optional coordinate of the mine.
        :param boardSize: Square dimension of the board grid.
        :param isOwnBoard: Indicates whether the board belongs to the local player.
        :returns: Prepared game board.
        """
        board = cls(isOwnBoard=isOwnBoard, boardSize=boardSize)
        for ship in ships:
            board.placeShip(ship)

        if mineCoordinate is not None:
            board.placeMine(mineCoordinate)

        return board


    @property
    def rowCount(self) -> int:
        """
        Gets the number of rows on the board.

        :returns: Number of rows.
        """
        return self._grid.rows


    @property
    def columnCount(self) -> int:
        """
        Gets the number of columns on the board.

        :returns: Number of columns.
        """
        return self._grid.cols


    @property
    def isOwnBoard(self) -> bool:
        """
        Checks if this board belongs to the local player.

        :returns: True if this is the players own board, False otherwise.
        """
        return self._isOwnBoard


    @property
    def ships(self) -> list[Ship]:
        """
        Gets the ships on the board.

        :returns: The list of ships.
        """
        return list(self._ships)


    @property
    def sunkShips(self) -> list[Ship]:
        """
        Gets the sunk ships on the board.

        :returns: The list of sunk ships.
        """
        return list(self._sunkShips)


    @property
    def mineCoordinate(self) -> Optional[tuple[int, int]]:
        """
        Gets the coordinate of the placed mine if present.

        :returns: The coordinate of the mine or None.
        """
        return self._mineCoordinate


    def getTile(self, rowIndex: int, columnIndex: int) -> Tile:
        """
        Gets the tile on the row and column.

        :param rowIndex: The row index.
        :param columnIndex: The column index.
        :returns: Tile at the specified position.
        """
        self._validateCoordinate((rowIndex, columnIndex))
        return self._grid[rowIndex, columnIndex]


    def canPlaceShip(self, ship: Ship) -> bool:
        """
        Check if a ship can be placed without any collision or out of bounds.

        :param ship: Ship to validate.
        :returns: True if the ship can be placed, False otherwise.
        """
        for coordinate in ship.coordinates:
            if not self._isWithinBounds(coordinate):
                return False
            if self._mineCoordinate == coordinate:
                return False
            
            for existingShip in self._ships:
                if existingShip.containsCoordinate(coordinate):
                    return False
                
        return True


    def placeShip(self, ship: Ship) -> None:
        """
        Place a ship onto the board grid.

        :param ship: A ship to place.
        """

        # Validate ship placement.
        if not self.canPlaceShip(ship):
            raise ValueError("Cannot place ship at the given coordinates")

        self._ships.append(ship)
        for rowIndex, columnIndex in ship.coordinates:
            tile = self._grid[rowIndex, columnIndex]
            tile.type = TileType.SHIP
            if ship.isSunk:
                tile.state = TileState.SHOT


    def removeShip(self, coordinate: tuple[int, int]) -> Optional[Ship]:
        """
        Remove a ship covering the given coordinate during placement.

        :param coordinate: Row and column index belonging to the ship.
        :returns: The removed ship or None if no ship was found.
        """
        self._validateCoordinate(coordinate)

        for index, ship in enumerate(self._ships):
            if not ship.containsCoordinate(coordinate):
                continue

            removedShip = self._ships.pop(index)

            for rowIndex, columnIndex in removedShip.coordinates:
                tile = self._grid[rowIndex, columnIndex]
                tile.type = TileType.EMPTY
                tile.state = TileState.UNKNOWN

            return removedShip
        
        return None


    def canPlaceMine(self, coordinate: tuple[int, int]) -> bool:
        """
        Checks if a mine can be placed at the given coordinate.

        :param coordinate: Target row and column index.
        :returns: True if the mine can be placed, False otherwise.
        """
        if not self._isWithinBounds(coordinate):
            return False
        
        if self._grid[coordinate].type == TileType.SHIP:
            return False
        
        for ship in self._ships:
            if ship.containsCoordinate(coordinate):
                return False
            
        return True


    def placeMine(self, coordinate: tuple[int, int]) -> None:
        """
        Place or move the mine at the given coordinate.

        :param coordinate: Target row and column index.
        """
        if not self.canPlaceMine(coordinate):
            raise ValueError("Cannot place mine at the given coordinate")

        # Remove the previous mine if it exists.
        if self._mineCoordinate is not None:
            previousRow, previousColumn = self._mineCoordinate
            self._grid[previousRow, previousColumn].type = TileType.EMPTY

        self._mineCoordinate = coordinate
        rowIndex, columnIndex = coordinate
        self._grid[rowIndex, columnIndex].type = TileType.MINE


    def removeMine(self) -> None:
        """
        Remove the currently placed mine from the board.
        """
        if self._mineCoordinate is None:
            return
        
        rowIndex, columnIndex = self._mineCoordinate

        if self._grid[rowIndex, columnIndex].type == TileType.MINE:
            self._grid[rowIndex, columnIndex].type = TileType.EMPTY

        self._mineCoordinate = None


    def applyShotResult(self, coordinate: tuple[int, int], tileType: Optional[TileType] = None) -> None:
        """
        Mark a tile as shot and update its type.

        :param coordinate: Target row and column index.
        :param tileType: Optional known tile type from the shot.
        """

        #Update the tile state to shot
        self._validateCoordinate(coordinate)
        rowIndex, columnIndex = coordinate
        tile = self._grid[rowIndex, columnIndex]
        tile.state = TileState.SHOT

        if tileType is not None:
            tile.type = tileType

        if tile.type != TileType.SHIP:
            return

        for ship in self._ships:
            if not ship.containsCoordinate(coordinate):
                continue

            ship.registerHit(coordinate)

            if ship.isSunk and (ship not in self._sunkShips):
                self._sunkShips.append(ship)


    def applyRadarReveal(self, coordinate: tuple[int, int], tileType: Optional[TileType] = None) -> None:
        """
        Reveal an unknown tile scanned by a radar.

        :param coordinate: Target row and column index.
        :param tileType: Optional tile type revealed by radar.
        """
        self._validateCoordinate(coordinate)
        rowIndex, columnIndex = coordinate
        tile = self._grid[rowIndex, columnIndex]

        if tileType is not None:
            tile.type = tileType

        if tile.state == TileState.UNKNOWN:
            tile.state = TileState.REVEALED


    def markShipSunk(self, startCoordinate: tuple[int, int], endCoordinate: tuple[int, int]) -> Ship:
        """
        Mark a ship between start and end coordinates as sunk.

        :param startCoordinate: Starting coordinate of the sunk ship.
        :param endCoordinate: Ending coordinate of the sunk ship.
        :returns: Ship instance marked as sunk.
        """
        self._validateCoordinate(startCoordinate)
        self._validateCoordinate(endCoordinate)

        for ship in self._ships:
            if not ship.coordinates:
                continue

            # Check if the ships coordinates match start and end coordinates
            if (ship.coordinates[0] == startCoordinate and ship.coordinates[-1] == endCoordinate) or (ship.coordinates[0] == endCoordinate and ship.coordinates[-1] == startCoordinate):
                for coordinate in ship.coordinates:
                    ship.registerHit(coordinate)
                    self._grid[coordinate].state = TileState.SHOT
                    self._grid[coordinate].type = TileType.SHIP
                ship.sink()

                if ship not in self._sunkShips:
                    self._sunkShips.append(ship)
                
                return ship

        # If no existing ship matches, reconstruct a new sunk ship
        reconstructedShip = Ship.fromStartEnd(startCoordinate, endCoordinate)

        for coordinate in reconstructedShip.coordinates:
            reconstructedShip.registerHit(coordinate)
            self._grid[coordinate].state = TileState.SHOT
            self._grid[coordinate].type = TileType.SHIP

        reconstructedShip.sink()
        self._ships.append(reconstructedShip)
        self._sunkShips.append(reconstructedShip)

        return reconstructedShip


    #FIXME: This method is not used anywhere in the codebase. Consider removing it if it's not needed.
    @staticmethod
    def reconstructShips(shipCoordinates: list[tuple[int, int]], hitCoordinates: set[tuple[int, int]]) -> list[Ship]:
        """
        Reconstruct ships from coordinate sets.

        :param shipCoordinates: Coordinates containing ship tiles.
        :param hitCoordinates: Coordinates that have already been hit.
        :returns: List of reconstructed Ship instances.
        """
        if not shipCoordinates:
            return []

        remaining = set(shipCoordinates)
        reconstructed: list[Ship] = []

        while remaining:
            startRow, startColumn = min(remaining)
            remaining.remove((startRow, startColumn))
            segment = [(startRow, startColumn)]

            # Check horizontal continuation first.
            if (startRow, startColumn + 1) in remaining:
                nextColumn = startColumn + 1
                while (startRow, nextColumn) in remaining:
                    remaining.remove((startRow, nextColumn))
                    segment.append((startRow, nextColumn))
                    nextColumn += 1
                    
            # Otherwise check vertical continuation downward.
            elif (startRow + 1, startColumn) in remaining:
                nextRow = startRow + 1
                while (nextRow, startColumn) in remaining:
                    remaining.remove((nextRow, startColumn))
                    segment.append((nextRow, startColumn))
                    nextRow += 1

            ship = Ship(segment)
            for coordinate in segment:
                if coordinate in hitCoordinates:
                    ship.registerHit(coordinate)
            reconstructed.append(ship)

        return reconstructed


    def _createEmptyGrid(self, rowCount: int, columnCount: int) -> Matrix[Tile]:
        """
        Create a matrix with distinct empty tiles.

        :param rowCount: Number of rows in the matrix.
        :param columnCount: Number of columns in the matrix.
        :returns: Matrix of distinct tiles.
        """

        rows: list[list[Tile]] = []

        for _ in range(rowCount):
            currentRow: list[Tile] = []

            for _ in range(columnCount):
                currentRow.append(Tile(type=TileType.EMPTY, state=TileState.UNKNOWN))

            rows.append(currentRow)

        return Matrix(rows)


    def _isWithinBounds(self, coordinate: tuple[int, int]) -> bool:
        """
        Checks if a coordinate is inside the board grid.

        :param coordinate: Row and column index tuple.
        :returns: True if inside bounds, False otherwise.
        """
        rowIndex, columnIndex = coordinate
        return 0 <= rowIndex < self._grid.rows and 0 <= columnIndex < self._grid.cols


    def _validateCoordinate(self, coordinate: tuple[int, int]) -> None:
        """
        Ensure a coordinate is within board bounds.

        :param coordinate: Row and column index tuple.
        """
        if not self._isWithinBounds(coordinate):
            raise IndexError(f"Coordinate {coordinate} is out of board bounds")