from enum import Enum
from typing import Optional

from PySide6.QtWidgets import QMainWindow, QStackedWidget, QWidget

from View.Assets.ColorPalette import ColorConvertor, ColorPalette


class ScreenState(Enum):
    NICKNAME = "nickname"
    LOBBY = "lobby"
    ROOM = "room"
    PLACEMENT = "placement"
    GAME = "game"
    ALERT = "alert"


class MainWindow(QMainWindow):
    _stack: QStackedWidget
    _screens: dict[ScreenState, QWidget]

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        """
        Constructs the main window, which controls the screen switching.

        :param parent: Optional parent QWidget.
        """
        super().__init__(parent)
        self._screens = {}

        self._stack = QStackedWidget(self)
        self._stack.setObjectName("MainScreen")
        self.setCentralWidget(self._stack)

        self._applyDarkTheme()


    def registerScreen(self, state: ScreenState, view: QWidget) -> None:
        """
        Registers a view widget for a screen state.

        :param state: The state to register the widget to key.
        :param view: View widget to display for the registered state.
        """
        self._screens[state] = view

        if self._stack.indexOf(view) == -1:
            self._stack.addWidget(view)


    def setScreenState(self, state: ScreenState) -> None:
        """
        Switches the visible screen according to the incoming state.

        :param state: The screen state to activate.
        """
        view = self._screens.get(state)

        if view is None:
            return

        self._stack.setCurrentWidget(view)


    def currentScreenState(self) -> Optional[ScreenState]:
        """
        Gets the ScreenState of the visible widget.

        :returns: The optional active state of the  screen.
        """
        currentWidget = self._stack.currentWidget()

        for state, view in self._screens.items():
            if view is currentWidget:
                return state
            
        return None


    def _applyDarkTheme(self) -> None:
        """
        Set the dark theme for the window and its child.
        """
        bgHex = ColorConvertor.colorToHex(ColorPalette.backgroundDark)
        self.setStyleSheet(
            f"""
            QMainWindow, QStackedWidget#MainScreenStack {{
                background-color: {bgHex};
                color: #E2E8F0;
            }}
            """
        )