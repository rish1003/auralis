from __future__ import annotations

from ctypes import byref, c_ulong, create_unicode_buffer, windll
from datetime import datetime
from types import SimpleNamespace
import subprocess
import sys

from PyQt6.QtCore import QTimer, Qt
from PyQt6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QScrollArea,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from auralis.core.context import AppContext
from auralis.core.scheduler.models.task import Task
from auralis.core.theme import DARK_THEME, LIGHT_THEME, app_font
from auralis.ui.components import CompactButton, NavButton, ToastHost
from auralis.ui.pages import (
    AddTaskDialog,
    AnalyticsPage,
    DashboardPage,
    FocusPage,
    MusicPage,
    SchedulePage,
    SettingsPage,
    TasksPage,
    db_task_to_item,
    priority_score,
)


class AuralisWindow(QMainWindow):
    def __init__(self, context: AppContext) -> None:
        super().__init__()
        self.context = context
        self.context.current_user = SimpleNamespace(id=1, username="Local user")
        self.theme = LIGHT_THEME
        self.notifications_muted = False
        self.session_focus_mode_active = False
        self._last_guard_message = ""
        self.focus_guard_timer = QTimer(self)
        self.focus_guard_timer.setInterval(2000)
        self.focus_guard_timer.timeout.connect(self.enforce_focus_guard)

        self.setWindowTitle("Auralis")
        self.resize(1480, 920)
        self.setMinimumSize(1240, 760)

        self._ensure_preferences()
        self._build_ui()
        self.apply_theme(self.theme)
        self.refresh_all()

    def _ensure_preferences(self) -> None:
        prefs = self.context.preferences.get_by_user_id(self.context.current_user.id)
        if prefs is None:
            self.context.preferences.reset_to_defaults(self.context.current_user.id)

    def _build_ui(self) -> None:
        central = QWidget()
        central.setObjectName("CentralShell")
        self.setCentralWidget(central)

        shell = QHBoxLayout(central)
        shell.setContentsMargins(20, 20, 20, 20)
        shell.setSpacing(18)

        self.sidebar = QWidget()
        self.sidebar.setObjectName("SidebarShell")
        self.sidebar.setFixedWidth(240)
        sidebar_layout = QVBoxLayout(self.sidebar)
        sidebar_layout.setContentsMargins(22, 22, 22, 22)
        sidebar_layout.setSpacing(14)

        self.logo = QLabel("Auralis")
        self.logo.setFont(app_font(28, 600, "Calypso"))
        self.subtitle = QLabel("Plan gently. Focus clearly.")
        self.subtitle.setFont(app_font(10, 400))
        sidebar_layout.addWidget(self.logo)
        sidebar_layout.addWidget(self.subtitle)
        sidebar_layout.addSpacing(16)

        self.nav_buttons: dict[str, NavButton] = {}
        for page_name, label in [
            ("dashboard", "Dashboard"),
            ("tasks", "Tasks"),
            ("schedule", "Schedule"),
            ("focus", "Focus"),
            ("analytics", "Analytics"),
            ("music", "Music"),
            ("settings", "Settings"),
        ]:
            button = NavButton(label)
            button.clicked.connect(lambda checked=False, key=page_name: self.show_page(key))
            sidebar_layout.addWidget(button)
            self.nav_buttons[page_name] = button

        sidebar_layout.addStretch(1)
        self.quick_add_btn = CompactButton("Quick add task", primary=True)
        self.quick_add_btn.clicked.connect(self.open_add_task_dialog)
        sidebar_layout.addWidget(self.quick_add_btn)

        self.page_shell = QWidget()
        self.page_shell.setObjectName("PageShell")
        page_shell_layout = QVBoxLayout(self.page_shell)
        page_shell_layout.setContentsMargins(16, 16, 16, 16)

        self.stack = QStackedWidget()
        self.stack.setContentsMargins(0, 0, 0, 0)
        page_shell_layout.addWidget(self.stack)

        self.toast_host = ToastHost(self.page_shell, self.theme)
        self.toast_host.raise_()

        self.dashboard_page = DashboardPage(self.context, self.open_add_task_dialog)
        self.tasks_page = TasksPage(self.context, self.open_add_task_dialog, self.delete_task)
        self.schedule_page = SchedulePage(self.context, self.generate_schedule, self.clear_schedule, self.complete_block)
        self.focus_page = FocusPage(self.context, self.toast_host)
        self.analytics_page = AnalyticsPage(self.context)
        self.music_page = MusicPage(self.context)
        self.settings_page = SettingsPage(self.save_preferences, self.reset_preferences)

        self.pages = {
            "dashboard": self.dashboard_page,
            "tasks": self._wrap_scroll(self.tasks_page),
            "schedule": self._wrap_scroll(self.schedule_page),
            "focus": self.focus_page,
            "analytics": self.analytics_page,
            "music": self.music_page,
            "settings": self.settings_page,
        }

        for name in ["dashboard", "tasks", "schedule", "focus", "analytics", "music", "settings"]:
            self.stack.addWidget(self.pages[name])

        shell.addWidget(self.sidebar)
        shell.addWidget(self.page_shell, 1)
        self.show_page("dashboard")

    def _wrap_scroll(self, widget: QWidget) -> QScrollArea:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setWidget(widget)
        return scroll

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if hasattr(self, "toast_host"):
            self.toast_host.resize(self.page_shell.size())

    def show_page(self, page_name: str) -> None:
        page_order = ["dashboard", "tasks", "schedule", "focus", "analytics", "music", "settings"]
        self.stack.setCurrentIndex(page_order.index(page_name))
        for key, button in self.nav_buttons.items():
            button.setChecked(key == page_name)
            button.apply_theme(self.theme)
        if page_name == "focus":
            self.focus_page.refresh_tasks()
            if bool(self.context.settings_store.load().get("monitoring", True)):
                self.focus_page.start_camera()

    def apply_theme(self, theme: dict[str, str]) -> None:
        self.theme = theme
        app_settings = self.context.settings_store.load()
        self.setStyleSheet(
            f"""
            QMainWindow {{
                background: {theme['bg']};
            }}
            QWidget#CentralShell {{
                background: {theme['bg']};
            }}
            QWidget {{
                color: {theme['text']};
                background: transparent;
            }}
            QScrollArea {{
                background: transparent;
                border: none;
            }}
            """
        )
        self.sidebar.setStyleSheet(
            f"""
            QWidget#SidebarShell {{
                background: {theme['panel']};
                border-radius: 28px;
                border: 1px solid {theme['border']};
            }}
            """
        )
        self.sidebar.setFixedWidth(220 if bool(app_settings.get("compact_sidebar", True)) else 260)
        self.page_shell.setStyleSheet(
            f"""
            QWidget#PageShell {{
                background: {theme['surface']};
                border-radius: 32px;
                border: 1px solid {theme['border']};
            }}
            """
        )
        self.logo.setStyleSheet(f"color: {theme['text']};")
        self.subtitle.setStyleSheet(f"color: {theme['text_soft']};")
        self.quick_add_btn.apply_theme(theme)
        self.toast_host.apply_theme(theme)

        self.dashboard_page.apply_theme(theme)
        self.tasks_page.apply_theme(theme)
        self.schedule_page.apply_theme(theme)
        self.focus_page.apply_theme(theme)
        self.analytics_page.apply_theme(theme)
        self.music_page.apply_theme(theme)
        self.settings_page.apply_theme(theme)
        for button in self.nav_buttons.values():
            button.apply_theme(theme)

    def refresh_all(self) -> None:
        prefs = self.context.preferences.get_by_user_id(self.context.current_user.id)
        next_theme = LIGHT_THEME
        app_settings = self.context.settings_store.load()
        if prefs:
            self.settings_page.load_preferences(prefs)
        self.settings_page.load_app_settings(app_settings)
        theme_name = self.settings_page.theme_mode.currentText()
        next_theme = DARK_THEME if theme_name == "Dark" else LIGHT_THEME
        self.dashboard_page.refresh_data()
        self.tasks_page.refresh_data(next_theme)
        self.schedule_page.refresh_data()
        self.focus_page.refresh_tasks()
        self.analytics_page.refresh_data()
        self.music_page.sync_from_settings()
        self.apply_theme(next_theme)

    def open_add_task_dialog(self, task_item=None) -> None:
        if task_item is not None and getattr(task_item, "db_id", None):
            existing_db_task = self.context.tasks.get(task_item.db_id)
            dialog_task = db_task_to_item(existing_db_task, self.theme) if existing_db_task else task_item
        else:
            existing_db_task = None
            dialog_task = task_item

        dialog = AddTaskDialog(self.theme, dialog_task, self)
        if dialog.exec() != dialog.DialogCode.Accepted:
            return

        built = dialog.build_task()
        now = datetime.utcnow().isoformat()
        if existing_db_task:
            existing_db_task.title = built.title
            existing_db_task.description = built.description
            existing_db_task.estimate_minutes = built.duration
            existing_db_task.remaining_minutes = built.remaining_minutes or 0
            existing_db_task.deadline = built.deadline_iso
            existing_db_task.priority = priority_score(built.priority)
            existing_db_task.updated_at = now
            self.context.tasks.update(existing_db_task)
            self.toast_host.push("Task updated", f"{built.title} was saved.", self.theme["accent_1"])
        else:
            task = Task(
                id=None,
                user_id=self.context.current_user.id,
                title=built.title,
                description=built.description,
                estimate_minutes=built.duration,
                remaining_minutes=built.remaining_minutes or 0,
                deadline=built.deadline_iso,
                priority=priority_score(built.priority),
                created_at=now,
                updated_at=now,
            )
            self.context.tasks.create(task)
            self.toast_host.push("Task created", f"{built.title} was added.", self.theme["accent_3"])

        self.sync_schedule_after_task_change()

    def delete_task(self, task_item) -> None:
        confirm = QMessageBox.question(
            self,
            "Delete task",
            f"Delete '{task_item.title}'?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if confirm != QMessageBox.StandardButton.Yes or task_item.db_id is None:
            return

        self.context.schedule.delete_for_task(task_item.db_id)
        self.context.tasks.delete(task_item.db_id)
        self.toast_host.push("Task deleted", f"{task_item.title} was removed.", self.theme["accent_5"])
        self.sync_schedule_after_task_change()

    def sync_schedule_after_task_change(self) -> None:
        try:
            self.context.scheduler.generate_schedule()
            self.toast_host.push(
                "Schedule refreshed",
                "Task changes were saved and the schedule was rebuilt.",
                self.theme["accent_4"],
            )
        except Exception as exc:
            self.toast_host.push(
                "Task saved",
                f"The task update was saved, but schedule generation needs attention: {exc}",
                self.theme["accent_2"],
            )
        self.refresh_all()

    def generate_schedule(self) -> None:
        try:
            self.context.scheduler.generate_schedule()
        except Exception as exc:
            self.toast_host.push("Schedule error", str(exc), self.theme["accent_2"])
            return
        self.refresh_all()
        self.toast_host.push("Schedule ready", "Tasks were scheduled successfully.", self.theme["accent_1"])
        self.show_page("schedule")

    def clear_schedule(self) -> None:
        confirm = QMessageBox.question(
            self,
            "Clear schedule",
            "Remove all scheduled blocks for this user?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if confirm != QMessageBox.StandardButton.Yes:
            return
        self.context.schedule.delete_for_user(self.context.current_user.id)
        self.refresh_all()
        self.toast_host.push("Schedule cleared", "All scheduled blocks were removed.", self.theme["accent_5"])

    def complete_block(self, block) -> None:
        self.context.scheduler.complete_block(
            {"id": block.id, "task_id": block.task_id, "duration": block.duration_minutes}
        )
        task = self.context.tasks.get(block.task_id)
        self.refresh_all()
        if task and task.remaining_minutes <= 0:
            self.toast_host.push("Task completed", f"{task.title} is now finished.", self.theme["accent_3"])
        else:
            self.toast_host.push("Block completed", "Progress was saved to the task and schedule.", self.theme["accent_3"])

    def save_preferences(self) -> None:
        settings = self.settings_page.current_settings()
        total_weight = settings["priority_weight"] + settings["deadline_weight"] + settings["time_left_weight"]
        if total_weight != 100:
            self.toast_host.push(
                "Weights must total 100",
                "Adjust the three scheduling weights so they add up to 100.",
                self.theme["accent_2"],
            )
            return

        self.context.preferences.set_for_user(
            user_id=self.context.current_user.id,
            weight_priority=settings["priority_weight"],
            weight_deadline=settings["deadline_weight"],
            weight_time_left=settings["time_left_weight"],
            default_chunk_size=settings["default_chunk"],
            daily_work_minutes=settings["daily_minutes"],
        )
        self.context.settings_store.save(
            {
                "theme_mode": settings["theme_mode"],
                "focus_minutes": settings["focus_minutes"],
                "reminders": settings["reminders"],
                "monitoring": settings["monitoring"],
                "compact_sidebar": settings["compact_sidebar"],
                "blocked_apps": settings["blocked_apps"],
                "blocked_websites": settings["blocked_websites"],
                "music_folder": self.context.settings_store.load().get("music_folder", ""),
            }
        )

        self.apply_theme(DARK_THEME if settings["theme_mode"] == "Dark" else LIGHT_THEME)
        if not settings["monitoring"]:
            self.focus_page.stop_camera()
        elif self.stack.currentWidget() is self.focus_page:
            self.focus_page.start_camera()
        self.refresh_all()
        self.toast_host.push("Preferences saved", "Planning settings were updated.", self.theme["accent_1"])

    def reset_preferences(self) -> None:
        self.context.preferences.reset_to_defaults(self.context.current_user.id)
        self.context.settings_store.reset()
        self.settings_page.set_defaults()
        self.apply_theme(LIGHT_THEME)
        self.refresh_all()
        self.toast_host.push("Preferences reset", "Default planning settings are back in place.", self.theme["accent_5"])

    def activate_focus_mode(self) -> None:
        self.session_focus_mode_active = True
        if not self.focus_guard_timer.isActive():
            self.focus_guard_timer.start()
        self.enforce_focus_guard()

    def deactivate_focus_mode(self) -> None:
        self.session_focus_mode_active = False
        self.focus_guard_timer.stop()

    def _guard_feedback(self, title: str, body: str) -> None:
        message = f"{title}: {body}"
        if message == self._last_guard_message:
            return
        self._last_guard_message = message
        self.toast_host.push(title, body, self.theme["accent_4"])

    def _list_running_processes(self) -> list[str]:
        try:
            completed = subprocess.run(
                ["tasklist", "/fo", "csv", "/nh"],
                capture_output=True,
                text=True,
                check=False,
            )
        except Exception:
            return []
        if completed.returncode != 0:
            return []
        process_names: list[str] = []
        for line in completed.stdout.splitlines():
            parts = [part.strip().strip('"') for part in line.split('","')]
            if parts:
                process_names.append(parts[0].strip('"'))
        return process_names

    def _terminate_process(self, image_name: str) -> bool:
        try:
            completed = subprocess.run(
                ["taskkill", "/f", "/im", image_name],
                capture_output=True,
                text=True,
                check=False,
            )
        except Exception:
            return False
        return completed.returncode == 0

    def _matches_blocked_site(self, window_title: str, blocked_site: str) -> bool:
        lowered_title = window_title.lower()
        lowered_site = blocked_site.lower().strip()
        candidates = {lowered_site}
        if lowered_site.startswith("www."):
            candidates.add(lowered_site[4:])
        site_root = lowered_site.replace("www.", "").split(".")[0]
        if site_root:
            candidates.add(site_root)
        return any(candidate and candidate in lowered_title for candidate in candidates)

    def _foreground_window_snapshot(self) -> tuple[str, str]:
        if sys.platform != "win32":
            return "", ""
        try:
            user32 = windll.user32
            kernel32 = windll.kernel32
            hwnd = user32.GetForegroundWindow()
            if not hwnd:
                return "", ""
            length = user32.GetWindowTextLengthW(hwnd)
            title_buffer = create_unicode_buffer(length + 1)
            user32.GetWindowTextW(hwnd, title_buffer, length + 1)
            pid = c_ulong()
            user32.GetWindowThreadProcessId(hwnd, byref(pid))
            process_handle = kernel32.OpenProcess(0x1000, False, pid.value)
            process_name = ""
            if process_handle:
                path_buffer = create_unicode_buffer(260)
                size = c_ulong(len(path_buffer))
                if kernel32.QueryFullProcessImageNameW(process_handle, 0, path_buffer, byref(size)):
                    process_name = path_buffer.value.split("\\")[-1]
                kernel32.CloseHandle(process_handle)
            return title_buffer.value, process_name
        except Exception:
            return "", ""

    def enforce_focus_guard(self) -> None:
        if not self.session_focus_mode_active:
            return
        settings = self.context.settings_store.load()
        blocked_apps = [str(app).strip() for app in settings.get("blocked_apps", []) if str(app).strip()]
        blocked_sites = [str(site).strip() for site in settings.get("blocked_websites", []) if str(site).strip()]
        closed_apps: list[str] = []
        running_processes = {name.lower() for name in self._list_running_processes()}
        for app_name in blocked_apps:
            if app_name.lower() in running_processes and self._terminate_process(app_name):
                closed_apps.append(app_name)
        if closed_apps:
            self._guard_feedback(
                "Focus mode active",
                f"Closed distracting apps: {', '.join(closed_apps[:3])}.",
            )

        if blocked_sites:
            window_title, process_name = self._foreground_window_snapshot()
            browser_processes = {"chrome.exe", "msedge.exe", "firefox.exe", "brave.exe", "opera.exe"}
            matched_site = next((site for site in blocked_sites if self._matches_blocked_site(window_title, site)), None)
            if matched_site and process_name.lower() in browser_processes:
                if self._terminate_process(process_name):
                    self._guard_feedback(
                        "Website blocked",
                        f"Closed {process_name} because {matched_site} was active during focus mode.",
                    )
                    return
            self._guard_feedback(
                "Focus mode active",
                f"Blocked sites are monitored during the session: {', '.join(blocked_sites[:3])}.",
            )

    def play_music(self) -> None:
        self.music_page.play_selected()

    def pause_music(self) -> None:
        self.music_page.pause_track()

    def next_music_track(self) -> None:
        self.music_page.next_track()

    def previous_music_track(self) -> None:
        self.music_page.previous_track()

    def toggle_music_mute(self) -> None:
        muted = self.music_page.toggle_mute()
        if muted is None:
            return
        state = "muted" if muted else "restored"
        self.toast_host.push("Sound updated", f"Music output is now {state}.", self.theme["accent_5"])

    def toggle_notification_mute(self) -> None:
        self.notifications_muted = not self.notifications_muted
        self.toast_host.set_muted(self.notifications_muted)
        if self.notifications_muted:
            self.focus_page.append_log("Notifications muted")
            self.focus_page.video_status.setText("Auralis notifications are muted.")
        else:
            self.toast_host.push("Notifications updated", "Auralis notifications are active again.", self.theme["accent_5"])

    def closeEvent(self, event) -> None:
        self.deactivate_focus_mode()
        self.focus_page.shutdown()
        self.context.db.close()
        super().closeEvent(event)


def run() -> int:
    app = QApplication.instance() or QApplication(sys.argv)
    context = AppContext()
    window = AuralisWindow(context)
    window.show()
    return app.exec()
