from enum import Enum

class ShotType(Enum):
    SINGLE = 0
    AREA_3X3 = 1
    LINE_HORIZ = 2
    LINE_VERT = 3
    RADAR_3X3 = 4

class Cooldown:
    _cooldownMap : dict[ShotType, int]
    _maxCooldown : int

    def __init__(self, maxCooldown : int) -> None:
        """
        Constructs the cooldown class.

        :param maxCooldown: The maximal cooldown for the shot types.
        """
        if maxCooldown <= 0:
            raise ValueError("Maximal cooldown has to be bigger than zero")

        self._maxCooldown = maxCooldown
        self._cooldownMap = {
            ShotType.AREA_3X3 : 0,
            ShotType.LINE_HORIZ : 0,
            ShotType.LINE_VERT : 0,
            ShotType.RADAR_3X3 : 0,
        }


    @property
    def cooldownMap(self) -> dict[ShotType, int]:
        """
        Gets the cooldown dictionary.

        :returns: The dictionary of the cooldown values.
        """
        return dict(self._cooldownMap)


    def isShotAvailable(self, shotType : ShotType) -> bool:
        """
        Checks if a shot is available.

        :param shotType: The shot type to be checked.
        :returns: True if the shot is available, False otherwise.
        """
        if shotType == ShotType.SINGLE:
            return True

        return self._cooldownMap[shotType] <= 0


    def setAllToMaxCooldown(self) -> None:
        """
        Sets all cooldowns to the maximum.
        """
        for shotType in self._cooldownMap.keys():
            self._cooldownMap[shotType] = self._maxCooldown


    def setCooldown(self, shotType: ShotType, remainingTurns: int) -> None:
        """
        Sets the remaining cooldown for one special shot.

        :param shotType: The shot type to update.
        :param remainingTurns: Remaining turns until the shot is ready.
        """
        if remainingTurns < 0:
            raise ValueError("Cooldown cannot be negative")
        if shotType != ShotType.SINGLE:
            self._cooldownMap[shotType] = remainingTurns


    def decreaseCooldowns(self) -> None:
        """
        Decreases all cooldowns by one to the minimum of 0.
        """
        for shotType in self._cooldownMap.keys():
            self._cooldownMap[shotType] = max(0, self._cooldownMap[shotType] - 1)


    def useShot(self, shotType : ShotType) -> None:
        """
        Uses a shot.

        :param shotType: The type of the shot to be used.
        """
        if shotType == ShotType.SINGLE:
            return

        self._cooldownMap[shotType] = self._maxCooldown