from PySide6.QtCore import QPointF, Qt, QRectF
from PySide6.QtGui import QBrush, QColor, QPainter, QPen, QPixmap

from Controller.Tile import Tile, TileState, TileType
from View.Assets.MIneAsset import MineAsset
from View.Assets.ColorPalette import ColorPalette


class TileAsset:
    @staticmethod
    def createPixmap(tile: Tile, tileSize: int, showHiddenElements: bool = False) -> QPixmap:
        """
        Creates a tile pixmap reflecting hit state, mine hit, or background fill.

        :param tile: Tile tile to be drawn.
        :param tileSize: Width and height of the square tile in pixels.
        :param showHiddenElements: True when revealing unshot board contents.
        :returns: Rendered QPixmap for the tile.
        """
        if tileSize <= 0:
            raise ValueError("Tile size must be positive")

        pixmap = QPixmap(tileSize, tileSize)
        pixmap.fill(ColorPalette.backgroundDark)

        # If the tile was revealed, fill it with semi transparent color
        if tile.state == TileState.REVEALED:
            painter = QPainter(pixmap)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            TileAsset._drawRevealedOverlay(painter=painter, tile=tile, tileSize=tileSize)
            painter.end()
            return pixmap

        # If the tile is not shot yet show it only if allowed
        if tile.state != TileState.SHOT:
            if not showHiddenElements:
                return pixmap

            if tile.type == TileType.MINE:
                minePixmap = MineAsset.createPixmap(tileSize=tileSize, isTriggered=False)
                painter = QPainter(pixmap)
                painter.drawPixmap(0, 0, minePixmap)
                painter.end()

            return pixmap

        # The tile has been shot draw a cross based on the tile contents
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        
        if tile.type == TileType.EMPTY:
            TileAsset._drawCross(painter=painter, tileSize=tileSize, color=ColorPalette.markerWaterHit)
            painter.end()
            return pixmap

        if tile.type == TileType.SHIP:
            TileAsset._drawCross(painter=painter, tileSize=tileSize, color=ColorPalette.markerShipHit)
            painter.end()
            return pixmap

        if tile.type == TileType.MINE:
            minePixmap = MineAsset.createPixmap(tileSize=tileSize, isTriggered=True)
            painter.drawPixmap(0, 0, minePixmap)
            TileAsset._drawCross(painter=painter, tileSize=tileSize, color=ColorPalette.markerShipHit)
            painter.end()
            return pixmap

        painter.end()

        return pixmap


    @staticmethod
    def createShotOverlayPixmap(tile: Tile, tileSize: int) -> QPixmap:
        """
        Creates a transparent tile overlay for a shot marker.

        :param tile: Tile whose shot marker should be drawn.
        :param tileSize: Width and height of the square tile in pixels.
        :returns: Transparent pixmap containing the shot marker.
        """
        if tileSize <= 0:
            raise ValueError("Tile size must be positive")

        pixmap = QPixmap(tileSize, tileSize)
        pixmap.fill(Qt.GlobalColor.transparent)
        if tile.state != TileState.SHOT:
            return pixmap

        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        if tile.type == TileType.MINE:
            minePixmap = MineAsset.createPixmap(tileSize=tileSize, isTriggered=True)
            painter.drawPixmap(0, 0, minePixmap)
            TileAsset._drawCross(painter=painter, tileSize=tileSize, color=ColorPalette.markerShipHit)
        elif tile.type == TileType.SHIP:
            TileAsset._drawCross(painter=painter, tileSize=tileSize, color=ColorPalette.markerShipHit)
        else:
            TileAsset._drawCross(painter=painter, tileSize=tileSize, color=ColorPalette.markerWaterHit)

        painter.end()
        return pixmap


    @staticmethod
    def _drawRevealedOverlay(painter: QPainter, tile: Tile, tileSize: int) -> None:
        """
        Fills a revealed tile semi transparent based on the tile type.

        :param painter: The active painter.
        :param tile: The tile to be filled.
        :param tileSize: Square tile dimension in pixels.
        """
        
        if tile.type == TileType.SHIP:
            overlayColor = ColorPalette.revealedShipFill
        elif tile.type == TileType.MINE:
            overlayColor = ColorPalette.revealedMineFill
        else:
            overlayColor = ColorPalette.revealedWaterFill

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(overlayColor))
        painter.drawRect(QRectF(0, 0, tileSize, tileSize))


    @staticmethod
    def _drawCross(painter: QPainter, tileSize: int, color: QColor) -> None:
        """
        Draws a diagonal cross across a tile.

        :param painter: The active painter.
        :param tileSize: Square tile dimension in pixels.
        :param color: The cross color.
        """
        margin = tileSize * 0.22
        lineWidth = max(1.5, tileSize * 0.06)

        pen = QPen(color, lineWidth)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        painter.setBrush(QBrush(Qt.BrushStyle.NoBrush))

        painter.drawLine(QPointF(margin, margin), QPointF(tileSize - margin, tileSize - margin))
        painter.drawLine(QPointF(margin, tileSize - margin), QPointF(tileSize - margin, margin))