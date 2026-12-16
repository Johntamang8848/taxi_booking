"""Tests for the CSV text-file repositories."""

from __future__ import annotations

import tempfile
import unittest
from datetime import date, datetime, time
from pathlib import Path

from taxi.errors import DataStorageError, NotFoundError
from taxi.models import Admin, Booking, BookingStatus, Customer, Driver
from taxi.repositories import (
    AdminRepository,
    BookingRepository,
    CustomerRepository,
    DriverRepository,
)

CUSTOMER_HEADER = (
    "customer_id,name,address,phone,email,password_hash,created_at\n"
)


def write_csv(path: Path, header: str, rows: list[str]) -> None:
    path.write_text(header + "\n".join(rows) + "\n", encoding="utf-8")


def customer_row(identifier: str = "C0001", email: str = "jane@example.com") -> str:
    return (
        f'{identifier},Jane Doe,"14 Maple Avenue, Bedford",07700 900201,'
        f'{email},hash,2026-12-08T09:00:00\n'
    )


class RepositoryTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self._temp = tempfile.TemporaryDirectory()
        self.addCleanup(self._temp.cleanup)
        self.directory = Path(self._temp.name)

    def path(self, name: str) -> Path:
        return self.directory / name


class CustomerRepositoryTests(RepositoryTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.repo = CustomerRepository(self.path("customers.csv"))

    def test_creates_file_with_header(self) -> None:
        self.assertTrue(self.path("customers.csv").exists())
        self.assertEqual(
            self.path("customers.csv").read_text(encoding="utf-8"),
            CUSTOMER_HEADER,
        )
        self.assertEqual(self.repo.list_all(), [])

    def test_add_generates_sequential_ids(self) -> None:
        first = self.repo.add(
            Customer(
                customer_id="",
                name="Jane Doe",
                address="14 Maple Avenue",
                phone="07700 900201",
                email="jane@example.com",
                password_hash="hash",
                created_at=datetime(2026, 12, 8, 9, 0),
            )
        )
        second = self.repo.add(
            Customer(
                customer_id="",
                name="John Smith",
                address="15 Maple Avenue",
                phone="07700 900202",
                email="john@example.com",
                password_hash="hash",
                created_at=datetime(2026, 12, 8, 9, 5),
            )
        )
        self.assertEqual(first.customer_id, "C0001")
        self.assertEqual(second.customer_id, "C0002")

    def test_add_keeps_explicit_id_and_rejects_duplicates(self) -> None:
        customer = Customer(
            customer_id="C0042",
            name="Jane Doe",
            address="14 Maple Avenue",
            phone="07700 900201",
            email="jane@example.com",
            password_hash="hash",
        )
        self.assertEqual(self.repo.add(customer).customer_id, "C0042")
        with self.assertRaisesRegex(DataStorageError, "already exists"):
            self.repo.add(
                Customer(
                    customer_id="C0042",
                    name="Other",
                    address="Somewhere",
                    phone="07700 900999",
                    email="other@example.com",
                    password_hash="hash",
                )
            )

    def test_ids_continue_after_the_highest_existing_number(self) -> None:
        self.repo.add(
            Customer(
                customer_id="C0007",
                name="Jane Doe",
                address="14 Maple Avenue",
                phone="07700 900201",
                email="jane@example.com",
                password_hash="hash",
            )
        )
        created = self.repo.add(
            Customer(
                customer_id="",
                name="John Smith",
                address="15 Maple Avenue",
                phone="07700 900202",
                email="john@example.com",
                password_hash="hash",
            )
        )
        self.assertEqual(created.customer_id, "C0008")

    def test_data_survives_a_new_repository_instance(self) -> None:
        self.repo.add(
            Customer(
                customer_id="",
                name="Jane Doe",
                address="14 Maple Avenue",
                phone="07700 900201",
                email="jane@example.com",
                password_hash="hash",
                created_at=datetime(2026, 12, 8, 9, 0),
            )
        )
        reloaded = CustomerRepository(self.path("customers.csv"))
        customer = reloaded.get("C0001")
        assert customer is not None
        self.assertEqual(customer.name, "Jane Doe")
        self.assertEqual(customer.created_at, datetime(2026, 12, 8, 9, 0))

    def test_email_lookup_is_case_insensitive_and_trimmed(self) -> None:
        self.repo.add(
            Customer(
                customer_id="",
                name="Jane Doe",
                address="14 Maple Avenue",
                phone="07700 900201",
                email="jane@example.com",
                password_hash="hash",
            )
        )
        self.assertIsNotNone(self.repo.get_by_email("  JANE@EXAMPLE.COM "))
        self.assertIsNone(self.repo.get_by_email("nobody@example.com"))

    def test_update_persists_changes(self) -> None:
        created = self.repo.add(
            Customer(
                customer_id="",
                name="Jane Doe",
                address="14 Maple Avenue",
                phone="07700 900201",
                email="jane@example.com",
                password_hash="hash",
            )
        )
        created.address = "99 New Street"
        self.repo.update(created)
        reloaded = CustomerRepository(self.path("customers.csv"))
        stored = reloaded.get(created.customer_id)
        assert stored is not None
        self.assertEqual(stored.address, "99 New Street")

    def test_update_missing_record_raises(self) -> None:
        missing = Customer(
            customer_id="C9999",
            name="Missing",
            address="Nowhere",
            phone="07700 900999",
            email="missing@example.com",
            password_hash="hash",
        )
        with self.assertRaisesRegex(NotFoundError, "C9999"):
            self.repo.update(missing)

    def test_delete_reports_whether_a_row_was_removed(self) -> None:
        created = self.repo.add(
            Customer(
                customer_id="",
                name="Jane Doe",
                address="14 Maple Avenue",
                phone="07700 900201",
                email="jane@example.com",
                password_hash="hash",
            )
        )
        self.assertTrue(self.repo.delete(created.customer_id))
        self.assertFalse(self.repo.delete(created.customer_id))
        self.assertIsNone(self.repo.get(created.customer_id))

    def test_blank_lines_and_utf8_bom_are_tolerated(self) -> None:
        content = (
            "\ufeff" + CUSTOMER_HEADER + customer_row() + "\n\n"
        )
        self.path("customers.csv").write_text(content, encoding="utf-8")
        repo = CustomerRepository(self.path("customers.csv"))
        self.assertEqual(len(repo.list_all()), 1)

    def test_missing_required_column_is_reported(self) -> None:
        self.path("customers.csv").write_text(
            "customer_id,name,email\nC0001,Jane,jane@example.com\n",
            encoding="utf-8",
        )
        with self.assertRaisesRegex(DataStorageError, "missing required column"):
            CustomerRepository(self.path("customers.csv")).list_all()

    def test_duplicate_ids_in_file_are_reported(self) -> None:
        write_csv(
            self.path("customers.csv"),
            CUSTOMER_HEADER,
            [customer_row(), customer_row()],
        )
        with self.assertRaisesRegex(DataStorageError, "duplicate customer_id"):
            CustomerRepository(self.path("customers.csv")).list_all()

    def test_invalid_timestamp_is_reported(self) -> None:
        write_csv(
            self.path("customers.csv"),
            CUSTOMER_HEADER,
            [
                'C0001,Jane Doe,14 Maple Avenue,07700 900201,'
                "jane@example.com,hash,not-a-date"
            ],
        )
        with self.assertRaisesRegex(DataStorageError, "created_at"):
            CustomerRepository(self.path("customers.csv")).list_all()

    def test_missing_id_is_reported(self) -> None:
        write_csv(
            self.path("customers.csv"),
            CUSTOMER_HEADER,
            [
                ',Jane Doe,14 Maple Avenue,07700 900201,'
                "jane@example.com,hash,2026-12-08T09:00:00"
            ],
        )
        with self.assertRaisesRegex(DataStorageError, "missing customer_id"):
            CustomerRepository(self.path("customers.csv")).list_all()


class DriverRepositoryTests(RepositoryTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.repo = DriverRepository(self.path("drivers.csv"))

    def test_boolean_and_driver_fields_round_trip(self) -> None:
        created = self.repo.add(
            Driver(
                driver_id="",
                name="Daniel Brooks",
                phone="07700 900101",
                email="daniel@example.com",
                username="driver1",
                password_hash="hash",
                active=False,
                created_at=datetime(2026, 12, 8, 9, 0),
            )
        )
        reloaded = DriverRepository(self.path("drivers.csv")).get(
            created.driver_id
        )
        assert reloaded is not None
        self.assertFalse(reloaded.active)
        self.assertEqual(reloaded.username, "driver1")

    def test_list_active_excludes_inactive_drivers(self) -> None:
        for index, active in enumerate((True, False, True), start=1):
            self.repo.add(
                Driver(
                    driver_id="",
                    name=f"Driver {index}",
                    phone="07700 900101",
                    email=f"driver{index}@example.com",
                    username=f"driver{index}",
                    password_hash="hash",
                    active=active,
                )
            )
        self.assertEqual(
            [driver.driver_id for driver in self.repo.list_active()],
            ["D0001", "D0003"],
        )

    def test_username_lookup_is_case_insensitive(self) -> None:
        self.repo.add(
            Driver(
                driver_id="",
                name="Daniel Brooks",
                phone="07700 900101",
                email="daniel@example.com",
                username="DriverOne",
                password_hash="hash",
            )
        )
        self.assertIsNotNone(self.repo.get_by_username("driverone"))
        self.assertIsNone(self.repo.get_by_username("missing"))

    def test_invalid_boolean_value_is_reported(self) -> None:
        self.path("drivers.csv").write_text(
            "driver_id,name,phone,email,username,password_hash,active,created_at\n"
            "D0001,Daniel,07700 900101,daniel@example.com,driver1,hash,maybe,"
            "2026-12-08T09:00:00\n",
            encoding="utf-8",
        )
        with self.assertRaisesRegex(DataStorageError, "active"):
            DriverRepository(self.path("drivers.csv")).list_all()


class AdminRepositoryTests(RepositoryTestCase):
    def test_admin_round_trip_and_username_lookup(self) -> None:
        repo = AdminRepository(self.path("admins.csv"))
        created = repo.add(
            Admin(
                admin_id="",
                name="CityCab Administrator",
                phone="01234 567890",
                email="admin@example.com",
                username="admin",
                password_hash="hash",
                created_at=datetime(2026, 12, 8, 9, 0),
            )
        )
        self.assertEqual(created.admin_id, "A0001")
        reloaded = AdminRepository(self.path("admins.csv"))
        self.assertIsNotNone(reloaded.get_by_username("ADMIN"))
        self.assertEqual(reloaded.list_all()[0].name, "CityCab Administrator")


class BookingRepositoryTests(RepositoryTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.repo = BookingRepository(self.path("bookings.csv"))

    def make_booking(self, **overrides) -> Booking:
        values = {
            "booking_id": "",
            "customer_id": "C0001",
            "pickup": "Bedford Station",
            "dropoff": "Luton Airport",
            "date": date(2026, 12, 9),
            "time": time(9, 30),
            "driver_id": "D0001",
            "status": BookingStatus.ASSIGNED,
            "created_at": datetime(2026, 12, 8, 9, 0),
            "updated_at": datetime(2026, 12, 8, 9, 5),
        }
        values.update(overrides)
        return Booking(**values)

    def test_booking_round_trip_preserves_types(self) -> None:
        created = self.repo.add(self.make_booking())
        self.assertEqual(created.booking_id, "B0001")
        stored = BookingRepository(self.path("bookings.csv")).get("B0001")
        assert stored is not None
        self.assertEqual(stored.date, date(2026, 12, 9))
        self.assertEqual(stored.time, time(9, 30))
        self.assertIs(stored.status, BookingStatus.ASSIGNED)
        self.assertEqual(stored.driver_id, "D0001")
        self.assertEqual(stored.scheduled_at, datetime(2026, 12, 9, 9, 30))

    def test_bookings_are_filtered_by_customer_and_driver(self) -> None:
        self.repo.add(self.make_booking(customer_id="C0001", driver_id="D0001"))
        self.repo.add(self.make_booking(customer_id="C0002", driver_id="D0002"))
        self.repo.add(
            self.make_booking(customer_id="C0001", driver_id="D0002")
        )
        self.assertEqual(len(self.repo.list_for_customer("C0001")), 2)
        self.assertEqual(len(self.repo.list_for_driver("D0002")), 2)

    def test_invalid_status_is_reported(self) -> None:
        self.path("bookings.csv").write_text(
            "booking_id,customer_id,pickup,dropoff,date,time,driver_id,status,"
            "created_at,updated_at\n"
            "B0001,C0001,Bedford,Luton,2026-12-09,09:30,D0001,Flying,"
            "2026-12-08T09:00:00,2026-12-08T09:00:00\n",
            encoding="utf-8",
        )
        with self.assertRaisesRegex(DataStorageError, "invalid booking status"):
            BookingRepository(self.path("bookings.csv")).list_all()

    def test_invalid_date_is_reported(self) -> None:
        self.path("bookings.csv").write_text(
            "booking_id,customer_id,pickup,dropoff,date,time,driver_id,status,"
            "created_at,updated_at\n"
            "B0001,C0001,Bedford,Luton,09/12/2026,09:30,D0001,Pending,"
            "2026-12-08T09:00:00,2026-12-08T09:00:00\n",
            encoding="utf-8",
        )
        with self.assertRaisesRegex(DataStorageError, "date"):
            BookingRepository(self.path("bookings.csv")).list_all()


if __name__ == "__main__":
    unittest.main()
