from dataclasses import dataclass
from functools import singledispatchmethod
from typing import Callable, Optional

from Controller.Cooldown import ShotType
from Controller.GameBoard import GameBoard
from Controller.Ship import Ship
from Controller.Tile import TileState, TileType

"""BEGIN: Structs for the payloads of the messages"""


@dataclass(frozen=True)
class RoomData:
    roomIdentifier: int
    ownerName: str
    playerCount: int


@dataclass(frozen=True)
class ShotTileData:
    coordinate: tuple[int, int]
    resultCode: str


@dataclass(frozen=True)
class SunkShipData:
    startCoordinate: tuple[int, int]
    endCoordinate: tuple[int, int]


@dataclass(frozen=True)
class UpdateData:
    isOwnBoard: bool
    tileEvents: tuple[ShotTileData, ...]
    sunkShips: tuple[SunkShipData, ...]


@dataclass(frozen=True)
class RecoverData:
    ownBoard: GameBoard
    opponentBoard: GameBoard
    ownCooldowns: dict[ShotType, int]
    opponentCooldowns: dict[ShotType, int]
    isYourTurn: bool


@dataclass(frozen=True)
class ParsedMessage:
    messageType: str
    payload: object = None


@dataclass(frozen=True)
class NickCommand:
    nickname: str


@dataclass(frozen=True)
class ReconnectCommand:
    token: str


@dataclass(frozen=True)
class JoinRoomCommand:
    roomIdentifier: int


@dataclass(frozen=True)
class GamemodeCommand:
    isDemo: bool


@dataclass(frozen=True)
class ShipPlacementCommand:
    ships: tuple[Ship, ...]
    mineCoordinate: tuple[int, int]


@dataclass(frozen=True)
class ShotCommand:
    shotType: ShotType
    coordinate: tuple[int, int]


"""END: Structs for the payloads of the messages"""


class MessageParser:
    _shotTypeToProtocolMap: dict[ShotType, str] = {
        ShotType.SINGLE: "STD",
        ShotType.AREA_3X3: "AREA",
        ShotType.LINE_HORIZ: "HORIZ",
        ShotType.LINE_VERT: "VERT",
        ShotType.RADAR_3X3: "RADAR",
    }

    _protocolToShotTypeMap: dict[str, ShotType] = {
        "STD": ShotType.SINGLE,
        "AREA": ShotType.AREA_3X3,
        "HORIZ": ShotType.LINE_HORIZ,
        "VERT": ShotType.LINE_VERT,
        "RADAR": ShotType.RADAR_3X3,
    }

    _protocolBoardCodeMap: dict[int, tuple[TileType, TileState, bool]] = {
        0: (TileType.EMPTY, TileState.UNKNOWN, False),
        1: (TileType.EMPTY, TileState.UNKNOWN, False),
        2: (TileType.SHIP, TileState.UNKNOWN, False),
        3: (TileType.MINE, TileState.UNKNOWN, False),
        4: (TileType.EMPTY, TileState.REVEALED, False),
        5: (TileType.SHIP, TileState.REVEALED, False),
        6: (TileType.MINE, TileState.REVEALED, False),
        7: (TileType.EMPTY, TileState.SHOT, False),
        8: (TileType.SHIP, TileState.SHOT, True),
        9: (TileType.MINE, TileState.SHOT, False),
    }


    @staticmethod
    def _handleNoPayloadMessage(messageType: str, payloadText: Optional[str]) -> ParsedMessage:
        """
        Handles protocol messages that has no data.

        :param messageType: Protocol message type name.
        :param payloadText: Optional payload string after the pipe separator.
        :returns: The parsed message.
        """
        if payloadText is not None:
            raise ValueError(f"Unexpected payload for {messageType}")

        return ParsedMessage(messageType=messageType, payload=None)


    @staticmethod
    def _handleWelcomeMessage(messageType: str, payloadText: Optional[str]) -> ParsedMessage:
        """
        Handles WELCOME message containing the reconnection token.

        :param messageType: Protocol message type name.
        :param payloadText: Reconnection token string.
        :returns: ParsedMessage with token payload.
        """
        if not payloadText:
            raise ValueError("Missing token in WELCOME message")

        return ParsedMessage(messageType=messageType, payload=payloadText)


    @staticmethod
    def _handleErrorMessage(messageType: str, payloadText: Optional[str]) -> ParsedMessage:
        """
        Handles ERROR message and extracts error code and detail.

        :param messageType: Protocol message type name.
        :param payloadText: Error payload string.
        :returns: ParsedMessage with (errorCode, errorDetail) tuple.
        """
        return ParsedMessage(messageType=messageType, payload=MessageParser._parseErrorPayload(payloadText))


    @staticmethod
    def _handleRoomsMessage(messageType: str, payloadText: Optional[str]) -> ParsedMessage:
        """
        Handles ROOMS message with available rooms.

        :param messageType: Protocol message type name.
        :param payloadText: The separated room list payload.
        :returns: ParsedMessage with list of RoomData.
        """
        return ParsedMessage(messageType=messageType, payload=MessageParser._parseRoomsPayload(payloadText))


    @staticmethod
    def _handleLobbyMessage(messageType: str, payloadText: Optional[str]) -> ParsedMessage:
        """
        Handles LOBBY status message.

        :param messageType: Protocol message type name.
        :param payloadText: The lobby state.
        :returns: ParsedMessage with lobby status string.
        """
        if payloadText not in ("WAITING", "READY"):
            raise ValueError(f"Invalid LOBBY status: {payloadText}")

        return ParsedMessage(messageType=messageType, payload=payloadText)


    @staticmethod
    def _handleOpponentMessage(messageType: str, payloadText: Optional[str]) -> ParsedMessage:
        """
        Handles OPPONENT message.

        :param messageType: Protocol message type name.
        :param payloadText: The opponent payload.
        :returns: The parsed message.
        """
        return ParsedMessage(messageType=messageType, payload=MessageParser._parseOpponentPayload(payloadText))


    @staticmethod
    def _handleStartMessage(messageType: str, payloadText: Optional[str]) -> ParsedMessage:
        """
        Handles START message indicating if the local player starts.

        :param messageType: Protocol message type name.
        :param payloadText: '0' or '1'.
        :returns: ParsedMessage with starting flag.
        """
        if payloadText not in ("0", "1"):
            raise ValueError(f"Invalid START value: {payloadText}")

        return ParsedMessage(messageType=messageType, payload=(payloadText == "1"))


    @staticmethod
    def _handleTurnMessage(messageType: str, payloadText: Optional[str]) -> ParsedMessage:
        """
        Handles TURN message.

        :param messageType: Protocol message type name.
        :param payloadText: Turn indicator.
        :returns: ParsedMessage with the turn indicator.
        """
        if payloadText not in ("YOUR_TURN", "YOUR TURN", "WAIT"):
            raise ValueError(f"Invalid TURN value: {payloadText}")

        return ParsedMessage(messageType=messageType, payload=(payloadText in ("YOUR_TURN", "YOUR TURN")))


    @staticmethod
    def _handleUpdateMessage(messageType: str, payloadText: Optional[str]) -> ParsedMessage:
        """
        Handles UPDATE message containing shot results and sunk ships.

        :param messageType: Protocol message type name.
        :param payloadText: Raw update payload string.
        :returns: ParsedMessage with UpdateData payload.
        """
        return ParsedMessage(messageType=messageType, payload=MessageParser._parseUpdatePayload(payloadText))


    @staticmethod
    def _handleCooldownsMessage(messageType: str, payloadText: Optional[str]) -> ParsedMessage:
        """
        Handles COOLDOWNS message.

        :param messageType: Protocol message type name.
        :param payloadText: Raw cooldowns payload string.
        :returns: ParsedMessage with ShotType to remaining turns map.
        """
        return ParsedMessage(messageType=messageType, payload=MessageParser._parseCooldownsPayload(payloadText))


    @staticmethod
    def _handleOverMessage(messageType: str, payloadText: Optional[str]) -> ParsedMessage:
        """
        Handles OVER message indicating match outcome.

        :param messageType: Protocol message type name.
        :param payloadText: The outcome string.
        :returns: ParsedMessage with the outcome string.
        """
        if payloadText not in ("WIN", "LOSE"):
            raise ValueError(f"Invalid OVER outcome: {payloadText}")

        return ParsedMessage(messageType=messageType, payload=payloadText)


    @staticmethod
    def _handleDisconnectMessage(messageType: str, payloadText: Optional[str]) -> ParsedMessage:
        """
        Handles DISCONNECT message for opponent timeout.

        :param messageType: Protocol message type name.
        :param payloadText: The disconnect payload string.
        :returns: The parsed message.
        """
        return ParsedMessage(messageType=messageType, payload=MessageParser._parseDisconnectPayload(payloadText))


    @staticmethod
    def _handleRecoverMessage(messageType: str, payloadText: Optional[str]) -> ParsedMessage:
        """
        Handles RECOVER message restoring the game.

        :param messageType: Protocol message type name.
        :param payloadText: The recovery payload string.
        :returns: ParsedMessage with the RecoverData.
        """
        return ParsedMessage(messageType=messageType, payload=MessageParser._parseRecoverPayload(payloadText))

    @staticmethod
    def _handleGameMessage(messageType: str, payloadText: Optional[str]) -> ParsedMessage:
        """
        Handles GAME as a full board synchronization payload.
        """
        return ParsedMessage(messageType=messageType, payload=MessageParser._parseRecoverPayload(payloadText))

    @staticmethod
    def _handleDemoShipsMessage(messageType: str, payloadText: Optional[str]) -> ParsedMessage:
        """
        Handles DEMOSHIPS as a full opponent-board payload.
        """
        if not payloadText:
            raise ValueError("Missing DEMOSHIPS payload")

        board = MessageParser._decodeBoard(payloadText, isOwnBoard=False)
        return ParsedMessage(messageType=messageType, payload=board)

    # The map has to be created after the definition of the handle functions
    _messageHandlerMap: dict[str, Callable[[str, Optional[str]], ParsedMessage]] = {
        "OK": _handleNoPayloadMessage,
        "READY": _handleNoPayloadMessage,
        "PONG": _handleNoPayloadMessage,
        "PING": _handleNoPayloadMessage,
        "WELCOME": _handleWelcomeMessage,
        "ERROR": _handleErrorMessage,
        "ROOMS": _handleRoomsMessage,
        "LOBBY": _handleLobbyMessage,
        "OPPONENT": _handleOpponentMessage,
        "START": _handleStartMessage,
        "TURN": _handleTurnMessage,
        "UPDATE": _handleUpdateMessage,
        "COOLDOWNS": _handleCooldownsMessage,
        "OVER": _handleOverMessage,
        "DISCONNECT": _handleDisconnectMessage,
        "RECOVER": _handleRecoverMessage,
        "GAME": _handleGameMessage,
        "DEMOSHIPS": _handleDemoShipsMessage,
    }


    def __init__(self) -> None:
        """
        Constructs a stateless protocol parser and encoder.

        :returns: None.
        """
        pass


    def parseMessage(self, rawLine: str) -> ParsedMessage:
        """
        Parses a single protocol message from the server.

        :param rawLine: The message line ended with \n.
        :returns: ParsedMessage containing messageType and decoded payload.
        """
        cleanedLine = rawLine.rstrip("\r\n")
        if not cleanedLine:
            raise ValueError("Empty protocol message")

        messageType, payloadText = self._splitTypeAndPayload(cleanedLine)
        handler = self._messageHandlerMap.get(messageType)
        if handler is None:
            raise ValueError(f"Unknown message type from server: {messageType}")

        return handler(messageType, payloadText)


    def parseCoordinate(self, coordinateText: str, boardSize: int = 10) -> tuple[int, int]:
        """
        Parses a board coordinate such as A1 or J10 into zero-based (row, column).

        :param coordinateText: Coordinate string in letter-number format.
        :returns: Tuple of (rowIndex, columnIndex).
        """
        normalized = coordinateText.strip().upper()
        if len(normalized) < 2 or len(normalized) > 3:
            raise ValueError(f"Invalid coordinate format: {coordinateText}")

        rowCharacter = normalized[0]
        columnPart = normalized[1:]

        if not ("A" <= rowCharacter <= "Z") or not columnPart.isdigit():
            raise ValueError(f"Invalid coordinate characters: {coordinateText}")

        rowIndex = ord(rowCharacter) - ord("A")
        columnIndex = int(columnPart) - 1

        if rowIndex < 0 or rowIndex >= boardSize:
            raise ValueError(f"Row index out of range: {coordinateText}")

        if columnIndex < 0 or columnIndex >= boardSize:
            raise ValueError(f"Column index out of range: {coordinateText}")

        return (rowIndex, columnIndex)


    @singledispatchmethod
    def toString(self, value: object) -> str:
        """
        Encodes an object or command into a protocol string.

        :param value: Value or command object to encode.
        :returns: The encoded protocol string.
        """
        raise TypeError(f"Unsupported value type for toString: {type(value).__name__}")


    @toString.register(tuple)
    def _(self, value: tuple[int, int], boardSize: int = 10) -> str:
        """
        Encodes a coordinate tuple into protocol format. (A1...J10)

        :param value: Tuple containing row and column indices. (00...99)
        :returns: Formatted board coordinate.
        """
        if len(value) != 2:
            raise ValueError("Coordinate tuple must have exactly two elements")

        rowIndex, columnIndex = value

        if rowIndex < 0 or rowIndex >= boardSize or columnIndex < 0 or columnIndex >= boardSize:
            raise ValueError(f"Coordinate out of bounds: {value}")

        rowCharacter = chr(ord("A") + rowIndex)

        return f"{rowCharacter}{columnIndex + 1}"


    @toString.register
    def _(self, value: ShotType) -> str:
        """
        Encodes a ShotType enum value into the protocol version.

        :param value: ShotType enum value.
        :returns: Protocol shot type string.
        """
        if value not in self._shotTypeToProtocolMap:
            raise ValueError(f"Unsupported shot type: {value}")

        return self._shotTypeToProtocolMap[value]


    @toString.register
    def _(self, value: NickCommand) -> str:
        """
        Encodes the NICK command message.

        :param value: The nick command.
        :returns: Formatted NICK protocol message.
        """
        if not value.nickname:
            raise ValueError("Nickname cannot be empty")

        return f"NICK|{value.nickname}"


    @toString.register
    def _(self, value: ReconnectCommand) -> str:
        """
        Encodes a RECONNECT command message.

        :param value: The reconnect command.
        :returns: Formatted RECONNECT protocol message.
        """
        if not value.token:
            raise ValueError("Reconnect token cannot be empty")

        return f"RECONNECT|{value.token}"


    @toString.register
    def _(self, value: JoinRoomCommand) -> str:
        """
        Encodes the JOIN command message.

        :param value: The join command.
        :returns: Formatted JOIN protocol message.
        """
        if value.roomIdentifier <= 0:
            raise ValueError("Room identifier must be positive")

        return f"JOIN|{value.roomIdentifier}"


    @toString.register
    def _(self, value: GamemodeCommand) -> str:
        """
        Encodes a GAMEMODE command message.

        :param value: The gamemode command.
        :returns: Formatted GAMEMODE protocol message.
        """
        modeName = "DEMO" if value.isDemo else "STD"

        return f"GAMEMODE|{modeName}"


    @toString.register
    def _(self, value: ShipPlacementCommand) -> str:
        """
        Encodes a SHIPS command message with ships and mine.

        :param value: The ship placement command.
        :returns: Formatted SHIPS protocol message.
        """
        if not value.ships:
            raise ValueError("At least one ship must be placed")

        encodedShips: list[str] = []
        for ship in value.ships:
            coordinates = ship.coordinates
            if not coordinates:
                raise ValueError("Ship has no coordinates")

            startString = self.toString(coordinates[0])
            endString = self.toString(coordinates[-1])
            encodedShips.append(f"{startString},{endString}")

        mineString = self.toString(value.mineCoordinate)
        shipsSection = ";".join(encodedShips)

        return f"SHIPS|{shipsSection}|MINE;{mineString}"


    @toString.register
    def _(self, value: ShotCommand) -> str:
        """
        Encodes a SHOOT command message.

        :param value: The shot command.
        :returns: Formatted SHOOT protocol message.
        """
        shotTypeString = self.toString(value.shotType)
        coordinateString = self.toString(value.coordinate)

        return f"SHOOT|{shotTypeString},{coordinateString}"


    def buildSimpleCommand(self, commandName: str) -> str:
        """
        Builds a command without parameters (HELLO, ROOMLIST, CREATE, PING, PONG, QUIT).

        :param commandName: Protocol command name.
        :returns: THe command string.
        """
        allowedCommands = {"HELLO", "ROOMLIST", "CREATE", "PING", "PONG", "QUIT"}
        uppercaseCommandName: str = commandName.upper()

        if uppercaseCommandName not in allowedCommands:
            raise ValueError(f"Unsupported simple command: {uppercaseCommandName}")

        return uppercaseCommandName


    @staticmethod
    def _splitTypeAndPayload(line: str) -> tuple[str, Optional[str]]:
        """
        Splits a protocol line into message type and payload.

        :param line: A protocol line.
        :returns: The split message type and the optional payload.
        """
        separatorIndex = line.find("|")
        if separatorIndex == -1:
            return (line, None)

        messageType = line[:separatorIndex]
        payload = line[separatorIndex + 1 :]
        if payload == "":
            return (messageType, None)

        return (messageType, payload)


    @staticmethod
    def _parseErrorPayload(payloadText: Optional[str]) -> tuple[str, str]:
        """
        Parses the ERROR payload.

        :param payloadText: The error message.
        :returns: A split message error code and detail.
        """
        if not payloadText:
            return ("UNKNOWN", "")

        parts = payloadText.split("|", 1)
        if len(parts) == 1:
            return ("UNKNOWN", parts[0])

        return (parts[0], parts[1])


    @staticmethod
    def _parseRoomsPayload(payloadText: Optional[str]) -> list[RoomData]:
        """
        Parses ROOMS payload containing id,owner and players.

        :param payloadText: The payload string with room info.
        :returns: List of room data.
        """
        if not payloadText:
            return []

        rooms: list[RoomData] = []
        rawEntries = payloadText.split(";")

        for entry in rawEntries:
            fields = entry.split(",")
            if len(fields) != 3:
                raise ValueError(f"Invalid room entry: {entry}")

            roomIdentifier = int(fields[0])
            ownerName = fields[1]
            playerCount = int(fields[2])

            rooms.append(RoomData(roomIdentifier=roomIdentifier, ownerName=ownerName, playerCount=playerCount))

        return rooms


    @staticmethod
    def _parseOpponentPayload(payloadText: Optional[str]) -> tuple[str, Optional[str]]:
        """
        Parses OPPONENT payload (JOINED;<nick>, OFFLINE, or ONLINE).

        :param payloadText: Raw payload string with the opponent info.
        :returns: A tuple with (eventKind, optionalNickname).
        """
        if not payloadText:
            raise ValueError("Missing OPPONENT payload")

        if payloadText in ("OFFLINE", "ONLINE"):
            return (payloadText, None)

        parts = payloadText.split(";", 1)
        if len(parts) != 2 or parts[0] != "JOINED" or not parts[1]:
            raise ValueError(f"Invalid OPPONENT payload: {payloadText}")

        return ("JOINED", parts[1])


    @staticmethod
    def _parseUpdatePayload(payloadText: Optional[str]) -> UpdateData:
        """
        Parses UPDATE payload with board flag, tile results, and optional sunk ships.

        :param payloadText: The update info.
        :returns: The update data structure.
        """
        if not payloadText:
            raise ValueError("Missing UPDATE payload")

        sections = payloadText.split("|")
        if len(sections) < 2:
            raise ValueError(f"Invalid UPDATE sections: {payloadText}")

        if sections[0] not in ("0", "1"):
            raise ValueError(f"Invalid UPDATE board flag: {sections[0]}")

        isOwnBoard = sections[0] == "1"
        tileEvents: list[ShotTileData] = []

        # Get the updated tiles
        if sections[1]:
            for item in sections[1].split(";"):
                pair = item.split(",")
                if len(pair) != 2:
                    raise ValueError(f"Invalid UPDATE tile item: {item}")

                resultCode = pair[0].strip()
                coordinate = MessageParser._parseCoordinateStatic(pair[1])
                tileEvents.append(ShotTileData(coordinate=coordinate, resultCode=resultCode))

        # Get the sunk ships, if any were sunk
        sunkShips: list[SunkShipData] = []
        for extraSection in sections[2:]:
            if not extraSection.startswith("SHIPSSUNK;"):
                continue

            sunkListText = extraSection[len("SHIPSSUNK;") :]
            if not sunkListText:
                continue

            # Get all the ships sunk
            for shipEntry in sunkListText.split(";"):
                shipCoords = shipEntry.split(",")
                if len(shipCoords) != 2:
                    raise ValueError(f"Invalid SHIPSSUNK entry: {shipEntry}")

                startCoordinate = MessageParser._parseCoordinateStatic(shipCoords[0])
                endCoordinate = MessageParser._parseCoordinateStatic(shipCoords[1])
                sunkShips.append(SunkShipData(startCoordinate=startCoordinate, endCoordinate=endCoordinate))

        return UpdateData(isOwnBoard=isOwnBoard, tileEvents=tuple(tileEvents), sunkShips=tuple(sunkShips))


    @staticmethod
    def _parseCooldownsPayload(payloadText: Optional[str]) -> dict[ShotType, int]:
        """
        Parses the COOLDOWNS payload into a cooldown map.

        :param payloadText: The information about the cooldowns.
        :returns: Dictionary of ShotType to cooldown turn count.
        """
        if not payloadText:
            raise ValueError("Missing COOLDOWNS payload")

        result: dict[ShotType, int] = {}
        for entry in payloadText.split(";"):
            pair = entry.split(",")
            if len(pair) != 2:
                raise ValueError(f"Invalid cooldown entry: {entry}")

            shotTypeName = pair[0].strip()
            if shotTypeName not in MessageParser._protocolToShotTypeMap:
                raise ValueError(f"Unknown shot type in COOLDOWNS: {shotTypeName}")

            cooldownValue = int(pair[1].strip())
            result[MessageParser._protocolToShotTypeMap[shotTypeName]] = cooldownValue

        return result


    @staticmethod
    def _parseDisconnectPayload(payloadText: Optional[str]) -> tuple[str, Optional[int]]:
        """
        Parses DISCONNECT payload (TIMEOUT,seconds or LEFT).

        :param payloadText: The information about the disconnect.
        :returns: Tuple of (reason, optionalTimeoutSeconds).
        """
        if not payloadText:
            raise ValueError("Missing DISCONNECT payload")

        # Opponent left the game
        if payloadText == "LEFT":
            return ("LEFT", None)

        # Opponent disconnected
        parts = payloadText.split(",", 1)
        if len(parts) != 2 or parts[0] != "TIMEOUT":
            raise ValueError(f"Invalid DISCONNECT payload: {payloadText}")

        return ("TIMEOUT", int(parts[1].strip()))


    @staticmethod
    def _parseRecoverPayload(payloadText: Optional[str]) -> RecoverData:
        """
        Parses RECOVER payload.

        :param payloadText: The information about the game state in string. (boards, cooldowns, turn)
        :returns: Reconstructed RecoverData instance.
        """
        if not payloadText:
            raise ValueError("Missing RECOVER payload")

        if ";COOLDOWNS|" in payloadText:
            boardsSection, cooldownSection = payloadText.split(";COOLDOWNS|", 1)
            cooldownParts = cooldownSection.split(":COOLDOWNS|", 1)
            if len(cooldownParts) != 2:
                raise ValueError("Invalid RECOVER cooldown sections")

            ownCooldownText, remainder = cooldownParts
            recoverParts = remainder.split(";TURN|", 1)
            if len(recoverParts) != 2:
                raise ValueError("Missing TURN section in RECOVER data")

            opponentCooldownText, turnValue = recoverParts
        else:
            parts = payloadText.split(";")
            if len(parts) != 3:
                raise ValueError("Invalid RECOVER data")

            boardsSection, cooldownsSection, turnSection = parts
            cooldownPair = cooldownsSection.split(":", 1)
            if len(cooldownPair) != 2:
                raise ValueError(f"Invalid RECOVER cooldowns section: {cooldownsSection}")

            ownCooldownText, opponentCooldownText = cooldownPair
            turnParts = turnSection.split("|", 1)
            turnValue = turnParts[1] if len(turnParts) == 2 else turnParts[0]

        boardPair = boardsSection.split(":", 1)
        if len(boardPair) != 2:
            raise ValueError(f"Invalid RECOVER boards section: {boardsSection}")

        # Get the boards
        ownBoard = MessageParser._decodeBoard(boardPair[0], isOwnBoard=True)
        opponentBoard = MessageParser._decodeBoard(boardPair[1], isOwnBoard=False)

        # Get the cooldown information
        ownCooldowns = MessageParser._parseCooldownsPayload(ownCooldownText)
        opponentCooldowns = MessageParser._parseCooldownsPayload(opponentCooldownText)

        if turnValue not in ("YOUR_TURN", "WAIT"):
            raise ValueError(f"Invalid turn value in RECOVER: {turnValue}")

        return RecoverData(
            ownBoard=ownBoard,
            opponentBoard=opponentBoard,
            ownCooldowns=ownCooldowns,
            opponentCooldowns=opponentCooldowns,
            isYourTurn=(turnValue == "YOUR_TURN"),
        )


    @staticmethod
    def _parseCoordinateStatic(coordinateText: str, boardSize: int = 10) -> tuple[int, int]:
        """
        Parses a board coordinate.

        :param coordinateText: Coordinate string format. (A1...J10)
        :returns: Row and column index. (00...99)
        """
        upperCoordinates = coordinateText.strip().upper()
        if len(upperCoordinates) < 2 or len(upperCoordinates) > 3:
            raise ValueError(f"Invalid coordinate format: {coordinateText}")

        rowCharacter = upperCoordinates[0]
        columnPart = upperCoordinates[1:]

        if not ("A" <= rowCharacter <= "Z") or not columnPart.isdigit():
            raise ValueError(f"Invalid coordinate characters: {coordinateText}")

        rowIndex = ord(rowCharacter) - ord("A")
        columnIndex = int(columnPart) - 1

        if rowIndex < 0 or rowIndex >= boardSize:
            raise ValueError(f"Row index out of range: {coordinateText}")

        if columnIndex < 0 or columnIndex >= boardSize:
            raise ValueError(f"Column index out of range: {coordinateText}")

        return (rowIndex, columnIndex)


    @staticmethod
    def _decodeBoard(encodedBoard: str, isOwnBoard: bool, boardSize: int = 10) -> GameBoard:
        """
        Decodes a separated board 0..9 into a GameBoard.

        :param encodedBoard: Separated sequence of integer tile codes.
        :param isOwnBoard: True if decoding the local players board, False for opponent.
        :param boardSize: The board size.
        :returns: A reconstructed game board.
        """

        # Get the raw numbers
        rawCodes = [item.strip() for item in encodedBoard.split(",")]
        expectedCount = boardSize * boardSize
        if len(rawCodes) != expectedCount:
            raise ValueError(f"Expected {expectedCount} board codes, got {len(rawCodes)}")

        # Create the board
        board = GameBoard.createForPlacement(boardSize=boardSize, isOwnBoard=isOwnBoard)
        shipCoordinates: list[tuple[int, int]] = []
        hitShipCoordinates: set[tuple[int, int]] = set()

        # Iterate over the code values and reconstruct the game state
        for flatIndex, rawCode in enumerate(rawCodes):
            codeValue = int(rawCode)

            if codeValue not in MessageParser._protocolBoardCodeMap:
                raise ValueError(f"Unknown board code: {codeValue}")

            rowIndex = flatIndex // boardSize
            columnIndex = flatIndex % boardSize
            tileType, tileState, isHitShip = MessageParser._protocolBoardCodeMap[codeValue]

            tile = board.getTile(rowIndex, columnIndex)
            tile.type = tileType
            tile.state = tileState

            if tileType == TileType.MINE:
                board.placeMine((rowIndex, columnIndex))
            elif tileType == TileType.SHIP:
                shipCoordinates.append((rowIndex, columnIndex))
                if isHitShip:
                    hitShipCoordinates.add((rowIndex, columnIndex))

        # Reconstruct all ships from the data
        reconstructedShips = MessageParser._reconstructShips(shipCoordinates, hitShipCoordinates)
        for ship in reconstructedShips:
            board.placeShip(ship)

        return board


    @staticmethod
    def _reconstructShips(shipCoordinates: list[tuple[int, int]], hitCoordinates: set[tuple[int, int]]) -> list[Ship]:
        """
        Reconstructs ships from decoded ship tile coordinates.

        :param shipCoordinates: Coordinates containing ship tiles.
        :param hitCoordinates: Coordinates where ship tiles were already shot.
        :returns: List of reconstructed ships.
        """
        if not shipCoordinates:
            return []

        remaining = set(shipCoordinates)
        ships: list[Ship] = []

        # Go over all coordinates
        while remaining:

            # Get the minimum of the coordinates.
            startRow, startColumn = min(remaining)
            remaining.remove((startRow, startColumn))
            segment = [(startRow, startColumn)]

            # Reconstruct the horizontal
            if (startRow, startColumn + 1) in remaining:
                nextColumn = startColumn + 1

                while (startRow, nextColumn) in remaining:
                    remaining.remove((startRow, nextColumn))
                    segment.append((startRow, nextColumn))
                    nextColumn += 1

            # Reconstruct the vertical
            elif (startRow + 1, startColumn) in remaining:
                nextRow = startRow + 1

                while (nextRow, startColumn) in remaining:
                    remaining.remove((nextRow, startColumn))
                    segment.append((nextRow, startColumn))
                    nextRow += 1

            # Create the ship and add the hit coordinates to their list
            ship = Ship(segment)
            for coordinate in segment:
                if coordinate in hitCoordinates:
                    ship.registerHit(coordinate)
                    
            ships.append(ship)

        return ships