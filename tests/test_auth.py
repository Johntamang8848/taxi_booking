"""Tests for customer registration and role-based login."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from taxi.errors import AuthenticationError, ConflictError, ValidationError
from taxi.models import Admin
from taxi.security import hash_password, verify_password

from tests.helpers import FIXED_NOW, FakeClock, add_driver, make_app


class AuthTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self._temp = tempfile.TemporaryDirectory()
        self.addCleanup(self._temp.cleanup)
        self.directory = Path(self._temp.name)
        self.app, self.clock = make_app(self.directory)
        self.auth = self.app.auth


class RegistrationTests(AuthTestCase):
    def test_registration_normalises_values_and_hashes_password(self) -> None:
        customer = self.auth.register_customer(
            "  Jane   Doe ",
            " 14 Maple Avenue,  Bedford ",
            "07700 900201",
            " Jane.Doe@Example.COM ",
            "Customer@123",
        )
        self.assertEqual(customer.customer_id, "C0001")
        self.assertEqual(customer.name, "Jane Doe")
        self.assertEqual(customer.address, "14 Maple Avenue, Bedford")
        self.assertEqual(customer.email, "jane.doe@example.com")
        self.assertNotEqual(customer.password_hash, "Customer@123")
        self.assertTrue(
            verify_password("Customer@123", customer.password_hash)
        )
        self.assertEqual(customer.created_at, FIXED_NOW)

    def test_registration_persists_to_text_file(self) -> None:
        self.auth.register_customer(
            "Jane Doe",
            "14 Maple Avenue",
            "07700 900201",
            "jane@example.com",
            "Customer@123",
        )
        contents = (self.directory / "customers.csv").read_text(encoding="utf-8")
        self.assertIn("jane@example.com", contents)
        self.assertNotIn("Customer@123", contents)
        self.assertIn("pbkdf2_sha256$", contents)

    def test_duplicate_email_is_rejected_case_insensitively(self) -> None:
        self.auth.register_customer(
            "Jane Doe",
            "14 Maple Avenue",
            "07700 900201",
            "jane@example.com",
            "Customer@123",
        )
        with self.assertRaisesRegex(ConflictError, "already exists"):
            self.auth.register_customer(
                "Janet Doe",
                "15 Maple Avenue",
                "07700 900202",
                "JANE@EXAMPLE.COM",
                "Customer@123",
            )

    def test_invalid_details_raise_validation_errors(self) -> None:
        cases = (
            ("J", "14 Maple Avenue", "07700 900201", "jane@example.com", "Customer@123"),
            ("Jane Doe", "", "07700 900201", "jane@example.com", "Customer@123"),
            ("Jane Doe", "14 Maple Avenue", "abc", "jane@example.com", "Customer@123"),
            ("Jane Doe", "14 Maple Avenue", "07700 900201", "invalid", "Customer@123"),
            ("Jane Doe", "14 Maple Avenue", "07700 900201", "jane@example.com", "short"),
        )
        for values in cases:
            with self.subTest(values=values[0:2] + (values[3],)):
                with self.assertRaises(ValidationError):
                    self.auth.register_customer(*values)


class CustomerLoginTests(AuthTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.customer = self.auth.register_customer(
            "Jane Doe",
            "14 Maple Avenue",
            "07700 900201",
            "jane@example.com",
            "Customer@123",
        )

    def test_login_with_normalised_email(self) -> None:
        logged_in = self.auth.login_customer(
            "  JANE@EXAMPLE.COM ", "Customer@123"
        )
        self.assertEqual(logged_in.customer_id, self.customer.customer_id)

    def test_wrong_password_is_rejected(self) -> None:
        with self.assertRaisesRegex(AuthenticationError, "Invalid email"):
            self.auth.login_customer("jane@example.com", "WrongPassword1")

    def test_unknown_email_is_rejected(self) -> None:
        with self.assertRaisesRegex(AuthenticationError, "Invalid email"):
            self.auth.login_customer("nobody@example.com", "Customer@123")

    def test_empty_credentials_are_rejected(self) -> None:
        with self.assertRaises(AuthenticationError):
            self.auth.login_customer("", "")


class DriverAndAdminLoginTests(AuthTestCase):
    def test_driver_login(self) -> None:
        driver = add_driver(self.app, username="driverx")
        logged_in = self.auth.login_driver(" DRIVERX ", "Password1")
        self.assertEqual(logged_in.driver_id, driver.driver_id)

    def test_driver_wrong_password(self) -> None:
        add_driver(self.app, username="driverx")
        with self.assertRaisesRegex(AuthenticationError, "Invalid username"):
            self.auth.login_driver("driverx", "WrongPassword1")

    def test_inactive_driver_cannot_log_in(self) -> None:
        add_driver(self.app, username="driverx", active=False)
        with self.assertRaisesRegex(AuthenticationError, "inactive"):
            self.auth.login_driver("driverx", "Password1")

    def test_admin_login(self) -> None:
        self.app.admins.add(
            Admin(
                admin_id="",
                name="Test Admin",
                phone="01234 567890",
                email="admin@example.com",
                username="adminuser",
                password_hash=hash_password("Password1", iterations=1_000),
                created_at=FIXED_NOW,
            )
        )
        logged_in = self.auth.login_admin("AdminUser", "Password1")
        self.assertEqual(logged_in.username, "adminuser")

    def test_admin_wrong_password(self) -> None:
        self.app.admins.add(
            Admin(
                admin_id="",
                name="Test Admin",
                phone="01234 567890",
                email="admin@example.com",
                username="adminuser",
                password_hash=hash_password("Password1", iterations=1_000),
                created_at=FIXED_NOW,
            )
        )
        with self.assertRaises(AuthenticationError):
            self.auth.login_admin("adminuser", "WrongPassword1")


class SeedAccountTests(unittest.TestCase):
    def test_default_accounts_are_created_once(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            clock = FakeClock()
            app, _ = make_app(directory, seed=True, clock=clock)
            self.assertTrue(app.default_accounts_seeded)
            admin = app.auth.login_admin("admin", "Admin@123")
            self.assertEqual(admin.name, "CityCab Administrator")
            for username in ("driver1", "driver2", "driver3"):
                driver = app.auth.login_driver(username, "Driver@123")
                self.assertTrue(driver.active)

            second, _ = make_app(directory, seed=True, clock=clock)
            self.assertFalse(second.default_accounts_seeded)
            self.assertEqual(len(second.drivers.list_all()), 3)
            self.assertEqual(len(second.admins.list_all()), 1)

    def test_seeding_is_disabled_for_isolated_tests(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            app, _ = make_app(directory, seed=False)
            self.assertFalse(app.default_accounts_seeded)
            self.assertEqual(app.drivers.list_all(), [])
            self.assertEqual(app.admins.list_all(), [])


if __name__ == "__main__":
    unittest.main()
