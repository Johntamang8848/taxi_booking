"""Shared helpers for the unit and workflow tests."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from pathlib import Path

from taxi.app import TaxiApplication
from taxi.models import Admin, Customer, Driver
from taxi.security import hash_password

FIXTURE_PASSWORD = "Password1"
# A deliberately cheap hash for tests that are not exercising security costs.
FIXTURE_HASH = hash_password(FIXTURE_PASSWORD, iterations=1_000)
FIXED_NOW = datetime(2026, 12, 8, 9, 0)


class FakeClock:
    """A controllable clock so future/past rules are deterministic."""

    def __init__(self, now: datetime = FIXED_NOW) -> None:
        self.current = now

    def __call__(self) -> datetime:
        return self.current

    def advance(self, **kwargs) -> None:
        self.current += timedelta(**kwargs)


def make_app(
    directory: str | Path,
    *,
    seed: bool = False,
    clock: FakeClock | None = None,
    trip_duration_minutes: int = 60,
) -> tuple[TaxiApplication, FakeClock]:
    clock = clock or FakeClock()
    app = TaxiApplication(
        directory,
        seed=seed,
        clock=clock,
        trip_duration_minutes=trip_duration_minutes,
    )
    return app, clock


def add_customer(
    app: TaxiApplication,
    *,
    name: str = "Test Customer",
    email: str = "test.customer@example.com",
    address: str = "1 Test Street, Bedford",
    phone: str = "07700 900401",
) -> Customer:
    return app.customers.add(
        Customer(
            customer_id="",
            name=name,
            address=address,
            phone=phone,
            email=email,
            password_hash=FIXTURE_HASH,
            created_at=app.clock(),
        )
    )


def add_driver(
    app: TaxiApplication,
    *,
    name: str = "Test Driver",
    username: str = "testdriver",
    email: str = "test.driver@example.com",
    phone: str = "07700 900402",
    active: bool = True,
) -> Driver:
    return app.drivers.add(
        Driver(
            driver_id="",
            name=name,
            phone=phone,
            email=email,
            username=username,
            password_hash=FIXTURE_HASH,
            active=active,
            created_at=app.clock(),
        )
    )


def add_admin(
    app: TaxiApplication,
    *,
    name: str = "Test Admin",
    username: str = "testadmin",
    email: str = "test.admin@example.com",
    phone: str = "07700 900403",
) -> Admin:
    return app.admins.add(
        Admin(
            admin_id="",
            name=name,
            phone=phone,
            email=email,
            username=username,
            password_hash=FIXTURE_HASH,
            created_at=app.clock(),
        )
    )


def slot(
    clock: FakeClock,
    *,
    days: int = 1,
    hour: int = 10,
    minute: int = 0,
) -> tuple[date, str]:
    """Return a future date and a HH:MM time relative to the fake clock."""

    return (
        (clock.current + timedelta(days=days)).date(),
        f"{hour:02d}:{minute:02d}",
    )
