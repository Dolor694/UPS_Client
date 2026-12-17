# cspell:words COOLDOWNS keepalive

import time
from enum import Enum
from typing import Callable, Optional, cast

from Controller.MessageParser import MessageParser, ParsedMessage
from Controller.NetworkClient import NetworkClient


class ClientState(Enum):
    AWAIT_HELLO = "await_hello"
    AWAIT_NICK = "await_nick"
    LOBBY = "lobby"
    GAME_SETUP = "game_setup"
    WAITING_FOR_SETUP = "waiting_for_setup"
    SHIP_PLACEMENT = "ship_placement"
    WAITING_FOR_OPPONENT = "waiting_for_opponent"
    PLAYING = "playing"


class ServerMessageController:
    _network: NetworkClient
    _parser: MessageParser
    _messageHandler: Callable[[ParsedMessage], None]
    _errorHandler: Callable[[str], None]
    _disconnectHandler: Callable[[], None]
    _lastPongAt: Optional[float]

    _stateMessages: dict[ClientState, frozenset[str]] = {
        ClientState.AWAIT_HELLO: frozenset({"WELCOME", "RECOVER"}),
        ClientState.AWAIT_NICK: frozenset({"OK", "ROOMS"}),
        ClientState.LOBBY: frozenset({"ROOMS", "OK", "LOBBY", "OPPONENT"}),
        ClientState.GAME_SETUP: frozenset({"OK", "LOBBY", "OPPONENT", "DISCONNECT", "ROOMS"}),
        ClientState.WAITING_FOR_SETUP: frozenset({"OPPONENT", "LOBBY", "OK", "DISCONNECT", "ROOMS"}),
        ClientState.SHIP_PLACEMENT: frozenset({"OK", "READY", "START", "DISCONNECT", "ROOMS"}),
        ClientState.WAITING_FOR_OPPONENT: frozenset({"READY", "START", "DISCONNECT", "ROOMS"}),
        ClientState.PLAYING: frozenset({
            "TURN", "UPDATE", "COOLDOWNS", "GAME", "OVER", "DISCONNECT", "ROOMS"
        }),
    }

    def __init__(
        self,
        network: NetworkClient,
        parser: MessageParser,
        messageHandler: Callable[[ParsedMessage], None],
        errorHandler: Callable[[str], None],
        disconnectHandler: Callable[[], None],
        isRoomActionPending: Callable[[], bool],
        pongSender: Callable[[], None],
    ) -> None:
        """
        Constructs the state-driven server message dispatcher.

        :param network: Network client supplying polled protocol lines.
        :param parser: Parser for server protocol messages.
        :param messageHandler: Callback for state-approved non-global messages.
        :param errorHandler: Callback for errors shown in the active view.
        :param disconnectHandler: Callback for unexpected socket disconnects.
        :param isRoomActionPending: Checks whether a lobby room command is pending.
        :param pongSender: Sends a PONG response to the server.
        """
        self._network = network
        self._parser = parser
        self._messageHandler = messageHandler
        self._errorHandler = errorHandler
        self._disconnectHandler = disconnectHandler
        self._isRoomActionPending = isRoomActionPending
        self._pongSender = pongSender
        self.state = ClientState.AWAIT_HELLO
        self._lastPongAt = None
        self._network.setMessageHandler(self.processMessage)
        self._network.setDisconnectHandler(self._handleDisconnect)

    @property
    def lastPongAt(self) -> Optional[float]:
        """
        Gets the monotonic time of the most recent keepalive response.

        :returns: Timestamp, or None if no PONG has been received.
        """
        return self._lastPongAt

    def setState(self, state: ClientState) -> None:
        """
        Updates the active protocol state.

        :param state: The new client protocol state.
        """
        self.state = state

    def poll(self) -> list[str]:
        """
        Polls the network receive buffer for complete server messages.

        :returns: The complete protocol lines received during this poll.
        """
        return self._network.pollMessages()

    def processMessage(self, rawLine: str) -> None:
        """
        Parses and dispatches a server line according to the active state.

        :param rawLine: A complete server protocol line.
        """
        try:
            parsed: ParsedMessage = self._parser.parseMessage(rawLine)
            if parsed.messageType == "ERROR":
                code, detail = self._parseErrorPayload(parsed.payload)
                self._errorHandler(detail or code)
                return
            if parsed.messageType == "PONG":
                self._lastPongAt = time.monotonic()
                return
            if parsed.messageType == "PING":
                self._pongSender()
                return
            if parsed.messageType not in self._stateMessages[self.state]:
                return

            previousState = self.state
            roomActionPending = self._isRoomActionPending()
            self._messageHandler(parsed)
            self._updateState(previousState, parsed, roomActionPending)
        except (ValueError, KeyError, IndexError, TypeError, ConnectionError) as error:
            self._errorHandler(str(error))

    @staticmethod
    def _parseErrorPayload(payload: object) -> tuple[str, str]:
        """
        Narrows and validates the protocol ERROR payload.

        :param payload: Parsed payload from MessageParser.
        :returns: Tuple containing error code and error detail.
        """
        if not isinstance(payload, tuple):
            raise ValueError("Invalid ERROR payload")

        typedPayload = cast(tuple[object, ...], payload)
        if len(typedPayload) != 2:
            raise ValueError("Invalid ERROR payload")

        code, detail = typedPayload
        if not isinstance(code, str) or not isinstance(detail, str):
            raise ValueError("Invalid ERROR payload")

        return code, detail

    def _handleDisconnect(self) -> None:
        """Delegates an unexpected connection loss to the UI controller."""
        self._disconnectHandler()

    def _updateState(
        self,
        previousState: ClientState,
        message: ParsedMessage,
        roomActionPending: bool,
    ) -> None:
        """
        Applies state transitions after the message's effects are handled.

        :param previousState: State in which the message arrived.
        :param message: The parsed message.
        :param roomActionPending: Whether a room action was pending before handling.
        """
        messageType = message.messageType
        if messageType in ("DISCONNECT", "OVER"):
            self.state = ClientState.LOBBY
            return

        if previousState == ClientState.AWAIT_HELLO:
            if messageType == "WELCOME":
                self.state = ClientState.AWAIT_NICK
            elif messageType == "RECOVER":
                self.state = ClientState.PLAYING
        elif previousState == ClientState.AWAIT_NICK and messageType == "OK":
            self.state = ClientState.LOBBY
        elif previousState == ClientState.LOBBY:
            if messageType == "OK" and roomActionPending:
                self.state = ClientState.GAME_SETUP
            elif messageType == "LOBBY":
                self.state = (
                    ClientState.WAITING_FOR_SETUP
                    if message.payload == "WAITING"
                    else ClientState.GAME_SETUP
                )
        elif previousState in (ClientState.GAME_SETUP, ClientState.WAITING_FOR_SETUP):
            if messageType == "LOBBY":
                self.state = ClientState.SHIP_PLACEMENT
        elif previousState == ClientState.SHIP_PLACEMENT:
            if messageType == "OK":
                self.state = ClientState.WAITING_FOR_OPPONENT
            elif messageType == "START":
                self.state = ClientState.PLAYING
        elif previousState == ClientState.WAITING_FOR_OPPONENT and messageType == "START":
            self.state = ClientState.PLAYING
