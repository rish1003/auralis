from __future__ import annotations

from dataclasses import dataclass


@dataclass
class TaskItem:
    title: str
    description: str
    priority: str
    date_label: str
    duration: int
    category: str
    tint: str
    db_id: int | None = None
    deadline_iso: str = ""
    remaining_minutes: int | None = None

    @property
    def meta(self) -> str:
        remainder = self.remaining_minutes if self.remaining_minutes is not None else self.duration
        return f"{self.date_label} - {remainder}/{self.duration} min - {self.category}"
