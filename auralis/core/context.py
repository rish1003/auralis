from auralis.core.scheduler.db.db_manager import DBManager
from auralis.core.scheduler.repositories.task_repository import TaskRepository
from auralis.core.scheduler.repositories.schedule_repository import ScheduleRepository
from auralis.core.scheduler.repositories.preferences_repository import PreferencesRepository
from auralis.core.scheduler.repositories.focus_session_repository import FocusSessionRepository
from auralis.core.scheduler.repositories.behavior_event_repository import BehaviorEventRepository
from auralis.core.scheduler.scheduling_service import SchedulingService
from auralis.core.settings_store import SettingsStore


class AppContext:
    def __init__(self):
        self.db = DBManager("auralis.db")

        self.tasks = TaskRepository(self.db)
        self.schedule = ScheduleRepository(self.db)
        self.preferences = PreferencesRepository(self.db)
        self.focus_sessions = FocusSessionRepository(self.db)
        self.behavior_events = BehaviorEventRepository(self.db)
        self.settings_store = SettingsStore()

        self.scheduler = SchedulingService(self)

        self.current_user = None
