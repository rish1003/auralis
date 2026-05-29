from datetime import datetime
from auralis.core.scheduler.models.scheduled_block import ScheduledBlock


class ScheduleRepository:
    def __init__(self, db_manager):
        self.conn = db_manager.get_connection()

    def create(self, block: ScheduledBlock):
        cur = self.conn.cursor()
        cur.execute("""
            INSERT INTO scheduled_blocks (
                user_id,
                task_id,
                date,
                start_time,
                end_time,
                duration_minutes,
                is_completed,
                completed_at,
                created_at,
                updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            block.user_id,
            block.task_id,
            block.date,
            block.start_time,
            block.end_time,
            block.duration_minutes,
            block.is_completed,
            block.completed_at,
            block.created_at,
            block.updated_at
        ))
        self.conn.commit()
        return cur.lastrowid

    def get_range(self, user_id: int, start_date: str, end_date: str):
        cur = self.conn.cursor()
        cur.execute("""
            SELECT *
            FROM scheduled_blocks
            WHERE user_id = ?
              AND date BETWEEN ? AND ?
            ORDER BY date ASC, start_time ASC
        """, (user_id, start_date, end_date))

        rows = cur.fetchall()
        return [self._row_to_block(row) for row in rows]

    def delete_for_task(self, task_id: int):
        cur = self.conn.cursor()
        cur.execute("DELETE FROM scheduled_blocks WHERE task_id = ?", (task_id,))
        self.conn.commit()

    def delete_incomplete_for_task(self, task_id: int):
        cur = self.conn.cursor()
        cur.execute(
            "DELETE FROM scheduled_blocks WHERE task_id = ? AND is_completed = 0",
            (task_id,),
        )
        self.conn.commit()

    def delete_for_user(self, user_id: int):
        cur = self.conn.cursor()
        cur.execute("DELETE FROM scheduled_blocks WHERE user_id = ?", (user_id,))
        self.conn.commit()

    def mark_block_completed(self, block_id: int):
        now = datetime.utcnow().isoformat()
        cur = self.conn.cursor()
        cur.execute("""
            UPDATE scheduled_blocks
            SET is_completed = 1,
                completed_at = ?,
                updated_at = ?
            WHERE id = ?
        """, (now, now, block_id))
        self.conn.commit()

    def _row_to_block(self, row):
        return ScheduledBlock(
            id=row["id"],
            user_id=row["user_id"],
            task_id=row["task_id"],
            date=row["date"],
            start_time=row["start_time"],
            end_time=row["end_time"],
            duration_minutes=row["duration_minutes"],
            is_completed=row["is_completed"],
            completed_at=row["completed_at"],
            created_at=row["created_at"],
            updated_at=row["updated_at"]
        )
