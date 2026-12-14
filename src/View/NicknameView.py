from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QFrame,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from View.Assets.ColorPalette import ColorPalette


class NicknameView(QWidget):
    nicknameSubmitted = Signal(str)

    _titleLabel: QLabel
    _promptLabel: QLabel
    _nicknameInput: QLineEdit
    _errorLabel: QLabel
    _submitButton: QPushButton

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        """
        Constructs a view, which will ask for the username after connection.

        :param parent: Optional parent QWidget.
        """
        super().__init__(parent)
        self._buildLayout()
        self._applyStyles()
        self._connectSignals()

    def getNickname(self) -> str:
        """
        Returns the nickname entered by the user.

        :returns: The trimmed nickname string.
        """
        return self._nicknameInput.text().strip()

    def clearInput(self) -> None:
        """
        Clears the nickname and error fields.
        """
        self._nicknameInput.clear()
        self._errorLabel.clear()

    def setErrorMessage(self, message: str) -> None:
        """
        Displays an error message.

        :param message: The message to display.
        """
        self._errorLabel.setText(message)

    def _buildLayout(self) -> None:
        """
        Creates the layout from the child widgets.
        """
        outerLayout = QVBoxLayout(self)
        outerLayout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        outerLayout.setContentsMargins(24, 24, 24, 24)

        cardFrame = QFrame(self)
        cardFrame.setObjectName("NicknameCard")
        cardFrame.setMaximumWidth(420)

        cardLayout = QVBoxLayout(cardFrame)
        cardLayout.setSpacing(14)
        cardLayout.setContentsMargins(28, 28, 28, 28)

        self._titleLabel = QLabel("TACTICAL BATTLESHIP", cardFrame)
        self._titleLabel.setObjectName("TitleLabel")
        self._titleLabel.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self._promptLabel = QLabel("Enter your nickname:", cardFrame)
        self._promptLabel.setObjectName("PromptLabel")

        self._nicknameInput = QLineEdit(cardFrame)
        self._nicknameInput.setObjectName("NicknameInput")
        self._nicknameInput.setPlaceholderText("e.g. Karel")
        self._nicknameInput.setMaxLength(24)

        self._errorLabel = QLabel("", cardFrame)
        self._errorLabel.setObjectName("ErrorLabel")

        self._submitButton = QPushButton("Confirm Name", cardFrame)
        self._submitButton.setObjectName("SubmitButton")
        self._submitButton.setCursor(Qt.CursorShape.PointingHandCursor)

        cardLayout.addWidget(self._titleLabel)
        cardLayout.addWidget(self._promptLabel)
        cardLayout.addWidget(self._nicknameInput)
        cardLayout.addWidget(self._errorLabel)
        cardLayout.addWidget(self._submitButton)

        outerLayout.addWidget(cardFrame)

    def _applyStyles(self) -> None:
        """
        Applies styling to the nickname page.
        """
        bgHex = self._colorToHex(ColorPalette.backgroundDark)
        borderHex = self._colorToHex(ColorPalette.gridLine)
        accentHex = self._colorToHex(ColorPalette.shipPrimary)
        errorHex = self._colorToHex(ColorPalette.shipHit)

        self.setStyleSheet(
            f"""
            QWidget {{
                background-color: {bgHex};
                color: #E2E8F0;
                font-family: Consolas, monospace;
            }}
            QFrame#NicknameCard {{
                background-color: #111C30;
                border: 1px solid {borderHex};
                border-radius: 10px;
            }}
            QLabel#TitleLabel {{
                color: {accentHex};
                font-size: 20px;
                font-weight: bold;
            }}
            QLabel#PromptLabel {{
                color: #CBD5E1;
                font-size: 13px;
            }}
            QLineEdit#NicknameInput {{
                background-color: {bgHex};
                border: 1px solid {borderHex};
                border-radius: 6px;
                padding: 8px 10px;
                font-size: 14px;
                color: #F8FAFC;
            }}
            QLineEdit#NicknameInput:focus {{
                border: 1px solid {accentHex};
            }}
            QLabel#ErrorLabel {{
                color: {errorHex};
                font-size: 12px;
                min-height: 16px;
            }}
            QPushButton#SubmitButton {{
                background-color: transparent;
                border: 1.5px solid {accentHex};
                border-radius: 6px;
                padding: 10px 14px;
                font-size: 14px;
                font-weight: bold;
                color: {accentHex};
            }}
            QPushButton#SubmitButton:hover {{
                background-color: rgba(0, 229, 255, 28);
            }}
            QPushButton#SubmitButton:pressed {{
                background-color: rgba(0, 229, 255, 55);
            }}
            """
        )

    def _connectSignals(self) -> None:
        """
        Connects button click and Enter key to send the name.
        """
        self._submitButton.clicked.connect(self._onSubmitClicked)
        self._nicknameInput.returnPressed.connect(self._onSubmitClicked)

    def _onSubmitClicked(self) -> None:
        """
        Validates the nickname and runs nicknameSubmitted.
        """
        nickname = self.getNickname()

        if not nickname:
            self.setErrorMessage("Nickname cannot be empty.")
            return

        self._errorLabel.clear()
        self.nicknameSubmitted.emit(nickname)

    @staticmethod
    def _colorToHex(color: QColor) -> str:
        """
        Converts a QColor into a hex string for the style.

        :param color: The QColor to transform.
        :returns: Hex color string.
        """
        return color.name(QColor.NameFormat.HexRgb)