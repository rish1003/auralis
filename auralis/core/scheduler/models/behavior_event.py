from datetime import datetime


class BehaviorEvent:
    def __init__(
        self,
        id: int | None,
        user_id: int,
        event_type: str,
        event_title: str,
        event_body: str,
        created_at: str | None = None,
    ):
        self.id = id
        self.user_id = user_id
        self.event_type = event_type
        self.event_title = event_title
        self.event_body = event_body
        self.created_at = created_at or datetime.utcnow().isoformat()
