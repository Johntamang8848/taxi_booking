"""Domain entities used by every layer of the application."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, time
from enum import Enum


class BookingStatus(str, Enum):
    """The lifecycle of a booking."""

    PENDING = "Pending"
    ASSIGNED = "Assigned"
    COMPLETED = "Completed"
    CANCELLED = "Cancelled"

    @property
    def is_active(self) -> bool:
        """True while the booking can still be changed or fulfilled."""

        return self in (BookingStatus.PENDING, BookingStatus.ASSIGNED)


@dataclass
class Customer:
    customer_id: str
    name: str
    address: str
    phone: str
    email: str
    password_hash: str
    created_at: datetime = field(default_factory=datetime.now)


@dataclass
class Driver:
    driver_id: str
    name: str
    phone: str
    email: str
    username: str
    password_hash: str
    active: bool = True
    created_at: datetime = field(default_factory=datetime.now)

    @property
    def label(self) -> str:
        return f"{self.name} ({self.driver_id})"


@dataclass
class Admin:
    admin_id: str
    name: str
    phone: str
    email: str
    username: str
    password_hash: str
    created_at: datetime = field(default_factory=datetime.now)


@dataclass
class Booking:
    booking_id: str
    customer_id: str
    pickup: str
    dropoff: str
    date: date
    time: time
    driver_id: str = ""
    status: BookingStatus = BookingStatus.PENDING
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)

    @property
    def scheduled_at(self) -> datetime:
        return datetime.combine(self.date, self.time)

    @property
    def route(self) -> str:
        return f"{self.pickup} -> {self.dropoff}"

    def ends_at(self, duration_minutes: int) -> datetime:
        from datetime import timedelta

        return self.scheduled_at + timedelta(minutes=duration_minutes)
