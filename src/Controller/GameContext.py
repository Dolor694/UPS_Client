from dataclasses import dataclass, field
from typing import Optional

from Controller.Cooldown import Cooldown, ShotType
from Controller.GameBoard import GameBoard
from Controller.Player import Player
from Controller.Ship import Ship


@dataclass
class GameSettings:
    boardSize : int = 10
    shipCount : int = 5
    countsOfSizes : dict[int, int] = field(default_factory=lambda : {5: 1, 4: 1, 3: 2, 2: 1})
    maxCooldown : int = 5
    isDemo : bool = False


class GameContext:
    _settings: GameSettings
    _players: tuple[Player, Player]
    _boards: tuple[GameBoard, GameBoard]
    _cooldowns: tuple[Cooldown, Cooldown]
    _currentTurnIndex: int
    _localPlayerIndex: int

    def __init__(
        self,
        firstPlayer: Player,
        secondPlayer: Player,
        settings: Optional[GameSettings] = None,
        localPlayerIndex: int = 0,
        currentTurnIndex: int = 0,
    ) -> None:
        """
        Constructs the game context for two players.

        :param firstPlayer: First player instance (index 0).
        :param secondPlayer: Second player instance (index 1).
        :param settings: Optional game settings configuration.
        :param localPlayerIndex: Index of the local client player (0 or 1).
        :param currentTurnIndex: Index of the player whose turn is active (0 or 1).
        """
        if localPlayerIndex not in (0, 1):
            raise ValueError("Local player index must be 0 or 1")

        if currentTurnIndex not in (0, 1):
            raise ValueError("Current turn index must be 0 or 1")

        self._settings = settings if settings is not None else GameSettings()
        self._players = (firstPlayer, secondPlayer)
        self._boards = (
            GameBoard.createForPlacement(boardSize=self._settings.boardSize, isOwnBoard=(localPlayerIndex == 0)),
            GameBoard.createForPlacement(boardSize=self._settings.boardSize, isOwnBoard=(localPlayerIndex == 1))
        )
        self._cooldowns = (
            Cooldown(maxCooldown=self._settings.maxCooldown),
            Cooldown(maxCooldown=self._settings.maxCooldown),
        )
        self._localPlayerIndex = localPlayerIndex
        self._currentTurnIndex = currentTurnIndex


    @property
    def settings(self) -> GameSettings:
        """
        Gets a copy of the current game settings.

        :returns: The copy of GameSettings.
        """
        return GameSettings(
            boardSize=self._settings.boardSize,
            shipCount=self._settings.shipCount,
            countsOfSizes=dict(self._settings.countsOfSizes),
            maxCooldown=self._settings.maxCooldown,
            isDemo=self._settings.isDemo,
        )


    @property
    def isDemo(self) -> bool:
        """
        Checks if the game is running in demo mode.

        :returns: True if demo mode is active, False otherwise.
        """
        return self._settings.isDemo


    @property
    def currentTurnIndex(self) -> int:
        """
        Gets the index of the player whose turn is currently active.

        :returns: The active player index (0 or 1).
        """
        return self._currentTurnIndex


    @property
    def localPlayerIndex(self) -> int:
        """
        Gets the index of the local player.

        :returns: The local player index (0 or 1).
        """
        return self._localPlayerIndex


    @property
    def isLocalPlayerTurn(self) -> bool:
        """
        Checks if it is currently the local player's turn.

        :returns: True if local player is on turn, False otherwise.
        """
        return self._currentTurnIndex == self._localPlayerIndex


    def setDemo(self, isDemo: bool) -> None:
        """
        Sets the demo mode flag in game settings.

        :param isDemo: True to enable demo mode, False for standard mode.
        """
        self._settings.isDemo = isDemo


    def setLocalPlayerIndex(self, playerIndex: int) -> None:
        """
        Sets which player index represents the local client.

        :param playerIndex: Player index (0 or 1).
        """
        if playerIndex not in (0, 1):
            raise ValueError("Player index must be 0 or 1")

        self._localPlayerIndex = playerIndex


    def setTurn(self, playerIndex: int) -> None:
        """
        Sets the active turn to the given player index.

        :param playerIndex: Player index whose turn should be active (0 or 1).
        """
        if playerIndex not in (0, 1):
            raise ValueError("Player index must be 0 or 1")

        self._currentTurnIndex = playerIndex


    def getPlayer(self, playerIndex: int) -> Player:
        """
        Gets the player at the specified index.

        :param playerIndex: Player index (0 or 1).
        :returns: The player on the index.
        """
        self._validatePlayerIndex(playerIndex)
        return self._players[playerIndex]


    def getLocalPlayer(self) -> Player:
        """
        Gets the local player.

        :returns: Local Player.
        """
        return self._players[self._localPlayerIndex]


    def getOpponentPlayer(self) -> Player:
        """
        Gets the opponent player.

        :returns: Opponent Player.
        """
        opponentIndex = self._localPlayerIndex ^ 1
        return self._players[opponentIndex]


    def getBoard(self, playerIndex: int) -> GameBoard:
        """
        Gets the game board belonging to the specified player index.

        :param playerIndex: Player index (0 or 1).
        :returns: The game board.
        """
        self._validatePlayerIndex(playerIndex)
        return self._boards[playerIndex]


    def getLocalBoard(self) -> GameBoard:
        """
        Gets the board of the local player.

        :returns: Local players game board.
        """
        return self._boards[self._localPlayerIndex]


    def getOpponentBoard(self) -> GameBoard:
        """
        Gets the board the opponent player.

        :returns: Opponent players game board.
        """
        opponentIndex = self._localPlayerIndex ^ 1
        return self._boards[opponentIndex]


    def getCooldowns(self, playerIndex: int) -> Cooldown:
        """
        Gets the cooldown tracker for the specified player.

        :param playerIndex: Player index (0 or 1).
        :returns: Cooldown instance.
        """
        self._validatePlayerIndex(playerIndex)
        return self._cooldowns[playerIndex]


    def getLocalCooldowns(self) -> Cooldown:
        """
        Gets the cooldown tracker for the local player.

        :returns: Local player's Cooldown instance.
        """
        return self._cooldowns[self._localPlayerIndex]


    def getPlayerOnTurn(self) -> Player:
        """
        Gets the player who is currently on turn.

        :returns: Active Player instance.
        """
        return self._players[self._currentTurnIndex]


    def setBoard(self, playerIndex: int, board: GameBoard) -> None:
        """
        Replaces the board for the specified player index.

        :param playerIndex: Player index (0 or 1).
        :param board: New GameBoard instance.
        """
        self._validatePlayerIndex(playerIndex)
        boardsList = list(self._boards)
        boardsList[playerIndex] = board
        self._boards = (boardsList[0], boardsList[1])


    def setCooldowns(self, playerIndex: int, cooldowns: Cooldown) -> None:
        """
        Replaces the cooldown tracker for the specified player index.

        :param playerIndex: Player index (0 or 1).
        :param cooldowns: New Cooldown instance.
        """
        self._validatePlayerIndex(playerIndex)
        cooldownsList = list(self._cooldowns)
        cooldownsList[playerIndex] = cooldowns
        self._cooldowns = (cooldownsList[0], cooldownsList[1])


    def placeFleet(self, playerIndex: int, ships: list[Ship], mineCoordinate: Optional[tuple[int, int]]) -> None:
        """
        Places ships and an optional mine onto a player's board.

        :param playerIndex: Player index (0 or 1).
        :param ships: Ships to place on the board.
        :param mineCoordinate: Optional mine coordinate.
        """
        self._validatePlayerIndex(playerIndex)
        board = self._boards[playerIndex]

        for ship in ships:
            board.placeShip(ship)

        if mineCoordinate is not None:
            board.placeMine(mineCoordinate)


    def applySpecialShotCooldown(self, playerIndex: int, shotType: ShotType) -> None:
        """
        Applies cooldown reset after a player uses a special shot.

        :param playerIndex: Player index who fired the shot (0 or 1).
        :param shotType: Shot type that was used.
        """
        self._validatePlayerIndex(playerIndex)
        self._cooldowns[playerIndex].useShot(shotType)


    def applyMineHit(self, playerIndex: int) -> None:
        """
        Sets all special shot cooldowns of the given player to maximum on mine hit.

        :param playerIndex: Player index who hit the mine (0 or 1).
        """
        self._validatePlayerIndex(playerIndex)
        self._cooldowns[playerIndex].setAllToMaxCooldown()


    def endTurn(self) -> None:
        """
        Switches the active turn and decreases cooldowns for the player now on turn.
        """
        self._currentTurnIndex ^= 1
        self._cooldowns[self._currentTurnIndex].decreaseCooldowns()


    def _validatePlayerIndex(self, playerIndex: int) -> None:
        """
        Validates that player index is 0 or 1.

        :param playerIndex: Player index to validate.
        """
        if playerIndex not in (0, 1):
            raise IndexError(f"Invalid player index: {playerIndex}")