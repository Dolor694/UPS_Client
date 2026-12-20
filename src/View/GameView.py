from dataclasses import dataclass
from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QButtonGroup, QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from Controller.GameBoard import GameBoard
from View.Assets.ColorPalette import ColorConvertor, ColorPalette
from View.BoardWidget import BoardWidget


@dataclass
class ShotItem:
    weaponId: str
    label: str
    defaultCooldown: int = 0


class _WeaponSlotWidget(QWidget):
    button: QPushButton
    cooldownLabel: QLabel
    weaponId: str

    def __init__(self, shot: ShotItem, parent: Optional[QWidget] = None) -> None:
        """
        Creates a single shot selector.

        :param shot: The shot definition with id, label, and cooldown.
        :param parent: Optional parent QWidget.
        """
        super().__init__(parent)
        self.weaponId = shot.weaponId
        self.setObjectName("ShotSlot")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.button = QPushButton(shot.label, self)
        self.button.setObjectName("WeaponButton")
        self.button.setCheckable(True)
        self.button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.button.setMinimumWidth(135)

        self.cooldownLabel = QLabel("READY", self)
        self.cooldownLabel.setObjectName("CooldownLabel")
        self.cooldownLabel.setAlignment(Qt.AlignmentFlag.AlignCenter)

        layout.addWidget(self.button)
        layout.addWidget(self.cooldownLabel)


    def setCooldown(self, remainingTurns: int) -> None:
        """
        Updates The cooldown and the option to select the shot.

        :param remainingTurns: Number of turns until shot is ready.
        """
        clampedTurns = max(0, remainingTurns)
        onCooldown = clampedTurns > 0

        self.button.setEnabled(not onCooldown)
        if onCooldown:
            self.button.setChecked(False)
            unitWord = "turn" if clampedTurns == 1 else "turns"
            self.cooldownLabel.setText(f"CD: {clampedTurns} {unitWord}")
            self.cooldownLabel.setProperty("onCooldown", True)
        else:
            self.cooldownLabel.setText("READY")
            self.cooldownLabel.setProperty("onCooldown", False)

        style = self.cooldownLabel.style()
        style.unpolish(self.cooldownLabel)
        style.polish(self.cooldownLabel)
        self.cooldownLabel.update()




class GameView(QWidget):
    attackRequested = Signal(int, int, str)
    resignRequested = Signal()

    _resignButton: QPushButton
    _opponentNameLabel: QLabel
    _localNameLabel: QLabel
    _ownBoardWidget: BoardWidget
    _enemyBoardWidget: BoardWidget
    _turnStatusLabel: QLabel
    _weaponGroup: QButtonGroup
    _weaponSlots: dict[str, _WeaponSlotWidget]
    _shotItems: list[ShotItem]
    _selectedWeaponId: str

    def __init__(self, boardSize: int = 10, weapons: Optional[list[ShotItem]] = None, parent: Optional[QWidget] = None) -> None:
        """
        Constructs the main game screen.

        :param boardSize: Square dimension of game boards.
        :param weapons: Optional list of shots.
        :param parent: Optional parent QWidget.
        """
        super().__init__(parent)
        self._shotItems = (
            weapons
            if weapons is not None
            else [
                ShotItem(weaponId="std", label="Standard Shot"),
                ShotItem(weaponId="radar_3x3", label="Radar"),
                ShotItem(weaponId="shot_3x3", label="Area 3x3"),
                ShotItem(weaponId="line", label="Horizontal shot"),
                ShotItem(weaponId="column", label="Vertical shot")
            ]
        )
        self._weaponSlots = {}
        self._selectedWeaponId = self._shotItems[0].weaponId if self._shotItems else "standard"

        self._buildLayout(boardSize=boardSize)
        self._applyStyles()
        self._connectSignals()
        self._initializeWeapons()
        self.setLocalTurn(False)


    def setPlayerNames(self, localName: str, opponentName: str) -> None:
        """
        Sets The name of the users above board.

        :param localName: Local player nickname.
        :param opponentName: Opponent nickname.
        """
        cleanLocal = localName.strip() if localName.strip() else "YOU"
        cleanOpponent = opponentName.strip() if opponentName.strip() else "OPPONENT"

        self._opponentNameLabel.setText(cleanOpponent)
        self._localNameLabel.setText(cleanLocal)


    def setBoards(
        self,
        ownBoard: GameBoard,
        enemyBoard: GameBoard,
        revealEnemyShips: bool = False,
    ) -> None:
        """
        Updates the models of the boards.

        :param ownBoard: GameBoard showing own fleet and opponent shots.
        :param enemyBoard: GameBoard showing the enemy board and the shots there.
        """

        self._ownBoardWidget.setBoard(ownBoard)
        self._enemyBoardWidget.setBoard(enemyBoard)
        self._enemyBoardWidget.setShowAllShips(revealEnemyShips)


    def setLocalTurn(self, isLocalTurn: bool) -> None:
        """
        Updates if it is the local players turn to shoot.

        :param isLocalTurn: True when local player can attack, False otherwise.
        """

        self._enemyBoardWidget.setLocalTurn(isLocalTurn)

        if isLocalTurn:
            self._turnStatusLabel.setText("YOUR TURN — Select weapon and click enemy board")
        else:
            self._turnStatusLabel.setText("OPPONENT TURN — Wait for the opponent")


    def setWeaponCooldown(self, weaponId: str, remainingTurns: int) -> None:
        """
        Sets remaining cooldown turns for a shot.

        :param weaponId: Id of the shot to update.
        :param remainingTurns: Remaining turns until ready.
        """
        slot = self._weaponSlots.get(weaponId)

        if slot is None:
            return

        wasSelected = slot.button.isChecked() or (self._selectedWeaponId == weaponId)
        slot.setCooldown(remainingTurns)

        if remainingTurns > 0 and wasSelected:
            self._selectFirstAvailableWeapon()


    def setAllCooldowns(self, cooldownsByWeaponId: dict[str, int]) -> None:
        """
        Updates cooldowns for all shots.

        :param cooldownsByWeaponId: Mapping of weaponId to remaining turns.
        """
        for weaponId, turns in cooldownsByWeaponId.items():
            self.setWeaponCooldown(weaponId=weaponId, remainingTurns=turns)

    def resetCooldowns(self) -> None:
        """
        Resets every weapon cooldown and makes all weapons selectable.
        """
        for weaponId in self._weaponSlots:
            self.setWeaponCooldown(weaponId=weaponId, remainingTurns=0)
        self._selectFirstAvailableWeapon()


    def setTurnStatus(self, message: str) -> None:
        """Sets the central turn/status label."""
        self._turnStatusLabel.setText(message)


    def setErrorMessage(self, message: str) -> None:
        """Sets the central turn/status label for an error or notice."""
        self._turnStatusLabel.setText(message)


    def getSelectedWeaponId(self) -> str:
        """
        Returns the currently active shot id.

        :returns: The active weapon id.
        """
        return self._selectedWeaponId


    def _buildLayout(self, boardSize: int) -> None:
        """
        Creates the page layout.

        :param boardSize: Square board size for the boards.
        """
        mainLayout = QVBoxLayout(self)
        mainLayout.setContentsMargins(24, 18, 24, 20)
        mainLayout.setSpacing(16)

        topBarLayout = QHBoxLayout()
        self._turnStatusLabel = QLabel("STANDING BY", self)
        self._turnStatusLabel.setObjectName("TurnStatusLabel")

        self._resignButton = QPushButton("Resign", self)
        self._resignButton.setObjectName("ResignButton")
        self._resignButton.setCursor(Qt.CursorShape.PointingHandCursor)

        topBarLayout.addWidget(self._turnStatusLabel, stretch=1)
        topBarLayout.addWidget(self._resignButton)

        boardsRowLayout = QHBoxLayout()
        boardsRowLayout.setSpacing(24)

        # Left side: my board
        leftColumnLayout = QVBoxLayout()
        leftColumnLayout.setSpacing(8)
        self._opponentNameLabel = QLabel("OPPONENT", self)
        self._opponentNameLabel.setObjectName("BoardOwnerLabel")
        self._opponentNameLabel.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self._ownBoardWidget = BoardWidget(boardSize=boardSize, showOwnFleet=True, isInteractive=False, parent=self)

        leftColumnLayout.addWidget(self._opponentNameLabel)
        leftColumnLayout.addWidget(self._ownBoardWidget, stretch=1)



        # Right side: opponents board
        rightColumnLayout = QVBoxLayout()
        rightColumnLayout.setSpacing(8)
        self._localNameLabel = QLabel("YOU", self)
        self._localNameLabel.setObjectName("BoardOwnerLabel")
        self._localNameLabel.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self._enemyBoardWidget = BoardWidget(boardSize=boardSize, showOwnFleet=False, isInteractive=True, parent=self)

        rightColumnLayout.addWidget(self._localNameLabel)
        rightColumnLayout.addWidget(self._enemyBoardWidget, stretch=1)

        boardsRowLayout.addLayout(leftColumnLayout, stretch=1)
        boardsRowLayout.addLayout(rightColumnLayout, stretch=1)

        # The shots (weapons)
        weaponsContainer = QFrame(self)
        weaponsContainer.setObjectName("WeaponsPanel")
        weaponsLayout = QHBoxLayout(weaponsContainer)
        weaponsLayout.setContentsMargins(16, 12, 16, 12)
        weaponsLayout.setSpacing(18)
        weaponsLayout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self._weaponGroup = QButtonGroup(self)
        self._weaponGroup.setExclusive(True)

        for item in self._shotItems:
            slot = _WeaponSlotWidget(shot=item, parent=weaponsContainer)
            self._weaponGroup.addButton(slot.button)
            weaponsLayout.addWidget(slot)
            self._weaponSlots[item.weaponId] = slot

        mainLayout.addLayout(topBarLayout)
        mainLayout.addLayout(boardsRowLayout, stretch=1)
        mainLayout.addWidget(weaponsContainer, alignment=Qt.AlignmentFlag.AlignHCenter)


    def _initializeWeapons(self) -> None:
        """
        Initializes the weapon picking buttons.
        """
        for item in self._shotItems:
            slot = self._weaponSlots.get(item.weaponId)

            if slot is not None:
                slot.setCooldown(item.defaultCooldown)

        self._selectFirstAvailableWeapon()


    def _selectFirstAvailableWeapon(self) -> None:
        """
        Selects the first weapon that is available.
        """
        for spec in self._shotItems:
            slot = self._weaponSlots.get(spec.weaponId)

            if slot is not None and slot.button.isEnabled():
                self._selectedWeaponId = spec.weaponId
                slot.button.setChecked(True)
                return


    def _applyStyles(self) -> None:
        """
        Applies the styling for the game page.
        """
        bgHex = ColorConvertor.colorToHex(ColorPalette.backgroundDark)
        borderHex = ColorConvertor.colorToHex(ColorPalette.gridLine)
        primaryHex = ColorConvertor.colorToHex(ColorPalette.shipPrimary)
        mineHex = ColorConvertor.colorToHex(ColorPalette.minePrimary)
        hitHex = ColorConvertor.colorToHex(ColorPalette.shipHit)

        self.setStyleSheet(
            f"""
            QWidget {{
                background-color: {bgHex};
                color: #E2E8F0;
                font-family: Consolas, monospace;
            }}
            QLabel#TurnStatusLabel {{
                color: {primaryHex};
                font-size: 14px;
                font-weight: bold;
            }}
            QPushButton#ResignButton {{
                background-color: rgba(255, 59, 92, 24);
                border: 1.5px solid {hitHex};
                border-radius: 6px;
                padding: 8px 18px;
                font-size: 13px;
                font-weight: bold;
                color: {hitHex};
            }}
            QPushButton#ResignButton:hover {{
                background-color: rgba(255, 59, 92, 55);
            }}
            QPushButton#ResignButton:pressed {{
                background-color: {hitHex};
                color: #0B1220;
            }}
            QLabel#BoardOwnerLabel {{
                color: #F8FAFC;
                font-size: 15px;
                font-weight: bold;
                padding: 4px 8px;
                border-bottom: 1.5px solid {borderHex};
            }}
            QFrame#WeaponsPanel {{
                background-color: #111C30;
                border: 1px solid {borderHex};
                border-radius: 10px;
            }}
            QPushButton#WeaponButton {{
                background-color: {bgHex};
                border: 1.5px solid {borderHex};
                border-radius: 6px;
                padding: 9px 14px;
                font-size: 12px;
                font-weight: bold;
                color: #CBD5E1;
            }}
            QPushButton#WeaponButton:hover:enabled {{
                border-color: {primaryHex};
                color: {primaryHex};
            }}
            QPushButton#WeaponButton:checked:enabled {{
                background-color: rgba(0, 229, 255, 32);
                border: 2px solid {primaryHex};
                color: {primaryHex};
            }}
            QPushButton#WeaponButton:disabled {{
                background-color: #1E293B;
                border: 1px solid #475569;
                color: #64748B;
            }}
            QLabel#CooldownLabel {{
                color: {primaryHex};
                font-size: 11px;
                font-weight: bold;
            }}
            QLabel#CooldownLabel[onCooldown="true"] {{
                color: {mineHex};
            }}
            """
        )


    def _connectSignals(self) -> None:
        """
        Connects The button and hot signals.
        """
        self._resignButton.clicked.connect(self.resignRequested.emit)
        self._enemyBoardWidget.tileClicked.connect(self._onEnemyTileClicked)

        for weaponId, slot in self._weaponSlots.items():
            slot.button.clicked.connect(self._makeWeaponClickHandler(weaponId=weaponId))


    def _makeWeaponClickHandler(self, weaponId: str):
        """
        Creates a click handler for a weapon button that updates the selected weapon.
        """

        def onWeaponClicked(_checked: bool = False) -> None:
            """
            Updates the selected weapon when a weapon button is clicked.
            """
            slot = self._weaponSlots.get(weaponId)
            if slot is None or not slot.button.isEnabled():
                return
            
            self._selectedWeaponId = weaponId
            slot.button.setChecked(True)

        return onWeaponClicked


    def _onEnemyTileClicked(self, rowIndex: int, colIndex: int) -> None:
        """
        Runs attackRequested with click on the enemy board.

        :param rowIndex: Target row on the board.
        :param colIndex: Target column on the board.
        """
        self.attackRequested.emit(rowIndex, colIndex, self._selectedWeaponId)