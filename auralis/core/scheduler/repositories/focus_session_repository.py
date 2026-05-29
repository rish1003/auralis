from auralis.core.scheduler.models.focus_session import FocusSession


class FocusSessionRepository:
    def __init__(self, db_manager):
        self.conn = db_manager.get_connection()

    def create(self, session: FocusSession):
        cur = self.conn.cursor()
        cur.execute(
            """
            INSERT INTO focus_sessions (
                user_id,
                task_id,
                duration_minutes,
                started_at,
                completed_at
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                session.user_id,
                session.task_id,
                session.duration_minutes,
                session.started_at,
                session.completed_at,
            ),
        )
        self.conn.commit()
        return cur.lastrowid

    def get_for_user(self, user_id: int):
        cur = self.conn.cursor()
        cur.execute(
            """
            SELECT *
            FROM focus_sessions
            WHERE user_id = ?
            ORDER BY completed_at DESC
            """,
            (user_id,),
        )
        rows = cur.fetchall()
        return [
            FocusSession(
                id=row["id"],
                user_id=row["user_id"],
                task_id=row["task_id"],
                duration_minutes=row["duration_minutes"],
                started_at=row["started_at"],
                completed_at=row["completed_at"],
            )
            for row in rows
        ]
