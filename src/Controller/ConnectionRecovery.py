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
        self._clock = clock
        self.reset()

    @property
    def isRecovering(self) -> bool:
        return self._recoveryStartedAt is not None

    def reset(self) -> None:
        self._lastMessageAt = self._clock()
        self._pingSentAt = None
        self._recoveryStartedAt = None
        self._lastReconnectAttemptAt = None
        self._timedOut = False

    def messageReceived(self) -> None:
        self._lastMessageAt = self._clock()

    def pongReceived(self) -> None:
        self.messageReceived()
        if not self.isRecovering:
            self._pingSentAt = None

    def recoverySucceeded(self) -> None:
        self.reset()

    def connectionLost(self) -> None:
        if not self.isRecovering:
            self._startRecovery(self._clock())

    def poll(self, isConnected: bool, hasReconnectToken: bool) -> Optional[RecoveryAction]:
        now = self._clock()
        if self._timedOut:
            return None

        recoveryStartedAt = self._recoveryStartedAt
        if recoveryStartedAt is not None:
            if now - recoveryStartedAt >= self.RECOVERY_TIMEOUT_SECONDS:
                self._timedOut = True
                return RecoveryAction.CLOSE_CONNECTION
            if hasReconnectToken and (
                self._lastReconnectAttemptAt is None
                or now - self._lastReconnectAttemptAt >= self.RECONNECT_EVERY_SECONDS
            ):
                self._lastReconnectAttemptAt = now
                return RecoveryAction.RECONNECT
            return None

        if not isConnected:
            return None

        if self._pingSentAt is None:
            if now - self._lastMessageAt >= self.PING_AFTER_SECONDS:
                self._pingSentAt = now
                return RecoveryAction.SEND_PING
            return None

        if now - self._pingSentAt >= self.RECONNECT_EVERY_SECONDS:
            self._startRecovery(now)
            if hasReconnectToken:
                self._lastReconnectAttemptAt = now
                return RecoveryAction.RECONNECT
        return None

    def _startRecovery(self, now: float) -> None:
        self._recoveryStartedAt = now
        self._lastReconnectAttemptAt = None
