from enum import Enum
from typing import TYPE_CHECKING, Callable, Optional, cast

if TYPE_CHECKING:
    from Controller.ClientController import ClientController


class ClientState(Enum):
    AWAIT_HELLO = "AWAIT_HELLO"
    AWAIT_NICK = "AWAIT_NICK"
    LOBBY = "LOBBY"
    GAME_SETUP = "GAME_SETUP"
    WAITING_FOR_SETUP = "WAITING_FOR_SETUP"
    SHIP_PLACEMENT = "SHIP_PLACEMENT"
    WAITING_FOR_OPPONENT = "WAITING_FOR_OPPONENT"
    PLAYING = "PLAYING"
    DISCONNECTED = "DISCONNECTED"


_StateMessageKey = tuple[ClientState, str]
_TransitionHandler = Callable[["ServerMessageController", str], Optional[ClientState]]


class ServerMessageController:
    """
    Processes incoming server messages according to the client state machine
    and delegates approved updates to the owned ClientController.
    """

    clientController: "ClientController"
    _state: ClientState
    _handlers: dict[_StateMessageKey, _TransitionHandler]
    _receiveBuffer: str
    _badFormatMessageCount: int

    def __init__(self, clientController: "ClientController") -> None:
        """
        Constructs the server message controller bound to a ClientController.

        :param clientController: Owning ClientController instance that executes approved updates.
        """
        self.clientController = clientController
        self._state = ClientState.AWAIT_HELLO
        self._receiveBuffer = ""
        self._badFormatMessageCount = 0
        self._handlers = {}
        self._registerHandlers()

    @property
    def state(self) -> ClientState:
        """
        Returns the current client state in the state machine.

        :returns: Active ClientState.
        """
        return self._state

    def setState(self, newState: ClientState | str) -> None:
        """
        Updates the current client state explicitly (e.g. after alert reset).

        :param newState: Target ClientState enum or matching state name string.
        """
        if isinstance(newState, ClientState):
            self._state = newState
            return
        for candidate in ClientState:
            if candidate.name == newState or candidate.value == newState:
                self._state = candidate
                return

    def poll(self) -> None:
        """
        Polls available data from the network buffer, splits complete newline-terminated
        messages, and processes each one.
        """
        network = self.clientController.network
        if not getattr(network, "isConnected", False):
            return

        try:
            chunk = self._readChunkFromNetwork()
        except OSError:
            self.clientController.handleConnectionLost()
            return

        if chunk is None:
            return

        if chunk == "":
            self.clientController.handleConnectionLost()
            return

        self._receiveBuffer += chunk
        while "\n" in self._receiveBuffer:
            rawLine, self._receiveBuffer = self._receiveBuffer.split("\n", 1)
            line = rawLine.strip("\r")
            if line:
                self.processMessage(line)

    def processMessage(self, rawLine: str) -> None:
        """
        Parses a single raw protocol line and applies the state machine transition.

        :param rawLine: Single newline-stripped protocol message from server.
        """
        try:
            parsed = self.clientController.parser.parseMessage(rawLine)
        except ValueError as error:
            self._badFormatMessageCount += 1
            self.clientController.showError(
                f"Invalid server message ({self._badFormatMessageCount}/3): {error}"
            )
            
            if self._badFormatMessageCount >= 3:
                self._state = ClientState.DISCONNECTED
                self.clientController.network.disconnectFromServer()
            return

        msgType = parsed.messageType.upper()

        # Global rules across all states: PING, PONG, and ERROR
        if msgType == "PING":
            self.clientController.sendPong()
            return

        if msgType == "PONG":
            return

        if msgType == "ERROR":
            detail = self._extractErrorMessage(parsed.payload)
            self.clientController.showError(detail)
            return

        if msgType == "RECOVER":
            self._state = _onRecover(self, rawLine)
            return

        handler = self._handlers.get((self._state, msgType))
        if handler is None:
            self.clientController.showError(
                f"Unexpected {msgType} in state {self._state.name}"
            )
            return

        nextState = handler(self, rawLine)
        if nextState is not None:
            self._state = nextState

    def _readChunkFromNetwork(self) -> Optional[str]:
        """
        Reads currently buffered/available text from the underlying NetworkClient.

        :returns: Received string chunk, empty string on EOF/close, or None if no data ready.
        """
        network = self.clientController.network
        for methodName in ("pollReceive", "readAvailable", "receiveLine", "recvText"):
            reader = getattr(network, methodName, None)
            if callable(reader):
                result = reader()
                if result is None:
                    return None
                if isinstance(result, bytes):
                    return result.decode("utf-8", errors="replace")
                return str(result)
        return None

    @staticmethod
    def _extractErrorMessage(payload: object) -> str:
        """
        Extracts a human-readable error message from parsed ERROR payload.

        :param payload: Parsed payload object from MessageParser.
        :returns: Formatted error message string.
        """
        rawPayload = payload
        if isinstance(payload, tuple):
            items = cast(tuple[object, ...], payload)
            parts: list[str] = []
            for item in items:
                if item is not None:
                    text = str(item)
                    if text:
                        parts.append(text)
            if parts:
                return parts[-1] if len(parts) == 1 else f"{parts[0]}: {parts[1]}"
        if rawPayload is None:
            return "Server returned an unspecified error."
        return str(rawPayload)

    def _registerHandlers(self) -> None:
        """
        Registers (ClientState, MessageType) -> transition handler mappings.
        """
        self._handlers = {
            # AWAIT_HELLO
            (ClientState.AWAIT_HELLO, "WELCOME"): _onWelcome,
            # AWAIT_NICK
            (ClientState.AWAIT_NICK, "OK"): _onNickOk,
            (ClientState.AWAIT_NICK, "ROOMS"): _onDispatchKeepState,
            # LOBBY
            (ClientState.LOBBY, "ROOMS"): _onDispatchKeepState,
            (ClientState.LOBBY, "OK"): _onLobbyOk,
            (ClientState.LOBBY, "LOBBY"): _onLobbyStatus,
            (ClientState.LOBBY, "OPPONENT"): _onDispatchKeepState,
            (ClientState.LOBBY, "OVER"): _onIgnoreKeepState,
            # GAME_SETUP
            (ClientState.GAME_SETUP, "OK"): _onRoomActionOk,
            (ClientState.GAME_SETUP, "LOBBY"): _onSetupLobby,
            (ClientState.GAME_SETUP, "OPPONENT"): _onDispatchKeepState,
            (ClientState.GAME_SETUP, "DISCONNECT"): _onDisconnect,
            (ClientState.GAME_SETUP, "ROOMS"): _onDispatchKeepState,
            # WAITING_FOR_SETUP
            (ClientState.WAITING_FOR_SETUP, "OPPONENT"): _onDispatchKeepState,
            (ClientState.WAITING_FOR_SETUP, "LOBBY"): _onSetupLobby,
            (ClientState.WAITING_FOR_SETUP, "OK"): _onRoomActionOk,
            (ClientState.WAITING_FOR_SETUP, "DISCONNECT"): _onDisconnect,
            (ClientState.WAITING_FOR_SETUP, "ROOMS"): _onDispatchKeepState,
            # SHIP_PLACEMENT
            (ClientState.SHIP_PLACEMENT, "OK"): _onPlacementOk,
            (ClientState.SHIP_PLACEMENT, "READY"): _onDispatchKeepState,
            (ClientState.SHIP_PLACEMENT, "START"): _onStart,
            (ClientState.SHIP_PLACEMENT, "DISCONNECT"): _onDisconnect,
            (ClientState.SHIP_PLACEMENT, "ROOMS"): _onDispatchKeepState,
            # WAITING_FOR_OPPONENT
            (ClientState.WAITING_FOR_OPPONENT, "READY"): _onDispatchKeepState,
            (ClientState.WAITING_FOR_OPPONENT, "START"): _onStart,
            (ClientState.WAITING_FOR_OPPONENT, "DISCONNECT"): _onDisconnect,
            (ClientState.WAITING_FOR_OPPONENT, "ROOMS"): _onDispatchKeepState,
            # PLAYING
            (ClientState.PLAYING, "OPPONENT"): _onDispatchKeepState,
            (ClientState.PLAYING, "TURN"): _onDispatchKeepState,
            (ClientState.PLAYING, "UPDATE"): _onDispatchKeepState,
            (ClientState.PLAYING, "DEMOSHIPS"): _onDispatchKeepState,
            (ClientState.PLAYING, "COOLDOWNS"): _onDispatchKeepState,
            (ClientState.PLAYING, "GAME"): _onDispatchKeepState,
            (ClientState.PLAYING, "OK"): _onRoomActionOk,
            (ClientState.PLAYING, "OVER"): _onOver,
            (ClientState.PLAYING, "DISCONNECT"): _onDisconnect,
            (ClientState.PLAYING, "ROOMS"): _onDispatchKeepState,
        }

"""The registered handlers for the messages in different states"""

def _onDispatchKeepState(smc: ServerMessageController, rawLine: str) -> ClientState:
    smc.clientController.dispatchMessage(rawLine)
    return smc.state


def _onIgnoreKeepState(smc: ServerMessageController, _rawLine: str) -> ClientState:
    return smc.state


def _onWelcome(smc: ServerMessageController, rawLine: str) -> ClientState:
    smc.clientController.dispatchMessage(rawLine)
    return ClientState.AWAIT_NICK


def _onRecover(smc: ServerMessageController, rawLine: str) -> ClientState:
    smc.clientController.dispatchMessage(rawLine)
    return ClientState.PLAYING


def _onNickOk(smc: ServerMessageController, rawLine: str) -> ClientState:
    smc.clientController.dispatchMessage(rawLine)
    return ClientState.LOBBY


def _onLobbyOk(smc: ServerMessageController, rawLine: str) -> ClientState:
    isRoomCreation = smc.clientController.isRoomCreationPending()
    smc.clientController.dispatchMessage(rawLine)
    if isRoomCreation:
        return ClientState.GAME_SETUP
    if smc.clientController.room is not None:
        return ClientState.WAITING_FOR_SETUP
    return ClientState.LOBBY


def _onRoomActionOk(smc: ServerMessageController, rawLine: str) -> ClientState:
    isRoomLeave = smc.clientController.isRoomLeavePending()
    smc.clientController.dispatchMessage(rawLine)
    if isRoomLeave:
        return ClientState.LOBBY
    return smc.state


def _onLobbyStatus(smc: ServerMessageController, rawLine: str) -> ClientState:
    smc.clientController.dispatchMessage(rawLine)
    if smc.state == ClientState.LOBBY:
        return ClientState.GAME_SETUP
    if smc.state in (ClientState.GAME_SETUP, ClientState.WAITING_FOR_SETUP):
        return ClientState.SHIP_PLACEMENT
    return smc.state


def _onSetupLobby(smc: ServerMessageController, rawLine: str) -> ClientState:
    smc.clientController.dispatchMessage(rawLine)
    return ClientState.SHIP_PLACEMENT


def _onPlacementOk(smc: ServerMessageController, rawLine: str) -> ClientState:
    smc.clientController.dispatchMessage(rawLine)
    return ClientState.WAITING_FOR_OPPONENT


def _onStart(smc: ServerMessageController, rawLine: str) -> ClientState:
    smc.clientController.dispatchMessage(rawLine)
    return ClientState.PLAYING


def _onOver(smc: ServerMessageController, rawLine: str) -> ClientState:
    smc.clientController.dispatchMessage(rawLine)
    return ClientState.GAME_SETUP


def _onDisconnect(smc: ServerMessageController, rawLine: str) -> ClientState:
    smc.clientController.dispatchMessage(rawLine)
    if (
        smc.state == ClientState.PLAYING
        and smc.clientController.isAwaitingOpponentReconnect()
    ):
        return ClientState.PLAYING
    return ClientState.LOBBY