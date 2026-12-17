import socket
from typing import TYPE_CHECKING, Callable, Optional

if TYPE_CHECKING:
    from Controller.ServerMessageController import ServerMessageController

_MessageLineCallback = Callable[[str], None]
_DisconnectCallback = Callable[[], None]


class NetworkClient:
    """
    Non-blocking TCP client managing receive/send line buffers and dispatching
    complete messages to a ServerMessageController.
    """

    _socket: Optional[socket.socket]
    _receiveBuffer: str
    _sendBuffer: str
    _isConnected: bool
    _serverMessageController: Optional["ServerMessageController"]
    _messageHandler: Optional[_MessageLineCallback]
    _disconnectHandler: Optional[_DisconnectCallback]
    _disconnectPending: bool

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
        self._disconnectPending = False

    def setServerMessageController(
        self,
        serverMessageController: Optional["ServerMessageController"],
    ) -> None:
        """
        Sets the ServerMessageController that receives complete protocol lines.

        :param serverMessageController: Target controller or None.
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

    @property
    def isConnected(self) -> bool:
        """
        Checks whether the socket is currently connected.

        :returns: True if connected, False otherwise.
        """
        return self._isConnected

    def connectToServer(self, hostAddress: str, portNumber: int) -> None:
        """
        Connects to the server over TCP and sets non-blocking mode.

        :param hostAddress: Server host or IP address.
        :param portNumber: Server TCP port number.
        :returns: None.
        """
        if not hostAddress:
            raise ValueError("Host address cannot be empty")

        if portNumber <= 0 or portNumber > 65535:
            raise ValueError("Port number must be between 1 and 65535")

        # Disconnect from the server before new connection
        if self._isConnected:
            self.disconnectFromServer(notify=False)

        # Create the socket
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

    def disconnectFromServer(
        self,
        notify: bool = True,
        preserveReceiveBuffer: bool = False,
    ) -> None:
        """
        Closes the socket connection and clears buffers.

        :param notify: Whether to notify the disconnect callback.
        :param preserveReceiveBuffer: Whether complete lines already read should still be processed.
        """
        wasConnected = self._isConnected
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

        if notify and wasConnected and self._disconnectHandler is not None:
            self._disconnectHandler()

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
        if not self._isConnected or self._socket is None:
            return []

        self._readAvailableBytes()

        messages = self._extractLines()

        # Dispatch each message waiting in the buffer to ServerMessageController
        for singleMessage in messages:
            print(singleMessage)
            self._dispatchLine(singleMessage)

        # Flush the buffer to send any responses produced during message handling
        self._flushSendBuffer()

        if self._disconnectPending:
            self._disconnectPending = False
            if self._disconnectHandler is not None:
                self._disconnectHandler()

        return messages

    def _dispatchLine(self, messageLine: str) -> None:
        """
        Dispatches a single complete line to ServerMessageController and optional handler.

        :param messageLine: Newline-stripped protocol line.
        """
        if self._serverMessageController is not None:
            self._serverMessageController.processMessage(messageLine)
            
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
                self.disconnectFromServer(notify=False, preserveReceiveBuffer=True)
                self._disconnectPending = True
                return

            if not chunk:
                self.disconnectFromServer(notify=False, preserveReceiveBuffer=True)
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
                self.disconnectFromServer()
                return

            if sentNow <= 0:
                break

            sentTotal += sentNow

        self._sendBuffer = rawBytes[sentTotal:].decode("utf-8", errors="replace")