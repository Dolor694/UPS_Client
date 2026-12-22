import time
from enum import Enum
from typing import Callable, Optional


class RecoveryAction(Enum):
    SEND_PING = "send_ping"
    RECONNECT = "reconnect"
    CLOSE_CONNECTION = "close_connection"


class ConnectionRecovery:
    PING_AFTER_SECONDS = 10.0
    RECONNECT_EVERY_SECONDS = 2.0
    RECOVERY_TIMEOUT_SECONDS = 30.0

    _clock: Callable[[], float]
    _lastMessageAt: float
    _pingSentAt: Optional[float]
    _recoveryStartedAt: Optional[float]
    _lastReconnectAttemptAt: Optional[float]
    _timedOut: bool

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        """
        Creates the class handeling the recovery after the connection has been lost.

        :param clock: The clock for the timing of disconnection and pinging.
        """
        self._clock = clock
        self.reset()

    @property
    def isRecovering(self) -> bool:
        """
        Checks if the client is trying to recover the game.

        :returns: True if the recovering is in process, False otherwise.
        """
        return self._recoveryStartedAt is not None

    def reset(self) -> None:
        """
        Resets the timers and properties for the reconnection.
        """
        self._lastMessageAt = self._clock()
        self._pingSentAt = None
        self._recoveryStartedAt = None
        self._lastReconnectAttemptAt = None
        self._timedOut = False

    def messageReceived(self) -> None:
        """
        Update the clock with the last message time.
        """
        self._lastMessageAt = self._clock()

    def pongReceived(self) -> None:
        """
        Updates the clock and pong state after pinging the server.
        """
        self.messageReceived()
        if not self.isRecovering:
            self._pingSentAt = None

    def recoverySucceeded(self) -> None:
        """
        Reset the state if the recovery succeeded.
        """
        self.reset()

    def connectionLost(self) -> None:
        """
        Updates the recovery start timer after the connectio has been lost.
        """
        if not self.isRecovering:
            self._startRecovery(self._clock())

    def handleRecovery(
        self,
        isConnected: bool,
        canReconnect: bool,
        recoveryTimeoutSeconds: Optional[float] = RECOVERY_TIMEOUT_SECONDS,
    ) -> Optional[RecoveryAction]:
        """
        Handles the recovery process.

        :param isConnected: Flag indicating if a player is connected.
        :param canReconnect: Flag indicating if an automatic reconnect handler is available.
        :param recoveryTimeoutSeconds: Optional timeout for the recovery process.
        :returns: The action that was taken for the reconnection.
        """
        now = self._clock()
        if self._timedOut:
            return None

        # Try to send the recovery message or close the connection.
        recoveryStartedAt = self._recoveryStartedAt
        if recoveryStartedAt is not None:
            if (
                recoveryTimeoutSeconds is not None
                and now - recoveryStartedAt >= recoveryTimeoutSeconds
            ):
                self._timedOut = True
                return RecoveryAction.CLOSE_CONNECTION
            if canReconnect and (
                self._lastReconnectAttemptAt is None
                or now - self._lastReconnectAttemptAt >= self.RECONNECT_EVERY_SECONDS
            ):
                self._lastReconnectAttemptAt = now
                return RecoveryAction.RECONNECT
            return None

        if not isConnected:
            return None

        # Send ping after PING_AFTER_SECONDS of no messages.
        if self._pingSentAt is None:
            if now - self._lastMessageAt >= self.PING_AFTER_SECONDS:
                self._pingSentAt = now
                return RecoveryAction.SEND_PING
            return None

        # Start the recovery if there was no response to the ping message.
        if now - self._pingSentAt >= self.RECONNECT_EVERY_SECONDS:
            self._startRecovery(now)
            if canReconnect:
                self._lastReconnectAttemptAt = now
                return RecoveryAction.RECONNECT
        return None

    def _startRecovery(self, now: float) -> None:
        """
        Starts the recovery process.

        :param now: The time the recovery should start.
        """
        self._recoveryStartedAt = now
        self._lastReconnectAttemptAt = None
