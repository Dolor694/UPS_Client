from typing import Optional

from PySide6.QtCore import QObject, QTimer

from Controller.Cooldown import Cooldown, ShotType
from Controller.Lobby import Lobby
from Controller.MessageParser import GamemodeCommand, JoinRoomCommand, MessageParser, NickCommand, ParsedMessage, RecoverData, RoomData, ShipPlacementCommand, ShotCommand, UpdateData
from Controller.NetworkClient import NetworkClient
from Controller.Player import Player
from Controller.Room import Room, RoomPhase
from Controller.ServerMessageController import ClientState, ServerMessageController
from Controller.Ship import Ship
from Controller.Tile import TileState, TileType
from View.AlertView import AlertType, AlertView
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
    alertView: AlertView

    network: NetworkClient
    parser: MessageParser
    serverMessages: ServerMessageController
    lobby: Lobby
    player: Player
    room: Optional[Room]
    opponentName: str
    opponentStatus: str
    isConnected: bool
    _pendingRoomAction: bool
    _localReady: bool
    _opponentReady: bool

    pollTimer: QTimer

    def __init__(self, mainWindow: MainWindow, nicknameView: NicknameView, lobbyView: LobbyView, roomView: RoomView, placementView: PlacementView, gameView: GameView, alertView: Optional[AlertView] = None) -> None:
        """
        Constructs the client controller.
        :param mainWindow: The main window of the application.
        :param nicknameView: The nickname selection view.
        :param lobbyView: The lobby view.
        :param roomView: The room view.
        :param placementView: The ship placement view.
        :param gameView: The game view.
        :param alertView: Optional connection, opponent, and result alert view.
        """
        super().__init__()
        # Register the UI components
        self.mainWindow = mainWindow
        self.nicknameView = nicknameView
        self.lobbyView = lobbyView
        self.roomView = roomView
        self.placementView = placementView
        self.gameView = gameView
        self.alertView = alertView if alertView is not None else AlertView(parent=mainWindow)

        # Initialize the network client and a parser
        self.network = NetworkClient()
        self.parser = MessageParser()
        self.lobby = Lobby()
        self.player = Player(name="")
        self.room: Room | None = None
        self.opponentName = ""
        self.opponentStatus = "WAITING"
        self.isConnected = False
        self._pendingRoomAction = False
        self._localReady = False
        self._opponentReady = False
        self.serverMessages = ServerMessageController(
            network=self.network,
            parser=self.parser,
            messageHandler=self._applyServerMessage,
            errorHandler=self._showError,
            disconnectHandler=self._handleConnectionLost,
            isRoomActionPending=self._isRoomActionPending,
            pongSender=self._sendPong,
        )

        # Set the poll time (small interval for UI)
        self.pollTimer = QTimer(self)
        self.pollTimer.setInterval(20)
        self.pollTimer.timeout.connect(self.serverMessages.poll)

        # Register the screens and connect signals
        self._registerScreens()
        self._connectUiSignals()


    def connectAndHello(self, filepath: str) -> None:
        """
        Connects to the server and sends a HELLO message.

        :param filepath: The path to the configuration file with address and port.
        """
        serverAddress: str
        portNumber: int

        if not filepath:
            self.nicknameView.setErrorMessage("File path cannot be empty")
            self.mainWindow.setScreenState(ScreenState.NICKNAME)
            return

        # Read the server address and port number from config
        try:
            with open(filepath, "r") as file:
                lines = file.readlines()
                if len(lines) >= 2:
                    serverAddress = lines[0].split("=")[1].strip()
                    portNumber = int(lines[1].split("=")[1].strip())
                else:
                    raise ValueError("File must contain at least two lines: address and port.")
        except (OSError, ValueError) as error:
            self.nicknameView.setErrorMessage(f"Failed to read server info from file: {error}")
            self.mainWindow.setScreenState(ScreenState.NICKNAME)
            return

        # Connect to the server and send HELLO
        try:
            self.network.connectToServer(serverAddress, portNumber)
            self.network.sendMessage(self.parser.buildSimpleCommand("HELLO"))
            self.isConnected = True
            self.pollTimer.start()
            self.mainWindow.setScreenState(ScreenState.NICKNAME)
        except (OSError, ValueError) as error:
            self.nicknameView.setErrorMessage(f"Connection failed: {error}")
            self.mainWindow.setScreenState(ScreenState.NICKNAME)


    def processMessage(self, rawLine: str) -> None:
        """
        Processes a single message received from the server.

        :param rawLine: The line received from the server.
        """
        self.serverMessages.processMessage(rawLine)


    def closeConnection(self) -> None:
        """
        Closes the connection to the server and stops polling.
        """
        self.pollTimer.stop()
        self.network.disconnectFromServer(notify=False)
        self.isConnected = False


    def _registerScreens(self) -> None:
        """
        Registers the screens to the main window.
        """
        self.mainWindow.registerScreen(ScreenState.NICKNAME, self.nicknameView)
        self.mainWindow.registerScreen(ScreenState.LOBBY, self.lobbyView)
        self.mainWindow.registerScreen(ScreenState.ROOM, self.roomView)
        self.mainWindow.registerScreen(ScreenState.PLACEMENT, self.placementView)
        self.mainWindow.registerScreen(ScreenState.GAME, self.gameView)
        self.mainWindow.registerScreen(ScreenState.ALERT, self.alertView)
        self.mainWindow.setScreenState(ScreenState.NICKNAME)


    def _connectUiSignals(self) -> None:
        """
        Connects the signals from the UI components to the handling functions.
        """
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
        self.alertView.actionRequested.connect(self._onAlertAction)


    def _submitNickname(self, nickname: str) -> None:
        """
        Submits the nickname to the server and rects to the response.

        :param nickname: The nickname to submit.
        """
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
        self.mainWindow.setScreenState(ScreenState.NICKNAME)


    def _handle_ok(self, _payload: object) -> None:
        if self.serverMessages.state == ClientState.AWAIT_NICK:
            self.mainWindow.setScreenState(ScreenState.LOBBY)
            self._refreshRooms()
        elif self._pendingRoomAction:
            self._pendingRoomAction = False
            self.roomView.setPlayers(self.player.name, self.opponentName or None)
            self.mainWindow.setScreenState(ScreenState.ROOM)
        elif self.serverMessages.state == ClientState.SHIP_PLACEMENT:
            self._localReady = True
            self.placementView.setStatusMessage("Fleet accepted. Waiting for the opponent...")


    def _handle_error(self, payload: tuple[str, str]) -> None:
        code, detail = payload
        self._showError(detail or code)


    def _handle_lobby(self, status: str) -> None:
        if self.serverMessages.state == ClientState.LOBBY:
            self.mainWindow.setScreenState(ScreenState.ROOM)
            self.roomView.setErrorMessage("Waiting for room setup...")
        elif self.serverMessages.state in (ClientState.GAME_SETUP, ClientState.WAITING_FOR_SETUP):
            self.mainWindow.setScreenState(ScreenState.PLACEMENT)
            self.placementView.resetPlacement()
        elif status == "WAITING":
            self.lobbyView.setErrorMessage("Waiting for a room...")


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
            self.opponentStatus = "READY"
        elif eventKind in ("ONLINE", "OFFLINE"):
            self.opponentStatus = eventKind
            if eventKind == "OFFLINE":
                self.roomView.setErrorMessage("Opponent disconnected.")
            else:
                self.roomView.setErrorMessage("Opponent reconnected.")
        self.roomView.setPlayers(self.player.name, self.opponentName or None)


    def _handle_ready(self, _payload: object) -> None:
        self._opponentReady = True
        self.roomView.setStartEnabled(True)
        self.placementView.setStatusMessage("Opponent fleet is ready.")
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
        self._refreshGameBoards()
        self.gameView.setLocalTurn(starts)
        self.mainWindow.setScreenState(ScreenState.GAME)


    def _handle_ships(self, _payload: object) -> None:
        pass


    def _handle_turn(self, isYourTurn: bool) -> None:
        if self.room is not None and self.room.gameContext is not None:
            context = self.room.gameContext
            context.setTurn(
                context.localPlayerIndex
                if isYourTurn
                else context.localPlayerIndex ^ 1
            )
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
        self._applyCooldowns(cooldowns)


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
            self._storeCooldowns(context.getLocalCooldowns(), data.ownCooldowns)
            self._storeCooldowns(context.getCooldowns(context.localPlayerIndex ^ 1), data.opponentCooldowns)
            self._applyCooldowns(data.ownCooldowns)
        self._refreshGameBoards()
        self.gameView.setLocalTurn(data.isYourTurn)
        self.mainWindow.setScreenState(ScreenState.GAME)


    def _handle_over(self, outcome: str) -> None:
        if outcome == "WIN":
            self.alertView.setAlert(AlertType.VICTORY)
        else:
            self.alertView.setAlert(AlertType.DEFEAT)
        self.mainWindow.setScreenState(ScreenState.ALERT)


    def _handle_disconnect(self, payload: tuple[str, int | None]) -> None:
        reason, timeout = payload
        message = "Opponent left." if reason == "LEFT" else f"Opponent disconnected. Reconnect timeout: {timeout}s"
        self.alertView.setAlert(AlertType.ENEMY_DISCONNECTED, message)
        self.room = None
        self.opponentName = ""
        self.opponentStatus = "WAITING"
        self._localReady = False
        self._opponentReady = False
        self.mainWindow.setScreenState(ScreenState.ALERT)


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
        elif current == ScreenState.GAME:
            self.gameView.setErrorMessage(message)
        elif current == ScreenState.ALERT:
            self.alertView.setAlert(self.alertView.currentKind(), message)

    def _applyServerMessage(self, parsed: ParsedMessage) -> None:
        """Dispatches a parsed message to its state-specific view/model handler."""
        handler = getattr(self, f"_handle_{parsed.messageType.lower()}", None)
        if callable(handler):
            handler(parsed.payload)

    def _isRoomActionPending(self) -> bool:
        """Returns whether a CREATE or JOIN acknowledgement is pending."""
        return self._pendingRoomAction

    def _sendPong(self) -> None:
        """Sends the protocol keepalive response."""
        self.network.sendMessage(self.parser.buildSimpleCommand("PONG"))

    def _applyCooldowns(self, cooldowns: dict[ShotType, int]) -> None:
        """Updates visible weapon cooldowns from a protocol cooldown map."""
        ids = {
            ShotType.SINGLE: "std",
            ShotType.RADAR_3X3: "radar_3x3",
            ShotType.AREA_3X3: "shot_3x3",
            ShotType.LINE_HORIZ: "line",
            ShotType.LINE_VERT: "column",
        }
        self.gameView.setAllCooldowns(
            {ids[shotType]: remaining for shotType, remaining in cooldowns.items() if shotType in ids}
        )
        if self.room is not None and self.room.gameContext is not None:
            self._storeCooldowns(self.room.gameContext.getLocalCooldowns(), cooldowns)

    @staticmethod
    def _storeCooldowns(cooldown: Cooldown, cooldowns: dict[ShotType, int]) -> None:
        """Copies protocol cooldown values into the session model."""
        for shotType, remaining in cooldowns.items():
            cooldown.setCooldown(shotType, remaining)

    def _handleConnectionLost(self) -> None:
        """Shows a connection alert after the network detects an unexpected close."""
        self.pollTimer.stop()
        self.isConnected = False
        self.alertView.setAlert(AlertType.DISCONNECTED)
        self.mainWindow.setScreenState(ScreenState.ALERT)

    def _onAlertAction(self, _action: str) -> None:
        """Returns to nickname or lobby based on the displayed alert."""
        if self.alertView.currentKind() == AlertType.DISCONNECTED:
            self.serverMessages.setState(ClientState.AWAIT_HELLO)
            self.mainWindow.setScreenState(ScreenState.NICKNAME)
            return

        self.room = None
        self.opponentName = ""
        self.opponentStatus = "WAITING"
        self._localReady = False
        self._opponentReady = False
        self.serverMessages.setState(ClientState.LOBBY)
        self.mainWindow.setScreenState(ScreenState.LOBBY)
        if self.network.isConnected:
            self._refreshRooms()