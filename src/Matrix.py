from typing import Generic, TypeVar

T = TypeVar("T")
class Matrix(Generic[T]):
    _data : list[list[T]]
    _rows : int
    _cols : int

    def __init__(self, rows: list[list[T]]) -> None:
        if not rows or not all(len(r) == len(rows[0]) for r in rows):
            raise ValueError("Matrix must be non-empty and rectangular")
        self._data: list[list[T]] = [list(r) for r in rows]
        self._rows = len(self._data)
        self._cols = len(self._data[0])

    @classmethod
    def filled(cls, rows: int, cols: int, value: T) -> "Matrix[T]":
        if rows <= 0 or cols <= 0:
            raise ValueError("Dimensions must be positive")
        return cls([[value for _ in range(cols)] for _ in range(rows)])

    @property
    def rows(self):
        return self._rows

    @property
    def cols(self):
        return self._cols

    def __getitem__(self, key: tuple[int, int]) -> T: 
        row, col = key

        if (row < 0 or col < 0):
            raise ValueError("Dimensions must be positive")

        return self._data[row][col]

    def __setitem__(self, key: tuple[int, int], value: T) -> None:
        row, col = key

        if (row < 0 or col < 0):
            raise ValueError("Dimensions must be positive")

        self._data[row][col] = value