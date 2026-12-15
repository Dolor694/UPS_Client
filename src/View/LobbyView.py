from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QScrollArea, QVBoxLayout, QWidget

from Controller.MessageParser import RoomData
from View.Assets.ColorPalette import ColorPalette, ColorConvertor


class RoomCardWidget(QFrame):
    roomClicked = Signal(int)

    _roomIdentifier: int

    def __init__(self, roomData: RoomData, parent: Optional[QWidget] = None) -> None:
        """
        Constructs a room card with a room.

        :param roomData: Room summary data. (Owner, id, player count)
        :param parent: Optional parent QWidget.
        """
        super().__init__(parent)
        self._roomIdentifier = roomData.roomIdentifier
        self.setObjectName("RoomCard")
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        rowLayout = QHBoxLayout(self)
        rowLayout.setContentsMargins(16, 12, 16, 12)

        roomTitleLabel = QLabel(f"ROOM #{roomData.roomIdentifier}", self)
        roomTitleLabel.setObjectName("RoomTitleLabel")

        ownerLabel = QLabel(f"Owner: {roomData.ownerName}", self)
        ownerLabel.setObjectName("RoomMetaLabel")

        playersLabel = QLabel(f"Players: {roomData.playerCount}/2", self)
        playersLabel.setObjectName("RoomMetaLabel")
        playersLabel.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

        rowLayout.addWidget(roomTitleLabel)
        rowLayout.addWidget(ownerLabel, stretch=1)
        rowLayout.addWidget(playersLabel)


    def mousePressEvent(self, event: QMouseEvent) -> None:
        """
        Signals roomClicked when the room box is clicked.

        :param event: Mouse press event.
        """
        if event.button() != Qt.MouseButton.LeftButton:
            super().mousePressEvent(event)
            return

        self.roomClicked.emit(self._roomIdentifier)


class LobbyView(QWidget):
    refreshRoomsRequested = Signal()
    createRoomRequested = Signal()
    roomSelected = Signal(int)

    _playerNameLabel: QLabel
    _refreshButton: QPushButton
    _createRoomButton: QPushButton
    _statusLabel: QLabel
    _roomsContainerLayout: QVBoxLayout
    _roomCards: list[RoomCardWidget]


    def __init__(self, parent: Optional[QWidget] = None) -> None:
        """
        Constructs a lobby screen. (player name, refresh button, and rooms)

        :param parent: Optional parent QWidget.
        """
        super().__init__(parent)
        self._roomCards = []
        self._buildLayout()
        self._applyStyles()
        self._connectSignals()


    def setPlayerName(self, nickname: str) -> None:
        """
        Sets the player nick in the top left.

        :param nickname: Local players nickname.
        """
        displayName = nickname.strip() if nickname.strip() else "UNKNOWN"
        self._playerNameLabel.setText(f"PLAYER: {displayName}")


    def setRooms(self, rooms: list[RoomData]) -> None:
        """
        Replaces displayed room boxes with new list of rooms.

        :param rooms: List of rooms to display.
        """
        self._clearRoomCards()

        # Display default text if no rooms are created
        if not rooms:
            self._statusLabel.setText("No active lobbies found. Click Refresh to scan.")
            self._statusLabel.show()
            return

        # Display the room data
        self._statusLabel.hide()
        for roomData in rooms:
            card = RoomCardWidget(roomData=roomData, parent=self)
            card.roomClicked.connect(self.roomSelected.emit)
            self._roomsContainerLayout.addWidget(card)
            self._roomCards.append(card)


    def setErrorMessage(self, message: str) -> None:
        """
        Displays an error message if no rooms are present or error from the server.

        :param message: Status message text.
        """
        self._statusLabel.setText(message)
        self._statusLabel.show()


    def _buildLayout(self) -> None:
        """
        Creates the layout of the page.
        """
        mainLayout = QVBoxLayout(self)
        mainLayout.setContentsMargins(24, 20, 24, 24)
        mainLayout.setSpacing(16)

        headerLayout = QHBoxLayout()
        headerLayout.setSpacing(12)

        self._playerNameLabel = QLabel("PILOT: ---", self)
        self._playerNameLabel.setObjectName("PlayerNameLabel")
        self._playerNameLabel.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)

        self._createRoomButton = QPushButton("Create Room", self)
        self._createRoomButton.setObjectName("CreateRoomButton")
        self._createRoomButton.setCursor(Qt.CursorShape.PointingHandCursor)

        self._refreshButton = QPushButton("Refresh", self)
        self._refreshButton.setObjectName("RefreshButton")
        self._refreshButton.setCursor(Qt.CursorShape.PointingHandCursor)

        headerLayout.addWidget(self._playerNameLabel, stretch=1)
        headerLayout.addWidget(self._createRoomButton)
        headerLayout.addWidget(self._refreshButton)

        self._statusLabel = QLabel("No active lobbies found. Click Refresh to scan.", self)
        self._statusLabel.setObjectName("StatusLabel")
        self._statusLabel.setAlignment(Qt.AlignmentFlag.AlignCenter)

        scrollArea = QScrollArea(self)
        scrollArea.setObjectName("RoomsScrollArea")
        scrollArea.setWidgetResizable(True)
        scrollArea.setFrameShape(QFrame.Shape.NoFrame)

        roomsContainer = QWidget(scrollArea)
        roomsContainer.setObjectName("RoomsContainer")

        self._roomsContainerLayout = QVBoxLayout(roomsContainer)
        self._roomsContainerLayout.setContentsMargins(0, 0, 0, 0)
        self._roomsContainerLayout.setSpacing(10)
        self._roomsContainerLayout.setAlignment(Qt.AlignmentFlag.AlignTop)

        scrollArea.setWidget(roomsContainer)

        mainLayout.addLayout(headerLayout)
        mainLayout.addWidget(self._statusLabel)
        mainLayout.addWidget(scrollArea, stretch=1)


    def _applyStyles(self) -> None:
        """
        Applies the styles for the page.
        """
        bgHex = ColorConvertor.colorToHex(ColorPalette.backgroundDark)
        borderHex = ColorConvertor.colorToHex(ColorPalette.gridLine)
        accentHex = ColorConvertor.colorToHex(ColorPalette.shipPrimary)
        createHex = ColorConvertor.colorToHex(ColorPalette.minePrimary)

        self.setStyleSheet(
            f"""
            QWidget {{
                background-color: {bgHex};
                color: #E2E8F0;
                font-family: Consolas, monospace;
            }}
            QLabel#PlayerNameLabel {{
                color: {accentHex};
                font-size: 16px;
                font-weight: bold;
            }}
            QPushButton#CreateRoomButton {{
                background-color: transparent;
                border: 1.5px solid {createHex};
                border-radius: 6px;
                padding: 8px 16px;
                font-size: 13px;
                font-weight: bold;
                color: {createHex};
            }}
            QPushButton#CreateRoomButton:hover {{
                background-color: rgba(255, 176, 0, 28);
            }}
            QPushButton#CreateRoomButton:pressed {{
                background-color: rgba(255, 176, 0, 55);
            }}
            QPushButton#RefreshButton {{
                background-color: transparent;
                border: 1.5px solid {accentHex};
                border-radius: 6px;
                padding: 8px 16px;
                font-size: 13px;
                font-weight: bold;
                color: {accentHex};
            }}
            QPushButton#RefreshButton:hover {{
                background-color: rgba(0, 229, 255, 28);
            }}
            QPushButton#RefreshButton:pressed {{
                background-color: rgba(0, 229, 255, 55);
            }}
            QLabel#StatusLabel {{
                color: #94A3B8;
                font-size: 13px;
                padding: 8px;
            }}
            QScrollArea#RoomsScrollArea, QWidget#RoomsContainer {{
                background-color: {bgHex};
            }}
            QFrame#RoomCard {{
                background-color: #111C30;
                border: 1px solid {borderHex};
                border-radius: 8px;
            }}
            QFrame#RoomCard:hover {{
                border: 1.5px solid {accentHex};
                background-color: #15233C;
            }}
            QLabel#RoomTitleLabel {{
                color: {accentHex};
                font-size: 14px;
                font-weight: bold;
            }}
            QLabel#RoomMetaLabel {{
                color: #CBD5E1;
                font-size: 13px;
            }}
            """
        )


    def _connectSignals(self) -> None:
        """
        Connects the UI controls to the lobby signals.
        """
        self._createRoomButton.clicked.connect(self.createRoomRequested.emit)
        self._refreshButton.clicked.connect(self.refreshRoomsRequested.emit)


    def _clearRoomCards(self) -> None:
        """
        Removes all currently displayed room cards.
        """
        for card in self._roomCards:
            self._roomsContainerLayout.removeWidget(card)
            card.deleteLater()

        self._roomCards.clear()
