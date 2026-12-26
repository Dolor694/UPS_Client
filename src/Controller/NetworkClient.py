from __future__ import annotations

import socket
from typing import TYPE_CHECKING, Callable, Optional

from Controller.ConnectionRecovery import ConnectionRecovery, RecoveryAction

if TYPE_CHECKING:
    from Controller.ServerMessageController import ServerMessageController

_MessageLineCallback = Callable[[str], None]
_DisconnectCallback = Callable[[], None]
_ReconnectAttemptCallback = Callable[[], None]


class NetworkClient:
    """
    Non-blocking TCP client managing receive/send line buffers and dispatching
    complete messages to a ServerMessageController.
    """

    RECOVERY_TIMEOUT_SECONDS = ConnectionRecovery.RECOVERY_TIMEOUT_SECONDS

    _socket: Optional[socket.socket]
    _receiveBuffer: str
    _sendBuffer: str
    _isConnected: bool
    _serverMessageController: Optional["ServerMessageController"]
    _messageHandler: Optional[_MessageLineCallback]
    _disconnectHandler: Optional[_DisconnectCallback]
    _reconnectAttemptHandler: Optional[_ReconnectAttemptCallback]
    _disconnectPending: bool
    _serverAddress: Optional[str]
    _serverPort: Optional[int]
    _reconnectToken: str
    _recovery: ConnectionRecovery
    _recoveryTimeoutSeconds: Optional[float]


    def __init__(
        self,
        serverMessageController: Optional["ServerMessageController"] = None,
        messageHandler: Optional[_MessageLineCallback] = None,
        disconnectHandler: Optional[_DisconnectCallback] = None,
    ) -> None:
        """
        Constructs a TCP network client with buffers for line reading.

        :param serverMessageController: Controller that processes incoming protocol lines.
        :param messageHandler: Optional extra callback receiving complete protocol lines.
        :param disconnectHandler: Optional callback invoked when the connection drops.
        """
        self._socket = None
        self._receiveBuffer = ""
        self._sendBuffer = ""
        self._isConnected = False
        self._serverMessageController = serverMessageController
        self._messageHandler = messageHandler
        self._disconnectHandler = disconnectHandler
        self._reconnectAttemptHandler = None
        self._disconnectPending = False
        self._serverAddress = None
        self._serverPort = None
        self._reconnectToken = ""
        self._recovery = ConnectionRecovery()
        self._recoveryTimeoutSeconds = ConnectionRecovery.RECOVERY_TIMEOUT_SECONDS


    def setServerMessageController(self, serverMessageController: ServerMessageController) -> None:
        """
        Sets the ServerMessageController that receives complete protocol lines.

        :param serverMessageController: Target controller.
        """
        self._serverMessageController = serverMessageController


    def setMessageHandler(self, messageHandler: Optional[_MessageLineCallback]) -> None:
        """
        Sets an additional callback that receives complete protocol lines.

        :param messageHandler: Optional callback taking a single protocol line.
        """
        self._messageHandler = messageHandler


    def setDisconnectHandler(self, disconnectHandler: Optional[_DisconnectCallback]) -> None:
        """
        Sets a callback invoked when an active socket connection is lost.

        :param disconnectHandler: Optional callback invoked on connection loss.
        """
        self._disconnectHandler = disconnectHandler


    def setReconnectAttemptHandler(
        self,
        reconnectAttemptHandler: Optional[_ReconnectAttemptCallback],
    ) -> None:
        """
        Sets the callback that reopens the connection and sends RECONNECT.

        :param reconnectAttemptHandler: Callback for an automatic recovery attempt.
        """
        self._reconnectAttemptHandler = reconnectAttemptHandler


    def setReconnectToken(self, token: str) -> None:
        """
        Sets the token used to restore an interrupted game session.

        :param token: Server-issued reconnect token.
        """
        self._reconnectToken = token


    def setRecoveryTimeoutSeconds(self, timeoutSeconds: Optional[float]) -> None:
        """
        Sets the timeout for automatic connection recovery.

        :param timeoutSeconds: Timeout in seconds, or None to keep retrying.
        """
        self._recoveryTimeoutSeconds = timeoutSeconds


    def recoverySucceeded(self) -> None:
        """
        Clears the recovery state after the client has restored its session.
        """
        self._recovery.recoverySucceeded()


    @property
    def isConnected(self) -> bool:
        """
        Checks whether the socket is currently connected.

        :returns: True if connected, False otherwise.
        """
        return self._isConnected


    @property
    def isRecovering(self) -> bool:
        """
        Checks whether an automatic reconnection is in progress.
        """
        return self._recovery.isRecovering


    def connectToServer(self, hostAddress: str, portNumber: int) -> None:
        """
        Connects to the server over TCP and sets non-blocking mode.

        :param hostAddress: Server host or IP address.
        :param portNumber: Server TCP port number.
        :returns: None.
        """
        self.disconnectFromServer(notify=False)
        self._serverAddress = hostAddress
        self._serverPort = portNumber
        self._reconnectToken = ""
        self._openConnection(hostAddress, portNumber)
        self._recovery.reset()


    def reconnectToServer(self, messageLine: str) -> None:
        """
        Opens a fresh socket to the remembered server and sends a reconnect command.

        :param messageLine: Encoded RECONNECT command.
        """
        if self._serverAddress is None or self._serverPort is None:
            raise ConnectionError("Server address is not available for reconnection")

        self._closeSocket()
        self._openConnection(self._serverAddress, self._serverPort)
        self.sendMessage(messageLine)


    def _openConnection(self, hostAddress: str, portNumber: int) -> None:
        if not hostAddress:
            raise ValueError("Host address cannot be empty")

        if portNumber <= 0 or portNumber > 65535:
            raise ValueError("Port number must be between 1 and 65535")

        clientSocket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        clientSocket.settimeout(0.2)

        # Connect to the server
        try:
            clientSocket.connect((hostAddress, portNumber))
            clientSocket.setblocking(False)
        except OSError:
            clientSocket.close()
            self._isConnected = False
            raise

        self._socket = clientSocket
        self._receiveBuffer = ""
        self._sendBuffer = ""
        self._disconnectPending = False
        self._isConnected = True


    def disconnectFromServer(self, notify: bool = True, preserveReceiveBuffer: bool = False) -> None:
        """
        Closes the socket connection and clears buffers.

        :param notify: Whether to notify the disconnect callback.
        :param preserveReceiveBuffer: Whether complete lines already read should still be processed.
        """
        wasConnected = self._isConnected
        self._closeSocket(preserveReceiveBuffer=preserveReceiveBuffer)
        self._disconnectPending = False
        self._recovery.reset()

        if notify and wasConnected and self._disconnectHandler is not None:
            self._disconnectHandler()


    def _closeSocket(self, preserveReceiveBuffer: bool = False) -> None:
        self._isConnected = False
        if not preserveReceiveBuffer:
            self._receiveBuffer = ""
        self._sendBuffer = ""

        if self._socket is not None:
            try:
                self._socket.close()
            except OSError:
                pass
            self._socket = None


    def sendMessage(self, messageLine: str) -> None:
        """
        Queues and flushes a message to the socket.

        :param messageLine: The message to send.
        """
        if not self._isConnected or self._socket is None:
            raise ConnectionError("Client is not connected to server")

        if not messageLine:
            return

        formattedLine = messageLine if messageLine.endswith("\n") else f"{messageLine}\n"
        self._sendBuffer += formattedLine
        self._flushSendBuffer()


    def pollMessages(self) -> list[str]:
        """
        Reads available data, dispatches complete lines to ServerMessageController,
        and flushes pending outbound messages.

        :returns: List of accepted messages without trailing newline characters.
        """
        messages: list[str] = []
        if self._isConnected and self._socket is not None:
            self._readAvailableBytes()
            messages = self._extractLines()

        for singleMessage in messages:
            print(singleMessage)
            self._dispatchLine(singleMessage)

        if self._isConnected:
            self._flushSendBuffer()

        if self._disconnectPending:
            self._disconnectPending = False
            self._handleUnexpectedDisconnect()

        self._processRecoveryAction()

        return messages


    def _dispatchLine(self, messageLine: str) -> None:
        """
        Dispatches a single complete line to ServerMessageController and optional handler.

        :param messageLine: Newline-stripped protocol line.
        """
        self._recovery.messageReceived()
        messageType = messageLine.partition("|")[0].upper()
        if self._serverMessageController is not None:
            self._serverMessageController.processMessage(messageLine)

        if messageType == "PONG":
            self._recovery.pongReceived()
        elif messageType == "RECOVER":
            self._recovery.recoverySucceeded()

        if self._messageHandler is not None:
            self._messageHandler(messageLine)


    def _readAvailableBytes(self) -> None:
        """
        Reads all currently available bytes from the socket.
        """
        if self._socket is None:
            return

        while True:
            try:
                chunk = self._socket.recv(4096)
            except BlockingIOError:
                return
            except OSError:
                self._closeSocket(preserveReceiveBuffer=True)
                self._disconnectPending = True
                return

            if not chunk:
                self._closeSocket(preserveReceiveBuffer=True)
                self._disconnectPending = True
                return

            self._receiveBuffer += chunk.decode("utf-8", errors="replace")


    def _extractLines(self) -> list[str]:
        """
        Gets all complete message lines from the receive buffer.

        :returns: List of message strings.
        """
        lines: list[str] = []

        while True:
            newlineIndex = self._receiveBuffer.find("\n")
            if newlineIndex == -1:
                break

            line = self._receiveBuffer[:newlineIndex]
            self._receiveBuffer = self._receiveBuffer[newlineIndex + 1 :]

            if line.endswith("\r"):
                line = line[:-1]

            if line:
                lines.append(line)

        return lines


    def _flushSendBuffer(self) -> None:
        """
        Sends all queued messages waiting to be sent.
        """
        if not self._isConnected or self._socket is None or not self._sendBuffer:
            return

        rawBytes = self._sendBuffer.encode("utf-8")
        sentTotal = 0

        while sentTotal < len(rawBytes):
            try:
                sentNow = self._socket.send(rawBytes[sentTotal:])
            except BlockingIOError:
                break
            except OSError:
                self._closeSocket()
                self._handleUnexpectedDisconnect()
                return

            if sentNow <= 0:
                break

            sentTotal += sentNow

        self._sendBuffer = rawBytes[sentTotal:].decode("utf-8", errors="replace")


    def _handleUnexpectedDisconnect(self) -> None:
        if self._recovery.isRecovering:
            return
        if self._reconnectAttemptHandler is not None:
            self._recovery.connectionLost()
            if self._disconnectHandler is not None:
                self._disconnectHandler()
            return
        if self._disconnectHandler is not None:
            self._disconnectHandler()


    def _processRecoveryAction(self) -> None:
        wasRecovering = self._recovery.isRecovering
        action = self._recovery.handleRecovery(
            isConnected=self._isConnected,
            canReconnect=self._reconnectAttemptHandler is not None,
            recoveryTimeoutSeconds=self._recoveryTimeoutSeconds,
        )
        if not wasRecovering and self._recovery.isRecovering:
            if self._disconnectHandler is not None:
                self._disconnectHandler()

        if action == RecoveryAction.SEND_PING:
            if self._isConnected:
                self.sendMessage("PING")
        elif action == RecoveryAction.RECONNECT:
            if self._reconnectAttemptHandler is None:
                return
            try:
                self._reconnectAttemptHandler()
            except OSError:
                self._closeSocket()
        elif action == RecoveryAction.CLOSE_CONNECTION:
            self._closeSocket()
            self._recovery.reset()
            if self._disconnectHandler is not None:
                self._disconnectHandler()