"""Application container and storage layout."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Callable

from .config import (
    ADMINS_FILENAME,
    BOOKINGS_FILENAME,
    CUSTOMERS_FILENAME,
    DEFAULT_DATA_DIR,
    DRIVERS_FILENAME,
    TRIP_DURATION_MINUTES,
)
from .repositories import (
    AdminRepository,
    BookingRepository,
    CustomerRepository,
    DriverRepository,
)
from .seed import seed_default_accounts
from .services import AdminService, AuthService, BookingService

Clock = Callable[[], datetime]


@dataclass(frozen=True)
class StoragePaths:
    """The four text files that make up the system's persistent data."""

    data_dir: Path
    customers: Path
    drivers: Path
    admins: Path
    bookings: Path

    @classmethod
    def under(cls, data_dir: Path) -> "StoragePaths":
        return cls(
            data_dir=data_dir,
            customers=data_dir / CUSTOMERS_FILENAME,
            drivers=data_dir / DRIVERS_FILENAME,
            admins=data_dir / ADMINS_FILENAME,
            bookings=data_dir / BOOKINGS_FILENAME,
        )


class TaxiApplication:
    """Wires repositories and services together.

    Both the console and the Tkinter GUI use this object.  Tests can pass a
    temporary data directory and a fixed clock, which makes date-dependent
    behaviour deterministic.
    """

    def __init__(
        self,
        data_dir: str | Path | None = None,
        *,
        seed: bool = True,
        clock: Clock = datetime.now,
        trip_duration_minutes: int = TRIP_DURATION_MINUTES,
    ) -> None:
        self.data_dir = (
            Path(data_dir).expanduser().resolve()
            if data_dir is not None
            else DEFAULT_DATA_DIR
        )
        self.paths = StoragePaths.under(self.data_dir)
        self.clock = clock

        self.customers = CustomerRepository(self.paths.customers)
        self.drivers = DriverRepository(self.paths.drivers)
        self.admins = AdminRepository(self.paths.admins)
        self.bookings = BookingRepository(self.paths.bookings)

        self.auth = AuthService(
            self.customers, self.drivers, self.admins, clock=clock
        )
        self.booking_service = BookingService(
            self.bookings,
            self.customers,
            self.drivers,
            clock=clock,
            trip_duration_minutes=trip_duration_minutes,
        )
        self.admin_service = AdminService(
            self.bookings, self.drivers, self.booking_service
        )

        self.default_accounts_seeded = False
        if seed:
            self.default_accounts_seeded = seed_default_accounts(
                self.drivers, self.admins, clock=clock
            )

    def describe_storage(self) -> str:
        return str(self.data_dir)


def create_app(
    data_dir: str | Path | None = None,
    *,
    seed: bool = True,
    clock: Clock = datetime.now,
    trip_duration_minutes: int = TRIP_DURATION_MINUTES,
) -> TaxiApplication:
    """Convenience factory used by the CLI and by tests."""

    return TaxiApplication(
        data_dir=data_dir,
        seed=seed,
        clock=clock,
        trip_duration_minutes=trip_duration_minutes,
    )
