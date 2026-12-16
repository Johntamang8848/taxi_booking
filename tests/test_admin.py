"""Tests for administrator assignment and overlap prevention."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from taxi.errors import (
    ConflictError,
    NotFoundError,
    OperationNotAllowedError,
)
from taxi.models import BookingStatus

from tests.helpers import add_customer, add_driver, make_app, slot


class AdminTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self._temp = tempfile.TemporaryDirectory()
        self.addCleanup(self._temp.cleanup)
        self.directory = Path(self._temp.name)
        self.app, self.clock = make_app(self.directory)
        self.service = self.app.admin_service
        self.bookings = self.app.booking_service
        self.customer = add_customer(self.app)
        self.alice = add_driver(
            self.app,
            name="Alice Adams",
            username="alice",
            email="alice@example.com",
            phone="07700 900411",
        )
        self.bob = add_driver(
            self.app,
            name="Bob Brown",
            username="bob",
            email="bob@example.com",
            phone="07700 900412",
        )
        self.inactive = add_driver(
            self.app,
            name="Colin Clark",
            username="colin",
            email="colin@example.com",
            phone="07700 900413",
            active=False,
        )

    def create(self, *, hour: int = 10, minute: int = 0, days: int = 1):
        trip_date, trip_time = slot(
            self.clock, days=days, hour=hour, minute=minute
        )
        return self.bookings.create_booking(
            self.customer.customer_id,
            "Bedford Station",
            "Luton Airport",
            trip_date,
            trip_time,
        )


class AssignmentTests(AdminTestCase):
    def test_assign_driver_sets_status_and_driver(self) -> None:
        booking = self.create()
        assigned = self.service.assign_driver(
            booking.booking_id, self.alice.driver_id
        )
        self.assertEqual(assigned.driver_id, self.alice.driver_id)
        self.assertIs(assigned.status, BookingStatus.ASSIGNED)

    def test_assigning_the_same_driver_again_is_rejected(self) -> None:
        booking = self.create()
        self.service.assign_driver(booking.booking_id, self.alice.driver_id)
        with self.assertRaisesRegex(OperationNotAllowedError, "already assigned"):
            self.service.assign_driver(
                booking.booking_id, self.alice.driver_id
            )

    def test_reassigning_to_another_driver_is_allowed(self) -> None:
        booking = self.create()
        self.service.assign_driver(booking.booking_id, self.alice.driver_id)
        reassigned = self.service.assign_driver(
            booking.booking_id, self.bob.driver_id
        )
        self.assertEqual(reassigned.driver_id, self.bob.driver_id)
        self.assertIs(reassigned.status, BookingStatus.ASSIGNED)

    def test_unknown_booking_is_rejected(self) -> None:
        with self.assertRaises(NotFoundError):
            self.service.assign_driver("B9999", self.alice.driver_id)

    def test_unknown_driver_is_rejected(self) -> None:
        booking = self.create()
        with self.assertRaisesRegex(NotFoundError, "Driver"):
            self.service.assign_driver(booking.booking_id, "D9999")

    def test_inactive_driver_cannot_be_assigned(self) -> None:
        booking = self.create()
        with self.assertRaisesRegex(OperationNotAllowedError, "inactive"):
            self.service.assign_driver(
                booking.booking_id, self.inactive.driver_id
            )

    def test_past_booking_cannot_be_assigned(self) -> None:
        booking = self.create()
        self.clock.advance(days=2)
        with self.assertRaisesRegex(OperationNotAllowedError, "upcoming"):
            self.service.assign_driver(booking.booking_id, self.alice.driver_id)

    def test_completed_booking_cannot_be_assigned(self) -> None:
        booking = self.create()
        self.service.assign_driver(booking.booking_id, self.alice.driver_id)
        self.bookings.complete_booking(
            booking.booking_id, self.alice.driver_id
        )
        with self.assertRaisesRegex(OperationNotAllowedError, "completed"):
            self.service.assign_driver(booking.booking_id, self.bob.driver_id)

    def test_cancelled_booking_cannot_be_assigned(self) -> None:
        booking = self.create()
        self.bookings.cancel_booking(
            booking.booking_id, self.customer.customer_id
        )
        with self.assertRaisesRegex(OperationNotAllowedError, "cancelled"):
            self.service.assign_driver(booking.booking_id, self.alice.driver_id)


class OverlapTests(AdminTestCase):
    def test_overlapping_assignments_are_blocked(self) -> None:
        first = self.create(hour=10)
        second = self.create(hour=10, minute=30)
        self.service.assign_driver(first.booking_id, self.alice.driver_id)
        with self.assertRaisesRegex(ConflictError, "already have booking"):
            self.service.assign_driver(second.booking_id, self.alice.driver_id)

    def test_booking_ending_before_another_starts_is_allowed(self) -> None:
        first = self.create(hour=10)
        second = self.create(hour=11)
        self.service.assign_driver(first.booking_id, self.alice.driver_id)
        assigned = self.service.assign_driver(
            second.booking_id, self.alice.driver_id
        )
        self.assertIs(assigned.status, BookingStatus.ASSIGNED)

    def test_booking_starting_before_another_ends_is_blocked(self) -> None:
        first = self.create(hour=10)
        second = self.create(hour=9, minute=30)
        self.service.assign_driver(first.booking_id, self.alice.driver_id)
        with self.assertRaises(ConflictError):
            self.service.assign_driver(second.booking_id, self.alice.driver_id)

    def test_different_drivers_can_cover_the_same_slot(self) -> None:
        first = self.create(hour=10)
        second = self.create(hour=10)
        self.service.assign_driver(first.booking_id, self.alice.driver_id)
        assigned = self.service.assign_driver(
            second.booking_id, self.bob.driver_id
        )
        self.assertEqual(assigned.driver_id, self.bob.driver_id)

    def test_cancelled_trip_does_not_block_the_slot(self) -> None:
        first = self.create(hour=10)
        second = self.create(hour=10)
        self.service.assign_driver(first.booking_id, self.alice.driver_id)
        self.bookings.cancel_booking(
            first.booking_id, self.customer.customer_id
        )
        assigned = self.service.assign_driver(
            second.booking_id, self.alice.driver_id
        )
        self.assertIs(assigned.status, BookingStatus.ASSIGNED)

    def test_completed_trip_does_not_block_the_slot(self) -> None:
        first = self.create(hour=10)
        second = self.create(hour=10)
        self.service.assign_driver(first.booking_id, self.alice.driver_id)
        self.bookings.complete_booking(
            first.booking_id, self.alice.driver_id
        )
        assigned = self.service.assign_driver(
            second.booking_id, self.alice.driver_id
        )
        self.assertIs(assigned.status, BookingStatus.ASSIGNED)

    def test_reassignment_is_checked_against_the_new_driver(self) -> None:
        first = self.create(hour=10)
        second = self.create(hour=10)
        self.service.assign_driver(first.booking_id, self.alice.driver_id)
        self.service.assign_driver(second.booking_id, self.bob.driver_id)
        with self.assertRaises(ConflictError):
            self.service.assign_driver(
                second.booking_id, self.alice.driver_id
            )


class AvailableDriverTests(AdminTestCase):
    def test_lists_only_free_active_drivers(self) -> None:
        first = self.create(hour=10)
        second = self.create(hour=10)
        self.service.assign_driver(first.booking_id, self.alice.driver_id)
        available = self.service.list_available_drivers(second.booking_id)
        self.assertEqual([driver.driver_id for driver in available], [self.bob.driver_id])

    def test_available_drivers_are_sorted_by_name(self) -> None:
        booking = self.create()
        available = self.service.list_available_drivers(booking.booking_id)
        self.assertEqual(
            [driver.name for driver in available],
            ["Alice Adams", "Bob Brown"],
        )

    def test_own_driver_stays_available_when_checking_the_same_booking(self) -> None:
        booking = self.create()
        self.service.assign_driver(booking.booking_id, self.alice.driver_id)
        available = self.service.list_available_drivers(booking.booking_id)
        self.assertIn(self.alice.driver_id, [driver.driver_id for driver in available])
        self.assertEqual(len(available), 2)

    def test_unassigning_frees_the_driver(self) -> None:
        first = self.create(hour=10)
        second = self.create(hour=10)
        self.service.assign_driver(first.booking_id, self.alice.driver_id)
        self.service.unassign_driver(first.booking_id)
        available = self.service.list_available_drivers(second.booking_id)
        self.assertIn(self.alice.driver_id, [driver.driver_id for driver in available])


class UnassignTests(AdminTestCase):
    def test_unassign_returns_booking_to_pending(self) -> None:
        booking = self.create()
        self.service.assign_driver(booking.booking_id, self.alice.driver_id)
        updated = self.service.unassign_driver(booking.booking_id)
        self.assertEqual(updated.driver_id, "")
        self.assertIs(updated.status, BookingStatus.PENDING)

    def test_unassign_pending_booking_is_rejected(self) -> None:
        booking = self.create()
        with self.assertRaisesRegex(OperationNotAllowedError, "Only assigned"):
            self.service.unassign_driver(booking.booking_id)

    def test_unassign_completed_booking_is_rejected(self) -> None:
        booking = self.create()
        self.service.assign_driver(booking.booking_id, self.alice.driver_id)
        self.bookings.complete_booking(
            booking.booking_id, self.alice.driver_id
        )
        with self.assertRaises(OperationNotAllowedError):
            self.service.unassign_driver(booking.booking_id)

    def test_unassign_past_booking_is_rejected(self) -> None:
        booking = self.create()
        self.service.assign_driver(booking.booking_id, self.alice.driver_id)
        self.clock.advance(days=2)
        with self.assertRaisesRegex(OperationNotAllowedError, "Past bookings"):
            self.service.unassign_driver(booking.booking_id)


class AdminViewTests(AdminTestCase):
    def test_list_drivers_puts_active_drivers_first(self) -> None:
        drivers = self.service.list_drivers()
        self.assertEqual(
            [driver.driver_id for driver in drivers],
            [self.alice.driver_id, self.bob.driver_id, self.inactive.driver_id],
        )

    def test_list_all_bookings_is_sorted(self) -> None:
        later = self.create(hour=15)
        earlier = self.create(hour=9)
        bookings = self.service.list_all_bookings()
        self.assertEqual(
            [booking.booking_id for booking in bookings],
            [earlier.booking_id, later.booking_id],
        )

    def test_list_assignable_bookings_excludes_past_and_inactive(self) -> None:
        upcoming = self.create(hour=15)
        past = self.create(hour=10)
        cancelled = self.create(hour=16)
        self.clock.advance(days=1, hours=2)
        self.bookings.cancel_booking(
            cancelled.booking_id, self.customer.customer_id
        )
        assignable = self.service.list_assignable_bookings()
        self.assertEqual(
            [booking.booking_id for booking in assignable],
            [upcoming.booking_id],
        )
        self.assertNotIn(past.booking_id, [b.booking_id for b in assignable])

    def test_driver_schedule_includes_all_non_cancelled_trips(self) -> None:
        first = self.create(hour=10)
        second = self.create(hour=12)
        third = self.create(hour=14)
        for booking in (first, second, third):
            self.service.assign_driver(booking.booking_id, self.alice.driver_id)
        self.bookings.complete_booking(first.booking_id, self.alice.driver_id)
        self.bookings.cancel_booking(
            second.booking_id, self.customer.customer_id
        )
        schedule = self.service.driver_schedule(self.alice.driver_id)
        self.assertEqual(
            [booking.booking_id for booking in schedule],
            [first.booking_id, third.booking_id],
        )

    def test_driver_schedule_for_unknown_driver(self) -> None:
        with self.assertRaises(NotFoundError):
            self.service.driver_schedule("D9999")

    def test_get_driver(self) -> None:
        self.assertEqual(
            self.service.get_driver(self.alice.driver_id).name, "Alice Adams"
        )
        with self.assertRaises(NotFoundError):
            self.service.get_driver("D9999")


if __name__ == "__main__":
    unittest.main()
