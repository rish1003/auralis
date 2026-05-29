from auralis.core.scheduler.models.preferences import UserPreferences
# core/preferences_repository.py
from datetime import datetime



class PreferencesRepository:
    def __init__(self, db_manager):
        self.conn = db_manager.get_connection()
    def _row_to_model(self, row) -> UserPreferences:
        return UserPreferences(
            id=row["id"],
            user_id=row["user_id"],
            weight_priority=row["weight_priority"],
            weight_deadline=row["weight_deadline"],
            weight_time_left=row["weight_time_left"],
            default_chunk_size=row["default_chunk_size"],
            daily_work_minutes=row["daily_work_minutes"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )
    def get_by_user_id(self, user_id: int) -> UserPreferences | None:
        cur = self.conn.cursor()
        cur.execute(
            "SELECT * FROM user_preferences WHERE user_id = ?",
            (user_id,),
        )
        row = cur.fetchone()
        if not row:
            return None
        return self._row_to_model(row)

    def create(self, prefs: UserPreferences) -> int:
        cur = self.conn.cursor()
        cur.execute(
            """
            INSERT INTO user_preferences (
                user_id,
                weight_priority,
                weight_deadline,
                weight_time_left,
                default_chunk_size,
                daily_work_minutes,
                created_at,
                updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                prefs.user_id,
                prefs.weight_priority,
                prefs.weight_deadline,
                prefs.weight_time_left,
                prefs.default_chunk_size,
                prefs.daily_work_minutes,
                prefs.created_at,
                prefs.updated_at,
            ),
        )
        self.conn.commit()
        prefs_id = cur.lastrowid
        return prefs_id

    def set_for_user(
        self,
        user_id: int,
        weight_priority: int,
        weight_deadline: int,
        weight_time_left: int,
        default_chunk_size: int,
        daily_work_minutes: int,
    ) -> UserPreferences:
        existing = self.get_by_user_id(user_id)
        now = datetime.utcnow().isoformat()

        if existing is None:
            prefs = UserPreferences(
                id=None,
                user_id=user_id,
                weight_priority=weight_priority,
                weight_deadline=weight_deadline,
                weight_time_left=weight_time_left,
                default_chunk_size=default_chunk_size,
                daily_work_minutes=daily_work_minutes,
                created_at=now,
                updated_at=now,
            )
            prefs.id = self.create(prefs)
            return prefs

        # Update existing row
        cur = self.conn.cursor()
        cur.execute(
            """
            UPDATE user_preferences
            SET
                weight_priority = ?,
                weight_deadline = ?,
                weight_time_left = ?,
                default_chunk_size = ?,
                daily_work_minutes = ?,
                updated_at = ?
            WHERE user_id = ?
            """,
            (
                weight_priority,
                weight_deadline,
                weight_time_left,
                default_chunk_size,
                daily_work_minutes,
                now,
                user_id,
            ),
        )
        self.conn.commit()

        existing.weight_priority = weight_priority
        existing.weight_deadline = weight_deadline
        existing.weight_time_left = weight_time_left
        existing.default_chunk_size = default_chunk_size
        existing.daily_work_minutes = daily_work_minutes
        existing.updated_at = now

        return existing

    def reset_to_defaults(self, user_id: int) -> UserPreferences:
        existing = self.get_by_user_id(user_id)
        now = datetime.utcnow().isoformat()

        default_priority = 34
        default_deadline = 33
        default_time_left = 33
        default_chunk = 90
        default_daily = 300

        if existing is None:
            prefs = UserPreferences(
                id=None,
                user_id=user_id,
                weight_priority=default_priority,
                weight_deadline=default_deadline,
                weight_time_left=default_time_left,
                default_chunk_size=default_chunk,
                daily_work_minutes=default_daily,
                created_at=now,
                updated_at=now,
            )
            prefs.id = self.create(prefs)
            return prefs

        cur = self.conn.cursor()
        cur.execute(
            """
            UPDATE user_preferences
            SET
                weight_priority = ?,
                weight_deadline = ?,
                weight_time_left = ?,
                default_chunk_size = ?,
                daily_work_minutes = ?,
                updated_at = ?
            WHERE user_id = ?
            """,
            (
                default_priority,
                default_deadline,
                default_time_left,
                default_chunk,
                default_daily,
                now,
                user_id,
            ),
        )
        self.conn.commit()

        existing.weight_priority = default_priority
        existing.weight_deadline = default_deadline
        existing.weight_time_left = default_time_left
        existing.default_chunk_size = default_chunk
        existing.daily_work_minutes = default_daily
        existing.updated_at = now

        return existing
