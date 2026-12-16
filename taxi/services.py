"""Business logic for authentication, bookings and administration."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Callable

from .config import TRIP_DURATION_MINUTES
from .errors import (
    AuthenticationError,
    ConflictError,
    NotFoundError,
    OperationNotAllowedError,
    PermissionDeniedError,
    ValidationError,
)
from .formatting import format_booking_slot, format_time
from .models import Admin, Booking, BookingStatus, Customer, Driver
from .repositories import (
    AdminRepository,
    BookingRepository,
    CustomerRepository,
    DriverRepository,
)
from .security import hash_password, verify_password
from .validation import (
    ensure_future,
    parse_date,
    parse_time,
    validate_address,
    validate_email,
    validate_location,
    validate_name,
    validate_password,
    validate_phone,
)

Clock = Callable[[], datetime]


def _booking_reference(value: object) -> str:
    reference = str(value or "").strip().upper()
    if not reference:
        raise ValidationError("Enter a booking reference.")
    return reference


class AuthService:
    """Registration and login for each role."""

    def __init__(
        self,
        customers: CustomerRepository,
        drivers: DriverRepository,
        admins: AdminRepository,
        *,
        clock: Clock = datetime.now,
    ) -> None:
        self._customers = customers
        self._drivers = drivers
        self._admins = admins
        self._clock = clock

    def register_customer(
        self,
        name: object,
        address: object,
        phone: object,
        email: object,
        password: object,
    ) -> Customer:
        clean_name = validate_name(name)
        clean_address = validate_address(address)
        clean_phone = validate_phone(phone)
        clean_email = validate_email(email)
        clean_password = validate_password(password)

        if self._customers.get_by_email(clean_email) is not None:
            raise ConflictError(
                "An account with that email address already exists. "
                "Please log in instead."
            )

        customer = Customer(
            customer_id="",
            name=clean_name,
            address=clean_address,
            phone=clean_phone,
            email=clean_email,
            password_hash=hash_password(clean_password),
            created_at=self._clock(),
        )
        return self._customers.add(customer)

    def login_customer(self, email: object, password: object) -> Customer:
        email_key = str(email or "").strip().casefold()
        customer = (
            self._customers.get_by_email(email_key) if email_key else None
        )
        if customer is None or not verify_password(
            password if isinstance(password, str) else "",
            customer.password_hash,
        ):
            raise AuthenticationError("Invalid email address or password.")
        return customer

    def login_driver(self, username: object, password: object) -> Driver:
        username_key = str(username or "").strip().casefold()
        driver = (
            self._drivers.get_by_username(username_key) if username_key else None
        )
        if driver is None or not verify_password(
            password if isinstance(password, str) else "",
            driver.password_hash,
        ):
            raise AuthenticationError("Invalid username or password.")
        if not driver.active:
            raise AuthenticationError(
                "This driver account is inactive. Contact an administrator."
            )
        return driver

    def login_admin(self, username: object, password: object) -> Admin:
        username_key = str(username or "").strip().casefold()
        admin = (
            self._admins.get_by_username(username_key) if username_key else None
        )
        if admin is None or not verify_password(
            password if isinstance(password, str) else "",
            admin.password_hash,
        ):
            raise AuthenticationError("Invalid username or password.")
        return admin


class BookingService:
    """Customer booking rules and driver schedule checks."""

    def __init__(
        self,
        bookings: BookingRepository,
        customers: CustomerRepository,
        drivers: DriverRepository,
        *,
        clock: Clock = datetime.now,
        trip_duration_minutes: int = TRIP_DURATION_MINUTES,
    ) -> None:
        if trip_duration_minutes < 1:
            raise ValueError("trip_duration_minutes must be positive.")
        self._bookings = bookings
        self._customers = customers
        self._drivers = drivers
        self._clock = clock
        self.trip_duration_minutes = trip_duration_minutes

    # -- queries ---------------------------------------------------------
    def now(self) -> datetime:
        return self._clock()

    def get_booking(self, booking_id: object) -> Booking:
        reference = _booking_reference(booking_id)
        booking = self._bookings.get(reference)
        if booking is None:
            raise NotFoundError(f"Booking {reference} was not found.")
        return booking

    def list_customer_bookings(self, customer_id: str) -> list[Booking]:
        bookings = self._bookings.list_for_customer(customer_id)
        return sorted(bookings, key=lambda item: (item.scheduled_at, item.booking_id))

    def list_upcoming_for_driver(self, driver_id: str) -> list[Booking]:
        if self._drivers.get(driver_id) is None:
            raise NotFoundError("Driver account not found.")
        now = self.now()
        bookings = [
            booking
            for booking in self._bookings.list_for_driver(driver_id)
            if booking.status is BookingStatus.ASSIGNED
            and booking.scheduled_at >= now
        ]
        return sorted(bookings, key=lambda item: (item.scheduled_at, item.booking_id))

    def list_all_for_driver(self, driver_id: str) -> list[Booking]:
        if self._drivers.get(driver_id) is None:
            raise NotFoundError("Driver account not found.")
        bookings = [
            booking
            for booking in self._bookings.list_for_driver(driver_id)
            if booking.status is not BookingStatus.CANCELLED
        ]
        return sorted(bookings, key=lambda item: (item.scheduled_at, item.booking_id))

    def driver_conflicts(
        self,
        driver_id: str,
        start: datetime,
        *,
        exclude_booking_id: str = "",
    ) -> list[Booking]:
        """Return active bookings for a driver that overlap the given start."""

        requested_end = start + timedelta(minutes=self.trip_duration_minutes)
        conflicts: list[Booking] = []
        for booking in self._bookings.list_all():
            if booking.booking_id == exclude_booking_id:
                continue
            if booking.driver_id != driver_id:
                continue
            if not booking.status.is_active:
                continue
            existing_start = booking.scheduled_at
            existing_end = existing_start + timedelta(
                minutes=self.trip_duration_minutes
            )
            if existing_start < requested_end and start < existing_end:
                conflicts.append(booking)
        return sorted(
            conflicts, key=lambda item: (item.scheduled_at, item.booking_id)
        )

    def is_driver_available(
        self,
        driver_id: str,
        start: datetime,
        *,
        exclude_booking_id: str = "",
    ) -> bool:
        return not self.driver_conflicts(
            driver_id, start, exclude_booking_id=exclude_booking_id
        )

    # -- customer actions -------------------------------------------------
    def create_booking(
        self,
        customer_id: str,
        pickup: object,
        dropoff: object,
        date_value: object,
        time_value: object,
    ) -> Booking:
        if self._customers.get(customer_id) is None:
            raise NotFoundError("Customer account not found.")

        clean_pickup = validate_location(pickup, "Pickup location")
        clean_dropoff = validate_location(dropoff, "Drop-off location")
        if clean_pickup.casefold() == clean_dropoff.casefold():
            raise ValidationError(
                "Pickup and drop-off locations must be different."
            )

        trip_date = parse_date(date_value)
        trip_time = parse_time(time_value)
        now = self.now()
        ensure_future(trip_date, trip_time, now)

        booking = Booking(
            booking_id="",
            customer_id=customer_id,
            pickup=clean_pickup,
            dropoff=clean_dropoff,
            date=trip_date,
            time=trip_time,
            status=BookingStatus.PENDING,
            created_at=now,
            updated_at=now,
        )
        return self._bookings.add(booking)

    def update_booking(
        self,
        booking_id: object,
        customer_id: str,
        *,
        pickup: object | None = None,
        dropoff: object | None = None,
        date_value: object | None = None,
        time_value: object | None = None,
    ) -> Booking:
        booking = self.get_booking(booking_id)
        self._require_owner(booking, customer_id)
        if not booking.status.is_active:
            raise OperationNotAllowedError(
                f"Booking {booking.booking_id} is {booking.status.value.lower()} "
                "and can no longer be changed."
            )
        now = self.now()
        if booking.scheduled_at <= now:
            raise OperationNotAllowedError("Past bookings cannot be changed.")

        new_pickup = (
            validate_location(pickup, "Pickup location")
            if pickup is not None
            else booking.pickup
        )
        new_dropoff = (
            validate_location(dropoff, "Drop-off location")
            if dropoff is not None
            else booking.dropoff
        )
        if new_pickup.casefold() == new_dropoff.casefold():
            raise ValidationError(
                "Pickup and drop-off locations must be different."
            )

        new_date = (
            parse_date(date_value) if date_value is not None else booking.date
        )
        new_time = (
            parse_time(time_value) if time_value is not None else booking.time
        )
        new_start = ensure_future(new_date, new_time, now)

        if booking.driver_id:
            conflicts = self.driver_conflicts(
                booking.driver_id,
                new_start,
                exclude_booking_id=booking.booking_id,
            )
            if conflicts:
                driver = self._drivers.get(booking.driver_id)
                driver_name = driver.name if driver else booking.driver_id
                raise ConflictError(
                    f"{driver_name} is already booked on "
                    f"{format_booking_slot(conflicts[0])}. Choose a different "
                    "time or ask an administrator to reassign the trip."
                )

        booking.pickup = new_pickup
        booking.dropoff = new_dropoff
        booking.date = new_date
        booking.time = new_time
        booking.updated_at = now
        return self._bookings.update(booking)

    def cancel_booking(self, booking_id: object, customer_id: str) -> Booking:
        booking = self.get_booking(booking_id)
        self._require_owner(booking, customer_id)
        if not booking.status.is_active:
            raise OperationNotAllowedError(
                f"Booking {booking.booking_id} is {booking.status.value.lower()} "
                "and cannot be cancelled again."
            )
        now = self.now()
        if booking.scheduled_at <= now:
            raise OperationNotAllowedError("Past bookings cannot be cancelled.")

        booking.status = BookingStatus.CANCELLED
        booking.updated_at = now
        return self._bookings.update(booking)

    def complete_booking(self, booking_id: object, driver_id: str) -> Booking:
        booking = self.get_booking(booking_id)
        if not booking.driver_id or booking.driver_id != driver_id:
            raise PermissionDeniedError(
                "This trip is not assigned to your driver account."
            )
        if booking.status is BookingStatus.COMPLETED:
            raise OperationNotAllowedError("This trip is already completed.")
        if booking.status is not BookingStatus.ASSIGNED:
            raise OperationNotAllowedError(
                "Only assigned trips can be marked as completed."
            )

        booking.status = BookingStatus.COMPLETED
        booking.updated_at = self.now()
        return self._bookings.update(booking)

    # -- helpers ---------------------------------------------------------
    def _require_owner(self, booking: Booking, customer_id: str) -> None:
        if booking.customer_id != customer_id:
            raise PermissionDeniedError(
                "This booking belongs to a different customer."
            )


class AdminService:
    """Administrator views, driver assignment and overlap prevention."""

    def __init__(
        self,
        bookings: BookingRepository,
        drivers: DriverRepository,
        booking_service: BookingService,
    ) -> None:
        self._bookings = bookings
        self._drivers = drivers
        self._booking_service = booking_service

    # -- dashboards ------------------------------------------------------
    def list_all_bookings(self) -> list[Booking]:
        return sorted(
            self._bookings.list_all(),
            key=lambda item: (item.scheduled_at, item.booking_id),
        )

    def list_drivers(self) -> list[Driver]:
        return sorted(
            self._drivers.list_all(),
            key=lambda item: (not item.active, item.name.casefold(), item.driver_id),
        )

    def list_assignable_bookings(self) -> list[Booking]:
        now = self._booking_service.now()
        return [
            booking
            for booking in self.list_all_bookings()
            if booking.status.is_active and booking.scheduled_at > now
        ]

    def driver_schedule(self, driver_id: str) -> list[Booking]:
        if self._drivers.get(driver_id) is None:
            raise NotFoundError("Driver account not found.")
        return self._booking_service.list_all_for_driver(driver_id)

    def get_driver(self, driver_id: str) -> Driver:
        driver = self._drivers.get(driver_id)
        if driver is None:
            raise NotFoundError("Driver account not found.")
        return driver

    # -- assignment ------------------------------------------------------
    def list_available_drivers(self, booking_id: object) -> list[Driver]:
        booking = self._booking_service.get_booking(booking_id)
        self._ensure_assignable(booking)
        available = [
            driver
            for driver in self._drivers.list_active()
            if self._booking_service.is_driver_available(
                driver.driver_id,
                booking.scheduled_at,
                exclude_booking_id=booking.booking_id,
            )
        ]
        return sorted(available, key=lambda item: (item.name.casefold(), item.driver_id))

    def assign_driver(self, booking_id: object, driver_id: str) -> Booking:
        booking = self._booking_service.get_booking(booking_id)
        self._ensure_assignable(booking)

        driver = self._drivers.get(str(driver_id or "").strip())
        if driver is None:
            raise NotFoundError("Driver account not found.")
        if not driver.active:
            raise OperationNotAllowedError(
                f"{driver.name}'s account is inactive and cannot be assigned."
            )
        if (
            booking.status is BookingStatus.ASSIGNED
            and booking.driver_id == driver.driver_id
        ):
            raise OperationNotAllowedError(
                f"Booking {booking.booking_id} is already assigned to "
                f"{driver.name}."
            )

        conflicts = self._booking_service.driver_conflicts(
            driver.driver_id,
            booking.scheduled_at,
            exclude_booking_id=booking.booking_id,
        )
        if conflicts:
            conflict = conflicts[0]
            conflict_end = conflict.ends_at(
                self._booking_service.trip_duration_minutes
            )
            raise ConflictError(
                f"Cannot assign {driver.name}: they already have booking "
                f"{conflict.booking_id} on {format_booking_slot(conflict)} "
                f"({format_time(conflict.time)}-{format_time(conflict_end.time())}). "
                f"Each trip reserves {self._booking_service.trip_duration_minutes} "
                "minutes, so the trips would overlap."
            )

        booking.driver_id = driver.driver_id
        booking.status = BookingStatus.ASSIGNED
        booking.updated_at = self._booking_service.now()
        return self._bookings.update(booking)

    def unassign_driver(self, booking_id: object) -> Booking:
        booking = self._booking_service.get_booking(booking_id)
        if booking.status is not BookingStatus.ASSIGNED:
            raise OperationNotAllowedError(
                "Only assigned bookings can be unassigned."
            )
        if booking.scheduled_at <= self._booking_service.now():
            raise OperationNotAllowedError(
                "Past bookings cannot be unassigned."
            )
        booking.driver_id = ""
        booking.status = BookingStatus.PENDING
        booking.updated_at = self._booking_service.now()
        return self._bookings.update(booking)

    def _ensure_assignable(self, booking: Booking) -> None:
        if not booking.status.is_active:
            raise OperationNotAllowedError(
                f"Booking {booking.booking_id} is "
                f"{booking.status.value.lower()} and cannot be assigned."
            )
        if booking.scheduled_at <= self._booking_service.now():
            raise OperationNotAllowedError(
                "Only upcoming bookings can be assigned to a driver."
            )
