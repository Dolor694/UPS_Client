from typing import Optional

from PySide6.QtCore import QPointF, QRectF, Qt, Signal, QEvent
from PySide6.QtGui import QColor, QFont, QMouseEvent, QPainter, QPen, QPixmap, QPaintEvent
from PySide6.QtWidgets import QSizePolicy, QWidget

from Controller.GameBoard import GameBoard
from Controller.Ship import Ship
from Controller.Tile import TileState
from View.Assets.MIneAsset import MineAsset
from View.Assets.ColorPalette import ColorPalette
from View.Assets.ShipAsset import ShipAsset
from View.Assets.TileAsset import TileAsset


class BoardWidget(QWidget):
    tileClicked = Signal(int, int)
    tileRightClicked = Signal(int, int)

    _board: Optional[GameBoard]
    _boardSize: int
    _axisMargin: int
    _showOwnFleet: bool
    _showAllShips: bool
    _isInteractive: bool
    _isLocalTurn: bool
    _hoverCoordinate: Optional[tuple[int, int]]

    def __init__(self, boardSize: int = 10, showOwnFleet: bool = False, isInteractive: bool = False, parent: Optional[QWidget] = None) -> None:
        """
        Constructs a board widget rendering the content.

        :param boardSize: Square dimension of the board.
        :param showOwnFleet: True to ships ships and mines on a board.
        :param isInteractive: True if clicking will work to interact with the board.
        :param parent: The parent widget.
        """
        super().__init__(parent)
        if boardSize <= 0:
            raise ValueError("Board size must be positive")

        self._board = None
        self._boardSize = boardSize
        self._axisMargin = 32
        self._showOwnFleet = showOwnFleet
        self._showAllShips = False
        self._isInteractive = isInteractive
        self._isLocalTurn = False
        self._hoverCoordinate = None

        self.setMinimumSize(360, 360)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMouseTracking(True)


    @property
    def isLocalTurn(self) -> bool:
        """
        Checks whether it is currently the local players turn.

        :returns: True if local player can play, False otherwise.
        """
        return self._isLocalTurn


    def setBoard(self, board: GameBoard) -> None:
        """
        Sets the GameBoard model.

        :param board: The game board.
        """
        self._board = board
        self._boardSize = self._board.rowCount
        self.update()

    def setShowAllShips(self, showAllShips: bool) -> None:
        """
        Sets whether ships on this board are shown regardless of their sunk state.

        :param showAllShips: True to reveal all ships.
        """
        self._showAllShips = showAllShips
        self.update()


    def setLocalTurn(self, isLocalTurn: bool) -> None:
        """
        Updates if it is the local players turn.

        :param isLocalTurn: True when local player can play, False otherwise.
        """
        self._isLocalTurn = isLocalTurn
        self.update()


    def setInteractive(self, isInteractive: bool) -> None:
        """
        Enables or disables user interaction on this board.

        :param isInteractive: True to allow interaction, False to disallow.
        """
        self._isInteractive = isInteractive
        self.update()


    def paintEvent(self, event: QPaintEvent) -> None:
        """
        Renders the board background, labels, tiles, ships, and overlays.

        :param event: The paint event object.
        """
        super().paintEvent(event)

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.fillRect(self.rect(), ColorPalette.backgroundDark)

        tileSize = self._calculateTileSize()
        if tileSize <= 0:
            painter.end()
            return

        gridOriginX = float(self._axisMargin)
        gridOriginY = float(self._axisMargin)

        self._drawCoordinates(painter=painter, originX=gridOriginX, originY=gridOriginY, tileSize=tileSize)

        painter.save()
        painter.translate(gridOriginX, gridOriginY)

        self._drawTiles(painter=painter, tileSize=tileSize)
        if self._showOwnFleet:
            self._drawOwnFleet(painter=painter, tileSize=tileSize)
            self._drawOwnShotOverlays(painter=painter, tileSize=tileSize)
        else:
            self._drawSunkShips(painter=painter, tileSize=tileSize)

        self._drawGridLines(painter=painter, tileSize=tileSize)
        self._drawHoverHighlight(painter=painter, tileSize=tileSize)

        painter.restore()
        painter.end()


    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        """
        Reacts to hover over a tile.

        :param event: Mouse move event.
        """
        coordinate = self._pixelToCoordinate(event.position().x(), event.position().y())
        if coordinate == self._hoverCoordinate:
            super().mouseMoveEvent(event)
            return

        self._hoverCoordinate = coordinate
        self.update()
        super().mouseMoveEvent(event)


    def leaveEvent(self, event: QEvent) -> None:
        """
        Removes hover highlight when cursor leaves.

        :param event: Leave event object.
        """
        if self._hoverCoordinate is not None:
            self._hoverCoordinate = None
            self.update()
        super().leaveEvent(event)


    def mousePressEvent(self, event: QMouseEvent) -> None:
        """
        Creates the TileClicked event if the tile is not shot and shooting is allowed.

        :param event: Mouse press event.
        """

        if not self._isInteractive:
            return

        if event.button() == Qt.MouseButton.RightButton:
            coordinate = self._pixelToCoordinate(event.position().x(), event.position().y())
            if coordinate is None:
                return

            self.tileRightClicked.emit(coordinate[0], coordinate[1])
            return

        if event.button() != Qt.MouseButton.LeftButton:
            super().mousePressEvent(event)
            return

        if not self._isLocalTurn:
            return

        coordinate = self._pixelToCoordinate(event.position().x(), event.position().y())
        if coordinate is None:
            return

        if not self._canShootAtCoordinate(coordinate):
            return

        self.tileClicked.emit(coordinate[0], coordinate[1])


    def _calculateTileSize(self) -> int:
        """
        Calculates square tile size in pixels.

        :returns: Tile size in pixels.
        """

        availableWidth = self.width() - self._axisMargin - 8
        availableHeight = self.height() - self._axisMargin - 8
        usableSize = min(availableWidth, availableHeight)

        if usableSize <= 0:
            return 0

        return usableSize // self._boardSize


    def _pixelToCoordinate(self, pixelX: float, pixelY: float) -> Optional[tuple[int, int]]:
        """
        Converts widget pixel coordinates into board coordinates.

        :param pixelX: Horizontal cursor position in pixels.
        :param pixelY: Vertical cursor position in pixels.
        :returns: The coordinates in the board.
        """
        tileSize = self._calculateTileSize()
        if tileSize <= 0:
            return None

        relX = pixelX - self._axisMargin
        relY = pixelY - self._axisMargin

        if relX < 0 or relY < 0:
            return None

        colIndex = int(relX // tileSize)
        rowIndex = int(relY // tileSize)

        if rowIndex < 0 or rowIndex >= self._boardSize or colIndex < 0 or colIndex >= self._boardSize:
            return None

        return (rowIndex, colIndex)


    def _canShootAtCoordinate(self, coordinate: tuple[int, int]) -> bool:
        """
        Checks if the given tile has not been shot.

        :param coordinate: Target coordinate.
        :returns: True if tile is not in the SHOT state, False otherwise.
        """
        if self._board is None:
            return False

        rowIndex, colIndex = coordinate
        try:
            tile = self._board.getTile(rowIndex, colIndex)
        except:
            return False

        return tile.state != TileState.SHOT


    def _drawCoordinates(self, painter: QPainter, originX: float, originY: float, tileSize: int) -> None:
        """
        Draws column numbers (1..10) above and row letters (A..J) left of the grid.

        :param painter: The painter instance.
        :param originX: Grid left offset in pixels.
        :param originY: Grid top offset in pixels.
        :param tileSize: Square tile size in pixels.
        """
        font = QFont("Consolas", max(9, int(tileSize * 0.32)))
        font.setBold(True)
        painter.setFont(font)
        painter.setPen(QColor(148, 163, 184))

        # Print all the row and column coordinates on the side
        for index in range(self._boardSize):
            colLabel = str(index + 1)
            colRect = QRectF(originX + index * tileSize, 0.0, float(tileSize), float(self._axisMargin))
            painter.drawText(colRect, Qt.AlignmentFlag.AlignCenter, colLabel)

            rowLabel = chr(ord("A") + index)
            rowRect = QRectF(0.0, originY + index * tileSize, float(self._axisMargin), float(tileSize))
            painter.drawText(rowRect, Qt.AlignmentFlag.AlignCenter, rowLabel)


    def _drawTiles(self, painter: QPainter, tileSize: int) -> None:
        """
        Draws all board tiles using the tile asset.

        :param painter: An active painter. (Translated to the origin)
        :param tileSize: Square tile size in pixels.
        """
        if self._board is None:
            return
        
        for rowIndex in range(self._boardSize):
            for colIndex in range(self._boardSize):

                tile = self._board.getTile(rowIndex, colIndex)

                tilePixmap = TileAsset.createPixmap(tile=tile, tileSize=tileSize, showHiddenElements=self._showOwnFleet)
                painter.drawPixmap(colIndex * tileSize, rowIndex * tileSize, tilePixmap)


    def _drawOwnFleet(self, painter: QPainter, tileSize: int) -> None:
        """
        Draws ships and mine when showOwnFleet is enabled.

        :param painter: An active painter. (Translated to the origin)
        :param tileSize: Square tile size in pixels.
        """
        if self._board is None:
            return

        for ship in self._board.ships:
            self._drawSingleShip(painter=painter, ship=ship, tileSize=tileSize)

        # Draw the mine
        if self._board.mineCoordinate is not None:
            mineRow, mineCol = self._board.mineCoordinate
            mineTile = self._board.getTile(mineRow, mineCol)

            isTriggered = mineTile.state == TileState.SHOT
            minePixmap = MineAsset.createPixmap(tileSize=tileSize, isTriggered=isTriggered)

            painter.drawPixmap(mineCol * tileSize, mineRow * tileSize, minePixmap)


    def _drawOwnShotOverlays(self, painter: QPainter, tileSize: int) -> None:
        """
        Draws incoming shot markers above the own fleet.

        :param painter: An active painter. (Translated to the origin)
        :param tileSize: Square tile size in pixels.
        """
        if self._board is None:
            return

        for rowIndex in range(self._boardSize):
            for colIndex in range(self._boardSize):
                self._drawShotOverlay(painter=painter, rowIndex=rowIndex, colIndex=colIndex, tileSize=tileSize)


    def _drawSunkShips(self, painter: QPainter, tileSize: int) -> None:
        """
        Draws only destroyed ships on the enemy board.

        :param painter: An active painter. (Translated to the origin)
        :param tileSize: Square tile size in pixels.
        """
        if self._board is None:
            return

        for ship in self._board.ships:
            if not ship.isSunk and not self._showAllShips:
                continue

            self._drawSingleShip(painter=painter, ship=ship, tileSize=tileSize)
            if not ship.isSunk:
                continue

            for rowIndex, colIndex in ship.coordinates:
                self._drawShotOverlay(
                    painter=painter,
                    rowIndex=rowIndex,
                    colIndex=colIndex,
                    tileSize=tileSize,
                )

        if self._showAllShips and self._board.mineCoordinate is not None:
            mineRow, mineCol = self._board.mineCoordinate
            mineTile = self._board.getTile(mineRow, mineCol)
            minePixmap = MineAsset.createPixmap(
                tileSize=tileSize,
                isTriggered=mineTile.state == TileState.SHOT,
            )
            painter.drawPixmap(mineCol * tileSize, mineRow * tileSize, minePixmap)


    def _drawShotOverlay(self, painter: QPainter, rowIndex: int, colIndex: int, tileSize: int) -> None:
        """
        Draws a shot marker over a ship segment.

        :param painter: An active painter. (Translated to the origin)
        :param rowIndex: Target tile row.
        :param colIndex: Target tile column.
        :param tileSize: Square tile size in pixels.
        """
        if self._board is None:
            return

        tile = self._board.getTile(rowIndex, colIndex)
        if tile.state != TileState.SHOT:
            return

        overlay: QPixmap = TileAsset.createShotOverlayPixmap(tile=tile, tileSize=tileSize)
        painter.drawPixmap(colIndex * tileSize, rowIndex * tileSize, overlay)


    def _drawSingleShip(self, painter: QPainter, ship: Ship, tileSize: int) -> None:
        """
        Draws the ship by its segments.

        :param painter: An active painter. (Translated to the origin)
        :param ship: Ship to draw.
        :param tileSize: Square tile size in pixels.
        """
        coordinates = ship.coordinates

        if not coordinates:
            return

        isHorizontal = len({row for row, _ in coordinates}) == 1
        isSunk = ship.isSunk

        # Draw the ship by segments
        for segmentIndex, (rowIndex, colIndex) in enumerate(coordinates):
            tile = self._board.getTile(rowIndex, colIndex) if self._board is not None else None
            isHit = tile is not None and tile.state == TileState.SHOT

            segmentPixmap: QPixmap = ShipAsset.createSegmentPixmap(
                tileSize=tileSize,
                isHorizontal=isHorizontal,
                isFront=(segmentIndex == len(coordinates) - 1),
                isRear=(segmentIndex == 0),
                isHit=isHit,
                isSunk=isSunk,
            )

            painter.drawPixmap(colIndex * tileSize, rowIndex * tileSize, segmentPixmap)


    def _drawGridLines(self, painter: QPainter, tileSize: int) -> None:
        """
        Draws grid lines over the cells.

        :param painter: An active painter. (Translated to the origin)
        :param tileSize: Square tile size in pixels.
        """
        pen = QPen(ColorPalette.gridLine, 1.0)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)

        totalSize = tileSize * self._boardSize
        for index in range(self._boardSize + 1):
            offset = float(index * tileSize)
            painter.drawLine(QPointF(offset, 0.0), QPointF(offset, float(totalSize)))
            painter.drawLine(QPointF(0.0, offset), QPointF(float(totalSize), offset))


    def _drawHoverHighlight(self, painter: QPainter, tileSize: int) -> None:
        """
        Highlights hovered tile when shooting is permitted and the tile is not shot.

        :param painter: An active painter. (Translated to the origin)
        :param tileSize: Square tile size in pixels.
        """
        if not self._isInteractive or not self._isLocalTurn or self._hoverCoordinate is None:
            return

        if not self._canShootAtCoordinate(self._hoverCoordinate):
            return

        rowIndex, colIndex = self._hoverCoordinate
        hoverRect = QRectF(colIndex * tileSize + 1.5, rowIndex * tileSize + 1.5, tileSize - 3.0, tileSize - 3.0,
)
        pen = QPen(ColorPalette.shipPrimary, 2.0)
        painter.setPen(pen)
        painter.setBrush(QColor(0, 229, 255, 24))
        painter.drawRect(hoverRect)