import os

from typing import Optional

from PySide6.QtCore import QObject, QTimer

from Controller.Cooldown import ShotType
from Controller.Lobby import Lobby
from Controller.MessageParser import GamemodeCommand, JoinRoomCommand, MessageParser, NickCommand, RecoverData, RoomData, ShipPlacementCommand, ShotCommand, UpdateData
from Controller.NetworkClient import NetworkClient
from Controller.Player import Player
from Controller.Room import Room, RoomPhase
from Controller.Ship import Ship
from Controller.Tile import TileState, TileType
from View.GameView import GameView
from View.LobbyView import LobbyView
from View.MainWindow import MainWindow, ScreenState
from View.NicknameView import NicknameView
from View.RoomView import RoomView
from View.ShipPlacementView import PlacementView


class ClientController(QObject):
    mainWindow: MainWindow
    nicknameView: NicknameView
    lobbyView: LobbyView
    roomView: RoomView
    placementView: PlacementView
    gameView: GameView

    network: NetworkClient
    parser: MessageParser
    lobby: Lobby
    player: Player
    room: Optional[Room]
    opponentName: str
    isConnected: bool
    _pendingRoomAction: bool

    pollTimer: QTimer

    def __init__(self, mainWindow: MainWindow, nicknameView: NicknameView, lobbyView: LobbyView, roomView: RoomView, placementView: PlacementView, gameView: GameView) -> None:
        super().__init__()
        # Register the UI components
        self.mainWindow = mainWindow
        self.nicknameView = nicknameView
        self.lobbyView = lobbyView
        self.roomView = roomView
        self.placementView = placementView
        self.gameView = gameView

        # Initialize the network client and a parser
        self.network = NetworkClient()
        self.parser = MessageParser()
        self.network.setMessageProcessor(self)
        self.lobby = Lobby()
        self.player = Player(name="")
        self.room: Room | None = None
        self.opponentName = ""
        self.isConnected = False
        self._pendingRoomAction = False

        # Set the poll time (small interval for UI)
        self.pollTimer = QTimer(self)
        self.pollTimer.setInterval(20)
        self.pollTimer.timeout.connect(self.network.pollMessages)

        # Register the screens and connect signals
        self._registerScreens()
        self._connectUiSignals()


    def connectAndHello(self) -> None:
        host = os.getenv("UPS_HOST", "127.28.194.101")
        port = int(os.getenv("UPS_PORT", "12345"))
        try:
            self.network.connectToServer(host, port)
            self.network.sendMessage(self.parser.buildSimpleCommand("HELLO"))
            self.isConnected = True
            self.pollTimer.start()
            self.mainWindow.setScreenState(ScreenState.NICKNAME)
        except (OSError, ValueError) as error:
            self.nicknameView.setErrorMessage(f"Connection failed: {error}")
            self.mainWindow.setScreenState(ScreenState.NICKNAME)


    def processMessage(self, rawLine: str) -> None:
        try:
            parsed = self.parser.parseMessage(rawLine)
            getattr(self, f"_handle_{parsed.messageType.lower()}")(parsed.payload)
        except (ValueError, KeyError, IndexError, TypeError) as error:
            self._showError(str(error))


    def closeConnection(self) -> None:
        self.pollTimer.stop()
        self.network.disconnectFromServer()
        self.isConnected = False


    def _registerScreens(self) -> None:
        self.mainWindow.registerScreen(ScreenState.NICKNAME, self.nicknameView)
        self.mainWindow.registerScreen(ScreenState.LOBBY, self.lobbyView)
        self.mainWindow.registerScreen(ScreenState.ROOM, self.roomView)
        self.mainWindow.registerScreen(ScreenState.PLACEMENT, self.placementView)
        self.mainWindow.registerScreen(ScreenState.GAME, self.gameView)
        self.mainWindow.setScreenState(ScreenState.NICKNAME)


    def _connectUiSignals(self) -> None:
        self.nicknameView.nicknameSubmitted.connect(self._submitNickname)
        self.lobbyView.refreshRoomsRequested.connect(self._refreshRooms)
        self.lobbyView.createRoomRequested.connect(self._createRoom)
        self.lobbyView.roomSelected.connect(self._joinRoom)
        self.roomView.leaveRoomRequested.connect(self._leaveRoom)
        self.roomView.startGameRequested.connect(self._sendStartPlaceholder)
        self.roomView.demoModeChanged.connect(self._setDemoMode)
        self.placementView.fleetSubmitted.connect(self._submitFleet)
        self.gameView.attackRequested.connect(self._submitAttack)
        self.gameView.resignRequested.connect(self._quitGame)


    def _submitNickname(self, nickname: str) -> None:
        self.player.setName(nickname)
        self.lobbyView.setPlayerName(nickname)
        self.network.sendMessage(self.parser.toString(NickCommand(nickname=nickname)))


    def _refreshRooms(self) -> None:
        self.network.sendMessage(self.parser.buildSimpleCommand("ROOMLIST"))


    def _createRoom(self) -> None:
        self._pendingRoomAction = True
        self.network.sendMessage(self.parser.buildSimpleCommand("CREATE"))


    def _joinRoom(self, roomId: int) -> None:
        self._pendingRoomAction = True
        self.network.sendMessage(self.parser.toString(JoinRoomCommand(roomIdentifier=roomId)))
        self.room = Room(roomId=roomId, ownerName=self.player.name)
        self.roomView.setRoomIdentifier(roomId)
        self.roomView.setPlayers(self.player.name, None)
        self.roomView.setOwnerState(False)
        self.mainWindow.setScreenState(ScreenState.ROOM)


    def _leaveRoom(self) -> None:
        self.network.sendMessage(self.parser.buildSimpleCommand("QUIT"))


    def _sendStartPlaceholder(self) -> None:
        # The room start is server-driven; this command is intentionally a no-op.
        self.roomView.setErrorMessage("Waiting for server to start the game...")


    def _setDemoMode(self, isDemo: bool) -> None:
        self.network.sendMessage(self.parser.toString(GamemodeCommand(isDemo=isDemo)))


    def _submitFleet(self, ships: list[Ship], mineCoordinate: tuple[int, int] | None) -> None:
        if mineCoordinate is None:
            self.placementView.setStatusMessage("Place the mine before sending the fleet.")
            return
        self.network.sendMessage(
            self.parser.toString(
                ShipPlacementCommand(ships=tuple(ships), mineCoordinate=mineCoordinate)
            )
        )


    def _submitAttack(self, rowIndex: int, columnIndex: int, weaponId: str) -> None:
        weaponMap = {
            "std": ShotType.SINGLE,
            "radar_3x3": ShotType.RADAR_3X3,
            "shot_3x3": ShotType.AREA_3X3,
            "line": ShotType.LINE_HORIZ,
            "column": ShotType.LINE_VERT,
        }
        shotType = weaponMap.get(weaponId)
        if shotType is None:
            self.gameView.setErrorMessage("Unknown weapon.")
            return
        self.network.sendMessage(
            self.parser.toString(
                ShotCommand(shotType=shotType, coordinate=(rowIndex, columnIndex))
            )
        )


    def _quitGame(self) -> None:
        self.network.sendMessage(self.parser.buildSimpleCommand("QUIT"))


    def _handle_welcome(self, token: str) -> None:
        self.player.setToken(token)


    def _handle_reconnect(self, _payload: object) -> None:
        pass


    def _handle_ok(self, _payload: object) -> None:
        if self._pendingRoomAction:
            self._pendingRoomAction = False
            self.mainWindow.setScreenState(ScreenState.ROOM)


    def _handle_error(self, payload: tuple[str, str]) -> None:
        code, detail = payload
        self._showError(detail or code)


    def _handle_lobby(self, status: str) -> None:
        self.mainWindow.setScreenState(ScreenState.LOBBY)
        if status == "WAITING":
            self.lobbyView.setErrorMessage("Waiting for a room...")
        self._refreshRooms()


    def _handle_rooms(self, rooms: list[RoomData]) -> None:
        self.lobby.resetAndFill(
            [
                Room(
                    roomId=room.roomIdentifier,
                    ownerName=room.ownerName,
                    playerCount=room.playerCount,
                )
                for room in rooms
            ]
        )
        self.lobbyView.setRooms(rooms)


    def _handle_opponent(self, payload: tuple[str, str | None]) -> None:
        eventKind, nickname = payload
        if eventKind == "JOINED" and nickname:
            self.opponentName = nickname
        self.roomView.setPlayers(self.player.name, self.opponentName or None)


    def _handle_ready(self, _payload: object) -> None:
        self.roomView.setStartEnabled(True)
        if self.room is not None:
            self.room.setPhase(RoomPhase.SETUP)


    def _handle_start(self, starts: bool) -> None:
        if self.room is None:
            self.room = Room(roomId=1, ownerName=self.player.name)
        opponent = Player(name=self.opponentName or "OPPONENT")
        localIndex = 0 if starts else 1
        first = self.player if localIndex == 0 else opponent
        second = opponent if localIndex == 0 else self.player
        self.room.initializeGame(
            firstPlayer=first,
            secondPlayer=second,
            localPlayerIndex=localIndex,
        )
        self.mainWindow.setScreenState(ScreenState.PLACEMENT)
        self.placementView.resetPlacement()


    def _handle_ships(self, _payload: object) -> None:
        pass


    def _handle_turn(self, isYourTurn: bool) -> None:
        self.mainWindow.setScreenState(ScreenState.GAME)
        self.gameView.setLocalTurn(isYourTurn)


    def _handle_update(self, update: UpdateData) -> None:
        if self.room is None or self.room.gameContext is None:
            return
        context = self.room.gameContext
        board = context.getLocalBoard() if update.isOwnBoard else context.getOpponentBoard()
        for event in update.tileEvents:
            row, column = event.coordinate
            tile = board.getTile(row, column)
            if event.resultCode in ("MISS", "M"):
                tile.type = TileType.EMPTY
                tile.state = TileState.SHOT
            elif event.resultCode in ("MINE", "DET"):
                tile.type = TileType.MINE
                tile.state = TileState.SHOT
            else:
                tile.type = TileType.SHIP
                tile.state = TileState.SHOT
        for sunk in update.sunkShips:
            ship = Ship.fromStartEnd(sunk.startCoordinate, sunk.endCoordinate)
            ship.sink()
            board.placeShip(ship)
        self._refreshGameBoards()


    def _handle_cooldowns(self, cooldowns: dict[ShotType, int]) -> None:
        if self.room is None or self.room.gameContext is None:
            return
        ids = {
            ShotType.SINGLE: "std",
            ShotType.RADAR_3X3: "radar_3x3",
            ShotType.AREA_3X3: "shot_3x3",
            ShotType.LINE_HORIZ: "line",
            ShotType.LINE_VERT: "column",
        }
        for shotType, remaining in cooldowns.items():
            weaponId = ids.get(shotType)
            if weaponId:
                self.gameView.setWeaponCooldown(weaponId, remaining)


    def _handle_game(self, data: RecoverData) -> None:
        self._handle_recover(data)


    def _handle_recover(self, data: RecoverData) -> None:
        if self.room is None:
            opponent = Player(name=self.opponentName or "OPPONENT")
            self.room = Room(roomId=1, ownerName=self.player.name)
            self.room.initializeGame(
                firstPlayer=self.player,
                secondPlayer=opponent,
                localPlayerIndex=0,
            )
        context = self.room.gameContext
        if context is not None:
            context.setBoard(context.localPlayerIndex, data.ownBoard)
            context.setBoard(context.localPlayerIndex ^ 1, data.opponentBoard)
            context.setTurn(context.localPlayerIndex if data.isYourTurn else context.localPlayerIndex ^ 1)
        self._refreshGameBoards()
        self.gameView.setLocalTurn(data.isYourTurn)
        self.mainWindow.setScreenState(ScreenState.GAME)


    def _handle_over(self, outcome: str) -> None:
        self.gameView.setTurnStatus(outcome)


    def _handle_disconnect(self, payload: tuple[str, int | None]) -> None:
        reason, timeout = payload
        message = "Opponent left." if reason == "LEFT" else f"Opponent disconnected. Reconnect timeout: {timeout}s"
        self.gameView.setTurnStatus(message)


    def _handle_pong(self, _payload: object) -> None:
        pass


    def _refreshGameBoards(self) -> None:
        if self.room is None or self.room.gameContext is None:
            return
        context = self.room.gameContext
        self.gameView.setPlayerNames(
            context.getLocalPlayer().name,
            context.getOpponentPlayer().name,
        )
        self.gameView.setBoards(context.getLocalBoard(), context.getOpponentBoard())


    def _showError(self, message: str) -> None:
        current = self.mainWindow.currentScreenState()
        if current == ScreenState.NICKNAME:
            self.nicknameView.setErrorMessage(message)
        elif current == ScreenState.LOBBY:
            self.lobbyView.setErrorMessage(message)
        elif current == ScreenState.ROOM:
            self.roomView.setErrorMessage(message)
        elif current == ScreenState.PLACEMENT:
            self.placementView.setStatusMessage(message)