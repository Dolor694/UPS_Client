import sys
from pathlib import Path

from PySide6.QtWidgets import QApplication

from Controller.ClientController import ClientController
from View.AlertView import AlertView
from View.GameView import GameView
from View.LobbyView import LobbyView
from View.MainWindow import MainWindow
from View.NicknameView import NicknameView
from View.RoomView import RoomView
from View.ShipPlacementView import PlacementView


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("Tactical Battleships")

    window = MainWindow()
    nicknameView = NicknameView(parent=window)
    lobbyView = LobbyView(parent=window)
    roomView = RoomView(parent=window)
    placementView = PlacementView(parent=window)
    gameView = GameView(parent=window)
    alertView = AlertView(parent=window)

    controller = ClientController(mainWindow=window, nicknameView=nicknameView, lobbyView=lobbyView, roomView=roomView, placementView=placementView, gameView=gameView, alertView=alertView)

    window.resize(1100, 720)
    window.show()
    #configPath: Path = Path(sys.executable).parent / "client_config.conf"
    homeConfigPath: Path = Path("client_config.conf")

    controller.connectAndHello(homeConfigPath)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())