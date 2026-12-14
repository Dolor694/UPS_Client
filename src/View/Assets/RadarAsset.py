from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QBrush, QPainter, QPen, QPixmap
from typing import Optional

from View.Assets.ColorPalette import ColorPalette


class RadarAsset:
    @staticmethod
    def createScanRectPixmap(topLeftCoordinate: tuple[int, int], bottomRightCoordinate: tuple[int, int], tileSize: int, boardSize: int = 10) -> QPixmap:
        """
        Creates a green radar frame.

        :param topLeftCoordinate: Top left coordinate of the scan.
        :param bottomRightCoordinate: Bottom right coordinate of the scan.
        :param tileSize: Width and height of a single square tile in pixels.
        :param boardSize: Square dimension of the board grid.
        :returns: QPixmap of the radar affected tiles.
        """
        if tileSize <= 0:
            raise ValueError("Tile size must be positive")

        if boardSize <= 0:
            raise ValueError("Board size must be positive")

        # Create the pixel map
        boardPixels = tileSize * boardSize
        pixmap = QPixmap(boardPixels, boardPixels)
        pixmap.fill(Qt.GlobalColor.transparent)

        clampedRect = RadarAsset.findRectangle(
            topLeftCoordinate=topLeftCoordinate,
            bottomRightCoordinate=bottomRightCoordinate,
            tileSize=tileSize,
            boardSize=boardSize,
        )

        if clampedRect is None:
            return pixmap

        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        # Paint the radar rectangle
        borderWidth = max(2.0, tileSize * 0.065)
        pen = QPen(ColorPalette.radarBorder, borderWidth)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(QBrush(ColorPalette.radarFill))
        painter.drawRect(clampedRect)

        painter.end()

        return pixmap


    @staticmethod
    def findRectangle(topLeftCoordinate: tuple[int, int], bottomRightCoordinate: tuple[int, int], tileSize: int, boardSize: int = 10) -> Optional[QRectF]:
        """
        Computes a pixel rectangle in valid board cells.

        :param topLeftCoordinate: Top left  coordinate.
        :param bottomRightCoordinate: Bottom right coordinate.
        :param tileSize: Square tile size in pixels.
        :param boardSize: Square board dimension.
        :returns: A rectangle of the affected tiles.
        """
        minRow = min(topLeftCoordinate[0], bottomRightCoordinate[0])
        maxRow = max(topLeftCoordinate[0], bottomRightCoordinate[0])
        minCol = min(topLeftCoordinate[1], bottomRightCoordinate[1])
        maxCol = max(topLeftCoordinate[1], bottomRightCoordinate[1])

        clampedMinRow = max(0, minRow)
        clampedMaxRow = min(boardSize - 1, maxRow)
        clampedMinCol = max(0, minCol)
        clampedMaxCol = min(boardSize - 1, maxCol)

        inset = max(1.5, tileSize * 0.05)
        x = clampedMinCol * tileSize + inset
        y = clampedMinRow * tileSize + inset
        width = (clampedMaxCol - clampedMinCol + 1) * tileSize - 2 * inset
        height = (clampedMaxRow - clampedMinRow + 1) * tileSize - 2 * inset
        
        return QRectF(x, y, width, height)