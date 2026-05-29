from datetime import datetime


class ScheduledBlock:
    def __init__(
        self,
        id: int | None,
        user_id: int,
        task_id: int,
        date: str,
        start_time: str,
        end_time: str,
        duration_minutes: int,
        is_completed: int = 0,
        completed_at: str | None = None,
        created_at: str | None = None,
        updated_at: str | None = None,
    ):
        self.id = id
        self.user_id = user_id
        self.task_id = task_id
        self.date = date
        self.start_time = start_time
        self.end_time = end_time
        self.duration_minutes = duration_minutes
        self.is_completed = is_completed
        self.completed_at = completed_at

        self.created_at = created_at or datetime.utcnow().isoformat()
        self.updated_at = updated_at or datetime.utcnow().isoformat()