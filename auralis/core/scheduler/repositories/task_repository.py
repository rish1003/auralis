from datetime import datetime
from auralis.core.scheduler.models.task import Task


class TaskRepository:
    def __init__(self, db_manager):
        self.conn = db_manager.get_connection()

    def create(self, task: Task):
        cur = self.conn.cursor()
        cur.execute("""
            INSERT INTO tasks (
                user_id,
                title,
                description,
                estimate_minutes,
                remaining_minutes,
                deadline,
                priority,
                created_at,
                updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            task.user_id,
            task.title,
            task.description,
            task.estimate_minutes,
            task.remaining_minutes,
            task.deadline,
            task.priority,
            task.created_at,
            task.updated_at
        ))
        self.conn.commit()
        return cur.lastrowid

    def get(self, task_id: int):
        cur = self.conn.cursor()
        cur.execute("SELECT * FROM tasks WHERE id = ?", (task_id,))
        row = cur.fetchone()

        if not row:
            return None

        return Task(
            id=row["id"],
            user_id=row["user_id"],
            title=row["title"],
            description=row["description"],
            estimate_minutes=row["estimate_minutes"],
            remaining_minutes=row["remaining_minutes"],
            deadline=row["deadline"],
            priority=row["priority"],
            created_at=row["created_at"],
            updated_at=row["updated_at"]
        )

    def get_all_for_user(self, user_id: int):
        cur = self.conn.cursor()
        cur.execute("SELECT * FROM tasks WHERE user_id = ?", (user_id,))
        rows = cur.fetchall()

        tasks = []
        for r in rows:
            tasks.append(Task(
                id=r["id"],
                user_id=r["user_id"],
                title=r["title"],
                description=r["description"],
                estimate_minutes=r["estimate_minutes"],
                remaining_minutes=r["remaining_minutes"],
                deadline=r["deadline"],
                priority=r["priority"],
                created_at=r["created_at"],
                updated_at=r["updated_at"],
            ))
        return tasks

    def update(self, task: Task):
        task.updated_at = datetime.utcnow().isoformat()

        rem = task.remaining_minutes if task.remaining_minutes is not None else task.estimate_minutes

        cur = self.conn.cursor()
        cur.execute("""
            UPDATE tasks
            SET
                title = ?,
                description = ?,
                estimate_minutes = ?,
                remaining_minutes = ?,
                deadline = ?,
                priority = ?,
                updated_at = ?
            WHERE id = ?
        """, (
            task.title,
            task.description,
            task.estimate_minutes,
            rem,
            task.deadline,
            task.priority,
            task.updated_at,
            task.id,
        ))
        self.conn.commit()

    def delete(self, task_id: int):
        cur = self.conn.cursor()
        cur.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
        self.conn.commit()
