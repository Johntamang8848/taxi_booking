"""Tests for customer booking rules and driver schedules."""

from __future__ import annotations

import tempfile
import unittest
from datetime import timedelta
from pathlib import Path

from taxi.errors import (
    ConflictError,
    NotFoundError,
    OperationNotAllowedError,
    PermissionDeniedError,
    ValidationError,
)
from taxi.models import BookingStatus

from tests.helpers import (
    FIXED_NOW,
    FakeClock,
    add_customer,
    add_driver,
    make_app,
    slot,
)


class BookingTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self._temp = tempfile.TemporaryDirectory()
        self.addCleanup(self._temp.cleanup)
        self.directory = Path(self._temp.name)
        self.app, self.clock = make_app(self.directory)
        self.service = self.app.booking_service
        self.customer = add_customer(self.app)
        self.other_customer = add_customer(
            self.app,
            name="Other Customer",
            email="other@example.com",
            phone="07700 900402",
        )

    def create(
        self,
        *,
        customer_id: str | None = None,
        days: int = 1,
        hour: int = 10,
        minute: int = 0,
        pickup: str = "Bedford Railway Station",
        dropoff: str = "Luton Airport",
    ):
        trip_date, trip_time = slot(
            self.clock, days=days, hour=hour, minute=minute
        )
        return self.service.create_booking(
            customer_id or self.customer.customer_id,
            pickup,
            dropoff,
            trip_date,
            trip_time,
        )


class CreateBookingTests(BookingTestCase):
    def test_creates_a_pending_booking(self) -> None:
        booking = self.create()
        self.assertEqual(booking.booking_id, "B0001")
        self.assertEqual(booking.customer_id, self.customer.customer_id)
        self.assertEqual(booking.pickup, "Bedford Railway Station")
        self.assertEqual(booking.dropoff, "Luton Airport")
        self.assertIs(booking.status, BookingStatus.PENDING)
        self.assertEqual(booking.driver_id, "")
        self.assertEqual(booking.created_at, FIXED_NOW)
        self.assertEqual(booking.updated_at, FIXED_NOW)

    def test_trims_locations(self) -> None:
        booking = self.create(
            pickup="  Bedford   Station ", dropoff=" Luton   Airport "
        )
        self.assertEqual(booking.pickup, "Bedford Station")
        self.assertEqual(booking.dropoff, "Luton Airport")

    def test_same_pickup_and_dropoff_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValidationError, "must be different"):
            self.create(pickup="Bedford Station", dropoff=" bedford station ")

    def test_unknown_customer_is_rejected(self) -> None:
        with self.assertRaisesRegex(NotFoundError, "Customer"):
            self.create(customer_id="C9999")

    def test_past_slot_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValidationError, "future"):
            self.service.create_booking(
                self.customer.customer_id,
                "Bedford Station",
                "Luton Airport",
                self.clock.current.date(),
                "08:59",
            )

    def test_slot_exactly_now_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValidationError, "future"):
            self.service.create_booking(
                self.customer.customer_id,
                "Bedford Station",
                "Luton Airport",
                self.clock.current.date(),
                "09:00",
            )

    def test_invalid_date_and_time_are_rejected(self) -> None:
        with self.assertRaisesRegex(ValidationError, "YYYY-MM-DD"):
            self.service.create_booking(
                self.customer.customer_id,
                "Bedford Station",
                "Luton Airport",
                "tomorrow",
                "10:00",
            )
        with self.assertRaisesRegex(ValidationError, "HH:MM"):
            self.service.create_booking(
                self.customer.customer_id,
                "Bedford Station",
                "Luton Airport",
                (self.clock.current + timedelta(days=1)).date(),
                "25:99",
            )

    def test_short_locations_are_rejected(self) -> None:
        with self.assertRaisesRegex(ValidationError, "Pickup location"):
            self.create(pickup="A", dropoff="Luton Airport")


class QueryBookingTests(BookingTestCase):
    def test_get_booking_is_case_insensitive(self) -> None:
        booking = self.create()
        self.assertEqual(
            self.service.get_booking(booking.booking_id.lower()).booking_id,
            booking.booking_id,
        )

    def test_get_unknown_booking(self) -> None:
        with self.assertRaisesRegex(NotFoundError, "B9999"):
            self.service.get_booking("B9999")

    def test_empty_booking_reference_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValidationError, "reference"):
            self.service.get_booking("   ")

    def test_customer_bookings_are_sorted_by_time(self) -> None:
        later = self.create(hour=16)
        earlier = self.create(hour=8)
        bookings = self.service.list_customer_bookings(
            self.customer.customer_id
        )
        self.assertEqual(
            [booking.booking_id for booking in bookings],
            [earlier.booking_id, later.booking_id],
        )

    def test_records_are_isolated_per_customer(self) -> None:
        self.create()
        self.create(customer_id=self.other_customer.customer_id)
        self.assertEqual(
            len(self.service.list_customer_bookings(self.customer.customer_id)),
            1,
        )
        self.assertEqual(
            len(
                self.service.list_customer_bookings(
                    self.other_customer.customer_id
                )
            ),
            1,
        )


class UpdateBookingTests(BookingTestCase):
    def test_customer_can_update_an_upcoming_booking(self) -> None:
        booking = self.create()
        new_date, new_time = slot(self.clock, days=2, hour=15, minute=30)
        updated = self.service.update_booking(
            booking.booking_id,
            self.customer.customer_id,
            pickup="Bedford Bus Station",
            dropoff="Milton Keynes Central",
            date_value=new_date,
            time_value=new_time,
        )
        self.assertEqual(updated.pickup, "Bedford Bus Station")
        self.assertEqual(updated.dropoff, "Milton Keynes Central")
        self.assertEqual(updated.date, new_date)
        self.assertEqual(updated.time.hour, 15)
        self.assertEqual(updated.time.minute, 30)
        self.assertEqual(updated.updated_at, FIXED_NOW)
        self.assertIs(updated.status, BookingStatus.PENDING)

    def test_partial_update_keeps_other_fields(self) -> None:
        booking = self.create()
        updated = self.service.update_booking(
            booking.booking_id,
            self.customer.customer_id,
            pickup="Bedford Bus Station",
        )
        self.assertEqual(updated.pickup, "Bedford Bus Station")
        self.assertEqual(updated.dropoff, "Luton Airport")
        self.assertEqual(updated.date, booking.date)
        self.assertEqual(updated.time, booking.time)

    def test_other_customer_cannot_update_booking(self) -> None:
        booking = self.create()
        with self.assertRaisesRegex(PermissionDeniedError, "different customer"):
            self.service.update_booking(
                booking.booking_id,
                self.other_customer.customer_id,
                pickup="Somewhere Else",
            )

    def test_past_booking_cannot_be_updated(self) -> None:
        booking = self.create()
        self.clock.advance(days=2)
        with self.assertRaisesRegex(OperationNotAllowedError, "Past bookings"):
            self.service.update_booking(
                booking.booking_id,
                self.customer.customer_id,
                pickup="Somewhere Else",
            )

    def test_cancelled_booking_cannot_be_updated(self) -> None:
        booking = self.create()
        self.service.cancel_booking(
            booking.booking_id, self.customer.customer_id
        )
        with self.assertRaisesRegex(OperationNotAllowedError, "cancelled"):
            self.service.update_booking(
                booking.booking_id,
                self.customer.customer_id,
                pickup="Somewhere Else",
            )

    def test_update_to_same_locations_is_rejected(self) -> None:
        booking = self.create()
        with self.assertRaisesRegex(ValidationError, "must be different"):
            self.service.update_booking(
                booking.booking_id,
                self.customer.customer_id,
                dropoff="Bedford Railway Station",
            )

    def test_update_cannot_move_assigned_booking_into_a_conflict(self) -> None:
        driver = add_driver(self.app)
        first = self.create(hour=10)
        second = self.create(hour=14)
        for booking in (first, second):
            self.app.admin_service.assign_driver(
                booking.booking_id, driver.driver_id
            )

        with self.assertRaisesRegex(ConflictError, "already booked"):
            self.service.update_booking(
                second.booking_id,
                self.customer.customer_id,
                time_value="10:30",
            )

    def test_update_assigned_booking_to_a_free_slot_is_allowed(self) -> None:
        driver = add_driver(self.app)
        booking = self.create(hour=10)
        self.app.admin_service.assign_driver(
            booking.booking_id, driver.driver_id
        )
        updated = self.service.update_booking(
            booking.booking_id,
            self.customer.customer_id,
            time_value="13:00",
        )
        self.assertEqual(updated.time.hour, 13)
        self.assertEqual(updated.driver_id, driver.driver_id)
        self.assertIs(updated.status, BookingStatus.ASSIGNED)


class CancelBookingTests(BookingTestCase):
    def test_customer_can_cancel_an_upcoming_booking(self) -> None:
        booking = self.create()
        cancelled = self.service.cancel_booking(
            booking.booking_id, self.customer.customer_id
        )
        self.assertIs(cancelled.status, BookingStatus.CANCELLED)
        self.assertEqual(cancelled.updated_at, FIXED_NOW)

    def test_cannot_cancel_twice(self) -> None:
        booking = self.create()
        self.service.cancel_booking(
            booking.booking_id, self.customer.customer_id
        )
        with self.assertRaisesRegex(OperationNotAllowedError, "cancelled"):
            self.service.cancel_booking(
                booking.booking_id, self.customer.customer_id
            )

    def test_other_customer_cannot_cancel(self) -> None:
        booking = self.create()
        with self.assertRaises(PermissionDeniedError):
            self.service.cancel_booking(
                booking.booking_id, self.other_customer.customer_id
            )

    def test_past_booking_cannot_be_cancelled(self) -> None:
        booking = self.create()
        self.clock.advance(days=2)
        with self.assertRaisesRegex(OperationNotAllowedError, "Past bookings"):
            self.service.cancel_booking(
                booking.booking_id, self.customer.customer_id
            )


class CompletionTests(BookingTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.driver = add_driver(self.app)
        self.other_driver = add_driver(
            self.app,
            name="Other Driver",
            username="otherdriver",
            email="other.driver@example.com",
            phone="07700 900403",
        )
        self.booking = self.create()

    def test_assigned_driver_can_complete_a_trip(self) -> None:
        self.app.admin_service.assign_driver(
            self.booking.booking_id, self.driver.driver_id
        )
        completed = self.service.complete_booking(
            self.booking.booking_id, self.driver.driver_id
        )
        self.assertIs(completed.status, BookingStatus.COMPLETED)

    def test_pending_booking_cannot_be_completed(self) -> None:
        with self.assertRaisesRegex(PermissionDeniedError, "not assigned"):
            self.service.complete_booking(
                self.booking.booking_id, self.driver.driver_id
            )

    def test_wrong_driver_cannot_complete(self) -> None:
        self.app.admin_service.assign_driver(
            self.booking.booking_id, self.driver.driver_id
        )
        with self.assertRaises(PermissionDeniedError):
            self.service.complete_booking(
                self.booking.booking_id, self.other_driver.driver_id
            )

    def test_cancelled_booking_cannot_be_completed(self) -> None:
        self.app.admin_service.assign_driver(
            self.booking.booking_id, self.driver.driver_id
        )
        self.service.cancel_booking(
            self.booking.booking_id, self.customer.customer_id
        )
        with self.assertRaisesRegex(OperationNotAllowedError, "assigned"):
            self.service.complete_booking(
                self.booking.booking_id, self.driver.driver_id
            )

    def test_completed_booking_cannot_be_completed_again(self) -> None:
        self.app.admin_service.assign_driver(
            self.booking.booking_id, self.driver.driver_id
        )
        self.service.complete_booking(
            self.booking.booking_id, self.driver.driver_id
        )
        with self.assertRaisesRegex(OperationNotAllowedError, "already"):
            self.service.complete_booking(
                self.booking.booking_id, self.driver.driver_id
            )


class DriverScheduleTests(BookingTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.driver = add_driver(self.app)
        self.other_driver = add_driver(
            self.app,
            name="Other Driver",
            username="otherdriver",
            email="other.driver@example.com",
            phone="07700 900403",
        )

    def assign(self, booking) -> None:
        self.app.admin_service.assign_driver(
            booking.booking_id, self.driver.driver_id
        )

    def test_upcoming_only_contains_assigned_future_trips(self) -> None:
        pending = self.create(hour=10)
        assigned = self.create(hour=12)
        cancelled = self.create(hour=14)
        completed = self.create(hour=16)
        self.assign(assigned)
        self.assign(cancelled)
        self.assign(completed)
        self.service.cancel_booking(cancelled.booking_id, self.customer.customer_id)
        self.service.complete_booking(completed.booking_id, self.driver.driver_id)

        upcoming = self.service.list_upcoming_for_driver(
            self.driver.driver_id
        )
        self.assertEqual([booking.booking_id for booking in upcoming], [assigned.booking_id])
        self.assertNotIn(pending.booking_id, [b.booking_id for b in upcoming])

    def test_past_trips_are_not_upcoming(self) -> None:
        past = self.create(hour=10)
        future = self.create(hour=16)
        self.assign(past)
        self.assign(future)
        self.clock.advance(days=1, hours=5)
        upcoming = self.service.list_upcoming_for_driver(
            self.driver.driver_id
        )
        self.assertEqual([booking.booking_id for booking in upcoming], [future.booking_id])

    def test_list_all_for_driver_excludes_cancelled_but_includes_completed(self) -> None:
        first = self.create(hour=10)
        second = self.create(hour=12)
        third = self.create(hour=14)
        for booking in (first, second, third):
            self.assign(booking)
        self.service.complete_booking(first.booking_id, self.driver.driver_id)
        self.service.cancel_booking(second.booking_id, self.customer.customer_id)
        all_bookings = self.service.list_all_for_driver(self.driver.driver_id)
        self.assertEqual(
            [booking.booking_id for booking in all_bookings], [first.booking_id, third.booking_id]
        )

    def test_unknown_driver_raises(self) -> None:
        with self.assertRaises(NotFoundError):
            self.service.list_upcoming_for_driver("D9999")
        with self.assertRaises(NotFoundError):
            self.service.list_all_for_driver("D9999")

    def test_trips_for_other_drivers_are_hidden(self) -> None:
        booking = self.create()
        self.app.admin_service.assign_driver(
            booking.booking_id, self.other_driver.driver_id
        )
        self.assertEqual(
            self.service.list_upcoming_for_driver(self.driver.driver_id), []
        )


class ConflictDetectionTests(BookingTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.driver = add_driver(self.app)
        self.booking = self.create(hour=10)
        self.app.admin_service.assign_driver(
            self.booking.booking_id, self.driver.driver_id
        )
        self.start = self.booking.scheduled_at

    def entries(self, start):
        return self.service.driver_conflicts(
            self.driver.driver_id, start
        )

    def test_overlapping_start_is_a_conflict(self) -> None:
        self.assertEqual(len(self.entries(self.start + timedelta(minutes=30))), 1)

    def test_one_minute_before_the_trip_is_a_conflict(self) -> None:
        self.assertEqual(len(self.entries(self.start - timedelta(minutes=1))), 1)

    def test_start_at_the_exact_end_is_allowed(self) -> None:
        self.assertEqual(
            self.service.driver_conflicts(
                self.driver.driver_id, self.start + timedelta(minutes=60)
            ),
            [],
        )

    def test_earlier_trip_ending_when_this_one_starts_is_allowed(self) -> None:
        self.assertEqual(
            self.service.driver_conflicts(
                self.driver.driver_id, self.start - timedelta(minutes=60)
            ),
            [],
        )

    def test_own_booking_can_be_excluded(self) -> None:
        self.assertFalse(
            self.service.is_driver_available(
                self.driver.driver_id, self.start
            )
        )
        self.assertTrue(
            self.service.is_driver_available(
                self.driver.driver_id,
                self.start,
                exclude_booking_id=self.booking.booking_id,
            )
        )

    def test_cancelled_trips_freeze_the_slot(self) -> None:
        self.service.cancel_booking(
            self.booking.booking_id, self.customer.customer_id
        )
        self.assertTrue(
            self.service.is_driver_available(
                self.driver.driver_id, self.start
            )
        )


if __name__ == "__main__":
    unittest.main()
