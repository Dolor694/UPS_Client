from enum import Enum
from typing import Optional

from Controller.GameContext import GameContext, GameSettings
from Controller.Player import Player
from Controller.Ship import Ship


class RoomPhase(Enum):
    WAITING_FOR_PLAYER = 0
    SETUP = 1
    PLACEMENT = 2
    PLAYING = 3
    WAITING_FOR_DISCONNECTED = 4
    FINISHED = 5


class Room:
    _roomId: int
    _ownerName: str
    _phase: RoomPhase
    _players: list[Optional[Player]]
    _shipsPlaced: list[bool]
    _opponentConnected: bool
    _reconnectTimeoutSeconds: int
    _gameContext: Optional[GameContext]

    def __init__(self, roomId: int, ownerName: str = "", phase: RoomPhase = RoomPhase.WAITING_FOR_PLAYER, playerCount: int = 1) -> None:
        """
        Constructs a room.

        :param roomId: Unique identifier of the room.
        :param ownerName: Nickname of the room owner.
        :param phase: Initial room phase.
        :param playerCount: Initial number of players in the room (0 to 2).
        """
        if roomId <= 0:
            raise ValueError("Room identifier must be positive")

        if playerCount < 0 or playerCount > 2:
            raise ValueError("Player count must be between 0 and 2")

        self._roomId = roomId
        self._ownerName = ownerName
        self._phase = phase
        self._players = [None, None]
        self._shipsPlaced = [False, False]
        self._opponentConnected = True
        self._reconnectTimeoutSeconds = 0
        self._gameContext = None

        for slotIndex in range(playerCount):
            self._players[slotIndex] = Player(name=ownerName if slotIndex == 0 else "")


    @property
    def roomId(self) -> int:
        """
        Gets the room identifier.

        :returns: Room identifier.
        """
        return self._roomId


    @property
    def ownerName(self) -> str:
        """
        Gets the nickname of the room owner.

        :returns: Owner nickname.
        """
        return self._ownerName


    @property
    def phase(self) -> RoomPhase:
        """
        Gets the current phase of the room.

        :returns: Current RoomPhase.
        """
        return self._phase


    @property
    def playerCount(self) -> int:
        """
        Gets the current number of players in the room.

        :returns: Number of connected players in the room (0 to 2).
        """
        count = 0
        for player in self._players:
            if player is not None:
                count += 1

        return count


    @property
    def isFull(self) -> bool:
        """
        Checks if the room already has two players.

        :returns: True if two players are present, False otherwise.
        """
        return self.playerCount >= 2


    @property
    def areAllShipsPlaced(self) -> bool:
        """
        Checks if both players have confirmed their ship placement.

        :returns: True if both players placed ships, False otherwise.
        """
        return self._shipsPlaced[0] and self._shipsPlaced[1]


    @property
    def isOpponentConnected(self) -> bool:
        """
        Checks whether the opponent is currently connected.

        :returns: True if opponent is connected, False otherwise.
        """
        return self._opponentConnected


    @property
    def reconnectTimeoutSeconds(self) -> int:
        """
        Gets the remaining reconnect timeout in seconds when opponent is offline.

        :returns: Timeout duration in seconds.
        """
        return self._reconnectTimeoutSeconds


    @property
    def gameContext(self) -> Optional[GameContext]:
        """
        Gets the active game context of the room if created.

        :returns: Active GameContext or None.
        """
        return self._gameContext


    def setOwnerName(self, ownerName: str) -> None:
        """
        Sets the nickname of the room owner.

        :param ownerName: Nickname of the room owner.
        """
        self._ownerName = ownerName


    def setPhase(self, phase: RoomPhase) -> None:
        """
        Sets the current phase of the room.

        :param phase: Target RoomPhase.
        """
        self._phase = phase


    def getPlayer(self, playerIndex: int) -> Optional[Player]:
        """
        Gets the player at the given slot index.

        :param playerIndex: Player slot index (0 or 1).
        :returns: The player or None if slot is empty.
        """
        self._validatePlayerIndex(playerIndex)
        return self._players[playerIndex]


    def setPlayer(self, playerIndex: int, player: Optional[Player]) -> None:
        """
        Sets or clears the player at the given slot index.

        :param playerIndex: Player slot index (0 or 1).
        :param player: Player instance or None.
        """
        self._validatePlayerIndex(playerIndex)
        self._players[playerIndex] = player


    def addPlayer(self, player: Player) -> int:
        """
        Adds a player into the first available slot in the room.

        :param player: Player instance to add.
        :returns: Slot index (0 or 1), or -1 if the room is full.
        """
        if self.isFull:
            return -1

        for slotIndex in range(2):
            if self._players[slotIndex] is not None:
                continue

            self._players[slotIndex] = player
            if not self._ownerName and slotIndex == 0:
                self._ownerName = player.name
            return slotIndex

        return -1


    def removePlayer(self, playerIndex: int) -> None:
        """
        Removes a player from the given slot index.

        :param playerIndex: Player slot index (0 or 1).
        """
        self._validatePlayerIndex(playerIndex)
        self._players[playerIndex] = None
        self._shipsPlaced[playerIndex] = False


    def initializeGame(
        self,
        firstPlayer: Player,
        secondPlayer: Player,
        isDemo: bool = False,
        localPlayerIndex: int = 0,
        settings: Optional[GameSettings] = None,
    ) -> GameContext:
        """
        Creates and stores a new GameContext for the room.

        :param firstPlayer: First player instance (index 0).
        :param secondPlayer: Second player instance (index 1).
        :param isDemo: True for demo mode, False for standard mode.
        :param localPlayerIndex: Local player index (0 or 1).
        :param settings: Optional custom game settings.
        :returns: Initialized GameContext instance.
        """
        effectiveSettings = settings if settings is not None else GameSettings()
        effectiveSettings.isDemo = isDemo

        self._players = [firstPlayer, secondPlayer]
        self._gameContext = GameContext(
            firstPlayer=firstPlayer,
            secondPlayer=secondPlayer,
            settings=effectiveSettings,
            localPlayerIndex=localPlayerIndex,
            currentTurnIndex=0
        )
        self._phase = RoomPhase.PLACEMENT
        return self._gameContext


    def attachRecoveredGameContext(self, gameContext: GameContext) -> None:
        """
        Attaches a GameContext after reconnection recovery.

        :param gameContext: The received GameContext.
        """
        self._gameContext = gameContext
        self._players = [gameContext.getPlayer(0), gameContext.getPlayer(1)]
        self._opponentConnected = True
        self._reconnectTimeoutSeconds = 0
        self._phase = RoomPhase.PLAYING


    def markShipsPlaced(self, playerIndex: int, ships: list[Ship], mineCoordinate: Optional[tuple[int, int]]) -> None:
        """
        Applies placed fleet and mine for a player and updates readiness state.

        :param playerIndex: Player slot index (0 or 1).
        :param ships: Placed ships.
        :param mineCoordinate: Optional mine coordinate.
        """
        self._validatePlayerIndex(playerIndex)
        if self._gameContext is not None:
            self._gameContext.placeFleet(playerIndex, ships, mineCoordinate)

        self._shipsPlaced[playerIndex] = True
        if self.areAllShipsPlaced:
            self._phase = RoomPhase.PLAYING


    def hasPlacedShips(self, playerIndex: int) -> bool:
        """
        Checks if the given player has already placed ships.

        :param playerIndex: Player slot index (0 or 1).
        :returns: True if ships are placed, False otherwise.
        """
        self._validatePlayerIndex(playerIndex)
        return self._shipsPlaced[playerIndex]


    def setOpponentDisconnected(self, timeoutSeconds: int) -> None:
        """
        Marks the opponent as disconnected while waiting for reconnect.

        :param timeoutSeconds: Reconnection timeout duration in seconds.
        """
        if timeoutSeconds < 0:
            raise ValueError("Timeout seconds cannot be negative")

        self._opponentConnected = False
        self._reconnectTimeoutSeconds = timeoutSeconds
        self._phase = RoomPhase.WAITING_FOR_DISCONNECTED


    def setOpponentReconnected(self) -> None:
        """
        Marks the opponent as back online during active gameplay.
        """
        self._opponentConnected = True
        self._reconnectTimeoutSeconds = 0
        if self._gameContext is not None:
            self._phase = RoomPhase.PLAYING


    def resetRoom(self) -> None:
        """
        Resets room match state after a finished game for a potential rematch.
        """
        self._gameContext = None
        self._shipsPlaced = [False, False]
        self._opponentConnected = True
        self._reconnectTimeoutSeconds = 0
        self._phase = RoomPhase.SETUP


    def _validatePlayerIndex(self, playerIndex: int) -> None:
        """
        Checks if the given player index is valid for a two players.

        :param playerIndex: Player slot index to check.
        """
        if playerIndex not in (0, 1):
            raise IndexError(f"Invalid player index: {playerIndex}")