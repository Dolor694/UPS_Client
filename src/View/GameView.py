from dataclasses import dataclass
from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QButtonGroup, QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from Controller.GameBoard import GameBoard
from View.Assets.ColorPalette import ColorConvertor, ColorPalette
from View.BoardWidget import BoardWidget


@dataclass
class WeaponSpec:
    weaponId: str
    label: str
    defaultCooldown: int = 0


class _WeaponSlotWidget(QWidget):
    button: QPushButton
    cooldownLabel: QLabel
    weaponId: str

    def __init__(self, spec: WeaponSpec, parent: Optional[QWidget] = None) -> None:
        """
        Creates a single weapon selector slot with a checkable button and cooldown text below it.

        :param spec: Weapon definition containing id, display label, and default cooldown.
        :param parent: Optional parent QWidget.
        :returns: None.
        """
        super().__init__(parent)
        self.weaponId = spec.weaponId
        self.setObjectName("WeaponSlot")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.button = QPushButton(spec.label, self)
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
        Updates enabled state, cooldown label, and styling based on remaining cooldown turns.

        :param remainingTurns: Number of turns remaining until weapon is ready (0 means ready).
        :returns: None.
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
    _weaponSpecs: list[WeaponSpec]
    _selectedWeaponId: str

    def __init__(
        self,
        boardSize: int = 10,
        weapons: Optional[list[WeaponSpec]] = None,
        parent: Optional[QWidget] = None,
    ) -> None:
        """
        Constructs the main battle screen with own and enemy boards, weapon selectors, and resign button.

        :param boardSize: Square dimension of both game boards.
        :param weapons: Optional list of weapon specs (defaults to standard shot, radar 3x3, and area shot).
        :param parent: Optional parent QWidget.
        :returns: None.
        """
        super().__init__(parent)
        self._weaponSpecs = (
            weapons
            if weapons is not None
            else [
                WeaponSpec(weaponId="standard", label="Standard Shot", defaultCooldown=0),
                WeaponSpec(weaponId="radar_3x3", label="Radar 3x3", defaultCooldown=2),
                WeaponSpec(weaponId="salvo", label="Area Shot", defaultCooldown=3),
            ]
        )
        self._weaponSlots = {}
        self._selectedWeaponId = self._weaponSpecs[0].weaponId if self._weaponSpecs else "standard"

        self._buildLayout(boardSize=boardSize)
        self._applyStyles()
        self._connectSignals()
        self._initializeWeapons()
        self.setLocalTurn(False)

    def setPlayerNames(self, localName: str, opponentName: str) -> None:
        """
        Sets opponent name above the left board and local player name above the right board.

        :param localName: Local player nickname (shown above right/enemy attack board).
        :param opponentName: Opponent nickname (shown above left/own board).
        :returns: None.
        """
        cleanLocal = localName.strip() if localName.strip() else "YOU"
        cleanOpponent = opponentName.strip() if opponentName.strip() else "OPPONENT"

        self._opponentNameLabel.setText(cleanOpponent)
        self._localNameLabel.setText(cleanLocal)

    def setBoards(self, ownBoard: GameBoard, enemyBoard: GameBoard) -> None:
        """
        Updates the models for the left (own) board and right (enemy) board.

        :param ownBoard: GameBoard showing own fleet and opponent shots.
        :param enemyBoard: GameBoard showing revealed/shot tiles on enemy waters.
        :returns: None.
        """

        self._ownBoardWidget.setBoard(ownBoard)
        self._enemyBoardWidget.setBoard(enemyBoard)

    def setLocalTurn(self, isLocalTurn: bool) -> None:
        """
        Updates whether it is the local player's turn to attack on the right board.

        :param isLocalTurn: True when local player can attack, False when waiting for opponent.
        :returns: None.
        """
        self._enemyBoardWidget.setLocalTurn(isLocalTurn)
        if isLocalTurn:
            self._turnStatusLabel.setText("YOUR TURN — Select weapon and click enemy board")
        else:
            self._turnStatusLabel.setText("OPPONENT TURN — Standing by")

    def setWeaponCooldown(self, weaponId: str, remainingTurns: int) -> None:
        """
        Sets remaining cooldown turns for a specific weapon; if currently selected, falls back to an available weapon.

        :param weaponId: Identifier of the weapon to update.
        :param remainingTurns: Remaining turns until ready (0 means ready).
        :returns: None.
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
        Updates cooldown counters for multiple weapons at once.

        :param cooldownsByWeaponId: Mapping of weaponId to remaining cooldown turns.
        :returns: None.
        """
        for weaponId, turns in cooldownsByWeaponId.items():
            self.setWeaponCooldown(weaponId=weaponId, remainingTurns=turns)

    def getSelectedWeaponId(self) -> str:
        """
        Returns the currently active weapon identifier.

        :returns: Active weapon ID string.
        """
        return self._selectedWeaponId

    def _buildLayout(self, boardSize: int) -> None:
        """
        Creates top bar with Resign button, dual central boards with labels, and bottom weapon selectors.

        :param boardSize: Square board size for both boards.
        :returns: None.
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

        # Left side: opponent name above, own board below (shows what opponent did)
        leftColumnLayout = QVBoxLayout()
        leftColumnLayout.setSpacing(8)
        self._opponentNameLabel = QLabel("OPPONENT", self)
        self._opponentNameLabel.setObjectName("BoardOwnerLabel")
        self._opponentNameLabel.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self._ownBoardWidget = BoardWidget(
            boardSize=boardSize,
            showOwnFleet=True,
            isInteractive=False,
            parent=self,
        )

        leftColumnLayout.addWidget(self._opponentNameLabel)
        leftColumnLayout.addWidget(self._ownBoardWidget, stretch=1)

        # Right side: own name above, enemy board below (we attack here)
        rightColumnLayout = QVBoxLayout()
        rightColumnLayout.setSpacing(8)
        self._localNameLabel = QLabel("YOU", self)
        self._localNameLabel.setObjectName("BoardOwnerLabel")
        self._localNameLabel.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self._enemyBoardWidget = BoardWidget(
            boardSize=boardSize,
            showOwnFleet=False,
            isInteractive=True,
            parent=self,
        )

        rightColumnLayout.addWidget(self._localNameLabel)
        rightColumnLayout.addWidget(self._enemyBoardWidget, stretch=1)

        boardsRowLayout.addLayout(leftColumnLayout, stretch=1)
        boardsRowLayout.addLayout(rightColumnLayout, stretch=1)

        weaponsContainer = QFrame(self)
        weaponsContainer.setObjectName("WeaponsPanel")
        weaponsLayout = QHBoxLayout(weaponsContainer)
        weaponsLayout.setContentsMargins(16, 12, 16, 12)
        weaponsLayout.setSpacing(18)
        weaponsLayout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self._weaponGroup = QButtonGroup(self)
        self._weaponGroup.setExclusive(True)

        for spec in self._weaponSpecs:
            slot = _WeaponSlotWidget(spec=spec, parent=weaponsContainer)
            self._weaponGroup.addButton(slot.button)
            weaponsLayout.addWidget(slot)
            self._weaponSlots[spec.weaponId] = slot

        mainLayout.addLayout(topBarLayout)
        mainLayout.addLayout(boardsRowLayout, stretch=1)
        mainLayout.addWidget(weaponsContainer, alignment=Qt.AlignmentFlag.AlignHCenter)

    def _initializeWeapons(self) -> None:
        """
        Applies initial cooldowns and selects the first available weapon.

        :returns: None.
        """
        for spec in self._weaponSpecs:
            slot = self._weaponSlots.get(spec.weaponId)
            if slot is not None:
                slot.setCooldown(spec.defaultCooldown)

        self._selectFirstAvailableWeapon()

    def _selectFirstAvailableWeapon(self) -> None:
        """
        Selects the first weapon that is not currently on cooldown.

        :returns: None.
        """
        for spec in self._weaponSpecs:
            slot = self._weaponSlots.get(spec.weaponId)
            if slot is not None and slot.button.isEnabled():
                self._selectedWeaponId = spec.weaponId
                slot.button.setChecked(True)
                return

    def _applyStyles(self) -> None:
        """
        Applies neon-minimalist styling, radio-like active states, disabled grey cooldowns, and red Resign button.

        :returns: None.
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
        Connects Resign button, enemy board clicks, and weapon radio buttons.

        :returns: None.
        """
        self._resignButton.clicked.connect(self.resignRequested.emit)
        self._enemyBoardWidget.tileClicked.connect(self._onEnemyTileClicked)

        for weaponId, slot in self._weaponSlots.items():
            slot.button.clicked.connect(
                self._makeWeaponClickHandler(weaponId=weaponId)
            )

    def _makeWeaponClickHandler(self, weaponId: str):
        def onWeaponClicked(_checked: bool = False) -> None:
            slot = self._weaponSlots.get(weaponId)
            if slot is None or not slot.button.isEnabled():
                return
            self._selectedWeaponId = weaponId
            slot.button.setChecked(True)

        return onWeaponClicked

    def _onEnemyTileClicked(self, rowIndex: int, colIndex: int) -> None:
        """
        Emits attackRequested with clicked coordinates and active weapon ID.

        :param rowIndex: Target row on enemy board.
        :param colIndex: Target column on enemy board.
        :returns: None.
        """
        self.attackRequested.emit(rowIndex, colIndex, self._selectedWeaponId)