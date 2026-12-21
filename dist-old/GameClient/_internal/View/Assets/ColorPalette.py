from PySide6.QtGui import QColor

# Colors for the frontend
class ColorPalette:
    backgroundDark: QColor = QColor(10, 16, 28)
    gridLine: QColor = QColor(28, 52, 78)
    shipPrimary: QColor = QColor(0, 229, 255)
    shipFill: QColor = QColor(0, 229, 255, 42)
    shipHit: QColor = QColor(255, 59, 92)
    shipHitFill: QColor = QColor(255, 59, 92, 65)
    shipSunk: QColor = QColor(148, 163, 184)
    minePrimary: QColor = QColor(255, 176, 0)
    mineFill: QColor = QColor(255, 176, 0, 50)
    mineTriggered: QColor = QColor(255, 59, 92)
    markerWaterHit: QColor = QColor(56, 189, 248)
    markerShipHit: QColor = QColor(255, 59, 92)
    radarBorder: QColor = QColor(34, 197, 94)
    radarFill: QColor = QColor(34, 197, 94, 28)
    revealedShipFill: QColor = QColor(255, 59, 92, 68)
    revealedMineFill: QColor = QColor(255, 140, 0, 68)
    revealedWaterFill: QColor = QColor(56, 189, 248, 60)

# Color convertor from QColor to hex
class ColorConvertor:
    @staticmethod
    def colorToHex(color: QColor) -> str:
        """
        Converts a QColor into a hex string for the style.

        :param color: The QColor to transform.
        :returns: Hex color string.
        """
        return color.name(QColor.NameFormat.HexRgb)