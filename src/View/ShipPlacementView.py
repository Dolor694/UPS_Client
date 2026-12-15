from dataclasses import dataclass
from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPixmap, QWheelEvent, QMouseEvent
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from Controller.GameBoard import GameBoard
from Controller.Ship import Ship
from Controller.Tile import TileState, TileType
from View.Assets.ColorPalette import ColorPalette, ColorConvertor
from View.Assets.MIneAsset import MineAsset
from View.Assets.ShipAsset import ShipAsset
from View.BoardWidget import BoardWidget


@dataclass
class PlacementItemSpec:
    itemId: str
    label: str
    length: int
    isMine: bool = False


class PlacementView(QWidget):
    fleetSubmitted = Signal(list, object)
    """
    Emits (placedShips, mineCoordinate) when all ships and the mine are validly placed.
    """

    _titleLabel: QLabel
    _boardWidget: BoardWidget
    _board: GameBoard
    _rotateButton: QPushButton
    _orientationLabel: QLabel
    _clearButton: QPushButton
    _submitButton: QPushButton
    _statusLabel: QLabel
    _paletteContainerLayout: QVBoxLayout
    _itemWidgets: dict[str, QFrame]

    _itemsToPlace: list[PlacementItemSpec]
    _selectedItemId: Optional[str]
    _isHorizontal: bool
    _placedShips: dict[str, Ship]
    _mineCoordinate: Optional[tuple[int, int]]

    def __init__(
        self,
        boardSize: int = 10,
        shipLengths: Optional[list[int]] = None,
        includeMine: bool = True,
        parent: Optional[QWidget] = None,
    ) -> None:
        """
        Constructs the ship and mine placement screen.

        :param boardSize: Square dimension of the game board.
        :param shipLengths: Lengths of ships to place (defaults to [4, 3, 3, 2, 2, 2, 1, 1, 1, 1] or tactical fleet).
        :param includeMine: True if a mine must also be placed before submitting.
        :param parent: Optional parent QWidget.
        :returns: None.
        """
        super().__init__(parent)
        self._board = GameBoard(True)
        self._isHorizontal = True
        self._placedShips = {}
        self._mineCoordinate = None
        self._itemWidgets = {}

        lengths = shipLengths if shipLengths is not None else [4, 3, 2, 2, 1]
        self._itemsToPlace = self._buildItemSpecs(lengths=lengths, includeMine=includeMine)
        self._selectedItemId = self._itemsToPlace[0].itemId if self._itemsToPlace else None

        self._buildLayout(boardSize=boardSize)
        self._applyStyles()
        self._connectSignals()
        self._rebuildPaletteCards()
        self._syncBoardAndState()

    def resetPlacement(self) -> None:
        """
        Clears all placed ships and the mine and restores the initial selection.

        :returns: None.
        """
        self._placedShips.clear()
        self._mineCoordinate = None
        self._board = GameBoard(True)
        self._selectedItemId = self._itemsToPlace[0].itemId if self._itemsToPlace else None
        self._statusLabel.setText("Select a ship or mine on the right and click on the board.")
        self._syncBoardAndState()

    def getPlacedShips(self) -> list[Ship]:
        """
        Returns all currently placed Ship models in placement order.

        :returns: List of placed Ship instances.
        """
        return [self._placedShips[spec.itemId] for spec in self._itemsToPlace if spec.itemId in self._placedShips]

    def getMineCoordinate(self) -> Optional[tuple[int, int]]:
        """
        Returns the placed mine (rowIndex, colIndex) coordinate or None if unplaced.

        :returns: Mine coordinate tuple or None.
        """
        return self._mineCoordinate

    def wheelEvent(self, event: QWheelEvent) -> None:
        """
        Rotates current placement orientation when scrolling the mouse wheel.

        :param event: Wheel event object.
        :returns: None.
        """
        deltaY = event.angleDelta().y()
        if deltaY == 0:
            super().wheelEvent(event)
            return

        self._toggleOrientation()
        event.accept()

    def _buildItemSpecs(self, lengths: list[int], includeMine: bool) -> list[PlacementItemSpec]:
        """
        Creates placement specifications for ships and optional mine.

        :param lengths: List of ship lengths.
        :param includeMine: True to include a mine item.
        :returns: List of PlacementItemSpec entries.
        """
        specs: list[PlacementItemSpec] = []
        for index, length in enumerate(lengths):
            specs.append(
                PlacementItemSpec(
                    itemId=f"ship_{index}_{length}",
                    label=f"Ship ({length})",
                    length=length,
                    isMine=False,
                )
            )

        if includeMine:
            specs.append(
                PlacementItemSpec(
                    itemId="mine_0",
                    label="Naval Mine",
                    length=1,
                    isMine=True,
                )
            )

        return specs

    def _buildLayout(self, boardSize: int) -> None:
        """
        Arranges header, central board, right-hand ship/mine dock, and bottom-right submit button.

        :param boardSize: Square board size.
        :returns: None.
        """
        mainLayout = QVBoxLayout(self)
        mainLayout.setContentsMargins(24, 18, 24, 20)
        mainLayout.setSpacing(14)

        self._titleLabel = QLabel("Pace your ships", self)
        self._titleLabel.setObjectName("TitleLabel")
        self._titleLabel.setAlignment(Qt.AlignmentFlag.AlignCenter)

        centerLayout = QHBoxLayout()
        centerLayout.setSpacing(20)

        self._boardWidget = BoardWidget(
            boardSize=boardSize,
            showOwnFleet=True,
            isInteractive=True,
            parent=self,
        )
        self._boardWidget.setLocalTurn(True)

        rightPanel = QFrame(self)
        rightPanel.setObjectName("DockPanel")
        rightPanel.setMinimumWidth(240)
        rightPanel.setMaximumWidth(300)

        rightLayout = QVBoxLayout(rightPanel)
        rightLayout.setContentsMargins(16, 16, 16, 16)
        rightLayout.setSpacing(12)

        dockHeader = QLabel("AVAILABLE UNITS", rightPanel)
        dockHeader.setObjectName("DockHeaderLabel")

        self._orientationLabel = QLabel("Orientation: HORIZONTAL", rightPanel)
        self._orientationLabel.setObjectName("OrientationLabel")

        self._rotateButton = QPushButton("Rotate (Wheel / Click)", rightPanel)
        self._rotateButton.setObjectName("RotateButton")
        self._rotateButton.setCursor(Qt.CursorShape.PointingHandCursor)

        self._clearButton = QPushButton("Clear All", rightPanel)
        self._clearButton.setObjectName("ClearButton")
        self._clearButton.setCursor(Qt.CursorShape.PointingHandCursor)

        self._paletteContainerLayout = QVBoxLayout()
        self._paletteContainerLayout.setSpacing(8)

        rightLayout.addWidget(dockHeader)
        rightLayout.addWidget(self._orientationLabel)
        rightLayout.addWidget(self._rotateButton)
        rightLayout.addWidget(self._clearButton)
        rightLayout.addLayout(self._paletteContainerLayout)
        rightLayout.addStretch(1)

        centerLayout.addWidget(self._boardWidget, stretch=1)
        centerLayout.addWidget(rightPanel)

        bottomLayout = QHBoxLayout()
        bottomLayout.setSpacing(16)

        self._statusLabel = QLabel("Select a unit on the right and click the board to place.", self)
        self._statusLabel.setObjectName("StatusLabel")

        self._submitButton = QPushButton("Send Fleet", self)
        self._submitButton.setObjectName("SubmitButton")
        self._submitButton.setCursor(Qt.CursorShape.PointingHandCursor)
        self._submitButton.setEnabled(False)

        bottomLayout.addWidget(self._statusLabel, stretch=1)
        bottomLayout.addWidget(self._submitButton)

        mainLayout.addWidget(self._titleLabel)
        mainLayout.addLayout(centerLayout, stretch=1)
        mainLayout.addLayout(bottomLayout)

    def _rebuildPaletteCards(self) -> None:
        """
        Builds visual preview cards for each ship and mine in the right dock.

        :returns: None.
        """
        self._itemWidgets.clear()
        for spec in self._itemsToPlace:
            card = QFrame(self)
            card.setObjectName("UnitCard")
            card.setCursor(Qt.CursorShape.PointingHandCursor)

            cardLayout = QHBoxLayout(card)
            cardLayout.setContentsMargins(10, 8, 10, 8)
            cardLayout.setSpacing(10)

            previewPixmap = self._createUnitPreviewPixmap(spec=spec)
            iconLabel = QLabel(card)
            iconLabel.setPixmap(previewPixmap)

            textLabel = QLabel(spec.label, card)
            textLabel.setObjectName("UnitLabel")

            stateLabel = QLabel("READY", card)
            stateLabel.setObjectName("UnitStateLabel")

            cardLayout.addWidget(iconLabel)
            cardLayout.addWidget(textLabel, stretch=1)
            cardLayout.addWidget(stateLabel)

            card.mousePressEvent = lambda event, itemId=spec.itemId: self._onPaletteCardClicked(event, itemId)
            self._paletteContainerLayout.addWidget(card)
            self._itemWidgets[spec.itemId] = card

    def _createUnitPreviewPixmap(self, spec: PlacementItemSpec) -> QPixmap:
        """
        Renders a small neon preview pixmap for a ship or naval mine.

        :param spec: Item specification to preview.
        :returns: Rendered QPixmap.
        """
        tilePx = 24
        if spec.isMine:
            return MineAsset.createPixmap(tileSize=tilePx, isTriggered=False)

        totalWidth = tilePx * spec.length
        pixmap = QPixmap(totalWidth, tilePx)
        pixmap.fill(Qt.GlobalColor.transparent)

        from PySide6.QtGui import QPainter
        painter = QPainter(pixmap)
        for index in range(spec.length):
            seg = ShipAsset.createSegmentPixmap(
                tileSize=tilePx,
                isHorizontal=True,
                isFront=(index == spec.length - 1),
                isRear=(index == 0),
                isHit=False,
                isSunk=False,
            )
            painter.drawPixmap(index * tilePx, 0, seg)
        painter.end()
        return pixmap

    def _applyStyles(self) -> None:
        """
        Applies neon-minimalist styling using ColorPalette colors.

        :returns: None.
        """
        bgHex = ColorConvertor.colorToHex(ColorPalette.backgroundDark)
        borderHex = ColorConvertor.colorToHex(ColorPalette.gridLine)
        primaryHex = ColorConvertor.colorToHex(ColorPalette.shipPrimary)
        mineHex = ColorConvertor.colorToHex(ColorPalette.minePrimary)

        self.setStyleSheet(
            f"""
            QWidget {{
                background-color: {bgHex};
                color: #E2E8F0;
                font-family: Consolas, monospace;
            }}
            QLabel#TitleLabel {{
                color: {primaryHex};
                font-size: 22px;
                font-weight: bold;
            }}
            QFrame#DockPanel {{
                background-color: #111C30;
                border: 1px solid {borderHex};
                border-radius: 10px;
            }}
            QLabel#DockHeaderLabel, QLabel#OrientationLabel {{
                color: #CBD5E1;
                font-size: 12px;
                font-weight: bold;
            }}
            QFrame#UnitCard {{
                background-color: {bgHex};
                border: 1px solid {borderHex};
                border-radius: 6px;
            }}
            QFrame#UnitCard[selected="true"] {{
                border: 1.5px solid {primaryHex};
                background-color: #15233C;
            }}
            QFrame#UnitCard[placed="true"] {{
                border: 1px solid #334155;
                opacity: 0.7;
            }}
            QLabel#UnitLabel {{
                color: #F8FAFC;
                font-size: 12px;
                font-weight: bold;
            }}
            QLabel#UnitStateLabel {{
                color: {mineHex};
                font-size: 11px;
                font-weight: bold;
            }}
            QPushButton#RotateButton, QPushButton#ClearButton {{
                background-color: transparent;
                border: 1px solid {primaryHex};
                border-radius: 6px;
                padding: 7px 10px;
                font-size: 12px;
                font-weight: bold;
                color: {primaryHex};
            }}
            QPushButton#RotateButton:hover, QPushButton#ClearButton:hover {{
                background-color: rgba(0, 229, 255, 24);
            }}
            QLabel#StatusLabel {{
                color: #94A3B8;
                font-size: 13px;
            }}
            QPushButton#SubmitButton {{
                background-color: transparent;
                border: 1.5px solid {primaryHex};
                border-radius: 6px;
                padding: 10px 20px;
                font-size: 14px;
                font-weight: bold;
                color: {primaryHex};
            }}
            QPushButton#SubmitButton:hover {{
                background-color: rgba(0, 229, 255, 28);
            }}
            QPushButton#SubmitButton:disabled {{
                border-color: #475569;
                color: #64748B;
            }}
            """
        )

    def _connectSignals(self) -> None:
        """
        Connects board clicks, orientation controls, reset, and submit button.

        :returns: None.
        """
        self._rotateButton.clicked.connect(self._toggleOrientation)
        self._clearButton.clicked.connect(self.resetPlacement)
        self._submitButton.clicked.connect(self._onSubmitClicked)
        self._boardWidget.tileClicked.connect(self._onBoardLeftClick)
        if hasattr(self._boardWidget, "tileRightClicked"):
            self._boardWidget.tileRightClicked.connect(self._onBoardRightClick)

    def _toggleOrientation(self) -> None:
        """
        Flips ship placement orientation between horizontal and vertical.

        :returns: None.
        """
        self._isHorizontal = not self._isHorizontal
        modeText = "HORIZONTAL" if self._isHorizontal else "VERTICAL"
        self._orientationLabel.setText(f"Orientation: {modeText}")

    def _onPaletteCardClicked(self, event: QMouseEvent, itemId: str) -> None:
        """
        Selects an unplaced unit from the right dock when left-clicked.

        :param event: Mouse event on the palette card.
        :param itemId: Identifier of clicked ship or mine.
        :returns: None.
        """
        if event.button() != Qt.MouseButton.LeftButton:
            return

        if itemId in self._placedShips or (itemId == "mine_0" and self._mineCoordinate is not None):
            self._statusLabel.setText("Unit already placed. Right-click it on the board to remove.")
            return

        self._selectedItemId = itemId
        self._refreshPaletteStates()

    def _onBoardLeftClick(self, rowIndex: int, colIndex: int) -> None:
        """
        Validates and places the currently selected ship or mine at the clicked coordinate.

        :param rowIndex: Target row index on board.
        :param colIndex: Target column index on board.
        :returns: None.
        """
        spec = self._findSelectedSpec()
        if spec is None:
            self._statusLabel.setText("All units placed or none selected. Right-click a unit to remove.")
            return

        if spec.isMine:
            self._tryPlaceMine(rowIndex=rowIndex, colIndex=colIndex, spec=spec)
            return

        self._tryPlaceShip(rowIndex=rowIndex, colIndex=colIndex, spec=spec)

    def _onBoardRightClick(self, rowIndex: int, colIndex: int) -> None:
        """
        Removes a placed ship or mine located at the right-clicked coordinate.

        :param rowIndex: Clicked row index.
        :param colIndex: Clicked column index.
        :returns: None.
        """
        target = (rowIndex, colIndex)
        if self._mineCoordinate == target:
            self._mineCoordinate = None
            self._selectedItemId = "mine_0"
            self._statusLabel.setText("Naval mine removed.")
            self._syncBoardAndState()
            return

        for itemId, ship in list(self._placedShips.items()):
            if target not in ship.coordinates:
                continue

            del self._placedShips[itemId]
            self._selectedItemId = itemId
            self._statusLabel.setText("Ship removed from board.")
            self._syncBoardAndState()
            return

    def _tryPlaceMine(self, rowIndex: int, colIndex: int, spec: PlacementItemSpec) -> None:
        """
        Places the mine if the target cell is within bounds and unoccupied.

        :param rowIndex: Target row index.
        :param colIndex: Target column index.
        :param spec: Mine item specification.
        :returns: None.
        """
        if self._mineCoordinate is not None:
            self._statusLabel.setText("Mine is already placed. Right-click it to move.")
            return

        if not self._isCellFree(rowIndex=rowIndex, colIndex=colIndex):
            self._statusLabel.setText("Cannot place mine on an occupied tile.")
            return

        self._mineCoordinate = (rowIndex, colIndex)
        self._selectNextUnplacedItem()
        self._statusLabel.setText("Naval mine placed.")
        self._syncBoardAndState()

    def _tryPlaceShip(self, rowIndex: int, colIndex: int, spec: PlacementItemSpec) -> None:
        """
        Places a ship starting at (rowIndex, colIndex) if bounds and occupancy rules pass.

        :param rowIndex: Starting row index.
        :param colIndex: Starting column index.
        :param spec: Ship item specification.
        :returns: None.
        """
        if spec.itemId in self._placedShips:
            self._statusLabel.setText("Ship already placed. Right-click it on the board to reset.")
            return

        coordinates = self._computeShipCoordinates(
            startRow=rowIndex,
            startCol=colIndex,
            length=spec.length,
            isHorizontal=self._isHorizontal,
        )
        if coordinates is None:
            self._statusLabel.setText("Ship does not fit inside board boundaries.")
            return

        for rIdx, cIdx in coordinates:
            if not self._isCellFree(rowIndex=rIdx, colIndex=cIdx):
                self._statusLabel.setText("Cannot place ship: tile is already occupied.")
                return

        self._placedShips[spec.itemId] = Ship(coordinates=coordinates)
        self._selectNextUnplacedItem()
        self._statusLabel.setText(f"{spec.label} placed.")
        self._syncBoardAndState()

    def _computeShipCoordinates(
        self,
        startRow: int,
        startCol: int,
        length: int,
        isHorizontal: bool,
    ) -> Optional[list[tuple[int, int]]]:
        """
        Computes ship coordinates from anchor cell and orientation, or None if out of bounds.

        :param startRow: Starting row index.
        :param startCol: Starting column index.
        :param length: Ship length in tiles.
        :param isHorizontal: True for horizontal placement, False for vertical.
        :returns: List of (row, col) coordinates or None when invalid.
        """
        if length <= 0:
            return None

        coords: list[tuple[int, int]] = []
        size = self._board.rowCount
        for offset in range(length):
            rIdx = startRow if isHorizontal else startRow + offset
            cIdx = startCol + offset if isHorizontal else startCol
            if rIdx < 0 or rIdx >= size or cIdx < 0 or cIdx >= size:
                return None
            coords.append((rIdx, cIdx))

        return coords

    def _isCellFree(self, rowIndex: int, colIndex: int) -> bool:
        """
        Checks whether a tile has no placed ship and no placed mine.

        :param rowIndex: Tile row index.
        :param colIndex: Tile column index.
        :returns: True if tile is free, False otherwise.
        """
        target = (rowIndex, colIndex)
        if self._mineCoordinate == target:
            return False

        for ship in self._placedShips.values():
            if target in ship.coordinates:
                return False

        return True

    def _selectNextUnplacedItem(self) -> None:
        """
        Automatically selects the next unplaced item if any remain.

        :returns: None.
        """
        for spec in self._itemsToPlace:
            if spec.isMine:
                if self._mineCoordinate is None:
                    self._selectedItemId = spec.itemId
                    return
                continue

            if spec.itemId not in self._placedShips:
                self._selectedItemId = spec.itemId
                return

        self._selectedItemId = None

    def _findSelectedSpec(self) -> Optional[PlacementItemSpec]:
        """
        Returns the currently selected PlacementItemSpec or None.

        :returns: Selected item specification or None.
        """
        if self._selectedItemId is None:
            return None

        for spec in self._itemsToPlace:
            if spec.itemId == self._selectedItemId:
                return spec

        return None

    def _allUnitsPlaced(self) -> bool:
        """
        Checks whether all required ships and the mine (when required) are placed.

        :returns: True when complete placement is achieved, False otherwise.
        """
        for spec in self._itemsToPlace:
            if spec.isMine:
                if self._mineCoordinate is None:
                    return False
                continue

            if spec.itemId not in self._placedShips:
                return False

        return True

    def _syncBoardAndState(self) -> None:
        """
        Rebuilds the temporary GameBoard model for preview and updates button/card states.

        :returns: None.
        """
        board = GameBoard(True)
        ships = self.getPlacedShips()

        for ship in ships:
            board.placeShip(ship)

        for ship in ships:
            for rIdx, cIdx in ship.coordinates:
                tile = board.getTile(rIdx, cIdx)
                tile.type = TileType.SHIP
                tile.state = TileState.UNKNOWN

        if self._mineCoordinate is not None:
            mRow, mCol = self._mineCoordinate
            board.placeMine(self._mineCoordinate)
            mineTile = board.getTile(mRow, mCol)
            mineTile.type = TileType.MINE
            mineTile.state = TileState.UNKNOWN

        self._board = board
        self._boardWidget.setBoard(self._board)
        self._submitButton.setEnabled(self._allUnitsPlaced())
        self._refreshPaletteStates()

    def _refreshPaletteStates(self) -> None:
        """
        Updates selection and placed badges on all unit cards in the right panel.

        :returns: None.
        """
        for spec in self._itemsToPlace:
            card = self._itemWidgets.get(spec.itemId)
            if card is None:
                continue

            isPlaced = (
                (self._mineCoordinate is not None)
                if spec.isMine
                else (spec.itemId in self._placedShips)
            )
            isSelected = (spec.itemId == self._selectedItemId) and not isPlaced

            card.setProperty("selected", isSelected)
            card.setProperty("placed", isPlaced)

            stateLabel = card.findChild(QLabel, "UnitStateLabel")
            if stateLabel is not None:
                stateLabel.setText("PLACED" if isPlaced else ("SELECTED" if isSelected else "READY"))

            style = card.style()
            style.unpolish(card)
            style.polish(card)
            card.update()

    def _onSubmitClicked(self) -> None:
        """
        Emits fleetSubmitted only if all ships and mine are validly placed.

        :returns: None.
        """
        if not self._allUnitsPlaced():
            self._submitButton.setEnabled(False)
            self._statusLabel.setText("Place all ships and the mine before sending.")
            return

        self.fleetSubmitted.emit(self.getPlacedShips(), self._mineCoordinate)