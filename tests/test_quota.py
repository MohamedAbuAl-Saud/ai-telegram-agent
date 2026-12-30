from datetime import datetime, timedelta, timezone

from limits.quota import QuotaService

DAY_ONE = datetime(2026, 12, 30, 12, 0, tzinfo=timezone.utc)
DAY_TWO = DAY_ONE + timedelta(days=1)


def build_service(db, moment=DAY_ONE):
    return QuotaService(db, free_daily_minutes=30, clock=lambda: moment)


def test_free_plan_allows_thirty_minutes(db):
    service = build_service(db)
    status = service.status(7)
    assert status.plan == "free"
    assert status.allowed is True
    assert status.limit_seconds == 1800


def test_consumption_blocks_when_limit_reached(db):
    service = build_service(db)
    service.consume(7, 1800)
    status = service.status(7)
    assert status.allowed is False
    assert status.remaining_seconds == 0


def test_window_resets_on_new_day(db):
    service = build_service(db)
    service.consume(7, 1800)
    next_day = QuotaService(db, free_daily_minutes=30, clock=lambda: DAY_TWO)
    status = next_day.status(7)
    assert status.used_seconds == 0
    assert status.allowed is True


def test_plan_switch_raises_limit(db):
    service = build_service(db)
    status = service.set_plan(7, "monthly", days=30)
    assert status.plan == "monthly"
    assert status.limit_seconds == 7200


def test_expired_plan_falls_back_to_free(db):
    service = build_service(db)
    service.set_plan(7, "weekly", days=1)
    later = QuotaService(db, free_daily_minutes=30, clock=lambda: DAY_TWO + timedelta(hours=1))
    status = later.status(7)
    assert status.plan == "free"


def test_unknown_plan_is_rejected(db):
    service = build_service(db)
    try:
        service.set_plan(7, "gold")
    except ValueError as error:
        assert "gold" in str(error)
    else:
        raise AssertionError("expected ValueError")
