from __future__ import annotations

from PyQt6.QtGui import QColor, QFont
from PyQt6.QtWidgets import QGraphicsDropShadowEffect, QWidget

LIGHT_THEME = {
    "bg": "#F4F1EC",
    "bg_soft": "#ECE7DF",
    "panel": "#F7F3EE",
    "surface": "#FCFAF7",
    "surface_alt": "#F2ECE4",
    "card": "#FFFDFC",
    "card_soft": "#F8F3EE",
    "border": "#E7DDD0",
    "text": "#4F5563",
    "text_soft": "#7B8191",
    "text_faint": "#A1A7B5",
    "accent_1": "#CDB8F2",
    "accent_2": "#F4B8CC",
    "accent_3": "#AFCFF3",
    "accent_4": "#BFE3D0",
    "accent_5": "#F6D1B8",
    "shadow": "#D7CCBF",
}

DARK_THEME = {
    "bg": "#191E28",
    "bg_soft": "#202737",
    "panel": "#232B3C",
    "surface": "#1D2432",
    "surface_alt": "#273043",
    "card": "#252E41",
    "card_soft": "#2A3448",
    "border": "#344058",
    "text": "#E8EDF7",
    "text_soft": "#AFB8CB",
    "text_faint": "#8C96AB",
    "accent_1": "#BDA6FF",
    "accent_2": "#FF9CBD",
    "accent_3": "#8CC5FF",
    "accent_4": "#87D9B1",
    "accent_5": "#FFBE93",
    "shadow": "#0D1018",
}


def app_font(size: int, weight: int = 400, family: str = "Montserrat") -> QFont:
    font = QFont(family, size)
    font.setWeight(weight)
    return font


def apply_shadow(widget: QWidget, theme: dict[str, str], hover: bool = False) -> None:
    effect = QGraphicsDropShadowEffect(widget)
    effect.setBlurRadius(22 if hover else 16)
    effect.setOffset(0, 8 if hover else 5)
    shadow = QColor(theme["shadow"])
    shadow.setAlpha(70 if hover else 40)
    effect.setColor(shadow)
    widget.setGraphicsEffect(effect)
