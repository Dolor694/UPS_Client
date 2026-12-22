from __future__ import annotations

from typing import Optional, Callable, cast
from pathlib import Path

from PySide6.QtCore import QObject, QTimer

from Controller.Cooldown import Cooldown, ShotType
from Controller.GameBoard import GameBoard
from Controller.Lobby import Lobby
from Controller.MessageParser import GamemodeCommand, JoinRoomCommand, MessageParser, NickCommand, ReconnectCommand, RecoverData, RoomData, ShipPlacementCommand, ShotCommand, UpdateData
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

_MessageDispatchFn = Callable[[object], None]

class ClientController(QObject):
    """
    Coordinates user-initiated UI actions, session state, and server-confirmed updates.
    """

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
    _pendingJoinRoomId: Optional[int]
    _pendingCreateRoom: bool
    _pendingLeaveRoom: bool
    _localReady: bool
    _opponentReady: bool
    _automaticReconnectPending: bool
    _gameReconnectPending: bool

    _dispatchMap: dict[str, _MessageDispatchFn]

    pollTimer: QTimer

    def __init__(
        self,
        mainWindow: MainWindow,
        nicknameView: NicknameView,
        lobbyView: LobbyView,
        roomView: RoomView,
        placementView: PlacementView,
        gameView: GameView,
        alertView: Optional[AlertView] = None,
    ) -> None:
        """
        Constructs the client controller and owns the network/parser components.

        :param mainWindow: The main window of the application.
        :param nicknameView: The nickname selection view.
        :param lobbyView: The lobby view.
        :param roomView: The room view.
        :param placementView: The ship placement view.
        :param gameView: The game view.
        :param alertView: Optional connection, opponent, and result alert view.
        """
        super().__init__()
        self.mainWindow = mainWindow
        self.nicknameView = nicknameView
        self.lobbyView = lobbyView
        self.roomView = roomView
        self.placementView = placementView
        self.gameView = gameView
        self.alertView = alertView if alertView is not None else AlertView(parent=mainWindow)

        self.network = NetworkClient()
        self.parser = MessageParser()
        self.lobby = Lobby()
        self.player = Player(name="")
        self.room = None
        self.opponentName = ""
        self.opponentStatus = "WAITING"
        self.isConnected = False
        self._pendingJoinRoomId = None
        self._pendingCreateRoom = False
        self._pendingLeaveRoom = False
        self._localReady = False
        self._opponentReady = False
        self._automaticReconnectPending = False
        self._gameReconnectPending = False
        self._dispatchMap = self._initDispatchMap()

        # ServerMessageController owns/holds reference to this ClientController and drives updates
        self.serverMessages = ServerMessageController(clientController=self)

        self.network.setServerMessageController(self.serverMessages)
        self.network.setDisconnectHandler(self.handleConnectionLost)
        self.network.setReconnectAttemptHandler(self._attemptReconnect)

        self.pollTimer = QTimer(self)
        self.pollTimer.setInterval(20)
        self.pollTimer.timeout.connect(self.network.pollMessages)

        self._registerScreens()
        self._connectUiSignals()

    def connectAndHello(self, filepath: Path) -> None:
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
        Processes a single message received from the server from ServerMessageController.

        :param rawLine: The line received from the server.
        """
        self.serverMessages.processMessage(rawLine)

    def closeConnection(self) -> None:
        """
        Closes the connection to the server and stops reading the data.
        """
        self.pollTimer.stop()
        self.network.disconnectFromServer(notify=False)
        self.isConnected = False

    def _attemptReconnect(self) -> None:
        """
        Reconnects to the game session or restarts the lobby handshake.
        """
        self.serverMessages.setState(ClientState.AWAIT_HELLO)
        if self._gameReconnectPending:
            token = self.player.token
            if not token:
                raise ConnectionError("Reconnect token is not available")
            command = self.parser.toString(ReconnectCommand(token=token))
        else:
            command = self.parser.buildSimpleCommand("HELLO")
        self.network.reconnectToServer(command)
        self.isConnected = True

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
        Connects the signals from the UI to the handlers.
        """
        self.nicknameView.nicknameSubmitted.connect(self._submitNickname)
        self.lobbyView.refreshRoomsRequested.connect(self.requestRoomList)
        self.lobbyView.createRoomRequested.connect(self._createRoom)
        self.lobbyView.roomSelected.connect(self._joinRoom)
        self.roomView.leaveRoomRequested.connect(self._leaveRoom)
        self.roomView.startGameRequested.connect(self._startGame)
        self.placementView.fleetSubmitted.connect(self._submitFleet)
        self.gameView.attackRequested.connect(self._submitAttack)
        self.gameView.resignRequested.connect(self._quitGame)
        self.alertView.actionRequested.connect(self._onAlertAction)



    """ The user actions """

    def _submitNickname(self, nickname: str) -> None:
        """
        Sends the nickname to the server.

        :param nickname: The nickname to submit.
        """
        self.player.setName(nickname)
        self.network.sendMessage(self.parser.toString(NickCommand(nickname=nickname)))

    def requestRoomList(self) -> None:
        """
        Requests the current list of rooms.
        """
        self.network.sendMessage(self.parser.buildSimpleCommand("ROOMLIST"))

    def _createRoom(self) -> None:
        """
        Requests creating a new room on the server.
        """
        self._pendingCreateRoom = True
        self._pendingJoinRoomId = None
        self._pendingLeaveRoom = False
        self.network.sendMessage(self.parser.buildSimpleCommand("CREATE"))

    def _joinRoom(self, roomId: int) -> None:
        """
        Requests joining an existing room.

        :param roomId: Target room id.
        """
        self._pendingJoinRoomId = roomId
        self._pendingCreateRoom = False
        self._pendingLeaveRoom = False
        self.network.sendMessage(self.parser.toString(JoinRoomCommand(roomIdentifier=roomId)))

    def _leaveRoom(self) -> None:
        """
        Sends the quit message to leave the current room.
        """
        self._pendingLeaveRoom = True
        self.network.sendMessage(self.parser.buildSimpleCommand("QUIT"))

    def _startGame(self) -> None:
        """
        Sends the selected game mode to the server.
        """
        self.network.sendMessage(
            self.parser.toString(GamemodeCommand(isDemo=self.roomView.isDemoMode()))
        )

    def _submitFleet(self, ships: list[Ship], mineCoordinate: tuple[int, int] | None) -> None:
        """
        Validates mine placement and sends the fleet to the server.

        :param ships: Placed ships list.
        :param mineCoordinate: The mine coordinate.
        """
        if mineCoordinate is None:
            self.placementView.setStatusMessage("Place the mine before sending the fleet.")
            return
        
        self.network.sendMessage(
            self.parser.toString(ShipPlacementCommand(ships=tuple(ships), mineCoordinate=mineCoordinate))
        )

    def _submitAttack(self, rowIndex: int, columnIndex: int, weaponId: str) -> None:
        """
        Sends a shot command for a tile and a shot to the server.

        :param rowIndex: Target board row index.
        :param columnIndex: Target board column index.
        :param weaponId: Selected weapon identifier from UI.
        """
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
            self.parser.toString(ShotCommand(shotType=shotType, coordinate=(rowIndex, columnIndex)))
        )

    def _quitGame(self) -> None:
        """
        Sends QUIT during an active game.
        """
        self._pendingLeaveRoom = True
        self.network.sendMessage(self.parser.buildSimpleCommand("QUIT"))

    def sendPong(self) -> None:
        """
        Sends a PONG to the server.
        """
        self.network.sendMessage(self.parser.buildSimpleCommand("PONG"))



    """ Dispatches the message"""

    def dispatchMessage(self, rawLine: str) -> None:
        """
        Parses a raw protocol line with MessageParser and dispatches it.

        :param rawLine: Raw message line from the server.
        """
        parsed = self.parser.parseMessage(rawLine)
        msgType = parsed.messageType.upper()
        handler = self._dispatchMap.get(msgType)

        # Fallback
        if handler is not None:
            handler(parsed.payload)



    """ Handles the server responses to the messages (moves the UI) """

    def applyWelcome(self, token: str) -> None:
        """
        Applies the welcome message and prepares nickname.

        :param token: The token received from the server.
        """
        self.player.setToken(token)
        self.network.setReconnectToken(token)
        if self._automaticReconnectPending:
            self.network.recoverySucceeded()
            self.network.setRecoveryTimeoutSeconds(self.network.RECOVERY_TIMEOUT_SECONDS)
            self._automaticReconnectPending = False
            if self.player.name:
                self.network.sendMessage(
                    self.parser.toString(NickCommand(nickname=self.player.name))
                )
                self.isConnected = True
                return
        self.mainWindow.setScreenState(ScreenState.NICKNAME)


    def applyNickConfirmed(self) -> None:
        """
        Enters the lobby after the server confirms the nickname.
        """
        self._pendingCreateRoom = False
        self._pendingJoinRoomId = None
        self.lobbyView.setPlayerName(self.player.name)
        self.mainWindow.setScreenState(ScreenState.LOBBY)
        self._gameReconnectPending = False
        self.requestRoomList()

    def applyRoomActionConfirmed(self, isShipPlacement: bool) -> None:
        """
        Applies server confirmation for room creation, join, or ship placement.

        :param isShipPlacement: True when confirming ship placement.
        """

        # Handle the ship placement
        if isShipPlacement:
            self._localReady = True
            self.placementView.setFleetSubmitted(True)
            self.placementView.setStatusMessage("Fleet accepted. Waiting for the opponent...")
            return

        # Create the room we sent the create message
        if self._pendingCreateRoom:
            self._pendingCreateRoom = False
            self.roomView.setPlayers(self.player.name, None)
            self.roomView.setOwnerState(True)
            self.mainWindow.setScreenState(ScreenState.ROOM)

        # Join the room if we sent the join message
        elif self._pendingJoinRoomId is not None:
            joinedId = self._pendingJoinRoomId
            self._pendingJoinRoomId = None
            roomInfo = self.lobby.getRoom(joinedId)
            opponentName = roomInfo.ownerName if roomInfo is not None else "HOST"
            self.opponentName = opponentName
            self.room = Room(roomId=joinedId, ownerName=opponentName)
            self.roomView.setRoomIdentifier(joinedId)
            self.roomView.setPlayers(self.player.name, opponentName)
            self.roomView.setOwnerState(False)
            self.mainWindow.setScreenState(ScreenState.ROOM)


    def isRoomCreationPending(self) -> bool:
        """
        Returns is the client is awaiting confirmation of a room creation request.
        """
        return self._pendingCreateRoom


    def isRoomLeavePending(self) -> bool:
        """
        Returns if the client is awaiting confirmation of a room leave request.
        """
        return self._pendingLeaveRoom


    def applyRoomLeaveConfirmed(self) -> None:
        """
        Returns to the lobby after the server confirms leaving the room.
        """
        self.resetMatchState()
        self.mainWindow.setScreenState(ScreenState.LOBBY)


    def applyLobbyStatus(self, status: str, fromState: str) -> None:
        """
        Applies a LOBBY message from the server based on the current state. (Changes the screen)

        :param status: Status string from the LOBBY message.
        :param fromState: ClientState name prior to/during handling.
        """
        self._pendingCreateRoom = False
        self._pendingJoinRoomId = None

        if fromState == "LOBBY":
            self.mainWindow.setScreenState(ScreenState.ROOM)
            self.roomView.setErrorMessage("Waiting for room setup...")
        elif fromState in ("GAME_SETUP", "WAITING_FOR_SETUP"):
            self.mainWindow.setScreenState(ScreenState.PLACEMENT)
            self.placementView.resetPlacement()
        elif status == "WAITING":
            self.lobbyView.setErrorMessage("Waiting for a room...")

    def applyRoomsList(self, rooms: list[RoomData]) -> None:
        """
        Updates the lobby rooms and refreshes LobbyView.

        :param rooms: The list of rooms from the server.
        """
        self.lobby.resetAndFill(
            [
                Room(roomId=room.roomIdentifier, ownerName=room.ownerName, playerCount=room.playerCount)
                for room in rooms
            ]
        )
        self.lobbyView.setRooms(rooms)


    def applyOpponentUpdate(self, eventKind: str, nickname: Optional[str]) -> None:
        """
        Updates opponent info in session and RoomView.

        :param eventKind: Opponent event kind ('JOINED', 'ONLINE', 'OFFLINE').
        :param nickname: Optional opponent nickname.
        """

        # A little ugly if block, might need some cleaning up later
        if eventKind == "JOINED" and nickname:
            self.opponentName = nickname
            self.opponentStatus = "READY"

        elif eventKind in ("ONLINE", "OFFLINE"):
            self.opponentStatus = eventKind

            if eventKind == "OFFLINE":
                self.roomView.setErrorMessage("Opponent disconnected.")
            else:
                self.roomView.setErrorMessage("Opponent reconnected.")
                if self.room is not None:
                    self.room.setOpponentReconnected()
                if (
                    self.alertView.currentKind() == AlertType.ENEMY_RECONNECTING
                    and self.mainWindow.currentScreenState() == ScreenState.ALERT
                ):
                    self.mainWindow.setScreenState(ScreenState.GAME)

        self.roomView.setPlayers(self.player.name, self.opponentName or None)


    def applyReady(self) -> None:
        """
        Marks opponent ships as ready.
        """
        self._opponentReady = True
        self.roomView.setStartEnabled(True)
        self.placementView.setStatusMessage("Opponent fleet is ready.")

        if self.room is not None:
            self.room.setPhase(RoomPhase.SETUP)


    def applyGameStart(self, starts: bool) -> None:
        """
        Starts the match and switches to GameView.

        :param starts: True if the local player has the first turn.
        """

        self.gameView.resetCooldowns()

        if self.room is None:
            self.room = Room(roomId=1, ownerName=self.player.name)

        opponent = Player(name=self.opponentName or "OPPONENT")
        localIndex = 0 if starts else 1
        first = self.player if localIndex == 0 else opponent
        second = opponent if localIndex == 0 else self.player
        context = self.room.initializeGame(firstPlayer=first, secondPlayer=second, localPlayerIndex=localIndex)
        context.placeFleet(
            playerIndex=context.localPlayerIndex,
            ships=self.placementView.getPlacedShips(),
            mineCoordinate=self.placementView.getMineCoordinate())
        
        self._refreshGameBoards()
        self.gameView.setLocalTurn(starts)
        self.mainWindow.setScreenState(ScreenState.GAME)


    def applyTurn(self, isYourTurn: bool) -> None:
        """
        Updates whose turn it is.

        :param isYourTurn: True when it is the local players turn.
        """
        if self.room is not None and self.room.gameContext is not None:
            context = self.room.gameContext
            context.setTurn(
                context.localPlayerIndex
                if isYourTurn
                else context.localPlayerIndex ^ 1
            )

        self.mainWindow.setScreenState(ScreenState.GAME)
        self.gameView.setLocalTurn(isYourTurn)


    def applyUpdate(self, update: UpdateData) -> None:
        """
        Applies shot events and sunk ships to the board.

        :param update: Parsed server update payload.
        """
        if self.room is None or self.room.gameContext is None:
            return
        
        context = self.room.gameContext
        board = context.getLocalBoard() if update.isOwnBoard else context.getOpponentBoard()

        revealedTileTypes: dict[str, TileType] = {
            "REVEALED_SHIP": TileType.SHIP,
            "REVEALED_MINE": TileType.MINE,
            "REVEALED_EMPTY": TileType.EMPTY,
        }
        
        for event in update.tileEvents:
            row, column = event.coordinate
            tile = board.getTile(row, column)

            if event.resultCode in revealedTileTypes:
                board.applyRadarReveal(event.coordinate, revealedTileTypes[event.resultCode])
            elif event.resultCode in ("MISS", "M"):
                tile.type = TileType.EMPTY
                tile.state = TileState.SHOT
            elif event.resultCode in ("MINE_HIT", "MINE", "DET"):
                tile.type = TileType.MINE
                tile.state = TileState.SHOT
            else:
                tile.type = TileType.SHIP
                tile.state = TileState.SHOT
                
        for sunk in update.sunkShips:
            board.markShipSunk(sunk.startCoordinate, sunk.endCoordinate)
        self._refreshGameBoards()


    def applyDemoShips(self, board: GameBoard) -> None:
        """
        Replaces the opponent board with all data sent in demo.

        :param board: Decoded opponent board received from the server.
        """

        if self.room is None or self.room.gameContext is None:
            return

        context = self.room.gameContext
        context.setDemo(True)
        context.setBoard(context.localPlayerIndex ^ 1, board)
        self._refreshGameBoards()


    def applyCooldowns(self, cooldowns: dict[ShotType, int]) -> None:
        """
        Updates weapon cooldowns in UI state.

        :param cooldowns: Mapping of ShotType to remaining turns.
        """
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

    def applyRecover(self, data: RecoverData) -> None:
        """
        Restores boards, turn state, and cooldowns from a RECOVER or GAME payload.

        :param data: Parsed recovery data.
        """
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
            self.applyCooldowns(data.ownCooldowns)

        self._refreshGameBoards()
        self.gameView.setLocalTurn(data.isYourTurn)
        self.mainWindow.setScreenState(ScreenState.GAME)
        self._gameReconnectPending = False
        self.network.setRecoveryTimeoutSeconds(self.network.RECOVERY_TIMEOUT_SECONDS)

    def applyGameOver(self, outcome: str) -> None:
        """
        Displays the game outcome on AlertView.

        :param outcome: Outcome string 'WIN' or 'LOSE'.
        """
        if self.room is not None:
            self.room.resetRoom()

        self._localReady = False
        self._opponentReady = False
        self.placementView.resetPlacement()
        self.gameView.resetCooldowns()

        if outcome == "WIN":
            self.alertView.setAlert(AlertType.VICTORY)
        else:
            self.alertView.setAlert(AlertType.DEFEAT)

        self.mainWindow.setScreenState(ScreenState.ALERT)


    def applyOpponentDisconnect(self, reason: str, timeout: Optional[int]) -> None:
        """
        Shows the alert for an opponent disconnection.

        :param reason: Disconnect reason 'LEFT' or 'TIMEOUT'.
        :param timeout: Optional reconnect timeout to show.
        """

        if reason == "TIMEOUT":

            if timeout is None or timeout < 0:
                self.showError("Invalid opponent reconnect timeout.")
                return
            
            if self.room is not None:
                self.room.setOpponentDisconnected(timeout)
            self.alertView.setAlert(
                AlertType.ENEMY_RECONNECTING,
                f"Your opponent has left. Waiting {timeout}s for reconnection.",
            )

            self.mainWindow.setScreenState(ScreenState.ALERT)
            return

        message = (
            "Your opponent left the game."
            if reason == "LEFT"
            else f"Opponent disconnected. Reconnect timeout: {timeout}s"
        )

        self.alertView.setAlert(AlertType.ENEMY_DISCONNECTED, message)
        self.resetMatchState()
        self.mainWindow.setScreenState(ScreenState.ALERT)

    def isAwaitingOpponentReconnect(self) -> bool:
        """
        Returns if the active room is waiting for the opponent to reconnect.
        """
        return (
            self.room is not None
            and self.room.phase == RoomPhase.WAITING_FOR_DISCONNECTED
        )

    def showError(self, message: str) -> None:
        """
        Shows an error message on the currently active view.

        :param message: Error text to display.
        """

        if self.network.isRecovering:
            return
        
        self._pendingCreateRoom = False
        self._pendingJoinRoomId = None
        self._pendingLeaveRoom = False
        current = self.mainWindow.currentScreenState()

        # Pick the view for the message
        if current == ScreenState.NICKNAME:
            self.nicknameView.setErrorMessage(message)
        elif current == ScreenState.LOBBY:
            self.lobbyView.setErrorMessage(message)
        elif current == ScreenState.ROOM:
            self.roomView.setErrorMessage(message)
        elif current == ScreenState.PLACEMENT:
            self.placementView.setFleetSubmitted(False)
            self.placementView.setStatusMessage(message)
        elif current == ScreenState.GAME:
            self.gameView.setErrorMessage(message)
        elif current == ScreenState.ALERT:
            self.alertView.setAlert(self.alertView.currentKind(), message)


    def handleConnectionLost(self) -> None:
        """
        Starts automatic recovery after an unexpected close.
        """
        self.isConnected = False
        if self.network.isRecovering:
            self._gameReconnectPending = (
                self.serverMessages.state == ClientState.PLAYING
                and bool(self.player.token)
            )
            if self._gameReconnectPending:
                return
            self._automaticReconnectPending = True
            self.network.setRecoveryTimeoutSeconds(None)
            self.alertView.setAlert(AlertType.RECONNECTING)
            self.mainWindow.setScreenState(ScreenState.ALERT)
            return

        self.pollTimer.stop()
        self.alertView.setAlert(AlertType.DISCONNECTED)
        self.mainWindow.setScreenState(ScreenState.ALERT)


    def resetMatchState(self) -> None:
        """
        Resets room and flags after match end or disconnect.
        """
        self.room = None
        self.opponentName = ""
        self.opponentStatus = "WAITING"
        self._pendingLeaveRoom = False
        self._localReady = False
        self._opponentReady = False


    def _refreshGameBoards(self) -> None:
        """
        Refreshes the GameView.
        """

        if self.room is None or self.room.gameContext is None:
            return
        
        context = self.room.gameContext
        self.gameView.setPlayerNames(
            context.getLocalPlayer().name,
            context.getOpponentPlayer().name,
        )
        self.gameView.setBoards(
            context.getLocalBoard(),
            context.getOpponentBoard(),
            revealEnemyShips=context.isDemo,
        )


    @staticmethod
    def _storeCooldowns(cooldown: Cooldown, cooldowns: dict[ShotType, int]) -> None:
        """
        Copies protocol cooldown values into the session.

        :param cooldown: The model to be changed.
        :param cooldowns: Mapping of ShotType to remaining turns.
        """

        for shotType, remaining in cooldowns.items():
            cooldown.setCooldown(shotType, remaining)


    def _onAlertAction(self, _action: str) -> None:
        """
        Returns to the room after a game ended, or to the lobby after other alerts.

        :param _action: Action identifier sent by AlertView.
        """
        if self.alertView.currentKind() == AlertType.DISCONNECTED:
            self._automaticReconnectPending = False
            self._gameReconnectPending = False
            self.network.setRecoveryTimeoutSeconds(self.network.RECOVERY_TIMEOUT_SECONDS)
            self.serverMessages.setState(ClientState.AWAIT_HELLO)
            self.mainWindow.setScreenState(ScreenState.NICKNAME)
            return

        if self.alertView.currentKind() in (AlertType.VICTORY, AlertType.DEFEAT):
            self.serverMessages.setState(ClientState.GAME_SETUP)
            self.mainWindow.setScreenState(ScreenState.ROOM)
            return

        self.resetMatchState()
        self.serverMessages.setState(ClientState.LOBBY)
        self.mainWindow.setScreenState(ScreenState.LOBBY)
        if self.network.isConnected:
            self.requestRoomList()

    """ Handlers for the incoming messages (controls for the UI) """

    def _onWelcomeMessage(self, payload: object) -> None:
        if isinstance(payload, str):
            self.applyWelcome(payload)


    def _onOkMessage(self, _payload: object) -> None:
        if self._pendingLeaveRoom:
            self.applyRoomLeaveConfirmed()
        elif self.serverMessages.state == ClientState.AWAIT_NICK:
            self.applyNickConfirmed()
        elif self.serverMessages.state == ClientState.SHIP_PLACEMENT:
            self.applyRoomActionConfirmed(isShipPlacement=True)
        else:
            self.applyRoomActionConfirmed(isShipPlacement=False)


    def _onLobbyMessage(self, payload: object) -> None:
        if isinstance(payload, str):
            self.applyLobbyStatus(payload, self.serverMessages.state.name)


    def _onRoomsMessage(self, payload: object) -> None:
        if isinstance(payload, list):
            items = cast(list[object], payload)
            rooms: list[RoomData] = []
            for item in items:
                if isinstance(item, RoomData):
                    rooms.append(item)
            self.applyRoomsList(rooms)


    def _onOpponentMessage(self, payload: object) -> None:
        if isinstance(payload, tuple):
            items = cast(tuple[object, object], payload)
            rawKind: str = cast(str, items[0])
            rawNick: str = cast(str, items[1])
            nick = rawNick
            self.applyOpponentUpdate(rawKind, nick)


    def _onReadyMessage(self, _payload: object) -> None:
        self.applyReady()


    def _onStartMessage(self, payload: object) -> None:
        self.applyGameStart(bool(payload))


    def _onTurnMessage(self, payload: object) -> None:
        self.applyTurn(bool(payload))


    def _onUpdateMessage(self, payload: object) -> None:
        if isinstance(payload, UpdateData):
            self.applyUpdate(payload)

    def _onDemoShipsMessage(self, payload: object) -> None:
        if isinstance(payload, GameBoard):
            self.applyDemoShips(payload)


    def _onCooldownsMessage(self, payload: object) -> None:
        if isinstance(payload, dict):
            items = cast(dict[object, object], payload)
            cooldowns: dict[ShotType, int] = {}
            for item in items:
                key = item
                value = items[item]
                if isinstance(key, ShotType) and isinstance(value, int):
                    cooldowns[key] = value
            self.applyCooldowns(cooldowns)


    def _onRecoverMessage(self, payload: object) -> None:
        if isinstance(payload, RecoverData):
            self.applyRecover(payload)


    def _onOverMessage(self, payload: object) -> None:
        self.applyGameOver(str(payload) if payload is not None else "")


    def _onDisconnectMessage(self, payload: object) -> None:
        if isinstance(payload, tuple):
            items = cast(tuple[object, object], payload)
            rawReason: str = cast(str, items[0])
            rawTimeout: Optional[int] = cast(Optional[int], items[1])
            timeout = rawTimeout if isinstance(rawTimeout, int) else None
            self.applyOpponentDisconnect(rawReason, timeout)


    def _onPongMessage(self, _payload: object) -> None:
        return


    def _initDispatchMap(self) -> dict[str, _MessageDispatchFn]:
        """
        Builds the mapping from uppercase protocol message types to typed dispatch handlers.

        :returns: Dictionary mapping message type names to payload handler callables.
        """
        return {
            "WELCOME": self._onWelcomeMessage,
            "OK": self._onOkMessage,
            "LOBBY": self._onLobbyMessage,
            "ROOMS": self._onRoomsMessage,
            "OPPONENT": self._onOpponentMessage,
            "READY": self._onReadyMessage,
            "START": self._onStartMessage,
            "TURN": self._onTurnMessage,
            "UPDATE": self._onUpdateMessage,
            "DEMOSHIPS": self._onDemoShipsMessage,
            "COOLDOWNS": self._onCooldownsMessage,
            "GAME": self._onRecoverMessage,
            "RECOVER": self._onRecoverMessage,
            "OVER": self._onOverMessage,
            "DISCONNECT": self._onDisconnectMessage,
            "PONG": self._onPongMessage,
        }