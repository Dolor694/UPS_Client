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
class PlacementItemContainer:
    itemId: str
    label: str
    length: int
    isMine: bool = False

"""
Helper class to handle the card mouse event

Could not assing lambda function, this removing the mousePressEvent worked (would work with lambda, but strict mypy would not allow it -> It did not know the type)
"""
class UnitCardWidget(QFrame):
    unitClicked = Signal(str)

    _itemId: str

    def __init__(self, itemId: str, labelText: str, previewPixmap: QPixmap, parent: Optional[QWidget] = None) -> None:
        """
        Constructs a preview card for ship or mine placement.

        :param itemId: Unique identifier of the unit.
        :param labelText: Display label for the unit.
        :param previewPixmap: The pixmap to show.
        :param parent: Optional parent QWidget.
        """
        super().__init__(parent)
        self._itemId = itemId
        self.setObjectName("UnitCard")
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        cardLayout = QHBoxLayout(self)
        cardLayout.setContentsMargins(10, 8, 10, 8)
        cardLayout.setSpacing(10)

        iconLabel = QLabel(self)
        iconLabel.setPixmap(previewPixmap)

        textLabel = QLabel(labelText, self)
        textLabel.setObjectName("UnitLabel")

        stateLabel = QLabel("READY", self)
        stateLabel.setObjectName("UnitStateLabel")

        cardLayout.addWidget(iconLabel)
        cardLayout.addWidget(textLabel, stretch=1)
        cardLayout.addWidget(stateLabel)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        """
        Runs unitClicked if the card was clicked.

        :param event: Mouse press event.
        """
        if event.button() != Qt.MouseButton.LeftButton:
            super().mousePressEvent(event)
            return

        self.unitClicked.emit(self._itemId)

class PlacementView(QWidget):
    fleetSubmitted = Signal(list, object)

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

    _itemsToPlace: list[PlacementItemContainer]
    _selectedItemId: Optional[str]
    _isHorizontal: bool
    _placedShips: dict[str, Ship]
    _mineCoordinate: Optional[tuple[int, int]]
    _fleetSubmitted: bool

    def __init__(self, boardSize: int = 10, shipLengths: Optional[list[int]] = None, includeMine: bool = True, parent: Optional[QWidget] = None) -> None:
        """
        Constructs the ship and mine placement screen.

        :param boardSize: Size of the game board.
        :param shipLengths: Lengths of ships to place.
        :param includeMine: True if a mine must be placed.
        :param parent: Optional parent QWidget.
        """
        super().__init__(parent)
        self._board = GameBoard(True)
        self._isHorizontal = True
        self._placedShips = {}
        self._mineCoordinate = None
        self._fleetSubmitted = False
        self._itemWidgets = {}

        lengths = shipLengths if shipLengths is not None else [5, 4, 3, 3, 2]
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
        """
        self._placedShips.clear()
        self._mineCoordinate = None
        self._fleetSubmitted = False
        self._board = GameBoard(True)
        self._selectedItemId = self._itemsToPlace[0].itemId if self._itemsToPlace else None
        self._statusLabel.setText("Select a ship or mine on the right and click on the board.")
        self._syncBoardAndState()


    def setFleetSubmitted(self, submitted: bool) -> None:
        """
        Updates whether the current fleet has been submitted to the server.

        :param submitted: True after sending or accepting the fleet.
        """
        self._fleetSubmitted = submitted
        self._submitButton.setEnabled(not submitted and self._allObjectsPlaced())


    def setStatusMessage(self, message: str) -> None:
        """
        Sets the placement status message.
        """
        self._statusLabel.setText(message)


    def getPlacedShips(self) -> list[Ship]:
        """
        Gets all currently placed ships in placement order.

        :returns: List of placed ships.
        """
        return [self._placedShips[item.itemId] for item in self._itemsToPlace if item.itemId in self._placedShips]


    def getMineCoordinate(self) -> Optional[tuple[int, int]]:
        """
        Gets the placed mine coordinate or None if not placed.

        :returns: The optional mine coordinate tuple.
        """
        return self._mineCoordinate


    def wheelEvent(self, event: QWheelEvent) -> None:
        """
        Rotates current placement rotation on scrolling.

        :param event: The wheel rotation event.
        """
        deltaY = event.angleDelta().y()
        if deltaY == 0:
            super().wheelEvent(event)
            return

        self._toggleRotation()
        event.accept()


    def _buildItemSpecs(self, lengths: list[int], includeMine: bool) -> list[PlacementItemContainer]:
        """
        Creates placement items for ships and optional mine.

        :param lengths: List of ship lengths.
        :param includeMine: True to include a mine.
        :returns: List of placement containers.
        """
        items: list[PlacementItemContainer] = []
        for index, length in enumerate(lengths):
            items.append(PlacementItemContainer(itemId=f"ship_{index}_{length}", label=f"Ship ({length})", length=length, isMine=False))

        if includeMine:
            items.append(PlacementItemContainer(itemId="mine", label="Mine", length=1, isMine=True))

        return items


    def _buildLayout(self, boardSize: int) -> None:
        """
        Builds the layout of the page.

        :param boardSize: The board size.
        """
        mainLayout = QVBoxLayout(self)
        mainLayout.setContentsMargins(24, 18, 24, 20)
        mainLayout.setSpacing(14)

        self._titleLabel = QLabel("Pace your ships", self)
        self._titleLabel.setObjectName("TitleLabel")
        self._titleLabel.setAlignment(Qt.AlignmentFlag.AlignCenter)

        centerLayout = QHBoxLayout()
        centerLayout.setSpacing(20)

        self._boardWidget = BoardWidget(boardSize=boardSize, showOwnFleet=True, isInteractive=True, parent=self)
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

        self._statusLabel = QLabel("Select a ship/mine on and click the board to place.", self)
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
        Builds the preview for each ship and mine.
        """
        self._itemWidgets.clear()

        # Build the preview for each object
        for item in self._itemsToPlace:
            previewPixmap = self._createUnitPreviewPixmap(spec=item)
            card = UnitCardWidget(itemId=item.itemId, labelText=item.label, previewPixmap=previewPixmap, parent=self,)
            card.unitClicked.connect(self._onCardClicked)
            self._paletteContainerLayout.addWidget(card)
            self._itemWidgets[item.itemId] = card


    def _createUnitPreviewPixmap(self, spec: PlacementItemContainer) -> QPixmap:
        """
        Creates a pixmap for each ship segment or the mine.

        :param spec: Item specifications to draw the item correctly.
        :returns: The pixmap of the tile.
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
        Applies the styles to the page.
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
        Connects the signals for controls.
        """
        self._rotateButton.clicked.connect(self._toggleRotation)
        self._clearButton.clicked.connect(self.resetPlacement)
        self._submitButton.clicked.connect(self._onSubmitClicked)
        self._boardWidget.tileClicked.connect(self._onBoardLeftClick)
        if hasattr(self._boardWidget, "tileRightClicked"):
            self._boardWidget.tileRightClicked.connect(self._onBoardRightClick)


    def _toggleRotation(self) -> None:
        """
        Flips ship placement rotation.
        """
        self._isHorizontal = not self._isHorizontal
        modeText = "HORIZONTAL" if self._isHorizontal else "VERTICAL"
        self._orientationLabel.setText(f"Orientation: {modeText}")


    def _onCardClicked(self, itemId: str) -> None:
        """
        Selects an unplaced object when clicked.

        :param itemId: Id of clicked ship or mine.
        """

        # Check if the object was placed
        if itemId in self._placedShips or (itemId == "mine" and self._mineCoordinate is not None):
            self._statusLabel.setText("Object already placed. Right-click it on the board to remove.")
            return

        # Set the item to selected
        self._selectedItemId = itemId
        self._refreshPaletteStates()


    def _onBoardLeftClick(self, rowIndex: int, colIndex: int) -> None:
        """
        Places the currently selected ship or mine at the clicked coordinate.

        :param rowIndex: Target row index on board.
        :param colIndex: Target column index on board.
        """
        spec = self._findSelectedItem()

        if spec is None:
            self._statusLabel.setText("All units placed or none selected. Right-click a unit to remove.")
            return

        if spec.isMine:
            self._tryToPlaceMine(rowIndex=rowIndex, colIndex=colIndex, spec=spec)
            return

        self._tryToPlaceShip(rowIndex=rowIndex, colIndex=colIndex, spec=spec)


    def _onBoardRightClick(self, rowIndex: int, colIndex: int) -> None:
        """
        Removes a placed ship or mine from the board.

        :param rowIndex: Clicked row index.
        :param colIndex: Clicked column index.
        """
        target = (rowIndex, colIndex)

        # Mine clicked
        if self._mineCoordinate == target:
            self._mineCoordinate = None
            self._selectedItemId = "mine"
            self._statusLabel.setText("Mine removed from the board.")
            self._syncBoardAndState()
            return

        # Ship clicked
        for itemId, ship in list(self._placedShips.items()):
            if target not in ship.coordinates:
                continue

            del self._placedShips[itemId]
            self._selectedItemId = itemId
            self._statusLabel.setText("Ship removed from board.")
            self._syncBoardAndState()
            return


    def _tryToPlaceMine(self, rowIndex: int, colIndex: int, spec: PlacementItemContainer) -> None:
        """
        Places the mine if the target cell is free.

        :param rowIndex: Target row index.
        :param colIndex: Target column index.
        :param spec: Mine item specification.
        """

        # Check for mine on board
        if self._mineCoordinate is not None:
            self._statusLabel.setText("Mine is already placed. Right-click it to move.")
            return

        # Check the tile
        if not self._isCellFree(rowIndex=rowIndex, colIndex=colIndex):
            self._statusLabel.setText("Cannot place mine on an occupied tile.")
            return

        # Place the mine to the clicked place
        self._mineCoordinate = (rowIndex, colIndex)
        self._selectNextUnplacedItem()
        self._statusLabel.setText("Naval mine placed.")
        self._syncBoardAndState()


    def _tryToPlaceShip(self, rowIndex: int, colIndex: int, spec: PlacementItemContainer) -> None:
        """
        Places a ship starting at clicked position, if the position si free.

        :param rowIndex: Starting row index.
        :param colIndex: Starting column index.
        :param spec: Ship item specification.
        """

        # Check if the ship is placed
        if spec.itemId in self._placedShips:
            self._statusLabel.setText("Ship already placed. Right-click it on the board to reset.")
            return

        coordinates = self._findAllShipCoordinates(
            startRow=rowIndex,
            startCol=colIndex,
            length=spec.length,
            isHorizontal=self._isHorizontal,
        )

        if coordinates is None:
            self._statusLabel.setText("Ship does not fit inside board boundaries.")
            return

        # Check the coordinates
        for rowIndex, colIndex in coordinates:
            if not self._isCellFree(rowIndex=rowIndex, colIndex=colIndex):
                self._statusLabel.setText("Cannot place ship: tile is already occupied.")
                return

        # Place the ship
        self._placedShips[spec.itemId] = Ship(coordinates=coordinates)
        self._selectNextUnplacedItem()
        self._statusLabel.setText(f"{spec.label} placed.")
        self._syncBoardAndState()


    def _findAllShipCoordinates(self, startRow: int, startCol: int, length: int, isHorizontal: bool) -> Optional[list[tuple[int, int]]]:
        """
        Calculates all ship coordinates needed for the placement.

        :param startRow: Starting row index.
        :param startCol: Starting column index.
        :param length: Ship length in tiles.
        :param isHorizontal: True for horizontal placement, False otherwise.
        :returns: List of coordinates or None when the placement is not valid.
        """
        if length <= 0:
            return None

        coords: list[tuple[int, int]] = []
        size = self._board.rowCount

        for offset in range(length):
            rowIndex = startRow if isHorizontal else startRow + offset
            colIndex = startCol + offset if isHorizontal else startCol

            if rowIndex < 0 or rowIndex >= size or colIndex < 0 or colIndex >= size:
                return None
            
            coords.append((rowIndex, colIndex))

        return coords


    def _isCellFree(self, rowIndex: int, colIndex: int) -> bool:
        """
        Checks if a tile has no placed items.

        :param rowIndex: Tile row index.
        :param colIndex: Tile column index.
        :returns: True if it is free, False otherwise.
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
        Automatically selects the next unplaced item if there are any.
        """
        for item in self._itemsToPlace:

            if item.isMine:
                if self._mineCoordinate is None:
                    self._selectedItemId = item.itemId
                    return
                
                continue

            if item.itemId not in self._placedShips:
                self._selectedItemId = item.itemId
                return

        self._selectedItemId = None


    def _findSelectedItem(self) -> Optional[PlacementItemContainer]:
        """
        Finds the currently selected item.

        :returns: Selected item or None.
        """
        if self._selectedItemId is None:
            return None

        for item in self._itemsToPlace:
            if item.itemId == self._selectedItemId:
                return item

        return None


    def _allObjectsPlaced(self) -> bool:
        """
        Checks if all ships and the mine are placed.

        :returns: True if all are placed, False otherwise.
        """

        # Check for all correct item ids, not just count (More safety in validation)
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
        Rebuilds the game board for preview.
        """
        board = GameBoard(True)
        ships = self.getPlacedShips()

        for ship in ships:
            board.placeShip(ship)

        for ship in ships:
            for rowIndex, colIndex in ship.coordinates:
                tile = board.getTile(rowIndex, colIndex)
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
        self._submitButton.setEnabled(
            not self._fleetSubmitted and self._allObjectsPlaced()
        )
        self._refreshPaletteStates()


    def _refreshPaletteStates(self) -> None:
        """
        Updates selection and placed indicators.
        """
        for item in self._itemsToPlace:
            card = self._itemWidgets.get(item.itemId)
            if card is None:
                continue

            isPlaced: bool = False

            if self._mineCoordinate is not None and item.isMine:
                isPlaced = True
            elif item.itemId in self._placedShips:
                isPlaced = True
            
            isSelected = (item.itemId == self._selectedItemId) and not isPlaced

            card.setProperty("selected", isSelected)
            card.setProperty("placed", isPlaced)

            stateLabel = card.findChild(QLabel, "UnitStateLabel")
            if stateLabel is not None:
                labelText: str
                if isPlaced:
                    labelText = "PLACED"
                elif isSelected:
                    labelText = "SELECTED"
                else:
                    labelText = "READY"

                stateLabel.setText(labelText)

            style = card.style()
            style.unpolish(card)
            style.polish(card)
            card.update()


    def _onSubmitClicked(self) -> None:
        """
        If al ships and mine are placed run fleetSubmitted.
        """

        # Check if all object were placed
        if not self._allObjectsPlaced():
            self._submitButton.setEnabled(False)
            self._statusLabel.setText("Place all ships and the mine before sending the fleet.")
            return

        if self._fleetSubmitted:
            return

        self._fleetSubmitted = True
        self.fleetSubmitted.emit(self.getPlacedShips(), self._mineCoordinate)