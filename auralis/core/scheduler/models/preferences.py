from datetime import datetime


class UserPreferences:
    def __init__(
        self,
        id: int | None,
        user_id: int,
        weight_priority: int,
        weight_deadline: int,
        weight_time_left: int,
        default_chunk_size: int,
        daily_work_minutes: int,
        created_at: str | None = None,
        updated_at: str | None = None,
    ):
        self.id = id
        self.user_id = user_id
        self.weight_priority = weight_priority
        self.weight_deadline = weight_deadline
        self.weight_time_left = weight_time_left
        self.default_chunk_size = default_chunk_size
        self.daily_work_minutes = daily_work_minutes

        self.created_at = created_at or datetime.utcnow().isoformat()
        self.updated_at = updated_at or datetime.utcnow().isoformat()