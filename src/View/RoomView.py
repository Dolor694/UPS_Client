from typing import Optional

from PySide6.QtCore import QRectF, QSize, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QMouseEvent, QPainter, QPaintEvent, QPen
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget, QAbstractButton

from View.Assets.ColorPalette import ColorPalette, ColorConvertor


class ModeToggleSwitch(QAbstractButton):
    modeToggled = Signal(bool)

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        """
        Constructs a sliding switch toggling game modes. (demo|standard)

        :param parent: Optional parent QWidget.
        """
        super().__init__(parent)
        self.setCheckable(True)
        self.setChecked(False)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumSize(QSize(84, 34))
        self.setMaximumSize(QSize(84, 34))


    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        """
        Toggles switch state on click and runs modeToggled.

        :param event: Mouse release.
        """
        if event.button() != Qt.MouseButton.LeftButton:
            super().mouseReleaseEvent(event)
            return

        if not self.rect().contains(event.position().toPoint()):
            super().mouseReleaseEvent(event)
            return

        self.setChecked(not self.isChecked())
        self.modeToggled.emit(self.isChecked())
        self.update()


    def paintEvent(self, event: QPaintEvent) -> None:
        """
        Draws the sliding button representing normal or demo mode.

        :param event: Paint event object.
        """
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        width = float(self.width())
        height = float(self.height())
        radius = height / 2.0

        isDemo = self.isChecked()
        trackColor = QColor(255, 176, 0, 55) if isDemo else QColor(0, 229, 255, 35)
        borderColor = ColorPalette.minePrimary if isDemo else ColorPalette.shipPrimary
        thumbColor = ColorPalette.minePrimary if isDemo else ColorPalette.shipPrimary

        painter.setPen(QPen(borderColor, 1.5))
        painter.setBrush(QBrush(trackColor))
        painter.drawRoundedRect(QRectF(1.0, 1.0, width - 2.0, height - 2.0), radius, radius)

        thumbDiameter = height - 8.0
        thumbMargin = 4.0
        thumbX = (width - thumbMargin - thumbDiameter) if isDemo else thumbMargin

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(thumbColor))
        painter.drawEllipse(QRectF(thumbX, thumbMargin, thumbDiameter, thumbDiameter))

        painter.end()


class RoomView(QWidget):
    leaveRoomRequested = Signal()
    startGameRequested = Signal()
    demoModeChanged = Signal(bool)

    _roomTitleLabel: QLabel
    _leaveButton: QPushButton
    _localPlayerCard: QFrame
    _localPlayerNameLabel: QLabel
    _opponentPlayerCard: QFrame
    _opponentPlayerNameLabel: QLabel
    _modeSwitchLabel: QLabel
    _demoSwitch: ModeToggleSwitch
    _startButton: QPushButton
    _waitingLabel: QLabel
    _statusLabel: QLabel
    _isOwner: bool

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        """
        Constructs a room waiting screen enabling for changing the game mode.

        :param parent: Optional parent QWidget.
        """
        super().__init__(parent)
        self._isOwner = False
        self._buildLayout()
        self._applyStyles()
        self._connectSignals()
        self.setOwnerState(False)


    def setRoomIdentifier(self, roomIdentifier: int) -> None:
        """
        Sets the room title to the active room ID.

        :param roomIdentifier: Id of the room.
        """
        self._roomTitleLabel.setText(f"ROOM #{roomIdentifier}")


    def setPlayers(self, localPlayerName: str, opponentPlayerName: Optional[str]) -> None:
        """
        Sets the player boxes for the players.

        :param localPlayerName: Nickname of the local player.
        :param opponentPlayerName: Nickname of the opponent or None if the user is alone in the room.
        """
        strippedLocal = localPlayerName.strip() if localPlayerName.strip() else "YOU"
        self._localPlayerNameLabel.setText(strippedLocal)

        if opponentPlayerName and opponentPlayerName.strip():
            self._opponentPlayerNameLabel.setText(opponentPlayerName.strip())
            self._opponentPlayerCard.setProperty("hasOpponent", True)
        else:
            self._opponentPlayerNameLabel.setText("Waiting for opponent...")
            self._opponentPlayerCard.setProperty("hasOpponent", False)

        self._refreshCardStyle(self._opponentPlayerCard)


    def setOwnerState(self, isOwner: bool) -> None:
        """
        Switches visibility of controls based on the owner.

        :param isOwner: True if local player is the owner, False otherwise.
        """
        self._isOwner = isOwner
        self._modeSwitchLabel.setVisible(isOwner)
        self._demoSwitch.setVisible(isOwner)
        self._startButton.setVisible(isOwner)
        self._waitingLabel.setVisible(not isOwner)
        self._syncModeLabel()


    def setDemoMode(self, isDemo: bool) -> None:
        """
        Sets the demo mode.

        :param isDemo: True for demo mode, False otherwise.
        """
        self._demoSwitch.setChecked(isDemo)
        self._syncModeLabel()
        self._demoSwitch.update()

    def isDemoMode(self) -> bool:
        """
        Returns whether demo mode is selected.
        """
        return self._demoSwitch.isChecked()


    def setStartEnabled(self, enabled: bool) -> None:
        """
        Enables or disables the start game button.

        :param enabled: True if game start is allowed, False otherwise.
        """
        self._startButton.setEnabled(enabled)


    def setErrorMessage(self, message: str) -> None:
        """
        Sets the error message.

        :param message: The error message.
        """
        self._statusLabel.setText(message)


    def _buildLayout(self) -> None:
        """
        Builds the layout of the page.
        """
        mainLayout = QVBoxLayout(self)
        mainLayout.setContentsMargins(24, 20, 24, 24)
        mainLayout.setSpacing(20)

        headerLayout = QHBoxLayout()
        self._roomTitleLabel = QLabel("ROOM #---", self)
        self._roomTitleLabel.setObjectName("RoomTitleLabel")

        self._leaveButton = QPushButton("Leave Room", self)
        self._leaveButton.setObjectName("LeaveButton")
        self._leaveButton.setCursor(Qt.CursorShape.PointingHandCursor)

        headerLayout.addWidget(self._roomTitleLabel, stretch=1)
        headerLayout.addWidget(self._leaveButton)

        playersLayout = QHBoxLayout()
        playersLayout.setSpacing(16)

        self._localPlayerCard, self._localPlayerNameLabel = self._createPlayerCard(roleTitle="YOU", cardObjectName="LocalPlayerCard")
        self._opponentPlayerCard, self._opponentPlayerNameLabel = self._createPlayerCard(roleTitle="OPPONENT", cardObjectName="OpponentPlayerCard")

        playersLayout.addWidget(self._localPlayerCard, stretch=1)
        playersLayout.addWidget(self._opponentPlayerCard, stretch=1)

        bottomLayout = QHBoxLayout()
        bottomLayout.setSpacing(16)

        self._statusLabel = QLabel("Waiting in room...", self)
        self._statusLabel.setObjectName("StatusLabel")

        self._waitingLabel = QLabel("Waiting for readiness / game start...", self)
        self._waitingLabel.setObjectName("WaitingLabel")

        self._modeSwitchLabel = QLabel("MODE: NORMAL", self)
        self._modeSwitchLabel.setObjectName("ModeSwitchLabel")

        self._demoSwitch = ModeToggleSwitch(self)

        self._startButton = QPushButton("Start Game", self)
        self._startButton.setObjectName("StartButton")
        self._startButton.setCursor(Qt.CursorShape.PointingHandCursor)

        modeControlsLayout = QHBoxLayout()
        modeControlsLayout.setSpacing(8)
        modeControlsLayout.addWidget(self._modeSwitchLabel)
        modeControlsLayout.addWidget(self._demoSwitch)
        modeControlsLayout.addWidget(self._startButton)

        bottomLayout.addWidget(self._statusLabel, stretch=1)
        bottomLayout.addWidget(self._waitingLabel)
        bottomLayout.addLayout(modeControlsLayout)

        mainLayout.addLayout(headerLayout)
        mainLayout.addLayout(playersLayout, stretch=1)
        mainLayout.addLayout(bottomLayout)


    def _createPlayerCard(self, roleTitle: str, cardObjectName: str) -> tuple[QFrame, QLabel]:
        """
        Builds a player box with role and the nickname.

        :param roleTitle: Header text indicating local player or opponent.
        :param cardObjectName: Object name for style.
        :returns: The frame with the box and the name.
        """
        card = QFrame(self)
        card.setObjectName(cardObjectName)

        layout = QVBoxLayout(card)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(8)

        roleLabel = QLabel(roleTitle, card)
        roleLabel.setObjectName("RoleLabel")

        nameLabel = QLabel("---", card)
        nameLabel.setObjectName("PlayerBoxNameLabel")

        layout.addWidget(roleLabel)
        layout.addWidget(nameLabel)
        layout.addStretch(1)

        return card, nameLabel


    def _applyStyles(self) -> None:
        """
        Applies the style for the page.
        """
        bgHex = ColorConvertor.colorToHex(ColorPalette.backgroundDark)
        borderHex = ColorConvertor.colorToHex(ColorPalette.gridLine)
        primaryHex = ColorConvertor.colorToHex(ColorPalette.shipPrimary)
        mineHex = ColorConvertor.colorToHex(ColorPalette.minePrimary)
        hitHex = ColorConvertor.colorToHex(ColorPalette.shipHit)

        self.setStyleSheet(
            f"""
            QWidget {{
                background-color: {bgHex};
                color: #E2E8F0;
                font-family: Consolas, monospace;
            }}
            QLabel#RoomTitleLabel {{
                color: {primaryHex};
                font-size: 20px;
                font-weight: bold;
            }}
            QFrame#LocalPlayerCard {{
                background-color: #111C30;
                border: 1.5px solid {primaryHex};
                border-radius: 10px;
            }}
            QFrame#OpponentPlayerCard {{
                background-color: #111C30;
                border: 1.5px dashed {borderHex};
                border-radius: 10px;
            }}
            QFrame#OpponentPlayerCard[hasOpponent="true"] {{
                border: 1.5px solid {mineHex};
            }}
            QLabel#RoleLabel {{
                color: #94A3B8;
                font-size: 12px;
                font-weight: bold;
            }}
            QLabel#PlayerBoxNameLabel {{
                color: #F8FAFC;
                font-size: 18px;
                font-weight: bold;
            }}
            QLabel#ModeSwitchLabel {{
                color: {primaryHex};
                font-size: 13px;
                font-weight: bold;
            }}
            QLabel#WaitingLabel {{
                color: {mineHex};
                font-size: 13px;
                font-weight: bold;
            }}
            QLabel#StatusLabel {{
                color: #94A3B8;
                font-size: 13px;
            }}
            QPushButton#StartButton {{
                background-color: transparent;
                border: 1.5px solid {primaryHex};
                border-radius: 6px;
                padding: 9px 18px;
                font-size: 13px;
                font-weight: bold;
                color: {primaryHex};
            }}
            QPushButton#StartButton:hover {{
                background-color: rgba(0, 229, 255, 28);
            }}
            QPushButton#StartButton:disabled {{
                border-color: #475569;
                color: #64748B;
            }}
            QPushButton#LeaveButton {{
                background-color: transparent;
                border: 1.5px solid {hitHex};
                border-radius: 6px;
                padding: 8px 16px;
                font-size: 13px;
                font-weight: bold;
                color: {hitHex};
            }}
            QPushButton#LeaveButton:hover {{
                background-color: rgba(255, 59, 92, 28);
            }}
            """
        )


    def _connectSignals(self) -> None:
        """
        Connects the signals for the buttons.
        """
        self._leaveButton.clicked.connect(self.leaveRoomRequested.emit)
        self._startButton.clicked.connect(self.startGameRequested.emit)
        self._demoSwitch.modeToggled.connect(self._onDemoSwitchToggled)


    def _onDemoSwitchToggled(self, isDemo: bool) -> None:
        """
        Updates mode label text and runs demoModeChanged.

        :param isDemo: True when demo mode is active, False for normal mode.
        """
        self._syncModeLabel()
        self.demoModeChanged.emit(isDemo)


    def _syncModeLabel(self) -> None:
        """
        Updates the label next to the demo switch.
        """
        if self._demoSwitch.isChecked():
            self._modeSwitchLabel.setText("MODE: DEMO")
            return

        self._modeSwitchLabel.setText("MODE: NORMAL")


    def _refreshCardStyle(self, widget: QWidget) -> None:
        """
        Redraws the stylesheet card.

        :param widget: Target widget to redraw.
        """
        style = widget.style()

        style.unpolish(widget)
        style.polish(widget)
        widget.update()
