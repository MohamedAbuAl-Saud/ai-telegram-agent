from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

DEFAULT_PLANS = {
    "free": {"daily_minutes": 30, "label": "Free", "price": "0"},
    "weekly": {"daily_minutes": 60, "label": "Weekly", "price": "3 USD"},
    "monthly": {"daily_minutes": 120, "label": "Monthly", "price": "8 USD"},
    "quarterly": {"daily_minutes": 180, "label": "3 months", "price": "18 USD"},
    "biannual": {"daily_minutes": 240, "label": "6 months", "price": "30 USD"},
}


def utcnow():
    return datetime.now(timezone.utc)


@dataclass
class QuotaStatus:
    user_id: int
    plan: str
    allowed: bool
    used_seconds: int
    limit_seconds: int
    remaining_seconds: int
    window_start: str
    reset_at: str
    plan_expires_at: str = ""

    def summary(self):
        if self.used_seconds < 60:
            used = f"{self.used_seconds}s"
        else:
            used = f"{round(self.used_seconds / 60, 1)} min"
        return f"plan={self.plan} used={used} of {round(self.limit_seconds / 60)} min resets={self.reset_at}"


class QuotaService:
    def __init__(self, db, free_daily_minutes=30, plans=None, clock=None):
        self.db = db
        self.plans = dict(plans or DEFAULT_PLANS)
        self.plans.setdefault("free", {"daily_minutes": free_daily_minutes, "label": "Free", "price": "0"})
        self.plans["free"]["daily_minutes"] = int(free_daily_minutes)
        self.clock = clock or utcnow

    def _plan_limits(self, plan):
        entry = self.plans.get(plan) or self.plans["free"]
        return int(entry["daily_minutes"]) * 60

    def _next_reset(self, moment):
        start_of_day = moment.replace(hour=0, minute=0, second=0, microsecond=0)
        return start_of_day + timedelta(days=1)

    def _load(self, user_id):
        row = self.db.fetchone("SELECT * FROM usage WHERE user_id = ?", (int(user_id),))
        return row

    def _ensure_row(self, user_id, moment):
        row = self._load(user_id)
        if row is None:
            self.db.execute(
                "INSERT INTO usage (user_id, plan, used_seconds, window_start, plan_expires_at) VALUES (?, ?, 0, ?, ?)",
                (int(user_id), "free", moment.date().isoformat(), ""),
            )
            row = self._load(user_id)
        return row

    def _roll_window(self, user_id, row, moment):
        today = moment.date().isoformat()
        if row["window_start"] != today:
            self.db.execute(
                "UPDATE usage SET used_seconds = 0, window_start = ? WHERE user_id = ?",
                (today, int(user_id)),
            )
            return self._load(user_id)
        return row

    def _active_plan(self, user_id, row, moment):
        plan = row["plan"] or "free"
        expires = row["plan_expires_at"] or ""
        if plan != "free" and expires:
            try:
                expiry = datetime.fromisoformat(expires)
            except ValueError:
                expiry = None
            if expiry is not None and expiry <= moment:
                self.db.execute("UPDATE usage SET plan = 'free', plan_expires_at = '' WHERE user_id = ?", (int(user_id),))
                return "free"
        return plan

    def status(self, user_id):
        moment = self.clock()
        row = self._ensure_row(user_id, moment)
        row = self._roll_window(user_id, row, moment)
        plan = self._active_plan(user_id, row, moment)
        limit_seconds = self._plan_limits(plan)
        used_seconds = int(row["used_seconds"])
        remaining = max(0, limit_seconds - used_seconds)
        return QuotaStatus(
            user_id=int(user_id),
            plan=plan,
            allowed=remaining > 0,
            used_seconds=used_seconds,
            limit_seconds=limit_seconds,
            remaining_seconds=remaining,
            window_start=row["window_start"],
            reset_at=self._next_reset(moment).isoformat(timespec="minutes"),
            plan_expires_at=row["plan_expires_at"] or "",
        )

    def consume(self, user_id, seconds):
        moment = self.clock()
        row = self._ensure_row(user_id, moment)
        row = self._roll_window(user_id, row, moment)
        plan = self._active_plan(user_id, row, moment)
        limit_seconds = self._plan_limits(plan)
        spent = max(0, int(seconds))
        new_total = min(limit_seconds, int(row["used_seconds"]) + spent)
        self.db.execute("UPDATE usage SET used_seconds = ? WHERE user_id = ?", (new_total, int(user_id)))
        return self.status(user_id)

    def set_plan(self, user_id, plan, days=None):
        if plan not in self.plans:
            raise ValueError(f"unknown plan: {plan}")
        moment = self.clock()
        expires = ""
        if days:
            expires = (moment + timedelta(days=int(days))).isoformat(timespec="seconds")
        self._ensure_row(user_id, moment)
        self.db.execute(
            "UPDATE usage SET plan = ?, plan_expires_at = ?, used_seconds = 0 WHERE user_id = ?",
            (plan, expires, int(user_id)),
        )
        return self.status(user_id)

    def reset(self, user_id):
        self.db.execute("UPDATE usage SET used_seconds = 0 WHERE user_id = ?", (int(user_id),))
        return self.status(user_id)
