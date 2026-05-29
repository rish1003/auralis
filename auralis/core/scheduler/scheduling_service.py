import heapq
from datetime import date, timedelta

from auralis.core.scheduler.models.task import Task
from auralis.core.scheduler.models.scheduled_block import ScheduledBlock


class SchedulingError(Exception):
    pass


class SchedulingService:
    def __init__(self, context):
        self.context = context
        self.work_start_hour = 9

    def generate_schedule(self):
        user = self.context.current_user
        if user is None:
            raise SchedulingError("No current user.")

        tasks = self.context.tasks.get_all_for_user(user.id)
        self.context.schedule.delete_for_user(user.id)

        active_tasks = []
        for t in tasks:
            if t.remaining_minutes > 0:
                active_tasks.append(t)

        if len(active_tasks) == 0:
            return

        today = date.today()

        deadlines = []
        deadline_by_task = {}

        for t in active_tasks:
            d = date.fromisoformat(t.deadline)
            deadlines.append(d)
            deadline_by_task[t.id] = d

        last_deadline = max(deadlines)

        if last_deadline < today:
            raise SchedulingError("All deadlines are in the past.")

        prefs = self.context.preferences.get_by_user_id(user.id)
        if prefs is None:
            raise SchedulingError("No preferences found.")

        w_p = float(prefs.weight_priority)
        w_d = float(prefs.weight_deadline)
        w_t = float(prefs.weight_time_left)

        total_w = w_p + w_d + w_t
        if total_w < 1e-6:
            total_w = 1e-6

        w_p /= total_w
        w_d /= total_w
        w_t /= total_w

        w_s = 0.4

        total_required = sum(t.remaining_minutes for t in active_tasks)

        num_days = (last_deadline - today).days + 1
        total_capacity = num_days * prefs.daily_work_minutes

        if total_required > total_capacity:
            raise SchedulingError(
                f"Not enough time. Required={total_required}, Capacity={total_capacity}"
            )

        remaining_by_task = {t.id: t.remaining_minutes for t in active_tasks}

        blocks_to_insert = []

        current_day = today
        while current_day <= last_deadline:

            candidates = []
            for t in active_tasks:
                rem = remaining_by_task.get(t.id, 0)
                if rem <= 0:
                    continue
                dl = deadline_by_task[t.id]
                if current_day > dl:
                    continue
                candidates.append((t, rem, dl))

            if not candidates:
                current_day += timedelta(days=1)
                continue

            R_max = max(rem for _, rem, _ in candidates)

            L_vals = []
            for _, _, dl in candidates:
                days_left = (dl - current_day).days
                if days_left < 0:
                    days_left = 0
                L_vals.append(days_left)

            L_max = max(L_vals) if L_vals else 0

            day_heap = []
            for (task, rem, dl) in candidates:
                score = self._compute_score(
                    task,
                    current_day,
                    rem,
                    w_p, w_d, w_t,
                    w_s,
                    dl,
                    R_max,
                    L_max,
                    prefs.daily_work_minutes,
                )
                heapq.heappush(day_heap, (-score, dl, task.id, task))

            minutes_left = prefs.daily_work_minutes
            current_start = self.work_start_hour * 60
            chunk_size = prefs.default_chunk_size

            while minutes_left > 0 and day_heap:
                neg_s, dl, tid, task = heapq.heappop(day_heap)
                rem = remaining_by_task.get(tid, 0)

                if rem <= 0 or current_day > dl:
                    continue

                block_minutes = min(rem, chunk_size, minutes_left)

                if block_minutes <= 0:
                    break

                start_str = self._minutes_to_hhmm(current_start)
                end_str = self._minutes_to_hhmm(current_start + block_minutes)

                block = ScheduledBlock(
                    id=None,
                    user_id=user.id,
                    task_id=tid,
                    date=current_day.strftime("%Y-%m-%d"),
                    start_time=start_str,
                    end_time=end_str,
                    duration_minutes=block_minutes,
                    is_completed=0,
                    completed_at=None,
                )

                blocks_to_insert.append(block)

                remaining_by_task[tid] = rem - block_minutes
                minutes_left -= block_minutes
                current_start += block_minutes

                new_rem = remaining_by_task[tid]
                if new_rem > 0 and current_day <= dl:
                    new_score = self._compute_score(
                        task,
                        current_day,
                        new_rem,
                        w_p, w_d, w_t,
                        w_s,
                        dl,
                        R_max,
                        L_max,
                        prefs.daily_work_minutes,
                    )
                    heapq.heappush(day_heap, (-new_score, dl, tid, task))

            current_day += timedelta(days=1)

        for b in blocks_to_insert:
            self.context.schedule.create(b)

    def _compute_score(
        self,
        task: Task,
        current_day,
        remaining,
        w_p,
        w_d,
        w_t,
        w_s,
        deadline,
        R_max,
        L_max,
        daily_work_minutes,
    ):
        priority_norm = task.priority / 5.0

        days_left = (deadline - current_day).days
        if days_left < 0:
            days_left = 0

        d_norm = 1.0 if L_max <= 0 else 1.0 - (days_left / float(L_max + 1))
        t_norm = 1.0 if R_max <= 0 else 1.0 - (remaining / float(R_max + 1))

        slack = days_left * daily_work_minutes - remaining
        if slack >= 0:
            s_penalty = 0.0
        else:
            ratio = abs(slack) / max(remaining, 1)
            if ratio > 1.0:
                ratio = 1.0
            s_penalty = ratio

        return w_p * priority_norm + w_d * d_norm + w_t * t_norm - w_s * s_penalty

    def complete_block(self, block_data: dict):
        block_id = block_data["id"]
        task_id = block_data["task_id"]
        duration = block_data.get("duration", 0)

        self.context.schedule.mark_block_completed(block_id)

        task = self.context.tasks.get(task_id)
        if not task:
            return

        new_remaining = task.remaining_minutes - duration
        if new_remaining < 0:
            new_remaining = 0

        task.remaining_minutes = new_remaining
        self.context.tasks.update(task)

        if task.remaining_minutes <= 0:
            self.context.schedule.delete_incomplete_for_task(task_id)

    def _minutes_to_hhmm(self, total_minutes: int) -> str:
        h = total_minutes // 60
        m = total_minutes % 60
        return f"{h:02d}:{m:02d}"
