from __future__ import annotations

import math

from PyQt6.QtCore import QEasingCurve, QPoint, QPropertyAnimation, QRect, Qt, QTimer, pyqtProperty
from PyQt6.QtGui import QColor, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import (
    QFrame,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from auralis.core.theme import LIGHT_THEME, app_font, apply_shadow


class GlowSplash(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self._phase = 0.0
        self.theme = LIGHT_THEME
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.SplashScreen)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

        screen = QWidget().screen() if self.screen() else None
        geometry = screen.availableGeometry() if screen else QRect(0, 0, 1440, 900)
        self.setGeometry(geometry)

        self.title = QLabel("Auralis", self)
        self.title.setFont(app_font(42, 600, "Calypso"))
        self.title.adjustSize()
        self.title.move((self.width() - self.title.width()) // 2, (self.height() - self.title.height()) // 2 - 10)

        self.subtitle = QLabel("Focused planning, softer pacing", self)
        self.subtitle.setFont(app_font(13, 300))
        self.subtitle.adjustSize()
        self.subtitle.move((self.width() - self.subtitle.width()) // 2, self.title.y() + self.title.height() + 18)
        self.apply_theme(LIGHT_THEME)

        self._animation = QPropertyAnimation(self, b"phase", self)
        self._animation.setStartValue(0.0)
        self._animation.setEndValue(1.0)
        self._animation.setDuration(4200)
        self._animation.setLoopCount(-1)
        self._animation.setEasingCurve(QEasingCurve.Type.InOutSine)
        self._animation.start()

    def apply_theme(self, theme: dict[str, str]) -> None:
        self.theme = theme
        self.title.setStyleSheet(f"color: {theme['text']}; background: transparent;")
        self.subtitle.setStyleSheet(f"color: {theme['text_soft']}; background: transparent;")
        self.update()

    def get_phase(self) -> float:
        return self._phase

    def set_phase(self, value: float) -> None:
        self._phase = value
        self.update()

    phase = pyqtProperty(float, fget=get_phase, fset=set_phase)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), QColor(self.theme["bg"]))
        breath = (math.sin(self._phase * math.tau) + 1.0) / 2.0
        radius = int(min(self.width(), self.height()) * (0.16 + 0.04 * breath))
        alpha = int(65 + 25 * breath)
        center = self.rect().center()
        for dx, dy, color in [
            (-130, -25, self.theme["accent_1"]),
            (110, 10, self.theme["accent_2"]),
            (0, 75, self.theme["accent_3"]),
        ]:
            glow = QColor(color)
            glow.setAlpha(alpha)
            painter.setBrush(glow)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(QPoint(center.x() + dx, center.y() + dy), radius, radius)
        haze = QColor(self.theme["card"])
        haze.setAlpha(110)
        painter.setBrush(haze)
        painter.drawRoundedRect(self.rect(), 0, 0)


class Toast(QFrame):
    def __init__(self, title: str, body: str, accent: str, theme: dict[str, str]) -> None:
        super().__init__()
        self.accent = accent
        self.theme = theme
        self.setObjectName("Toast")
        self.setFixedWidth(420)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Maximum)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(8)

        self.badge = QLabel()
        self.badge.setFixedSize(42, 6)
        self.title_label = QLabel(title)
        self.title_label.setFont(app_font(12, 600))
        self.title_label.setWordWrap(True)
        self.title_label.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
        self.body_label = QLabel(body)
        self.body_label.setWordWrap(True)
        self.body_label.setFont(app_font(11, 400))
        self.body_label.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.MinimumExpanding)
        layout.addWidget(self.badge, alignment=Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(self.title_label)
        layout.addWidget(self.body_label)
        layout.activate()
        self.setMinimumHeight(self.sizeHint().height())

        self.opacity = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(self.opacity)
        self.apply_theme(theme)

        self.fade_in = QPropertyAnimation(self.opacity, b"opacity", self)
        self.fade_in.setDuration(220)
        self.fade_in.setStartValue(0.0)
        self.fade_in.setEndValue(1.0)
        self.fade_in.start()

        self.fade_out = QPropertyAnimation(self.opacity, b"opacity", self)
        self.fade_out.setDuration(280)
        self.fade_out.setStartValue(1.0)
        self.fade_out.setEndValue(0.0)
        self.fade_out.finished.connect(self.deleteLater)
        QTimer.singleShot(4800, self.fade_out.start)

    def apply_theme(self, theme: dict[str, str]) -> None:
        self.theme = theme
        self.badge.setStyleSheet(f"background: {self.accent}; border-radius: 2px;")
        self.title_label.setStyleSheet(f"color: {theme['text']}; background: transparent;")
        self.body_label.setStyleSheet(f"color: {theme['text_soft']}; background: transparent;")
        self.setStyleSheet(
            f"QFrame#Toast {{ background: {theme['card']}; border: 1px solid {theme['border']}; border-radius: 20px; }}"
        )


class ToastHost(QWidget):
    def __init__(self, parent: QWidget, theme: dict[str, str]) -> None:
        super().__init__(parent)
        self.theme = theme
        self.muted = False
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.resize(parent.size())
        self.move(0, 0)
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(0, 20, 24, 0)
        self.layout.setSpacing(12)
        self.layout.addStretch(1)
        self.raise_()

    def apply_theme(self, theme: dict[str, str]) -> None:
        self.theme = theme
        for toast in self.findChildren(Toast):
            toast.apply_theme(theme)

    def set_muted(self, muted: bool) -> None:
        self.muted = muted

    def push(self, title: str, body: str, accent: str) -> None:
        if self.muted:
            return
        toast = Toast(title, body, accent, self.theme)
        self.layout.insertWidget(0, toast, alignment=Qt.AlignmentFlag.AlignRight)


class CompactButton(QPushButton):
    def __init__(self, text: str, primary: bool = False) -> None:
        super().__init__(text)
        self.primary = primary
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(34)
        self.setFont(app_font(10, 500))

    def apply_theme(self, theme: dict[str, str]) -> None:
        if self.primary:
            self.setStyleSheet(
                f"QPushButton {{ background: {theme['accent_3']}; color: #132034; border: none; border-radius: 14px; padding: 0 14px; }}"
                f"QPushButton:hover {{ background: {theme['accent_1']}; }}"
            )
        else:
            self.setStyleSheet(
                f"QPushButton {{ background: {theme['bg_soft']}; color: {theme['text']}; border: none; border-radius: 14px; padding: 0 14px; }}"
                f"QPushButton:hover {{ background: {theme['card_soft']}; }}"
            )


class NavButton(QPushButton):
    def __init__(self, text: str) -> None:
        super().__init__(text)
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(38)
        self.setFont(app_font(11, 500))

    def apply_theme(self, theme: dict[str, str]) -> None:
        if self.isChecked():
            self.setStyleSheet(
                f"""
                QPushButton {{
                    text-align: left;
                    padding-left: 16px;
                    border-radius: 16px;
                    border: none;
                    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {theme['accent_1']}, stop:0.52 {theme['accent_2']}, stop:1 {theme['accent_3']});
                    color: #223047;
                }}
                """
            )
        else:
            self.setStyleSheet(
                f"""
                QPushButton {{
                    text-align: left;
                    padding-left: 16px;
                    border-radius: 16px;
                    border: none;
                    background: transparent;
                    color: {theme['text_soft']};
                }}
                QPushButton:hover {{
                    background: {theme['surface']};
                    color: {theme['text']};
                }}
                """
            )


class SectionHeader(QWidget):
    def __init__(self, title: str, subtitle: str = "") -> None:
        super().__init__()
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.title_label = QLabel(title)
        self.title_label.setFont(app_font(23, 600))
        self.subtitle_label = QLabel(subtitle)
        self.subtitle_label.setFont(app_font(10, 400))
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)
        layout.addWidget(self.title_label)
        if subtitle:
            layout.addWidget(self.subtitle_label)

    def apply_theme(self, theme: dict[str, str]) -> None:
        self.title_label.setStyleSheet(f"color: {theme['text']}; background: transparent;")
        self.subtitle_label.setStyleSheet(f"color: {theme['text_soft']}; background: transparent;")


class CardFrame(QFrame):
    def __init__(self, radius: int = 22) -> None:
        super().__init__()
        self.radius = radius

    def apply_theme(self, theme: dict[str, str], alt: bool = False) -> None:
        apply_shadow(self, theme)
        background = theme["card_soft"] if alt else theme["card"]
        self.setStyleSheet(f"QFrame {{ background: {background}; border: none; border-radius: {self.radius}px; }}")


class StatCard(CardFrame):
    def __init__(self, title: str, value: str, note: str, tint: str) -> None:
        super().__init__(20)
        self.tint = tint
        self.setFixedHeight(114)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(4)
        self.title_label = QLabel(title.upper())
        self.title_label.setFont(app_font(9, 600))
        self.value_label = QLabel(value)
        self.value_label.setFont(app_font(21, 600))
        self.note_label = QLabel(note)
        self.note_label.setFont(app_font(10, 400))
        self.note_label.setWordWrap(True)
        self.line = QLabel()
        self.line.setFixedHeight(5)
        layout.addWidget(self.title_label)
        layout.addWidget(self.value_label)
        layout.addWidget(self.note_label)
        layout.addStretch(1)
        layout.addWidget(self.line)

    def apply_theme(self, theme: dict[str, str], alt: bool = False) -> None:
        super().apply_theme(theme, alt)
        self.title_label.setStyleSheet(f"color: {theme['text_faint']}; background: transparent;")
        self.value_label.setStyleSheet(f"color: {theme['text']}; background: transparent;")
        self.note_label.setStyleSheet(f"color: {theme['text_soft']}; background: transparent;")
        self.line.setStyleSheet(f"background: {self.tint}; border-radius: 2px;")


class InfoCard(CardFrame):
    def __init__(self, title: str, lines: list[str]) -> None:
        super().__init__(20)
        self.labels: list[QLabel] = []
        self.heading = QLabel(title)
        self.heading.setFont(app_font(9, 600))
        self.setFixedHeight(128)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(8)
        layout.addWidget(self.heading)
        for line in lines:
            label = QLabel(line)
            label.setFont(app_font(10, 400))
            self.labels.append(label)
            layout.addWidget(label)
        layout.addStretch(1)

    def apply_theme(self, theme: dict[str, str], alt: bool = True) -> None:
        super().apply_theme(theme, alt)
        self.heading.setStyleSheet(f"color: {theme['text_faint']}; background: transparent;")
        for label in self.labels:
            label.setStyleSheet(f"color: {theme['text']}; background: transparent;")


class TimelineBlock(CardFrame):
    def __init__(self, time_label: str, title: str, detail: str, tint: str) -> None:
        super().__init__(18)
        self.tint = tint
        self.setFixedHeight(82)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(12)
        self.pill = QLabel()
        self.pill.setFixedSize(8, 44)
        self.time_label = QLabel(time_label)
        self.time_label.setFont(app_font(11, 600))
        self.time_label.setFixedWidth(74)
        text_col = QVBoxLayout()
        text_col.setSpacing(2)
        self.title_label = QLabel(title)
        self.title_label.setFont(app_font(13, 600))
        self.detail_label = QLabel(detail)
        self.detail_label.setFont(app_font(10, 400))
        text_col.addWidget(self.title_label)
        text_col.addWidget(self.detail_label)
        layout.addWidget(self.pill)
        layout.addWidget(self.time_label)
        layout.addLayout(text_col, 1)

    def apply_theme(self, theme: dict[str, str], alt: bool = False) -> None:
        super().apply_theme(theme, alt)
        self.pill.setStyleSheet(f"background: {self.tint}; border-radius: 4px;")
        self.time_label.setStyleSheet(f"color: {theme['text_faint']}; background: transparent;")
        self.title_label.setStyleSheet(f"color: {theme['text']}; background: transparent;")
        self.detail_label.setStyleSheet(f"color: {theme['text_soft']}; background: transparent;")


class MiniChart(CardFrame):
    def __init__(self) -> None:
        super().__init__(22)
        self.setMinimumHeight(210)
        self.values = [42, 68, 55, 79, 61, 73, 84]
        self.colors: list[str] = []

    def apply_theme(self, theme: dict[str, str], alt: bool = False) -> None:
        super().apply_theme(theme, alt)
        self.colors = [theme["accent_4"], theme["accent_3"], theme["accent_1"], theme["accent_2"]]
        self.update()

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        theme = getattr(self.window(), "theme", LIGHT_THEME)
        rect = self.rect().adjusted(22, 18, -22, -18)
        painter.setPen(QPen(QColor(theme["border"]), 1))
        for step in range(4):
            y = rect.top() + step * rect.height() / 3
            painter.drawLine(rect.left(), int(y), rect.right(), int(y))
        bar_w = rect.width() / (len(self.values) * 1.55)
        for index, value in enumerate(self.values):
            x = rect.left() + index * bar_w * 1.55 + 8
            h = rect.height() * (value / 100)
            y = rect.bottom() - h
            color = QColor(self.colors[index % len(self.colors)] if self.colors else theme["accent_3"])
            path = QPainterPath()
            path.addRoundedRect(x, y, bar_w, h, 12, 12)
            painter.fillPath(path, color)
