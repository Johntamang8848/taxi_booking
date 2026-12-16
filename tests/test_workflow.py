"""End-to-end workflow tests, including persistence across restarts."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from taxi.config import DEMO_CUSTOMER_EMAIL
from taxi.demo import seed_demo_data
from taxi.models import BookingStatus

from tests.helpers import FakeClock, make_app, slot


class EndToEndWorkflowTests(unittest.TestCase):
    def test_customer_booking_admin_assignment_and_driver_completion(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            clock = FakeClock()
            app, _ = make_app(directory, seed=True, clock=clock)
            self.assertTrue(app.default_accounts_seeded)

            # Customer registers and books a taxi.
            customer = app.auth.register_customer(
                "Jane Doe",
                "14 Maple Avenue, Bedford",
                "07700 900201",
                "jane@example.com",
                "Customer@123",
            )
            trip_date, trip_time = slot(clock, days=1, hour=9, minute=30)
            booking = app.booking_service.create_booking(
                customer.customer_id,
                "Bedford Railway Station",
                "Luton Airport Terminal",
                trip_date,
                trip_time,
            )
            self.assertIs(booking.status, BookingStatus.PENDING)

            # Administrator assigns a driver.
            admin = app.auth.login_admin("admin", "Admin@123")
            self.assertEqual(admin.name, "CityCab Administrator")
            driver = app.drivers.list_all()[0]
            assigned = app.admin_service.assign_driver(
                booking.booking_id, driver.driver_id
            )
            self.assertIs(assigned.status, BookingStatus.ASSIGNED)
            self.assertEqual(assigned.driver_id, driver.driver_id)

            # Driver sees the trip, then completes it after the journey.
            logged_in_driver = app.auth.login_driver(
                driver.username, "Driver@123"
            )
            upcoming = app.booking_service.list_upcoming_for_driver(
                logged_in_driver.driver_id
            )
            self.assertEqual(
                [item.booking_id for item in upcoming], [booking.booking_id]
            )
            completed = app.booking_service.complete_booking(
                booking.booking_id, logged_in_driver.driver_id
            )
            self.assertIs(completed.status, BookingStatus.COMPLETED)

            # A second trip is booked and then cancelled by the customer.
            second_date, second_time = slot(clock, days=2, hour=14, minute=0)
            second = app.booking_service.create_booking(
                customer.customer_id,
                "Bedford High Street",
                "Milton Keynes Central",
                second_date,
                second_time,
            )
            cancelled = app.booking_service.cancel_booking(
                second.booking_id, customer.customer_id
            )
            self.assertIs(cancelled.status, BookingStatus.CANCELLED)

            # Restart the application from the same text files.
            reloaded_app, _ = make_app(directory, seed=True, clock=clock)
            self.assertFalse(reloaded_app.default_accounts_seeded)

            reloaded_customer = reloaded_app.auth.login_customer(
                "jane@example.com", "Customer@123"
            )
            self.assertEqual(
                reloaded_customer.customer_id, customer.customer_id
            )

            reloaded_booking = reloaded_app.booking_service.get_booking(
                booking.booking_id
            )
            self.assertIs(reloaded_booking.status, BookingStatus.COMPLETED)
            self.assertEqual(reloaded_booking.driver_id, driver.driver_id)
            self.assertEqual(
                reloaded_booking.pickup, "Bedford Railway Station"
            )

            reloaded_second = reloaded_app.booking_service.get_booking(
                second.booking_id
            )
            self.assertIs(reloaded_second.status, BookingStatus.CANCELLED)

            reloaded_driver = reloaded_app.auth.login_driver(
                driver.username, "Driver@123"
            )
            self.assertEqual(
                reloaded_driver.driver_id, driver.driver_id
            )
            reloaded_admin = reloaded_app.auth.login_admin(
                "admin", "Admin@123"
            )
            self.assertEqual(reloaded_admin.admin_id, admin.admin_id)

            # All four human-readable files exist and contain data.
            for filename in (
                "customers.csv",
                "drivers.csv",
                "admins.csv",
                "bookings.csv",
            ):
                path = Path(directory) / filename
                self.assertTrue(path.exists(), filename)
                self.assertGreater(path.stat().st_size, 0, filename)
                self.assertIn(",", path.read_text(encoding="utf-8"))


class DemoDataTests(unittest.TestCase):
    def test_demo_data_is_idempotent(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            app, _ = make_app(directory, seed=True)
            customer, created = seed_demo_data(app)
            self.assertEqual(created, 2)
            self.assertEqual(customer.email, DEMO_CUSTOMER_EMAIL)

            bookings = app.booking_service.list_customer_bookings(
                customer.customer_id
            )
            self.assertEqual(len(bookings), 2)
            self.assertTrue(
                any(
                    booking.status is BookingStatus.ASSIGNED
                    for booking in bookings
                )
            )

            customer_again, created_again = seed_demo_data(app)
            self.assertEqual(created_again, 0)
            self.assertEqual(customer_again.customer_id, customer.customer_id)
            self.assertEqual(
                len(
                    app.booking_service.list_customer_bookings(
                        customer.customer_id
                    )
                ),
                2,
            )
            self.assertEqual(
                len(app.customers.list_all()),
                1,
            )

    def test_demo_requires_seeded_driver_for_assignment(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            app, _ = make_app(directory, seed=False)
            customer, created = seed_demo_data(app)
            self.assertEqual(created, 2)
            bookings = app.booking_service.list_customer_bookings(
                customer.customer_id
            )
            self.assertTrue(
                all(
                    booking.status is BookingStatus.PENDING
                    for booking in bookings
                )
            )


if __name__ == "__main__":
    unittest.main()
