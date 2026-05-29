from datetime import datetime


class FocusSession:
    def __init__(
        self,
        id: int | None,
        user_id: int,
        task_id: int | None,
        duration_minutes: int,
        started_at: str | None = None,
        completed_at: str | None = None,
    ):
        self.id = id
        self.user_id = user_id
        self.task_id = task_id
        self.duration_minutes = duration_minutes
        self.started_at = started_at or datetime.utcnow().isoformat()
        self.completed_at = completed_at or datetime.utcnow().isoformat()
