import math

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QBrush, QPainter, QPen, QPixmap

from View.Assets.ColorPalette import ColorPalette


class MineAsset:
    @staticmethod
    def createPixmap(tileSize: int, isTriggered: bool = False) -> QPixmap:
        """
        Creates a neon-minimalist naval mine pixmap with spikes and core ring.

        :param tileSize: Width and height of the square tile in pixels.
        :param isTriggered: True if the mine has been triggered or hit.
        :returns: Rendered QPixmap representing the mine.
        """
        if tileSize <= 0:
            raise ValueError("Tile size must be positive")

        pixmap = QPixmap(tileSize, tileSize)
        pixmap.fill(Qt.GlobalColor.transparent)

        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        strokeColor = ColorPalette.mineTriggered if isTriggered else ColorPalette.minePrimary
        fillColor = ColorPalette.shipHitFill if isTriggered else ColorPalette.mineFill
        lineWidth = max(1.5, tileSize * 0.05)

        center = QPointF(tileSize / 2.0, tileSize / 2.0)
        outerRadius = tileSize * 0.24
        spikeOuterRadius = tileSize * 0.37
        coreRadius = tileSize * 0.09

        spikePen = QPen(strokeColor, lineWidth)
        spikePen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(spikePen)

        for spikeIndex in range(8):
            angleRadians = spikeIndex * (math.pi / 4.0)
            startPoint = QPointF(
                center.x() + math.cos(angleRadians) * (outerRadius * 0.85),
                center.y() + math.sin(angleRadians) * (outerRadius * 0.85),
            )
            endPoint = QPointF(
                center.x() + math.cos(angleRadians) * spikeOuterRadius,
                center.y() + math.sin(angleRadians) * spikeOuterRadius,
            )
            painter.drawLine(startPoint, endPoint)

        painter.setBrush(QBrush(fillColor))
        painter.drawEllipse(center, outerRadius, outerRadius)

        painter.setBrush(QBrush(strokeColor))
        painter.drawEllipse(center, coreRadius, coreRadius)

        painter.end()
        return pixmap