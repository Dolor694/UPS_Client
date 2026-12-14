from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QPainter, QPainterPath, QPen, QPixmap, QColor

from View.Assets.ColorPalette import ColorPalette


class ShipAsset:
    @staticmethod
    def createSegmentPixmap(
        tileSize: int,
        isHorizontal: bool = True,
        isFront: bool = False,
        isRear: bool = False,
        isHit: bool = False,
        isSunk: bool = False,
    ) -> QPixmap:
        """
        Creates a ship segment pixmap for a single tile.

        :param tileSize: Width and height of the tile in pixels.
        :param isHorizontal: True for horizontal orientation, False for vertical.
        :param isFront: True if this segment is the front of the ship.
        :param isRear: True if this segment is the end of the ship.
        :param isHit: True if this tile has already been hit.
        :param isSunk: True if the whole ship is sunk.
        :returns: QPixmap of the ship segment.
        """
        if tileSize <= 0:
            raise ValueError("Tile size must be positive")

        pixmap = QPixmap(tileSize, tileSize)
        pixmap.fill(Qt.GlobalColor.transparent)

        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        # Get the collors based on the ship state
        strokeColor, fillColor = ShipAsset._pickColors(isHit=isHit, isSunk=isSunk)
        pen = QPen(strokeColor, max(1.5, tileSize * 0.055))
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(QBrush(fillColor))

        # Margin from the side of the tile
        margin = tileSize * 0.14
        rect = QRectF(margin, margin, tileSize - 2 * margin, tileSize - 2 * margin)

        # Create the path for the ship tile
        hullPath = ShipAsset._buildHullPath(rect=rect, isHorizontal=isHorizontal, isFront=isFront, isRear=isRear)
        painter.drawPath(hullPath)
        ShipAsset._drawDeck(painter=painter, rect=rect, isHorizontal=isHorizontal)

        painter.end()
        return pixmap


    @staticmethod
    def _pickColors(isHit: bool, isSunk: bool) -> tuple[QColor, QColor]:
        """
        Selects stroke and fill colors according to the state of the ship.

        :param isHit: True if the segment is hit.
        :param isSunk: True if the ship is sunk.
        :returns: Tuple of (strokeQColor, fillQColor).
        """
        if isSunk:
            return (ColorPalette.shipSunk, ColorPalette.shipHitFill)

        if isHit:
            return (ColorPalette.shipHit, ColorPalette.shipHitFill)

        return (ColorPalette.shipPrimary, ColorPalette.shipFill)


    @staticmethod
    def _buildHullPath(rect: QRectF, isHorizontal: bool, isFront: bool, isRear: bool) -> QPainterPath:
        """
        Builds a  path for a ship segment.

        :param rect: The rectangle for the segment.
        :param isHorizontal: True if the ship is horizontal, False if vertical.
        :param isFront: True if the segment is front of the ship.
        :param isRear: True if the segment is the end of the ship.
        :returns: QPainterPath The path of the tile.
        """
        path = QPainterPath()
        left = rect.left()
        right = rect.right()
        top = rect.top()
        bottom = rect.bottom()
        centerX = rect.center().x()
        centerY = rect.center().y()

        # horizontal ship
        if isHorizontal:
            rightPoint = QPointF(right + rect.width() * 0.12, centerY) if isFront else QPointF(right, centerY)
            leftPoint = QPointF(left - rect.width() * 0.08, centerY) if isRear else QPointF(left, centerY)
            path.moveTo(leftPoint)
            path.lineTo(left + rect.width() * 0.2, top)
            path.lineTo(right - rect.width() * 0.25, top)
            path.lineTo(rightPoint)
            path.lineTo(right - rect.width() * 0.25, bottom)
            path.lineTo(left + rect.width() * 0.2, bottom)
            path.closeSubpath()
            return path

        #vertical ship
        topPoint = QPointF(centerX, top - rect.height() * 0.12) if isFront else QPointF(centerX, top)
        bottomPoint = QPointF(centerX, bottom + rect.height() * 0.08) if isRear else QPointF(centerX, bottom)
        path.moveTo(topPoint)
        path.lineTo(right, top + rect.height() * 0.25)
        path.lineTo(right, bottom - rect.height() * 0.2)
        path.lineTo(bottomPoint)
        path.lineTo(left, bottom - rect.height() * 0.2)
        path.lineTo(left, top + rect.height() * 0.25)
        path.closeSubpath()
        return path

    @staticmethod
    def _drawDeck(painter: QPainter, rect: QRectF, isHorizontal: bool) -> None:
        """
        Draws a centerline on the ship segment.

        :param painter: Active QPainter.
        :param rect: The rectangle for the segment.
        :param isHorizontal: True if the ship is horizontal, False if vertical.
        """
        detailPen = QPen(painter.pen().color())
        detailPen.setWidthF(max(1.0, painter.pen().widthF() * 0.6))
        painter.setPen(detailPen)

        if isHorizontal:
            inset = rect.width() * 0.22
            painter.drawLine(QPointF(rect.left() + inset, rect.center().y()), QPointF(rect.right() - inset, rect.center().y()))
            return

        inset = rect.height() * 0.22
        painter.drawLine(QPointF(rect.center().x(), rect.top() + inset), QPointF(rect.center().x(), rect.bottom() - inset))