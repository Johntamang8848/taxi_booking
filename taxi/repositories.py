"""CSV text-file repositories.

Each entity type has one human-readable CSV file.  The repositories hide the
details of reading, writing, ID generation and safe replacement of files from
the services and user interfaces.  Writes go to a temporary file first and are
then atomically moved into place, so a crash cannot leave a half-written file.
"""

from __future__ import annotations

import csv
import os
import re
import tempfile
from abc import ABC, abstractmethod
from datetime import date, datetime, time
from pathlib import Path
from threading import RLock
from typing import ClassVar, Generic, TypeVar

from .errors import DataStorageError, NotFoundError
from .models import Admin, Booking, BookingStatus, Customer, Driver

T = TypeVar("T")


def _read_datetime(row: dict[str, str], field_name: str, path: Path) -> datetime:
    text = row.get(field_name, "").strip()
    try:
        value = datetime.fromisoformat(text)
    except ValueError as exc:
        raise DataStorageError(
            f"{path.name}: '{field_name}' is not a valid timestamp ({text!r})."
        ) from exc
    if value.tzinfo is not None:
        value = value.replace(tzinfo=None)
    return value


def _read_date(row: dict[str, str], field_name: str, path: Path) -> date:
    text = row.get(field_name, "").strip()
    try:
        return date.fromisoformat(text)
    except ValueError as exc:
        raise DataStorageError(
            f"{path.name}: '{field_name}' is not a valid date ({text!r})."
        ) from exc


def _read_time(row: dict[str, str], field_name: str, path: Path) -> time:
    text = row.get(field_name, "").strip()
    try:
        return time.fromisoformat(text)
    except ValueError as exc:
        raise DataStorageError(
            f"{path.name}: '{field_name}' is not a valid time ({text!r})."
        ) from exc


def _read_bool(row: dict[str, str], field_name: str, path: Path) -> bool:
    text = row.get(field_name, "").strip().lower()
    if text in {"1", "true", "yes", "y", "active"}:
        return True
    if text in {"0", "false", "no", "n", "inactive"}:
        return False
    raise DataStorageError(
        f"{path.name}: '{field_name}' must be true or false (found {text!r})."
    )


class CsvRepository(Generic[T], ABC):
    """Base repository for a single CSV file."""

    fieldnames: ClassVar[tuple[str, ...]]
    id_field: ClassVar[str]
    id_prefix: ClassVar[str]

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self._lock = RLock()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._lock:
            if not self.path.exists() or self.path.stat().st_size == 0:
                self._write_rows([])

    # -- persistence -----------------------------------------------------
    def _read_rows(self) -> list[dict[str, str]]:
        with self.path.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            actual_fields = tuple(reader.fieldnames or ())
            if not actual_fields:
                return []
            missing = [
                field for field in self.fieldnames if field not in actual_fields
            ]
            if missing:
                raise DataStorageError(
                    f"{self.path.name} is missing required column(s): "
                    + ", ".join(missing)
                    + "."
                )

            rows: list[dict[str, str]] = []
            seen_ids: set[str] = set()
            for line_number, raw_row in enumerate(reader, start=2):
                if not any(
                    str(value or "").strip() for value in raw_row.values()
                ):
                    continue
                row = {
                    field: str(raw_row.get(field) or "") for field in self.fieldnames
                }
                record_id = row[self.id_field].strip()
                if not record_id:
                    raise DataStorageError(
                        f"{self.path.name}, row {line_number}: "
                        f"missing {self.id_field}."
                    )
                if record_id in seen_ids:
                    raise DataStorageError(
                        f"{self.path.name}: duplicate {self.id_field} "
                        f"{record_id!r}."
                    )
                seen_ids.add(record_id)
                rows.append(row)
            return rows

    def _write_rows(self, rows: list[dict[str, str]]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd, temporary_name = tempfile.mkstemp(
            prefix=f"{self.path.stem}.",
            suffix=".tmp",
            dir=self.path.parent,
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="") as handle:
                writer = csv.DictWriter(
                    handle, fieldnames=self.fieldnames, extrasaction="ignore"
                )
                writer.writeheader()
                for row in rows:
                    writer.writerow(
                        {
                            field: str(row.get(field) or "")
                            for field in self.fieldnames
                        }
                    )
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary_name, self.path)
        except Exception:
            try:
                os.unlink(temporary_name)
            except FileNotFoundError:
                pass
            raise

    # -- public API ------------------------------------------------------
    def list_all(self) -> list[T]:
        with self._lock:
            rows = self._read_rows()
            entities: list[T] = []
            for row in rows:
                try:
                    entities.append(self.from_row(row))
                except DataStorageError:
                    raise
                except (KeyError, TypeError, ValueError) as exc:
                    raise DataStorageError(
                        f"Could not read a record from {self.path.name}: {exc}"
                    ) from exc
            return entities

    def get(self, entity_id: str) -> T | None:
        target = str(entity_id or "").strip()
        if not target:
            return None
        for entity in self.list_all():
            if str(getattr(entity, self.id_field)) == target:
                return entity
        return None

    def count(self) -> int:
        return len(self.list_all())

    def add(self, entity: T) -> T:
        with self._lock:
            rows = self._read_rows()
            current_id = str(getattr(entity, self.id_field) or "").strip()
            existing_ids = {row[self.id_field] for row in rows}
            if current_id:
                if current_id in existing_ids:
                    raise DataStorageError(
                        f"{self.id_field} {current_id!r} already exists in "
                        f"{self.path.name}."
                    )
            else:
                current_id = self._generate_id(existing_ids)
                setattr(entity, self.id_field, current_id)
            rows.append(self.to_row(entity))
            self._write_rows(rows)
            return entity

    def update(self, entity: T) -> T:
        with self._lock:
            rows = self._read_rows()
            target = str(getattr(entity, self.id_field))
            for index, row in enumerate(rows):
                if row[self.id_field] == target:
                    rows[index] = self.to_row(entity)
                    self._write_rows(rows)
                    return entity
            raise NotFoundError(
                f"{target} was not found in {self.path.name}."
            )

    def delete(self, entity_id: str) -> bool:
        with self._lock:
            rows = self._read_rows()
            target = str(entity_id or "").strip()
            kept = [row for row in rows if row[self.id_field] != target]
            if len(kept) == len(rows):
                return False
            self._write_rows(kept)
            return True

    def _generate_id(self, existing_ids: set[str]) -> str:
        pattern = re.compile(rf"^{re.escape(self.id_prefix)}(\d+)$")
        numbers = []
        for value in existing_ids:
            match = pattern.match(value)
            if match:
                numbers.append(int(match.group(1)))
        return f"{self.id_prefix}{max(numbers, default=0) + 1:04d}"

    @abstractmethod
    def from_row(self, row: dict[str, str]) -> T:
        """Convert one CSV row into a domain object."""

    @abstractmethod
    def to_row(self, entity: T) -> dict[str, str]:
        """Convert a domain object into one CSV row."""


class CustomerRepository(CsvRepository[Customer]):
    fieldnames = (
        "customer_id",
        "name",
        "address",
        "phone",
        "email",
        "password_hash",
        "created_at",
    )
    id_field = "customer_id"
    id_prefix = "C"

    def from_row(self, row: dict[str, str]) -> Customer:
        return Customer(
            customer_id=row["customer_id"],
            name=row["name"],
            address=row["address"],
            phone=row["phone"],
            email=row["email"],
            password_hash=row["password_hash"],
            created_at=_read_datetime(row, "created_at", self.path),
        )

    def to_row(self, entity: Customer) -> dict[str, str]:
        return {
            "customer_id": entity.customer_id,
            "name": entity.name,
            "address": entity.address,
            "phone": entity.phone,
            "email": entity.email,
            "password_hash": entity.password_hash,
            "created_at": entity.created_at.isoformat(timespec="seconds"),
        }

    def get_by_email(self, email: str) -> Customer | None:
        target = str(email or "").strip().casefold()
        for customer in self.list_all():
            if customer.email.casefold() == target:
                return customer
        return None


class DriverRepository(CsvRepository[Driver]):
    fieldnames = (
        "driver_id",
        "name",
        "phone",
        "email",
        "username",
        "password_hash",
        "active",
        "created_at",
    )
    id_field = "driver_id"
    id_prefix = "D"

    def from_row(self, row: dict[str, str]) -> Driver:
        return Driver(
            driver_id=row["driver_id"],
            name=row["name"],
            phone=row["phone"],
            email=row["email"],
            username=row["username"],
            password_hash=row["password_hash"],
            active=_read_bool(row, "active", self.path),
            created_at=_read_datetime(row, "created_at", self.path),
        )

    def to_row(self, entity: Driver) -> dict[str, str]:
        return {
            "driver_id": entity.driver_id,
            "name": entity.name,
            "phone": entity.phone,
            "email": entity.email,
            "username": entity.username,
            "password_hash": entity.password_hash,
            "active": "true" if entity.active else "false",
            "created_at": entity.created_at.isoformat(timespec="seconds"),
        }

    def get_by_username(self, username: str) -> Driver | None:
        target = str(username or "").strip().casefold()
        for driver in self.list_all():
            if driver.username.casefold() == target:
                return driver
        return None

    def list_active(self) -> list[Driver]:
        return [driver for driver in self.list_all() if driver.active]


class AdminRepository(CsvRepository[Admin]):
    fieldnames = (
        "admin_id",
        "name",
        "phone",
        "email",
        "username",
        "password_hash",
        "created_at",
    )
    id_field = "admin_id"
    id_prefix = "A"

    def from_row(self, row: dict[str, str]) -> Admin:
        return Admin(
            admin_id=row["admin_id"],
            name=row["name"],
            phone=row["phone"],
            email=row["email"],
            username=row["username"],
            password_hash=row["password_hash"],
            created_at=_read_datetime(row, "created_at", self.path),
        )

    def to_row(self, entity: Admin) -> dict[str, str]:
        return {
            "admin_id": entity.admin_id,
            "name": entity.name,
            "phone": entity.phone,
            "email": entity.email,
            "username": entity.username,
            "password_hash": entity.password_hash,
            "created_at": entity.created_at.isoformat(timespec="seconds"),
        }

    def get_by_username(self, username: str) -> Admin | None:
        target = str(username or "").strip().casefold()
        for admin in self.list_all():
            if admin.username.casefold() == target:
                return admin
        return None


class BookingRepository(CsvRepository[Booking]):
    fieldnames = (
        "booking_id",
        "customer_id",
        "pickup",
        "dropoff",
        "date",
        "time",
        "driver_id",
        "status",
        "created_at",
        "updated_at",
    )
    id_field = "booking_id"
    id_prefix = "B"

    def from_row(self, row: dict[str, str]) -> Booking:
        try:
            status = BookingStatus(row["status"].strip())
        except ValueError as exc:
            allowed = ", ".join(status.value for status in BookingStatus)
            raise DataStorageError(
                f"{self.path.name}: invalid booking status "
                f"{row['status']!r} (expected one of: {allowed})."
            ) from exc
        return Booking(
            booking_id=row["booking_id"],
            customer_id=row["customer_id"],
            pickup=row["pickup"],
            dropoff=row["dropoff"],
            date=_read_date(row, "date", self.path),
            time=_read_time(row, "time", self.path),
            driver_id=row["driver_id"],
            status=status,
            created_at=_read_datetime(row, "created_at", self.path),
            updated_at=_read_datetime(row, "updated_at", self.path),
        )

    def to_row(self, entity: Booking) -> dict[str, str]:
        return {
            "booking_id": entity.booking_id,
            "customer_id": entity.customer_id,
            "pickup": entity.pickup,
            "dropoff": entity.dropoff,
            "date": entity.date.isoformat(),
            "time": entity.time.strftime("%H:%M"),
            "driver_id": entity.driver_id,
            "status": entity.status.value,
            "created_at": entity.created_at.isoformat(timespec="seconds"),
            "updated_at": entity.updated_at.isoformat(timespec="seconds"),
        }

    def list_for_customer(self, customer_id: str) -> list[Booking]:
        return [
            booking
            for booking in self.list_all()
            if booking.customer_id == customer_id
        ]

    def list_for_driver(self, driver_id: str) -> list[Booking]:
        return [
            booking
            for booking in self.list_all()
            if booking.driver_id == driver_id
        ]
