from auralis.core.scheduler.models.behavior_event import BehaviorEvent


class BehaviorEventRepository:
    def __init__(self, db_manager):
        self.conn = db_manager.get_connection()

    def create(self, event: BehaviorEvent):
        cur = self.conn.cursor()
        cur.execute(
            """
            INSERT INTO behavior_events (
                user_id,
                event_type,
                event_title,
                event_body,
                created_at
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                event.user_id,
                event.event_type,
                event.event_title,
                event.event_body,
                event.created_at,
            ),
        )
        self.conn.commit()
        return cur.lastrowid

    def get_for_user(self, user_id: int):
        cur = self.conn.cursor()
        cur.execute(
            """
            SELECT *
            FROM behavior_events
            WHERE user_id = ?
            ORDER BY created_at DESC
            """,
            (user_id,),
        )
        rows = cur.fetchall()
        return [
            BehaviorEvent(
                id=row["id"],
                user_id=row["user_id"],
                event_type=row["event_type"],
                event_title=row["event_title"],
                event_body=row["event_body"],
                created_at=row["created_at"],
            )
            for row in rows
        ]
