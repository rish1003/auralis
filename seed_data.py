from datetime import datetime, timedelta

from auralis.core.context import AppContext
from auralis.core.scheduler.models.task import Task
from auralis.core.scheduler.models.preferences import UserPreferences


def seed():
    ctx = AppContext()

    # 🔹 Fake user
    user_id = 1
    ctx.current_user = type("User", (), {"id": user_id})()

    now = datetime.utcnow().isoformat()

    # 🔹 Preferences
    prefs = ctx.preferences.get_by_user_id(user_id)
    if prefs is None:
        prefs = UserPreferences(
            id=None,
            user_id=user_id,
            weight_priority=40,
            weight_deadline=30,
            weight_time_left=30,
            default_chunk_size=60,
            daily_work_minutes=300,
            created_at=now,
            updated_at=now,
        )
        ctx.preferences.create(prefs)

    # 🔹 Clear old tasks (optional)
    existing = ctx.tasks.get_all_for_user(user_id)
    for t in existing:
        ctx.tasks.delete(t.id)

    # 🔹 Create fake tasks
    today = datetime.now()

    fake_tasks = [
        ("Finish ML Assignment", 180, 1, 5),
        ("Prepare Interview Questions", 120, 2, 4),
        ("Build Auralis UI Polish", 240, 3, 5),
        ("Revise DBMS Concepts", 90, 2, 3),
        ("Workout", 60, 1, 2),
        ("Read Book", 45, 5, 1),
    ]

    for title, minutes, days_ahead, priority in fake_tasks:
        deadline = (today + timedelta(days=days_ahead)).strftime("%Y-%m-%d")

        task = Task(
            id=None,
            user_id=user_id,
            title=title,
            description="Auto-generated task",
            estimate_minutes=minutes,
            remaining_minutes=minutes,
            deadline=deadline,
            priority=priority,
            created_at=now,
            updated_at=now,
        )

        ctx.tasks.create(task)

    print("✅ Seed data inserted successfully!")


if __name__ == "__main__":
    seed()