import sys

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
    app.setApplicationName("Tactical Battleship")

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
    controller.connectAndHello("./client_config.conf")
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())