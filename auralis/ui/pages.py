from __future__ import annotations

from datetime import date, datetime, timedelta
from pathlib import Path

from PyQt6.QtCore import QDate, Qt, QTimer, QUrl
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDateEdit,
    QDialog,
    QFileDialog,
    QFormLayout,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QProgressBar,
    QFrame,
    QScrollArea,
    QSlider,
    QSpinBox,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from auralis.core.focus_monitor import FocusMonitorThread
from auralis.core.models import TaskItem
from auralis.core.scheduler.models.behavior_event import BehaviorEvent
from auralis.core.scheduler.models.focus_session import FocusSession
from auralis.core.scheduler.models.task import Task as DbTask
from auralis.core.theme import LIGHT_THEME, app_font
from auralis.ui.components import CardFrame, CompactButton, MiniChart, SectionHeader, StatCard, ToastHost

try:
    from PyQt6.QtMultimedia import QAudioOutput, QMediaPlayer
except Exception:  # pragma: no cover - optional runtime dependency
    QAudioOutput = None
    QMediaPlayer = None


def priority_name(priority_value: int) -> str:
    if priority_value >= 4:
        return "High"
    if priority_value <= 2:
        return "Low"
    return "Medium"


def priority_score(priority_text: str) -> int:
    return {"High": 5, "Medium": 3, "Low": 1}.get(priority_text, 3)


def priority_tint(theme: dict[str, str], priority_text: str) -> str:
    return {
        "High": theme["accent_2"],
        "Medium": theme["accent_3"],
        "Low": theme["accent_4"],
    }.get(priority_text, theme["accent_3"])


def format_deadline(deadline_iso: str) -> str:
    try:
        dt = datetime.strptime(deadline_iso, "%Y-%m-%d")
        return dt.strftime("%a, %b %d")
    except Exception:
        return deadline_iso


def today_iso() -> str:
    return date.today().strftime("%Y-%m-%d")


def is_task_done(task: DbTask) -> bool:
    return task.remaining_minutes <= 0


def is_task_overdue(task: DbTask) -> bool:
    return task.remaining_minutes > 0 and task.deadline < today_iso()


def db_task_to_item(task: DbTask, theme: dict[str, str]) -> TaskItem:
    priority_text = priority_name(task.priority)
    return TaskItem(
        title=task.title,
        description=task.description or "No description yet.",
        priority=priority_text,
        date_label=format_deadline(task.deadline),
        duration=task.estimate_minutes,
        category="Scheduled",
        tint=priority_tint(theme, priority_text),
        db_id=task.id,
        deadline_iso=task.deadline,
        remaining_minutes=task.remaining_minutes,
    )


class AddTaskDialog(QDialog):
    def __init__(self, theme: dict[str, str], task: TaskItem | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.theme = theme
        self.setWindowTitle("Task details")
        self.setModal(True)
        self.resize(460, 430)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)

        title = QLabel("Add task" if task is None else "Edit task")
        title.setFont(app_font(18, 600))
        layout.addWidget(title)

        form = QFormLayout()
        form.setSpacing(10)

        self.title_edit = QLineEdit(task.title if task else "")
        self.desc_edit = QTextEdit(task.description if task else "")
        self.desc_edit.setFixedHeight(90)

        self.priority_combo = QComboBox()
        self.priority_combo.addItems(["High", "Medium", "Low"])
        if task:
            self.priority_combo.setCurrentText(task.priority)

        self.deadline_edit = QDateEdit()
        self.deadline_edit.setCalendarPopup(True)
        if task and task.deadline_iso:
            self.deadline_edit.setDate(QDate.fromString(task.deadline_iso, "yyyy-MM-dd"))
        else:
            self.deadline_edit.setDate(QDate.currentDate().addDays(1))

        self.duration_spin = QSpinBox()
        self.duration_spin.setRange(15, 480)
        self.duration_spin.setSingleStep(15)
        self.duration_spin.setValue(task.duration if task else 60)

        self.remaining_spin = QSpinBox()
        self.remaining_spin.setRange(0, 480)
        self.remaining_spin.setSingleStep(15)
        self.remaining_spin.setValue(task.remaining_minutes if task and task.remaining_minutes is not None else (task.duration if task else 60))

        self.category_edit = QLineEdit(task.category if task else "Work")

        form.addRow("Title", self.title_edit)
        form.addRow("Description", self.desc_edit)
        form.addRow("Priority", self.priority_combo)
        form.addRow("Deadline", self.deadline_edit)
        form.addRow("Estimate (min)", self.duration_spin)
        form.addRow("Remaining (min)", self.remaining_spin)
        form.addRow("Category", self.category_edit)
        layout.addLayout(form)

        actions = QHBoxLayout()
        self.cancel_btn = CompactButton("Cancel")
        self.save_btn = CompactButton("Save task", primary=True)
        self.cancel_btn.clicked.connect(self.reject)
        self.save_btn.clicked.connect(self.accept)
        actions.addStretch(1)
        actions.addWidget(self.cancel_btn)
        actions.addWidget(self.save_btn)
        layout.addLayout(actions)
        self.apply_theme(theme)

    def apply_theme(self, theme: dict[str, str]) -> None:
        self.theme = theme
        self.setStyleSheet(
            f"""
            QDialog {{ background: {theme['panel']}; }}
            QLabel {{ color: {theme['text']}; background: transparent; }}
            QLineEdit, QTextEdit, QComboBox, QDateEdit, QSpinBox {{
                background: {theme['card']};
                color: {theme['text']};
                border: none;
                border-radius: 12px;
                padding: 8px 10px;
            }}
            """
        )
        self.cancel_btn.apply_theme(theme)
        self.save_btn.apply_theme(theme)

    def build_task(self) -> TaskItem:
        priority = self.priority_combo.currentText()
        duration = self.duration_spin.value()
        remaining = min(self.remaining_spin.value(), duration)
        deadline_iso = self.deadline_edit.date().toString("yyyy-MM-dd")
        return TaskItem(
            title=self.title_edit.text().strip() or "Untitled task",
            description=self.desc_edit.toPlainText().strip() or "No description yet.",
            priority=priority,
            date_label=format_deadline(deadline_iso),
            duration=duration,
            category=self.category_edit.text().strip() or "Work",
            tint=priority_tint(self.theme, priority),
            deadline_iso=deadline_iso,
            remaining_minutes=remaining,
        )


class TaskCard(CardFrame):
    def __init__(self, task: TaskItem, on_edit, on_delete) -> None:
        super().__init__(20)
        self.task = task
        self.on_edit = on_edit
        self.on_delete = on_delete

        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 14, 16, 14)
        outer.setSpacing(10)

        top = QHBoxLayout()
        self.title_label = QLabel(task.title)
        self.title_label.setFont(app_font(15, 600))
        self.priority_pill = QLabel(task.priority)
        self.priority_pill.setFont(app_font(9, 600))
        self.priority_pill.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.priority_pill.setFixedHeight(26)
        self.priority_pill.setMinimumWidth(74)
        top.addWidget(self.title_label)
        top.addStretch(1)
        top.addWidget(self.priority_pill)

        self.desc_label = QLabel(task.description)
        self.desc_label.setWordWrap(True)
        self.desc_label.setFont(app_font(10, 400))

        bottom = QHBoxLayout()
        self.meta_label = QLabel(task.meta)
        self.meta_label.setFont(app_font(9, 400))
        bottom.addWidget(self.meta_label)
        bottom.addStretch(1)
        self.edit_btn = CompactButton("Edit")
        self.delete_btn = CompactButton("Delete")
        self.edit_btn.clicked.connect(lambda: self.on_edit(self.task))
        self.delete_btn.clicked.connect(lambda: self.on_delete(self.task))
        bottom.addWidget(self.edit_btn)
        bottom.addWidget(self.delete_btn)

        outer.addLayout(top)
        outer.addWidget(self.desc_label)
        outer.addLayout(bottom)
        self.setFixedHeight(138)

    def apply_theme(self, theme: dict[str, str], alt: bool = False) -> None:
        super().apply_theme(theme, alt)
        self.title_label.setStyleSheet(f"color: {theme['text']}; background: transparent;")
        self.desc_label.setStyleSheet(f"color: {theme['text_soft']}; background: transparent;")
        self.meta_label.setStyleSheet(f"color: {theme['text_faint']}; background: transparent;")
        self.priority_pill.setStyleSheet(f"background: {self.task.tint}; color: #233149; border-radius: 13px; padding: 0 10px;")
        self.edit_btn.apply_theme(theme)
        self.delete_btn.apply_theme(theme)


class ScheduleBlockCard(CardFrame):
    def __init__(self, block, title: str, on_complete) -> None:
        super().__init__(18)
        self.block = block
        self.on_complete = on_complete
        self.setMinimumHeight(92)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(18, 14, 18, 14)
        layout.setSpacing(16)

        self.time_label = QLabel(f"{block.date}  {block.start_time}-{block.end_time}")
        self.time_label.setFont(app_font(10, 600))
        self.time_label.setMinimumWidth(220)
        self.title_label = QLabel(title)
        self.title_label.setFont(app_font(13, 600))
        status_text = "Completed" if bool(block.is_completed) else f"{block.duration_minutes} min"
        self.meta_label = QLabel(status_text)
        self.meta_label.setFont(app_font(9, 400))
        text_col = QVBoxLayout()
        text_col.setSpacing(2)
        text_col.addWidget(self.title_label)
        text_col.addWidget(self.meta_label)

        self.complete_btn = CompactButton("Done", primary=True)
        self.complete_btn.clicked.connect(lambda: self.on_complete(self.block))
        self.complete_btn.setVisible(not bool(block.is_completed))

        layout.addWidget(self.time_label, 1)
        layout.addLayout(text_col, 2)
        layout.addWidget(self.complete_btn)

    def apply_theme(self, theme: dict[str, str], alt: bool = False) -> None:
        super().apply_theme(theme, alt)
        self.time_label.setStyleSheet(f"color: {theme['text_faint']}; background: transparent;")
        title_color = theme["text_soft"] if bool(self.block.is_completed) else theme["text"]
        self.title_label.setStyleSheet(f"color: {title_color}; background: transparent;")
        self.meta_label.setStyleSheet(f"color: {theme['text_soft']}; background: transparent;")
        self.complete_btn.apply_theme(theme)


class DashboardPage(QWidget):
    def __init__(self, context, add_task_callback) -> None:
        super().__init__()
        self.context = context
        self.add_task_callback = add_task_callback

        self.header = SectionHeader("Dashboard")
        self.summary = CardFrame(22)
        self.stat_cards = [
            StatCard("Tasks due", "0", "Nothing loaded yet", LIGHT_THEME["accent_2"]),
            StatCard("Today planned", "0m", "Schedule not generated", LIGHT_THEME["accent_3"]),
            StatCard("Completion", "0%", "No blocks completed yet", LIGHT_THEME["accent_4"]),
        ]
        self.upcoming_card = CardFrame(20)
        self.tasks_card = CardFrame(20)
        self.add_btn = CompactButton("Add task", primary=True)
        self.add_btn.clicked.connect(self.add_task_callback)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(16)

        top = QHBoxLayout()
        top.addWidget(self.header)
        top.addStretch(1)
        top.addWidget(self.add_btn)
        layout.addLayout(top)

        summary_layout = QVBoxLayout(self.summary)
        summary_layout.setContentsMargins(18, 16, 18, 16)
        summary_layout.setSpacing(6)
        self.summary_title = QLabel("Calm planning, shared state")
        self.summary_title.setFont(app_font(17, 600))
        self.summary_body = QLabel("Add tasks once, then the dashboard and schedule update together.")
        self.summary_body.setFont(app_font(10, 400))
        self.summary_body.setWordWrap(True)
        summary_layout.addWidget(self.summary_title)
        summary_layout.addWidget(self.summary_body)
        layout.addWidget(self.summary)

        stats = QGridLayout()
        stats.setHorizontalSpacing(12)
        for index, card in enumerate(self.stat_cards):
            stats.addWidget(card, 0, index)
        layout.addLayout(stats)

        lower = QHBoxLayout()
        lower.setSpacing(12)

        self.upcoming_layout = QVBoxLayout(self.upcoming_card)
        self.upcoming_layout.setContentsMargins(18, 16, 18, 16)
        self.upcoming_title = QLabel("Next scheduled blocks")
        self.upcoming_title.setFont(app_font(12, 600))
        self.upcoming_rows = [QLabel("") for _ in range(4)]
        self.upcoming_layout.addWidget(self.upcoming_title)
        for row in self.upcoming_rows:
            row.setFont(app_font(10, 400))
            self.upcoming_layout.addWidget(row)
        self.upcoming_layout.addStretch(1)

        self.tasks_layout = QVBoxLayout(self.tasks_card)
        self.tasks_layout.setContentsMargins(18, 16, 18, 16)
        self.tasks_title = QLabel("Tasks needing attention")
        self.tasks_title.setFont(app_font(12, 600))
        self.task_rows = [QLabel("") for _ in range(4)]
        self.tasks_layout.addWidget(self.tasks_title)
        for row in self.task_rows:
            row.setFont(app_font(10, 400))
            self.tasks_layout.addWidget(row)
        self.tasks_layout.addStretch(1)

        lower.addWidget(self.upcoming_card, 1)
        lower.addWidget(self.tasks_card, 1)
        layout.addLayout(lower)
        layout.addStretch(1)

    def refresh_data(self) -> None:
        user = self.context.current_user
        if user is None:
            return

        tasks = self.context.tasks.get_all_for_user(user.id)
        blocks = self.context.schedule.get_range(user.id, "0001-01-01", "2100-01-01")
        pending_tasks = [task for task in tasks if task.remaining_minutes > 0]
        completed_tasks = [task for task in tasks if is_task_done(task)]
        overdue_tasks = [task for task in tasks if is_task_overdue(task)]
        today_str = today_iso()
        today_blocks = [block for block in blocks if block.date == today_str]
        completed_blocks = [block for block in blocks if block.is_completed]
        upcoming_blocks = [block for block in blocks if not block.is_completed and (block.date > today_str or (block.date == today_str and block.end_time >= datetime.now().strftime("%H:%M")))]

        self.stat_cards[0].value_label.setText(str(len(pending_tasks)))
        self.stat_cards[0].note_label.setText(f"{len(overdue_tasks)} overdue, {len(completed_tasks)} completed")
        self.stat_cards[1].value_label.setText(f"{sum(block.duration_minutes for block in today_blocks if not block.is_completed)}m")
        self.stat_cards[1].note_label.setText(f"{sum(block.duration_minutes for block in completed_blocks if block.date == today_str)}m completed today")
        completion = int((len(completed_blocks) / max(len(blocks), 1)) * 100) if blocks else 0
        self.stat_cards[2].value_label.setText(f"{completion}%")
        self.stat_cards[2].note_label.setText(f"{len(completed_blocks)} of {len(blocks)} blocks completed")

        self.summary_body.setText(
            f"{len(tasks)} tasks in the system, {len(pending_tasks)} still active, and {len(upcoming_blocks)} upcoming work blocks."
        )

        upcoming = sorted(upcoming_blocks, key=lambda block: (block.date, block.start_time))[:4]
        task_map = {task.id: task for task in tasks}
        for label, block in zip(self.upcoming_rows, upcoming):
            task = task_map.get(block.task_id)
            task_title = task.title if task else "Unknown task"
            status = "Today" if block.date == today_str else format_deadline(block.date)
            label.setText(f"{status}  {block.start_time}-{block.end_time}  {task_title}")
        for label in self.upcoming_rows[len(upcoming):]:
            label.setText("No upcoming scheduled blocks.")

        soon = sorted(pending_tasks, key=lambda task: (task.deadline, -task.priority, task.remaining_minutes))[:4]
        for label, task in zip(self.task_rows, soon):
            flag = "Overdue" if task.deadline < today_str else format_deadline(task.deadline)
            label.setText(f"{flag}  {task.title}  {task.remaining_minutes}/{task.estimate_minutes} min left")
        for label in self.task_rows[len(soon):]:
            label.setText("No pending tasks.")

    def apply_theme(self, theme: dict[str, str]) -> None:
        self.header.apply_theme(theme)
        self.summary.apply_theme(theme, True)
        self.summary_title.setStyleSheet(f"color: {theme['text']}; background: transparent;")
        self.summary_body.setStyleSheet(f"color: {theme['text_soft']}; background: transparent;")
        self.add_btn.apply_theme(theme)
        for card in self.stat_cards:
            card.apply_theme(theme)
        self.upcoming_card.apply_theme(theme)
        self.tasks_card.apply_theme(theme, True)
        for heading in (self.upcoming_title, self.tasks_title):
            heading.setStyleSheet(f"color: {theme['text']}; background: transparent;")
        for row in self.upcoming_rows:
            row.setStyleSheet(f"color: {theme['text_soft']}; background: transparent; padding: 4px 0;")
        for row in self.task_rows:
            row.setStyleSheet(f"color: {theme['text_soft']}; background: transparent; padding: 4px 0;")


class TasksPage(QWidget):
    def __init__(self, context, add_task_callback, delete_task_callback) -> None:
        super().__init__()
        self.context = context
        self.add_task_callback = add_task_callback
        self.delete_task_callback = delete_task_callback
        self.tasks: list[TaskItem] = []
        self.task_cards: list[TaskCard] = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(16)

        top = QHBoxLayout()
        self.header = SectionHeader("Tasks")
        self.add_btn = CompactButton("Add task", primary=True)
        self.add_btn.clicked.connect(self.add_task_callback)
        top.addWidget(self.header)
        top.addStretch(1)
        top.addWidget(self.add_btn)
        layout.addLayout(top)

        self.list_layout = QVBoxLayout()
        self.list_layout.setSpacing(10)
        layout.addLayout(self.list_layout)
        layout.addStretch(1)

    def refresh_data(self, theme: dict[str, str]) -> None:
        user = self.context.current_user
        if user is None:
            return
        tasks = self.context.tasks.get_all_for_user(user.id)
        tasks = sorted(tasks, key=lambda task: (task.deadline, -task.priority, task.title.lower()))
        self.tasks = [db_task_to_item(task, theme) for task in tasks]
        self.rebuild_list()

    def rebuild_list(self) -> None:
        while self.list_layout.count():
            item = self.list_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        self.task_cards.clear()
        for task in self.tasks:
            card = TaskCard(task, self.edit_task, self.delete_task)
            self.task_cards.append(card)
            self.list_layout.addWidget(card)

    def edit_task(self, task: TaskItem) -> None:
        self.add_task_callback(task)

    def delete_task(self, task: TaskItem) -> None:
        self.delete_task_callback(task)

    def apply_theme(self, theme: dict[str, str]) -> None:
        self.header.apply_theme(theme)
        self.add_btn.apply_theme(theme)
        for task in self.tasks:
            task.tint = priority_tint(theme, task.priority)
        for card in self.task_cards:
            card.apply_theme(theme)


class SchedulePage(QWidget):
    def __init__(self, context, generate_callback, clear_callback, complete_callback) -> None:
        super().__init__()
        self.context = context
        self.generate_callback = generate_callback
        self.clear_callback = clear_callback
        self.complete_callback = complete_callback
        self.block_cards: list[ScheduleBlockCard] = []

        self.header = SectionHeader("Schedule")
        self.generate_btn = CompactButton("Generate schedule", primary=True)
        self.clear_btn = CompactButton("Clear schedule")
        self.generate_btn.clicked.connect(self.generate_callback)
        self.clear_btn.clicked.connect(self.clear_callback)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(16)

        top = QHBoxLayout()
        top.setSpacing(10)
        top.addWidget(self.header)
        top.addStretch(1)
        top.addWidget(self.clear_btn)
        top.addWidget(self.generate_btn)
        layout.addLayout(top)

        self.blocks_layout = QVBoxLayout()
        self.blocks_layout.setSpacing(12)
        layout.addLayout(self.blocks_layout)
        layout.addStretch(1)

    def refresh_data(self) -> None:
        user = self.context.current_user
        if user is None:
            return
        blocks = self.context.schedule.get_range(user.id, date.today().strftime("%Y-%m-%d"), "2100-01-01")
        task_map = {task.id: task for task in self.context.tasks.get_all_for_user(user.id)}

        while self.blocks_layout.count():
            item = self.blocks_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self.block_cards.clear()

        if not blocks:
            empty = QLabel("No schedule generated yet. Add tasks and generate a plan.")
            empty.setFont(app_font(10, 400))
            empty.setStyleSheet("padding: 18px 8px;")
            self.blocks_layout.addWidget(empty)
            self.block_cards = []
            return

        ordered_blocks = sorted(blocks, key=lambda block: (bool(block.is_completed), block.date, block.start_time))
        for block in ordered_blocks:
            task = task_map.get(block.task_id)
            if task is None:
                title = "Archived task"
            else:
                title = task.title
            card = ScheduleBlockCard(block, title, self.complete_callback)
            self.block_cards.append(card)
            self.blocks_layout.addWidget(card)

    def apply_theme(self, theme: dict[str, str]) -> None:
        self.header.apply_theme(theme)
        self.generate_btn.apply_theme(theme)
        self.clear_btn.apply_theme(theme)
        for block in self.block_cards:
            block.apply_theme(theme)
        for label in self.findChildren(QLabel):
            if label not in [card.time_label for card in self.block_cards] and label not in [card.title_label for card in self.block_cards] and label not in [card.meta_label for card in self.block_cards]:
                label.setStyleSheet(f"color: {theme['text_soft']}; background: transparent;")


class FocusPage(QWidget):
    def __init__(self, context, toast_host: ToastHost) -> None:
        super().__init__()
        self.context = context
        self.toast_host = toast_host
        self.monitor: FocusMonitorThread | None = None
        default_focus = int(self.context.settings_store.load().get("focus_minutes", 25))
        self.remaining = default_focus * 60
        self.elapsed_seconds = 0
        self.next_break_reminder_at = 20 * 60
        self.session_applied = False
        self.session_started_at: str | None = None
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(16)

        self.header = SectionHeader("Focus")
        layout.addWidget(self.header)

        shell = QHBoxLayout()
        shell.setSpacing(12)

        self.timer_card = CardFrame(24)
        timer_layout = QVBoxLayout(self.timer_card)
        timer_layout.setContentsMargins(20, 18, 20, 18)
        timer_layout.setSpacing(12)

        self.session_label = QLabel("Current focus session")
        self.session_label.setFont(app_font(10, 600))
        self.task_combo = QComboBox()
        self.task_combo.currentIndexChanged.connect(self.on_task_changed)
        self.duration_spin = QSpinBox()
        self.duration_spin.setRange(5, 240)
        self.duration_spin.setSingleStep(5)
        self.duration_spin.setSuffix(" min")
        self.duration_spin.setValue(default_focus)
        self.duration_spin.valueChanged.connect(self.on_duration_changed)
        selectors = QHBoxLayout()
        selectors.addWidget(self.task_combo, 1)
        selectors.addWidget(self.duration_spin)

        self.clock = QLabel("25:00")
        self.clock.setFont(app_font(42, 600))
        self.clock.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.task_label = QLabel("Choose a task to start")
        self.task_label.setFont(app_font(12, 400))
        self.task_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.progress = QProgressBar()
        self.progress.setRange(0, self.remaining)
        self.progress.setValue(self.remaining)
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(8)

        controls = QHBoxLayout()
        self.start_btn = CompactButton("Start", primary=True)
        self.pause_btn = CompactButton("Pause")
        self.reset_btn = CompactButton("Reset")
        self.start_btn.clicked.connect(lambda: self.start_timer("button"))
        self.pause_btn.clicked.connect(lambda: self.pause_timer("button"))
        self.reset_btn.clicked.connect(lambda: self.reset_timer("button"))
        controls.addWidget(self.start_btn)
        controls.addWidget(self.pause_btn)
        controls.addWidget(self.reset_btn)

        timer_layout.addWidget(self.session_label)
        timer_layout.addLayout(selectors)
        timer_layout.addStretch(1)
        timer_layout.addWidget(self.clock)
        timer_layout.addWidget(self.task_label)
        timer_layout.addWidget(self.progress)
        timer_layout.addStretch(1)
        timer_layout.addLayout(controls)

        self.video_card = CardFrame(24)
        video_layout = QVBoxLayout(self.video_card)
        video_layout.setContentsMargins(20, 18, 20, 18)
        video_layout.setSpacing(10)
        self.video_title = QLabel("Webcam and guidance")
        self.video_title.setFont(app_font(14, 600))
        self.guidance_toggle_btn = CompactButton("Show controls")
        self.guidance_toggle_btn.clicked.connect(self.toggle_guidance_panel)
        title_row = QHBoxLayout()
        title_row.setSpacing(10)
        title_row.addWidget(self.video_title)
        title_row.addStretch(1)
        title_row.addWidget(self.guidance_toggle_btn)
        self.video_status = QLabel("Camera is idle.")
        self.video_status.setFont(app_font(10, 400))
        self.gesture_status = QLabel("Gesture: None")
        self.gesture_status.setFont(app_font(10, 600))
        self.presence_status = QLabel("Engagement: Searching for user")
        self.presence_status.setFont(app_font(10, 500))
        self.preview_card = CardFrame(18)
        preview_layout = QVBoxLayout(self.preview_card)
        preview_layout.setContentsMargins(0, 0, 0, 0)
        self.video_preview = QLabel("Webcam preview")
        self.video_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.video_preview.setFixedSize(420, 220)
        self.video_preview.setFont(app_font(16, 500, "Calypso"))
        preview_layout.addWidget(self.video_preview)
        self.guidance_card = CardFrame(18)
        guidance_layout = QVBoxLayout(self.guidance_card)
        guidance_layout.setContentsMargins(14, 12, 14, 12)
        guidance_layout.setSpacing(8)
        self.gesture_list_title = QLabel("Gesture controls")
        self.gesture_list_title.setFont(app_font(11, 600))
        self.gesture_list = QLabel(
            "\n".join(
                [
                    "1. Palm Wave -> Start focus session",
                    "2. Fist Hold -> Pause session",
                    "3. Thumbs Up -> Play music",
                    "4. Swipe Right -> Next track",
                    "5. Swipe Left -> Previous track",
                    "6. Peace Sign -> Mute sound",
                    "7. Call Gesture -> Mute notifications",
                ]
            )
        )
        self.gesture_list.setWordWrap(True)
        self.gesture_list.setFont(app_font(10, 400))
        self.detection_list_title = QLabel("Detection system")
        self.detection_list_title.setFont(app_font(11, 600))
        self.detection_list = QLabel(
            "\n".join(
                [
                    "1. Prolonged eye closure",
                    "2. Yawning detection",
                    "3. Eye rubbing detection",
                    "4. Tiredness detection (combined fatigue signals)",
                    "5. Slouching detection",
                    "6. Nail biting detection",
                    "7. Mobile phone detection",
                    "8. User presence and engagement tracking",
                ]
            )
        )
        self.detection_list.setWordWrap(True)
        self.detection_list.setFont(app_font(10, 400))
        self.guidance_divider = QFrame()
        self.guidance_divider.setFrameShape(QFrame.Shape.HLine)
        self.guidance_divider.setFixedHeight(1)
        guidance_layout.addWidget(self.gesture_list_title)
        guidance_layout.addWidget(self.gesture_list)
        guidance_layout.addWidget(self.guidance_divider)
        guidance_layout.addWidget(self.detection_list_title)
        guidance_layout.addWidget(self.detection_list)
        self.guidance_card.setVisible(False)
        self.log_title = QLabel("Activity log")
        self.log_title.setFont(app_font(11, 600))
        self.log_list = QListWidget()
        self.log_list.setMinimumHeight(100)
        self.camera_start_btn = CompactButton("Start camera", primary=True)
        self.camera_stop_btn = CompactButton("Stop camera")
        self.camera_start_btn.clicked.connect(self.start_camera)
        self.camera_stop_btn.clicked.connect(self.stop_camera)
        video_controls = QHBoxLayout()
        video_controls.addWidget(self.camera_start_btn)
        video_controls.addWidget(self.camera_stop_btn)

        video_layout.addLayout(title_row)
        video_layout.addWidget(self.video_status)
        video_layout.addWidget(self.gesture_status)
        video_layout.addWidget(self.presence_status)
        video_layout.addWidget(self.preview_card, alignment=Qt.AlignmentFlag.AlignTop)
        video_layout.addWidget(self.guidance_card)
        video_layout.addWidget(self.log_title)
        video_layout.addWidget(self.log_list)
        video_layout.addLayout(video_controls)

        shell.addWidget(self.timer_card, 3)
        shell.addWidget(self.video_card, 2)
        layout.addLayout(shell)

    def refresh_tasks(self) -> None:
        if self.context.current_user is None:
            return
        default_focus = int(self.context.settings_store.load().get("focus_minutes", 25))
        current_id = self.task_combo.currentData()
        self.task_combo.blockSignals(True)
        self.task_combo.clear()
        tasks = self.context.tasks.get_all_for_user(self.context.current_user.id)
        active_tasks = [task for task in tasks if task.remaining_minutes > 0]
        for task in active_tasks:
            label = f"{task.title} ({task.remaining_minutes} min left)"
            self.task_combo.addItem(label, task.id)
        self.task_combo.blockSignals(False)
        if active_tasks:
            index = 0
            for idx in range(self.task_combo.count()):
                if self.task_combo.itemData(idx) == current_id:
                    index = idx
                    break
            self.task_combo.setCurrentIndex(index)
            self.on_task_changed(index)
        else:
            self.task_label.setText("No active tasks available")
            self.duration_spin.blockSignals(True)
            self.duration_spin.setValue(default_focus)
            self.duration_spin.blockSignals(False)
            self.remaining = default_focus * 60
            self.session_applied = False
            self.sync_display()

    def on_task_changed(self, index: int) -> None:
        task_id = self.task_combo.itemData(index)
        if task_id is None:
            return
        task = self.context.tasks.get(task_id)
        if not task:
            return
        default_focus = int(self.context.settings_store.load().get("focus_minutes", 25))
        minutes = max(min(task.remaining_minutes, default_focus), 5)
        self.task_label.setText(task.title)
        self.duration_spin.blockSignals(True)
        self.duration_spin.setValue(minutes)
        self.duration_spin.blockSignals(False)
        self.remaining = minutes * 60
        self.session_applied = False
        self.sync_display()

    def on_duration_changed(self, minutes: int) -> None:
        self.remaining = minutes * 60
        self.session_applied = False
        self.sync_display()

    def format_remaining(self) -> str:
        return f"{self.remaining // 60:02d}:{self.remaining % 60:02d}"

    def start_timer(self, source: str = "button") -> None:
        if self.task_combo.count() == 0:
            self.toast_host.push("No task selected", "Add a task before starting a focus session.", self.window().theme["accent_5"])
            return
        if not self.timer.isActive():
            self.session_applied = False
            self.session_started_at = datetime.utcnow().isoformat()
            if self.elapsed_seconds == 0:
                self.next_break_reminder_at = 20 * 60
            self.timer.start(1000)
            title = "Session started" if source == "button" else "Gesture confirmed"
            body = f"Working on {self.task_label.text()}."
            window = self.window()
            if hasattr(window, "activate_focus_mode"):
                window.activate_focus_mode()
            self.toast_host.push(title, body, self.window().theme["accent_1"])

    def pause_timer(self, source: str = "button") -> None:
        if self.timer.isActive():
            self.timer.stop()
            window = self.window()
            if hasattr(window, "deactivate_focus_mode"):
                window.deactivate_focus_mode()
            title = "Timer paused" if source == "button" else "Gesture pause"
            self.toast_host.push(title, "Session paused. Resume when you are ready.", self.window().theme["accent_2"])

    def reset_timer(self, source: str = "button") -> None:
        self.timer.stop()
        window = self.window()
        if hasattr(window, "deactivate_focus_mode"):
            window.deactivate_focus_mode()
        self.remaining = self.duration_spin.value() * 60
        self.elapsed_seconds = 0
        self.next_break_reminder_at = 20 * 60
        self.session_applied = False
        self.session_started_at = None
        self.sync_display()
        title = "Timer reset" if source == "button" else "Gesture reset"
        self.toast_host.push(title, "The focus timer was reset to the selected duration.", self.window().theme["accent_4"])

    def tick(self) -> None:
        if self.remaining > 0:
            self.remaining -= 1
            self.elapsed_seconds += 1
            settings = self.context.settings_store.load()
            if bool(settings.get("reminders", True)) and self.elapsed_seconds >= self.next_break_reminder_at and self.remaining > 0:
                self.toast_host.push(
                    "Break reminder",
                    "You have been focusing for a while. Stretch, blink, and reset your posture if needed.",
                    self.window().theme["accent_3"],
                )
                self.next_break_reminder_at += 20 * 60
            self.sync_display()
            return
        self.timer.stop()
        window = self.window()
        if hasattr(window, "deactivate_focus_mode"):
            window.deactivate_focus_mode()
        self.apply_session_progress()
        self.toast_host.push("Session complete", "Nice work. Mark the block done or take a break.", self.window().theme["accent_3"])

    def sync_display(self) -> None:
        self.clock.setText(self.format_remaining())
        total = max(self.duration_spin.value() * 60, 1)
        self.progress.setRange(0, total)
        self.progress.setValue(min(self.remaining, total))

    def start_camera(self) -> None:
        app_settings = self.context.settings_store.load()
        if not bool(app_settings.get("monitoring", True)):
            self.set_camera_status("Monitoring is turned off in settings.")
            return
        if self.monitor and self.monitor.isRunning():
            return
        self.monitor = FocusMonitorThread(self)
        self.monitor.frame_ready.connect(self.update_frame)
        self.monitor.status_changed.connect(self.set_camera_status)
        self.monitor.event_detected.connect(self.on_monitor_event)
        self.monitor.gesture_command.connect(self.handle_gesture_command)
        self.monitor.gesture_seen.connect(self.set_gesture_status)
        self.monitor.presence_changed.connect(self.set_presence_status)
        self.monitor.log_message.connect(self.append_log)
        self.monitor.start()
        self.toast_host.push("Camera starting", "Trying to open the webcam and load available detectors.", self.window().theme["accent_3"])

    def stop_camera(self) -> None:
        if self.monitor:
            self.monitor.stop()
            self.monitor = None
        self.video_preview.setPixmap(QPixmap())
        self.video_preview.setText("Webcam preview")
        self.set_camera_status("Camera is idle.")
        self.set_gesture_status("None")
        self.set_presence_status("Searching for user")
        self.toast_host.push("Camera stopped", "Webcam monitoring has been turned off.", self.window().theme["accent_5"])

    def set_camera_status(self, text: str) -> None:
        self.video_status.setText(text)
        self.append_log(text)

    def set_gesture_status(self, text: str) -> None:
        self.gesture_status.setText(f"Gesture: {text}")

    def set_presence_status(self, text: str) -> None:
        self.presence_status.setText(f"Engagement: {text}")

    def toggle_guidance_panel(self) -> None:
        is_visible = self.guidance_card.isVisible()
        self.guidance_card.setVisible(not is_visible)
        self.guidance_toggle_btn.setText("Hide controls" if not is_visible else "Show controls")

    def update_frame(self, image) -> None:
        pixmap = QPixmap.fromImage(image)
        pixmap = pixmap.scaled(
            self.video_preview.size(),
            Qt.AspectRatioMode.KeepAspectRatioByExpanding,
            Qt.TransformationMode.SmoothTransformation,
        )
        self.video_preview.setPixmap(pixmap)

    def on_monitor_event(self, event_type: str, title: str, body: str) -> None:
        user = self.context.current_user
        if user is not None:
            self.context.behavior_events.create(
                BehaviorEvent(
                    id=None,
                    user_id=user.id,
                    event_type=event_type,
                    event_title=title,
                    event_body=body,
                )
            )
        self.toast_host.push(title, body, self.window().theme["accent_2"])
        self.video_status.setText(body)
        self.append_log(f"{title}: {body}")

    def apply_session_progress(self) -> None:
        if self.session_applied:
            return
        task_id = self.task_combo.currentData()
        if task_id is None:
            return
        task = self.context.tasks.get(task_id)
        if not task:
            return
        spent_minutes = self.duration_spin.value()
        task.remaining_minutes = max(task.remaining_minutes - spent_minutes, 0)
        self.context.tasks.update(task)
        user = self.context.current_user
        if user is not None:
            self.context.focus_sessions.create(
                FocusSession(
                    id=None,
                    user_id=user.id,
                    task_id=task.id,
                    duration_minutes=spent_minutes,
                    started_at=self.session_started_at,
                    completed_at=datetime.utcnow().isoformat(),
                )
            )
        self.session_applied = True
        self.elapsed_seconds = 0
        self.next_break_reminder_at = 20 * 60
        self.session_started_at = None
        window = self.window()
        if hasattr(window, "refresh_all"):
            window.refresh_all()
        else:
            self.refresh_tasks()
        self.toast_host.push(
            "Progress saved",
            f"{spent_minutes} minutes were logged to {task.title}.",
            self.window().theme["accent_4"],
        )

    def select_adjacent_task(self, step: int) -> None:
        if self.task_combo.count() == 0:
            return
        next_index = (self.task_combo.currentIndex() + step) % self.task_combo.count()
        self.task_combo.setCurrentIndex(next_index)
        self.toast_host.push(
            "Task changed",
            f"Selected {self.task_label.text()}.",
            self.window().theme["accent_5"],
        )

    def handle_gesture_command(self, command: str, title: str, body: str) -> None:
        if command == "start_timer":
            self.start_timer("gesture")
        elif command == "pause_timer":
            self.pause_timer("gesture")
            window = self.window()
            if hasattr(window, "pause_music"):
                window.pause_music()
        elif command == "reset_timer":
            self.reset_timer("gesture")
        elif command == "play_music":
            window = self.window()
            if hasattr(window, "play_music"):
                window.play_music()
        elif command == "mute_sound":
            window = self.window()
            if hasattr(window, "toggle_music_mute"):
                window.toggle_music_mute()
        elif command == "mute_notifications":
            window = self.window()
            if hasattr(window, "toggle_notification_mute"):
                window.toggle_notification_mute()
        elif command == "previous_track":
            window = self.window()
            if hasattr(window, "previous_music_track"):
                window.previous_music_track()
        elif command == "next_track":
            window = self.window()
            if hasattr(window, "next_music_track"):
                window.next_music_track()
        self.toast_host.push(title, body, self.window().theme["accent_2"])
        self.video_status.setText(body)
        self.append_log(f"{title}: {body}")

    def append_log(self, text: str) -> None:
        if not text:
            return
        if self.log_list.count() and self.log_list.item(0).text() == text:
            return
        self.log_list.insertItem(0, QListWidgetItem(text))
        while self.log_list.count() > 14:
            self.log_list.takeItem(self.log_list.count() - 1)

    def shutdown(self) -> None:
        self.stop_camera()

    def apply_theme(self, theme: dict[str, str]) -> None:
        self.header.apply_theme(theme)
        self.timer_card.apply_theme(theme)
        self.video_card.apply_theme(theme, True)
        self.preview_card.apply_theme(theme)
        self.guidance_card.apply_theme(theme)
        self.session_label.setStyleSheet(f"color: {theme['text_faint']}; background: transparent;")
        self.clock.setStyleSheet(f"color: {theme['text']}; background: transparent;")
        self.task_label.setStyleSheet(f"color: {theme['text_soft']}; background: transparent;")
        self.video_title.setStyleSheet(f"color: {theme['text']}; background: transparent;")
        self.video_status.setStyleSheet(f"color: {theme['text_soft']}; background: transparent;")
        self.gesture_status.setStyleSheet(f"color: {theme['text']}; background: transparent;")
        self.presence_status.setStyleSheet(f"color: {theme['text_soft']}; background: transparent;")
        self.gesture_list_title.setStyleSheet(f"color: {theme['text']}; background: transparent;")
        self.gesture_list.setStyleSheet(f"color: {theme['text_faint']}; background: transparent;")
        self.detection_list_title.setStyleSheet(f"color: {theme['text']}; background: transparent;")
        self.detection_list.setStyleSheet(f"color: {theme['text_faint']}; background: transparent;")
        self.guidance_divider.setStyleSheet(f"background: {theme['border']}; border: none;")
        self.log_title.setStyleSheet(f"color: {theme['text']}; background: transparent;")
        combo_style = f"background: {theme['bg_soft']}; color: {theme['text']}; border: none; border-radius: 12px; padding: 6px 10px;"
        self.task_combo.setStyleSheet(combo_style)
        self.duration_spin.setStyleSheet(combo_style)
        self.video_preview.setStyleSheet(
            f"background: qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 {theme['bg_soft']},stop:1 {theme['card_soft']}); color: {theme['text_faint']}; border-radius: 18px;"
        )
        self.log_list.setStyleSheet(
            f"background: {theme['bg_soft']}; color: {theme['text']}; border: none; border-radius: 16px; padding: 8px;"
        )
        for button in (self.start_btn, self.pause_btn, self.reset_btn, self.camera_start_btn, self.camera_stop_btn, self.guidance_toggle_btn):
            button.apply_theme(theme)
        self.progress.setStyleSheet(
            f"QProgressBar {{ background: {theme['surface_alt']}; border-radius: 4px; border: none; }} QProgressBar::chunk {{ border-radius: 4px; background: qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 {theme['accent_1']},stop:1 {theme['accent_3']}); }}"
        )


class MusicPage(QWidget):
    def __init__(self, context) -> None:
        super().__init__()
        self.context = context
        self.playlist: list[str] = []
        self.current_index = -1
        self.audio_output = QAudioOutput() if QAudioOutput else None
        self.player = QMediaPlayer() if QMediaPlayer else None
        if self.player and self.audio_output:
            self.player.setAudioOutput(self.audio_output)
            self.audio_output.setVolume(0.45)
            self.player.mediaStatusChanged.connect(self.on_media_status_changed)

        self.header = SectionHeader("Music")
        self.card = CardFrame(24)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)
        layout.addWidget(self.header)
        card_layout = QVBoxLayout(self.card)
        card_layout.setContentsMargins(18, 16, 18, 16)
        card_layout.setSpacing(10)

        self.body = QLabel("")
        self.body.setWordWrap(True)
        self.body.setFont(app_font(11, 400))

        self.folder_label = QLabel("No music folder selected")
        self.folder_label.setWordWrap(True)
        self.folder_label.setFont(app_font(10, 400))
        self.pick_folder_btn = CompactButton("Choose folder", primary=True)
        self.reload_btn = CompactButton("Reload folder")
        self.play_btn = CompactButton("Play")
        self.pause_btn = CompactButton("Pause")
        self.prev_btn = CompactButton("Previous")
        self.next_btn = CompactButton("Next")
        self.pick_folder_btn.clicked.connect(self.choose_folder)
        self.reload_btn.clicked.connect(self.reload_folder)
        self.play_btn.clicked.connect(self.play_selected)
        self.pause_btn.clicked.connect(self.pause_track)
        self.prev_btn.clicked.connect(self.previous_track)
        self.next_btn.clicked.connect(self.next_track)

        self.track_list = QListWidget()
        self.track_list.itemDoubleClicked.connect(lambda *_: self.play_selected())
        self.now_playing = QLabel("Nothing playing")
        self.now_playing.setFont(app_font(10, 500))

        self.volume_slider = QSlider(Qt.Orientation.Horizontal)
        self.volume_slider.setRange(0, 100)
        self.volume_slider.setValue(45)
        self.volume_slider.valueChanged.connect(self.on_volume_changed)

        top_row = QHBoxLayout()
        top_row.addWidget(self.pick_folder_btn)
        top_row.addWidget(self.reload_btn)
        top_row.addStretch(1)

        controls = QHBoxLayout()
        controls.addWidget(self.prev_btn)
        controls.addWidget(self.play_btn)
        controls.addWidget(self.pause_btn)
        controls.addWidget(self.next_btn)

        if self.body.text():
            card_layout.addWidget(self.body)
        card_layout.addLayout(top_row)
        card_layout.addWidget(self.folder_label)
        card_layout.addWidget(self.track_list)
        card_layout.addWidget(self.now_playing)
        card_layout.addLayout(controls)
        card_layout.addWidget(self.volume_slider)
        layout.addWidget(self.card)
        layout.addStretch(1)

        settings = self.context.settings_store.load()
        saved_folder = str(settings.get("music_folder", "")).strip()
        if saved_folder:
            self.load_folder(saved_folder)
        else:
            self.sync_from_settings()

    def supported_audio_available(self) -> bool:
        return self.player is not None and self.audio_output is not None

    def choose_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Choose music folder")
        if folder:
            self.load_folder(folder)

    def reload_folder(self) -> None:
        folder = str(self.context.settings_store.load().get("music_folder", "")).strip()
        if folder:
            self.load_folder(folder)
        else:
            self.sync_from_settings()

    def sync_from_settings(self) -> None:
        folder = str(self.context.settings_store.load().get("music_folder", "")).strip()
        if folder:
            self.load_folder(folder)
            return
        self.playlist = []
        self.current_index = -1
        self.track_list.clear()
        self.folder_label.setText("No music folder selected")
        self.now_playing.setText("Nothing playing")
        if self.player:
            self.player.stop()

    def load_folder(self, folder: str) -> None:
        path = Path(folder)
        if not path.exists() or not path.is_dir():
            self.folder_label.setText("Selected music folder is unavailable.")
            self.track_list.clear()
            self.playlist = []
            return

        self.playlist = sorted(
            str(item) for item in path.iterdir() if item.suffix.lower() in {".mp3", ".wav", ".m4a", ".ogg", ".flac"}
        )
        self.track_list.clear()
        for track in self.playlist:
            self.track_list.addItem(Path(track).name)

        settings = self.context.settings_store.load()
        settings["music_folder"] = str(path)
        self.context.settings_store.save(settings)
        self.folder_label.setText(f"Music folder: {path}")
        self.current_index = 0 if self.playlist else -1
        if self.playlist:
            self.track_list.setCurrentRow(0)
            self.now_playing.setText(f"Loaded {len(self.playlist)} tracks.")
        else:
            self.now_playing.setText("No audio files found in this folder.")

    def play_selected(self) -> None:
        if not self.supported_audio_available():
            self.now_playing.setText("Qt multimedia support is unavailable in this environment.")
            return
        if not self.playlist:
            self.now_playing.setText("Choose a folder with audio files first.")
            return
        if self.track_list.currentRow() >= 0:
            self.current_index = self.track_list.currentRow()
        elif self.current_index < 0:
            self.current_index = 0
        track_path = self.playlist[self.current_index]
        self.player.setSource(QUrl.fromLocalFile(track_path))
        self.player.play()
        self.track_list.setCurrentRow(self.current_index)
        self.now_playing.setText(f"Now playing: {Path(track_path).name}")

    def pause_track(self) -> None:
        if self.player:
            self.player.pause()
            self.now_playing.setText("Playback paused")

    def next_track(self) -> None:
        if not self.playlist:
            return
        self.current_index = (max(self.current_index, 0) + 1) % len(self.playlist)
        self.play_selected()

    def previous_track(self) -> None:
        if not self.playlist:
            return
        self.current_index = (max(self.current_index, 0) - 1) % len(self.playlist)
        self.play_selected()

    def on_media_status_changed(self, status) -> None:
        if self.player is None or not self.playlist:
            return
        if status == QMediaPlayer.MediaStatus.EndOfMedia:
            self.next_track()

    def on_volume_changed(self, value: int) -> None:
        if self.audio_output:
            self.audio_output.setVolume(value / 100.0)

    def toggle_mute(self) -> bool | None:
        if self.audio_output is None:
            return None
        currently_muted = self.audio_output.isMuted()
        self.audio_output.setMuted(not currently_muted)
        if not currently_muted:
            self.now_playing.setText("Sound muted")
        else:
            self.now_playing.setText("Sound restored")
        return not currently_muted

    def apply_theme(self, theme: dict[str, str]) -> None:
        self.header.apply_theme(theme)
        self.card.apply_theme(theme)
        self.body.setStyleSheet(f"color: {theme['text_soft']}; background: transparent;")
        self.folder_label.setStyleSheet(f"color: {theme['text_faint']}; background: transparent;")
        self.now_playing.setStyleSheet(f"color: {theme['text']}; background: transparent;")
        self.track_list.setStyleSheet(
            f"background: {theme['bg_soft']}; color: {theme['text']}; border: none; border-radius: 14px; padding: 8px;"
        )
        self.volume_slider.setStyleSheet("background: transparent;")
        for button in (self.pick_folder_btn, self.reload_btn, self.play_btn, self.pause_btn, self.prev_btn, self.next_btn):
            button.apply_theme(theme)


class AnalyticsPage(QWidget):
    def __init__(self, context) -> None:
        super().__init__()
        self.context = context
        self.header = SectionHeader("Analytics")
        self.stat_cards = [
            StatCard("Focus time", "0m", "Scheduled blocks", LIGHT_THEME["accent_3"]),
            StatCard("Tasks done", "0", "Completed tasks", LIGHT_THEME["accent_2"]),
            StatCard("Avg session", "0m", "Average block size", LIGHT_THEME["accent_4"]),
        ]
        self.chart_shell = CardFrame(24)
        self.chart = MiniChart()
        self.chart_title = QLabel("Planned work by day")
        self.chart_title.setFont(app_font(12, 600))
        self.breakdown_card = CardFrame(24)
        self.breakdown_title = QLabel("Workload summary")
        self.breakdown_title.setFont(app_font(12, 600))
        self.breakdown_rows = [QLabel("") for _ in range(4)]

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(16)
        layout.addWidget(self.header)
        stats = QGridLayout()
        stats.setHorizontalSpacing(10)
        for index, card in enumerate(self.stat_cards):
            stats.addWidget(card, 0, index)
        layout.addLayout(stats)

        lower = QHBoxLayout()
        lower.setSpacing(10)
        chart_layout = QVBoxLayout(self.chart_shell)
        chart_layout.setContentsMargins(18, 16, 18, 16)
        chart_layout.addWidget(self.chart_title)
        chart_layout.addWidget(self.chart)
        breakdown_layout = QVBoxLayout(self.breakdown_card)
        breakdown_layout.setContentsMargins(18, 16, 18, 16)
        breakdown_layout.addWidget(self.breakdown_title)
        for row in self.breakdown_rows:
            row.setFont(app_font(10, 400))
            breakdown_layout.addWidget(row)
        breakdown_layout.addStretch(1)
        lower.addWidget(self.chart_shell, 3)
        lower.addWidget(self.breakdown_card, 1)
        layout.addLayout(lower)
        layout.addStretch(1)

    def refresh_data(self) -> None:
        user = self.context.current_user
        if user is None:
            return
        tasks = self.context.tasks.get_all_for_user(user.id)
        blocks = self.context.schedule.get_range(user.id, "0001-01-01", "2100-01-01")
        sessions = self.context.focus_sessions.get_for_user(user.id)
        behavior_events = self.context.behavior_events.get_for_user(user.id)
        today_str = today_iso()
        completed_blocks = [block for block in blocks if block.is_completed]
        upcoming_blocks = [block for block in blocks if not block.is_completed and block.date >= today_str]
        total_completed_minutes = sum(session.duration_minutes for session in sessions)
        total_planned_minutes = sum(block.duration_minutes for block in upcoming_blocks)
        done_tasks = sum(1 for task in tasks if is_task_done(task))
        avg_block = int(total_completed_minutes / len(sessions)) if sessions else 0

        self.stat_cards[0].value_label.setText(f"{total_completed_minutes}m")
        self.stat_cards[0].note_label.setText(f"{total_planned_minutes}m still planned")
        self.stat_cards[1].value_label.setText(str(done_tasks))
        self.stat_cards[1].note_label.setText(f"{len(tasks) - done_tasks} tasks still open")
        self.stat_cards[2].value_label.setText(f"{avg_block}m")
        self.stat_cards[2].note_label.setText(f"{len(sessions)} completed focus sessions")

        planned_by_day: dict[str, int] = {}
        for block in upcoming_blocks:
            planned_by_day[block.date] = planned_by_day.get(block.date, 0) + block.duration_minutes
        day_keys = sorted(planned_by_day.keys())[:7]
        values = [planned_by_day[key] for key in day_keys] or [0]
        peak = max(values) if values else 1
        self.chart.values = [int((value / max(peak, 1)) * 100) for value in values] or [0]
        self.chart.update()

        pending_tasks = sum(1 for task in tasks if task.remaining_minutes > 0)
        overdue = sum(1 for task in tasks if is_task_overdue(task))
        due_today = sum(1 for task in tasks if task.remaining_minutes > 0 and task.deadline == today_str)
        recent_behaviors: dict[str, int] = {}
        for event in behavior_events:
            recent_behaviors[event.event_type] = recent_behaviors.get(event.event_type, 0) + 1
        top_behavior = max(recent_behaviors.items(), key=lambda item: item[1])[0].replace("_", " ") if recent_behaviors else "none"
        self.breakdown_rows[0].setText(f"Pending tasks: {pending_tasks}")
        self.breakdown_rows[1].setText(f"Overdue tasks: {overdue}")
        self.breakdown_rows[2].setText(f"Due today: {due_today}")
        self.breakdown_rows[3].setText(f"Top behavior signal: {top_behavior}")

    def apply_theme(self, theme: dict[str, str]) -> None:
        self.header.apply_theme(theme)
        for card in self.stat_cards:
            card.apply_theme(theme)
        self.chart_shell.apply_theme(theme, True)
        self.breakdown_card.apply_theme(theme, True)
        self.chart_title.setStyleSheet(f"color: {theme['text']}; background: transparent;")
        self.breakdown_title.setStyleSheet(f"color: {theme['text']}; background: transparent;")
        for row in self.breakdown_rows:
            row.setStyleSheet(f"color: {theme['text_soft']}; background: transparent; padding: 3px 0;")
        self.chart.apply_theme(theme)


class SettingsPage(QWidget):
    def __init__(self, save_callback, reset_callback) -> None:
        super().__init__()
        self.save_callback = save_callback
        self.reset_callback = reset_callback
        self.blocker_apps = ["Discord.exe", "Chrome.exe", "Spotify.exe"]
        self.blocked_websites = ["youtube.com", "instagram.com", "reddit.com"]
        self.blocker_labels: list[QLabel] = []
        self.website_labels: list[QLabel] = []

        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 16, 16, 16)
        outer.setSpacing(16)
        self.header = SectionHeader("Settings")
        outer.addWidget(self.header)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        outer.addWidget(self.scroll, 1)

        body = QWidget()
        self.scroll.setWidget(body)
        layout = QVBoxLayout(body)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        self.weights_card = CardFrame(22)
        weights_form = QFormLayout(self.weights_card)
        weights_form.setContentsMargins(18, 16, 18, 16)
        self.priority_weight = QSpinBox()
        self.priority_weight.setRange(0, 100)
        self.priority_weight.setValue(34)
        self.deadline_weight = QSpinBox()
        self.deadline_weight.setRange(0, 100)
        self.deadline_weight.setValue(33)
        self.time_left_weight = QSpinBox()
        self.time_left_weight.setRange(0, 100)
        self.time_left_weight.setValue(33)
        weights_form.addRow("Priority weight (%)", self.priority_weight)
        weights_form.addRow("Deadline weight (%)", self.deadline_weight)
        weights_form.addRow("Time-left weight (%)", self.time_left_weight)

        self.general_card = CardFrame(22)
        general_form = QFormLayout(self.general_card)
        general_form.setContentsMargins(18, 16, 18, 16)
        self.daily_minutes = QSpinBox()
        self.daily_minutes.setRange(60, 900)
        self.daily_minutes.setValue(300)
        self.default_chunk = QSpinBox()
        self.default_chunk.setRange(15, 180)
        self.default_chunk.setValue(90)
        self.focus_minutes = QSpinBox()
        self.focus_minutes.setRange(10, 90)
        self.focus_minutes.setValue(25)
        self.theme_mode = QComboBox()
        self.theme_mode.addItems(["Light", "Dark"])
        general_form.addRow("Daily work minutes", self.daily_minutes)
        general_form.addRow("Default chunk size (min)", self.default_chunk)
        general_form.addRow("Focus session length", self.focus_minutes)
        general_form.addRow("Theme", self.theme_mode)

        self.behavior_card = CardFrame(22)
        behavior_layout = QVBoxLayout(self.behavior_card)
        behavior_layout.setContentsMargins(18, 16, 18, 16)
        self.reminders = QCheckBox("Enable break reminders")
        self.reminders.setChecked(True)
        self.monitoring = QCheckBox("Enable webcam guidance toasts")
        self.monitoring.setChecked(True)
        self.compact_sidebar = QCheckBox("Use compact sidebar spacing")
        self.compact_sidebar.setChecked(True)
        for box in [self.reminders, self.monitoring, self.compact_sidebar]:
            behavior_layout.addWidget(box)

        self.blocker_card = CardFrame(22)
        blocker_layout = QVBoxLayout(self.blocker_card)
        blocker_layout.setContentsMargins(18, 16, 18, 16)
        self.blocker_title = QLabel("Blocked apps")
        self.blocker_title.setFont(app_font(14, 600))
        self.blocker_note = QLabel("Apps listed here can later be targeted by gesture-triggered focus mode.")
        self.blocker_note.setWordWrap(True)
        self.blocker_note.setFont(app_font(10, 400))
        self.blocker_input_row = QHBoxLayout()
        self.blocker_input = QLineEdit("")
        self.blocker_add_btn = CompactButton("Add app", primary=True)
        self.blocker_add_btn.clicked.connect(self.add_blocked_app)
        self.blocker_input_row.addWidget(self.blocker_input, 1)
        self.blocker_input_row.addWidget(self.blocker_add_btn)
        self.blocker_list = QVBoxLayout()
        blocker_layout.addWidget(self.blocker_title)
        blocker_layout.addWidget(self.blocker_note)
        blocker_layout.addLayout(self.blocker_input_row)
        blocker_layout.addLayout(self.blocker_list)
        self.rebuild_blocker_list()

        self.website_card = CardFrame(22)
        website_layout = QVBoxLayout(self.website_card)
        website_layout.setContentsMargins(18, 16, 18, 16)
        self.website_title = QLabel("Website targets")
        self.website_title.setFont(app_font(14, 600))
        self.website_note = QLabel("Website names are stored with your focus profile so browser-related distraction targets are visible in one place.")
        self.website_note.setWordWrap(True)
        self.website_note.setFont(app_font(10, 400))
        self.website_input_row = QHBoxLayout()
        self.website_input = QLineEdit("")
        self.website_add_btn = CompactButton("Add site", primary=True)
        self.website_add_btn.clicked.connect(self.add_blocked_website)
        self.website_input_row.addWidget(self.website_input, 1)
        self.website_input_row.addWidget(self.website_add_btn)
        self.website_list = QVBoxLayout()
        website_layout.addWidget(self.website_title)
        website_layout.addWidget(self.website_note)
        website_layout.addLayout(self.website_input_row)
        website_layout.addLayout(self.website_list)
        self.rebuild_website_list()

        actions = QHBoxLayout()
        self.reset_btn = CompactButton("Reset to defaults")
        self.save_btn = CompactButton("Save preferences", primary=True)
        self.reset_btn.clicked.connect(self.reset_callback)
        self.save_btn.clicked.connect(self.save_callback)
        actions.addStretch(1)
        actions.addWidget(self.reset_btn)
        actions.addWidget(self.save_btn)

        layout.addWidget(self.weights_card)
        layout.addWidget(self.general_card)
        layout.addWidget(self.behavior_card)
        layout.addWidget(self.blocker_card)
        layout.addWidget(self.website_card)
        layout.addLayout(actions)
        layout.addStretch(1)

    def rebuild_blocker_list(self) -> None:
        while self.blocker_list.count():
            item = self.blocker_list.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self.blocker_labels.clear()
        for app in self.blocker_apps:
            row = QLabel(app)
            row.setFont(app_font(10, 400))
            self.blocker_labels.append(row)
            self.blocker_list.addWidget(row)

    def rebuild_website_list(self) -> None:
        while self.website_list.count():
            item = self.website_list.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self.website_labels.clear()
        for site in self.blocked_websites:
            row = QLabel(site)
            row.setFont(app_font(10, 400))
            self.website_labels.append(row)
            self.website_list.addWidget(row)

    def add_blocked_app(self) -> None:
        app_name = self.blocker_input.text().strip()
        if not app_name or app_name in self.blocker_apps:
            return
        self.blocker_apps.append(app_name)
        self.blocker_input.clear()
        self.rebuild_blocker_list()
        self.apply_theme(self.window().theme)

    def add_blocked_website(self) -> None:
        site_name = self.website_input.text().strip()
        if not site_name or site_name in self.blocked_websites:
            return
        self.blocked_websites.append(site_name)
        self.website_input.clear()
        self.rebuild_website_list()
        self.apply_theme(self.window().theme)

    def current_settings(self) -> dict[str, object]:
        return {
            "priority_weight": self.priority_weight.value(),
            "deadline_weight": self.deadline_weight.value(),
            "time_left_weight": self.time_left_weight.value(),
            "daily_minutes": self.daily_minutes.value(),
            "default_chunk": self.default_chunk.value(),
            "focus_minutes": self.focus_minutes.value(),
            "theme_mode": self.theme_mode.currentText(),
            "reminders": self.reminders.isChecked(),
            "monitoring": self.monitoring.isChecked(),
            "compact_sidebar": self.compact_sidebar.isChecked(),
            "blocked_apps": list(self.blocker_apps),
            "blocked_websites": list(self.blocked_websites),
        }

    def load_preferences(self, prefs) -> None:
        self.priority_weight.setValue(prefs.weight_priority)
        self.deadline_weight.setValue(prefs.weight_deadline)
        self.time_left_weight.setValue(prefs.weight_time_left)
        self.default_chunk.setValue(prefs.default_chunk_size)
        self.daily_minutes.setValue(prefs.daily_work_minutes)

    def load_app_settings(self, settings: dict[str, object]) -> None:
        self.focus_minutes.setValue(int(settings.get("focus_minutes", 25)))
        self.theme_mode.setCurrentText(str(settings.get("theme_mode", "Light")))
        self.reminders.setChecked(bool(settings.get("reminders", True)))
        self.monitoring.setChecked(bool(settings.get("monitoring", True)))
        self.compact_sidebar.setChecked(bool(settings.get("compact_sidebar", True)))
        self.blocker_apps = list(settings.get("blocked_apps", ["Discord.exe", "Chrome.exe", "Spotify.exe"]))
        self.blocked_websites = list(settings.get("blocked_websites", ["youtube.com", "instagram.com", "reddit.com"]))
        self.rebuild_blocker_list()
        self.rebuild_website_list()

    def set_defaults(self) -> None:
        self.priority_weight.setValue(34)
        self.deadline_weight.setValue(33)
        self.time_left_weight.setValue(33)
        self.daily_minutes.setValue(300)
        self.default_chunk.setValue(90)
        self.focus_minutes.setValue(25)
        self.theme_mode.setCurrentText("Light")
        self.reminders.setChecked(True)
        self.monitoring.setChecked(True)
        self.compact_sidebar.setChecked(True)
        self.blocker_apps = ["Discord.exe", "Chrome.exe", "Spotify.exe"]
        self.blocked_websites = ["youtube.com", "instagram.com", "reddit.com"]
        self.rebuild_blocker_list()
        self.rebuild_website_list()

    def apply_theme(self, theme: dict[str, str]) -> None:
        self.header.apply_theme(theme)
        self.weights_card.apply_theme(theme)
        self.general_card.apply_theme(theme)
        self.behavior_card.apply_theme(theme, True)
        self.blocker_card.apply_theme(theme)
        self.website_card.apply_theme(theme, True)
        self.scroll.setStyleSheet("background: transparent; border: none;")
        base_style = f"background: {theme['card']}; color: {theme['text']}; border: none; border-radius: 12px; padding: 6px 8px;"
        for widget in [
            self.priority_weight,
            self.deadline_weight,
            self.time_left_weight,
            self.daily_minutes,
            self.default_chunk,
            self.focus_minutes,
            self.theme_mode,
            self.blocker_input,
            self.website_input,
        ]:
            widget.setStyleSheet(base_style)
        for box in [self.reminders, self.monitoring, self.compact_sidebar]:
            box.setStyleSheet(f"color: {theme['text']};")
        self.blocker_title.setStyleSheet(f"color: {theme['text']}; background: transparent;")
        self.blocker_note.setStyleSheet(f"color: {theme['text_soft']}; background: transparent;")
        self.website_title.setStyleSheet(f"color: {theme['text']}; background: transparent;")
        self.website_note.setStyleSheet(f"color: {theme['text_soft']}; background: transparent;")
        for label in self.blocker_labels:
            label.setStyleSheet(f"color: {theme['text']}; background: transparent; padding: 4px 0;")
        for label in self.website_labels:
            label.setStyleSheet(f"color: {theme['text']}; background: transparent; padding: 4px 0;")
        self.blocker_add_btn.apply_theme(theme)
        self.website_add_btn.apply_theme(theme)
        self.reset_btn.apply_theme(theme)
        self.save_btn.apply_theme(theme)
        self.setStyleSheet(f"QLabel {{ color: {theme['text']}; background: transparent; }}")
