from typing import Iterable, Optional

from Controller.Room import Room


class Lobby:
    _listedRooms: dict[int, Room]

    def __init__(self, rooms: Optional[dict[int, Room]] = None) -> None:
        """
        Constructs a lobby storing available game rooms.

        :param rooms: Optional initial mapping of room identifiers to Room instances.
        """
        self._listedRooms = dict(rooms) if rooms is not None else {}


    @property
    def listedRooms(self) -> dict[int, Room]:
        """
        Gets the listed rooms dictionary.

        :returns: Dictionary mapping room identifiers to Room instances.
        """
        return dict(self._listedRooms)


    def getRoom(self, roomId: int) -> Optional[Room]:
        """
        Gets a room by its identifier if present in the lobby.

        :param roomId: Identifier of the room to retrieve.
        :returns: Matching Room instance or None if not found.
        """
        return self._listedRooms.get(roomId)


    def doesRoomExist(self, roomId: int) -> bool:
        """
        Checks if a room exists in the lobby.

        :param roomId: Id of the room to check.
        :returns: True if the room is in the lobby, False otherwise.
        """
        return roomId in self._listedRooms


    def addRoom(self, room: Room) -> None:
        """
        Adds a room if its id is not already in the lobby.

        :param room: Room instance to add.
        """
        if room.roomId in self._listedRooms:
            raise ValueError("A room with said id already exists")

        self._listedRooms[room.roomId] = room


    def removeRoom(self, roomId: int) -> None:
        """
        Removes a room from the lobby.

        :param roomId: Id of the room to remove.
        """
        if roomId not in self._listedRooms:
            return

        self._listedRooms.pop(roomId)


    def clear(self) -> None:
        """
        Removes all rooms from the lobby.
        """
        self._listedRooms.clear()


    def fill(self, rooms: Iterable[Room]) -> None:
        """
        Adds multiple rooms into the lobby.

        :param rooms: THe rooms to add.
        """
        for room in rooms:
            self.addRoom(room)


    def resetAndFill(self, rooms: Iterable[Room]) -> None:
        """
        Clears current rooms and fills the lobby with new ones.

        :param rooms: Rooms to fill the lobby the lobby with.
        """
        self.clear()
        self.fill(rooms)