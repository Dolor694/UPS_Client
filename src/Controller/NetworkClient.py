import socket
from typing import Callable, Optional


class NetworkClient:
    _socket: Optional[socket.socket]
    _receiveBuffer: str
    _sendBuffer: str
    _isConnected: bool
    _messageProcessor: Optional[object]
    _messageHandler: Optional[Callable[[str], None]]
    _disconnectHandler: Optional[Callable[[], None]]
    _disconnectPending: bool

    def __init__(self, messageProcessor: Optional[object] = None, messageHandler: Optional[Callable[[str], None]] = None) -> None:
        """
        Constructs a TCP network client with buffers for line reading.
        """
        self._socket = None
        self._receiveBuffer = ""
        self._sendBuffer = ""
        self._isConnected = False
        self._messageProcessor = messageProcessor
        self._messageHandler = messageHandler
        self._disconnectHandler = None
        self._disconnectPending = False


    def setMessageProcessor(self, messageProcessor: object) -> None:
        """Sets the object that receives complete protocol lines."""
        self._messageProcessor = messageProcessor


    def setMessageHandler(self, messageHandler: Optional[Callable[[str], None]]) -> None:
        """Sets a callback that receives complete protocol lines."""
        self._messageHandler = messageHandler


    def setDisconnectHandler(self, disconnectHandler: Optional[Callable[[], None]]) -> None:
        """Sets a callback invoked when an active socket connection is lost."""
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


    def disconnectFromServer(self, notify: bool = True, preserveReceiveBuffer: bool = False) -> None:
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
        Reads available data and returns all waiting messages split with newline.

        :returns: List of accepted messages without trailing newline characters.
        """
        if not self._isConnected or self._socket is None:
            return []

        self._readAvailableBytes()

        messages = self._extractLines()

        # A handler takes precedence so a line is never dispatched twice.
        for singleMessage in messages:
            print(singleMessage)
            if self._messageHandler is not None:
                self._messageHandler(singleMessage)
            elif self._messageProcessor is not None:
                processMessage = getattr(self._messageProcessor, "processMessage", None)
                if callable(processMessage):
                    processMessage(singleMessage)

        # Flush the buffer to send the responses
        self._flushSendBuffer()
        if self._disconnectPending:
            self._disconnectPending = False
            if self._disconnectHandler is not None:
                self._disconnectHandler()
        return messages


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