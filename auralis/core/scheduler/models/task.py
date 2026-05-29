from datetime import datetime


class Task:
    def __init__(
        self,
        id: int | None,
        user_id: int,
        title: str,
        description: str,
        estimate_minutes: int,
        remaining_minutes: int,
        deadline: str,
        priority: int,
        created_at: str | None = None,
        updated_at: str | None = None,
    ):
        self.id = id
        self.user_id = user_id
        self.title = title
        self.description = description
        self.estimate_minutes = estimate_minutes
        self.remaining_minutes = remaining_minutes
        self.deadline = deadline
        self.priority = priority

        self.created_at = created_at or datetime.utcnow().isoformat()
        self.updated_at = updated_at or datetime.utcnow().isoformat()