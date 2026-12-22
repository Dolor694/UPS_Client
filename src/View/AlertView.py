from enum import Enum
from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from View.Assets.ColorPalette import ColorConvertor, ColorPalette


class AlertType(Enum):
    DISCONNECTED = "disconnected"
    RECONNECTING = "reconnecting"
    ENEMY_DISCONNECTED = "enemy_disconnected"
    ENEMY_RECONNECTING = "enemy_reconnecting"
    VICTORY = "victory"
    DEFEAT = "defeat"


class AlertView(QWidget):
    """
    Alert screen for notifications.
    """

    actionRequested: Signal = Signal(str)

    _kind: AlertType
    _titleLabel: QLabel
    _messageLabel: QLabel
    _actionButton: QPushButton
    _cardFrame: QFrame

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        """
        Constructs an alert screen.
        
        :param parent: Optional parent QWidget.
        """
        super().__init__(parent)
        self._kind = AlertType.DISCONNECTED
        self._setupUi()
        self.setAlert(AlertType.DISCONNECTED)

    def _setupUi(self) -> None:
        """
        Initializes the UI components and layout.
        """
        rootLayout = QVBoxLayout(self)
        rootLayout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        bgHex = ColorConvertor.colorToHex(ColorPalette.backgroundDark)
        self.setStyleSheet(f"AlertView {{ background-color: {bgHex}; }}")

        self._cardFrame = QFrame(self)
        self._cardFrame.setObjectName("AlertCard")
        self._cardFrame.setFixedWidth(480)

        cardLayout = QVBoxLayout(self._cardFrame)
        cardLayout.setContentsMargins(32, 28, 32, 28)
        cardLayout.setSpacing(16)

        self._titleLabel = QLabel(self._cardFrame)
        self._titleLabel.setObjectName("AlertTitle")
        self._titleLabel.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self._messageLabel = QLabel(self._cardFrame)
        self._messageLabel.setObjectName("AlertMessage")
        self._messageLabel.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._messageLabel.setWordWrap(True)

        buttonRow = QHBoxLayout()
        buttonRow.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self._actionButton = QPushButton(self._cardFrame)
        self._actionButton.setObjectName("AlertActionButton")
        self._actionButton.setCursor(Qt.CursorShape.PointingHandCursor)
        self._actionButton.setMinimumWidth(180)
        self._actionButton.clicked.connect(self._onActionClicked)

        buttonRow.addWidget(self._actionButton)

        cardLayout.addWidget(self._titleLabel)
        cardLayout.addWidget(self._messageLabel)
        cardLayout.addSpacing(8)
        cardLayout.addLayout(buttonRow)

        rootLayout.addWidget(self._cardFrame)


    def setAlert(self, kind: AlertType, customMessage: Optional[str] = None) -> None:
        """
        Sets the alert based on the type.

        :param kind: The type of alert.
        :param customMessage: Optional message for the alert.
        """
        self._kind = kind

        buttonText: Optional[str]
        if kind == AlertType.VICTORY:
            titleText = "VICTORY"
            defaultMessage = "All enemy ships have been destroyed."
            buttonText = "Back to Room"
            accentColor = ColorPalette.shipPrimary
        elif kind == AlertType.DEFEAT:
            titleText = "DEFEAT"
            defaultMessage = "Your fleet has been destroyed."
            buttonText = "Back to Room"
            accentColor = ColorPalette.shipHit
        elif kind == AlertType.ENEMY_DISCONNECTED:
            titleText = "ENEMY DISCONNECTED"
            defaultMessage = "Your opponent has lost connection or left the match."
            buttonText = "Back to Lobby"
            accentColor = ColorPalette.shipHit
        elif kind == AlertType.ENEMY_RECONNECTING:
            titleText = "OPPONENT LEFT"
            defaultMessage = "Your opponent has left. Waiting for reconnection."
            buttonText = None
            accentColor = ColorPalette.shipHit
        elif kind == AlertType.RECONNECTING:
            titleText = "RECONNECTING"
            defaultMessage = "Connection to the server was interrupted. Reconnecting automatically..."
            buttonText = None
            accentColor = ColorPalette.shipSunk
        else:
            titleText = "CONNECTION LOST"
            defaultMessage = "Connection to the server was interrupted."
            buttonText = "Reconnect / Nickname"
            accentColor = ColorPalette.shipSunk

        self._titleLabel.setText(titleText)
        self._messageLabel.setText(customMessage if customMessage is not None else defaultMessage)
        self._actionButton.setVisible(buttonText is not None)
        if buttonText is not None:
            self._actionButton.setText(buttonText)
        self._applyAccentStyle(accentColor)


    def currentKind(self) -> AlertType:
        """
        Returns the currently displayed AlertKind.

        :returns: The current alert type.
        """
        return self._kind


    def _applyAccentStyle(self, accentColor: QColor) -> None:
        """
        Styles the page for the allert.
        """
        accentHex = ColorConvertor.colorToHex(accentColor)
        surfaceHex = ColorConvertor.colorToHex(ColorPalette.backgroundDark)

        self._cardFrame.setStyleSheet(
            f"""
            QFrame#AlertCard {{
                background-color: {surfaceHex};
                border: 1px solid {accentHex};
                border-radius: 10px;
            }}
            QLabel#AlertTitle {{
                color: {accentHex};
                font-size: 24px;
                font-weight: 700;
                letter-spacing: 2px;
            }}
            QLabel#AlertMessage {{
                color: #CBD5E1;
                font-size: 14px;
            }}
            QPushButton#AlertActionButton {{
                background-color: transparent;
                color: {accentHex};
                border: 1px solid {accentHex};
                border-radius: 6px;
                padding: 10px 18px;
                font-size: 13px;
                font-weight: 600;
            }}
            QPushButton#AlertActionButton:hover {{
                background-color: {accentHex};
                color: #0B1220;
            }}
            """
        )


    def _onActionClicked(self) -> None:
        """
        Signals the click on the action button.
        """
        self.actionRequested.emit(self._kind.value)