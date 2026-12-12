from typing import Optional

class Player:
    _name : str
    _token : Optional[str]

    def __init__(self, name : str, token : Optional[str] = None) -> None:
        """
        Constructs a player

        :param name: The name of the player.
        :param token: An optional token from the server.
        """
        self._name = name
        self._token = token


    @property
    def name(self) -> str:
        """
        Gets the players name.
        
        :returns: The players name.
        """
        return self._name


    @property
    def token(self) -> str:
        """
        Gets the token of a player.

        :returns: The token if it exists, empty string otherwise.
        """
        if self._token is None:
            return ""

        return self._token


    def setName(self, name : str) -> None:
        """
        Sets the name of the player

        :param name: The name to set for the player.
        """
        self._name = name


    def setToken(self, token : str) -> None:
        """
        Sets the token of a player.

        :param token: The token to be set to the player
        """
        self._token = token